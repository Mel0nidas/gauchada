"""El Motor: la única pieza que habla con el modelo.

Interfaz chica: `responder(pedido, ruta_captura) -> str` (texto crudo en el idioma
de respuestas). Si algo sale mal levanta `ErrorDelMotor` con un tipo.
Se puede cambiar `MotorClaudeCode` por otro (por ejemplo, con clave de API)
sin tocar el resto.

Nunca se leen ni se muestran las credenciales de Claude Code: se llama al
programa `claude` y él usa la sesión que ya está iniciada.
"""

from __future__ import annotations

import atexit
import base64
import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
from datetime import datetime
import threading
from enum import Enum
from importlib import resources
from pathlib import Path
from typing import Callable, Protocol

from gauchada import diagnostico

TIEMPO_LIMITE = 30  # segundos
MODELO_POR_DEFECTO = "haiku"


class TipoDeError(Enum):
    SIN_INTERNET = "sin_internet"
    DEMORA = "demora"
    FALLA = "falla"
    SIN_SESION = "sin_sesion"
    SIN_CUPO = "sin_cupo"


class ErrorDelMotor(Exception):
    def __init__(self, tipo: TipoDeError, detalle: str = "", vuelve_a: datetime | None = None):
        super().__init__(f"{tipo.value}: {detalle}")
        self.tipo = tipo
        self.detalle = detalle
        self.vuelve_a = vuelve_a  # solo con SIN_CUPO: hora local a la que vuelve, si se sabe


class Motor(Protocol):
    def responder(self, pedido: str, ruta_captura: Path) -> str: ...


PARA_MAYORES = "Sos Gauchada, un asistente que ayuda a una persona mayor a la que le cuesta la computadora."
PARA_TODOS = "Sos Gauchada, un asistente que ayuda a una persona a usar su computadora."


def leer_instrucciones() -> str:
    texto = resources.files("gauchada").joinpath("instrucciones.txt").read_text(encoding="utf-8")
    from gauchada import estilo

    return texto if estilo.modo_mayores() else texto.replace(PARA_MAYORES, PARA_TODOS, 1)


def armar_pedido(pedido: str, ruta_captura: Path | None = None) -> str:
    return (
        f"Pedido de la persona: {pedido}\n"
        "La captura de su pantalla es la imagen de este mensaje.\n"
        "Respondé con el idioma de respuestas."
    )


def armar_mensaje(pedido: str, ruta_captura: Path) -> bytes:
    """El mensaje para `claude --input-format stream-json`: la captura adentro y el pedido.

    La imagen viaja en el mensaje: el modelo no tiene ninguna herramienta (ni para leer archivos)
    y contesta en una sola vuelta.
    """
    contenido: list[dict] = []
    try:
        datos = Path(ruta_captura).read_bytes()
    except OSError:
        datos = b""
    if datos:
        tipo = "image/png" if datos[:4] == b"\x89PNG" else "image/jpeg"
        contenido.append(
            {"type": "image", "source": {"type": "base64", "media_type": tipo, "data": base64.b64encode(datos).decode("ascii")}}
        )
    contenido.append({"type": "text", "text": armar_pedido(pedido)})
    mensaje = {"type": "user", "message": {"role": "user", "content": contenido}}
    return (json.dumps(mensaje, ensure_ascii=False) + "\n").encode("utf-8")


def resultado_de_la_salida(salida: str) -> str:
    """De la salida en renglones (`stream-json`), el renglón del resultado. Si no hay, la salida entera."""
    for renglon in reversed(salida.splitlines()):
        renglon = renglon.strip()
        if renglon.startswith("{") and '"type":"result"' in renglon.replace(" ", ""):
            return renglon
    return salida


def entorno_limpio(entorno: dict[str, str]) -> dict[str, str]:
    """Copia del entorno sin las variables que empiezan con CLAUDE o ANTHROPIC."""
    return {
        k: v
        for k, v in entorno.items()
        if not k.upper().startswith(("CLAUDE", "ANTHROPIC"))
    }


def hay_internet(timeout: float = 3.0) -> bool:
    try:
        with socket.create_connection(("api.anthropic.com", 443), timeout=timeout):
            return True
    except OSError:
        return False


def leer_salida_json(salida: str) -> str:
    """Saca el texto de la respuesta de `claude --output-format json`.

    Levanta ErrorDelMotor(FALLA) si la salida no se entiende o marca error.
    """
    try:
        datos = json.loads(salida)
    except (json.JSONDecodeError, TypeError) as e:
        raise ErrorDelMotor(TipoDeError.FALLA, "salida que no es JSON") from e
    if not isinstance(datos, dict):
        raise ErrorDelMotor(TipoDeError.FALLA, "salida JSON inesperada")
    if datos.get("is_error") or datos.get("subtype") not in (None, "success"):
        raise ErrorDelMotor(TipoDeError.FALLA, f"claude devolvió error: {datos.get('subtype')}")
    resultado = datos.get("result")
    if not isinstance(resultado, str):
        raise ErrorDelMotor(TipoDeError.FALLA, "respuesta sin texto")
    return resultado


Ejecutar = Callable[..., subprocess.CompletedProcess]


class MotorClaudeCode:
    """Llama a Claude Code sin ventana, con la sesión local."""

    def __init__(
        self,
        modelo: str = MODELO_POR_DEFECTO,
        tiempo_limite: float = TIEMPO_LIMITE,
        ejecutable: str | None = None,
        ejecutar: Ejecutar = subprocess.run,
        comprobar_internet: Callable[[], bool] = hay_internet,
        instrucciones: str | None = None,
    ):
        self.modelo = modelo
        self.tiempo_limite = tiempo_limite
        self.ejecutable = ejecutable
        # Con el ejecutor de siempre se usa uno propio que se puede cancelar (T02).
        self._real = ejecutar is subprocess.run
        self._ejecutar = self._correr_cancelable if self._real else ejecutar
        self._tibio: subprocess.Popen | None = None  # un claude ya arrancado, esperando el pedido
        self._base: Path | None = None
        self._instrucciones_escritas: str | None = None
        self._proceso: subprocess.Popen | None = None
        self._cancelado = False
        self._candado = threading.Lock()
        self._hay_internet = comprobar_internet
        self.instrucciones = instrucciones if instrucciones is not None else leer_instrucciones()

    def armar_comando(self, ejecutable: str, archivo_instrucciones: Path | str) -> list[str]:
        """El comando de Claude Code. El pedido y la captura no van acá: entran por la entrada estándar.

        - `--tools ""`: el modelo no tiene ninguna herramienta. No puede leer archivos (H11) ni
          hacer nada: mira la imagen del mensaje y contesta texto.
        - `--permission-prompts none` y `--restricted`: por las dudas, nada pide permiso y se
          ignoran los archivos de configuración del usuario.
        - Las instrucciones van en un archivo: la línea de comando de Windows no acepta más de
          unos 32.000 caracteres.
        """
        return [
            ejecutable,
            "-p",
            "--model", self.modelo,
            "--effort", "low",  # piensa menos antes de contestar: medido, un 25 % más rápido en lo difícil
            "--tools", "",
            "--restricted",
            "--permission-prompts", "none",
            "--strict-mcp-config",
            "--disable-slash-commands",
            "--no-session-persistence",
            "--system-prompt-file", str(archivo_instrucciones),
            "--input-format", "stream-json",
            "--output-format", "stream-json",
            "--verbose",
        ]

    def _error_de_conexion_o(self, tipo: TipoDeError, detalle: str) -> ErrorDelMotor:
        if not self._hay_internet():
            return ErrorDelMotor(TipoDeError.SIN_INTERNET, detalle)
        return ErrorDelMotor(tipo, detalle)

    # --- carpetas y proceso precalentado ---

    def _carpetas(self) -> tuple[Path, Path]:
        """Una carpeta vacía donde corre claude y el archivo de instrucciones. Duran lo que el motor."""
        if self._base is None:
            self._base = Path(tempfile.mkdtemp(prefix="gauchada-motor-"))
            (self._base / "trabajo").mkdir()
            atexit.register(self.cerrar)
        archivo = self._base / "instrucciones.txt"
        if self._instrucciones_escritas != self.instrucciones:
            archivo.write_text(self.instrucciones, encoding="utf-8")
            self._instrucciones_escritas = self.instrucciones
        return self._base / "trabajo", archivo

    def _opciones(self, trabajo: Path) -> dict:
        opciones: dict = {"cwd": str(trabajo), "env": entorno_limpio(dict(os.environ))}
        if os.name == "nt":
            opciones["creationflags"] = subprocess.CREATE_NO_WINDOW
        return opciones

    def precalentar(self) -> None:
        """Arranca claude antes de que llegue el pedido (tarda más de un segundo en estar listo).

        Queda esperando en su entrada estándar: no manda nada a ningún lado hasta que haya un
        pedido. Se llama al activarse el asistente; `enfriar` lo cierra si no se usó.
        """
        if not self._real:
            return
        with self._candado:
            if self._tibio is not None and self._tibio.poll() is None:
                return
            self._tibio = None
        ejecutable = self.ejecutable or shutil.which("claude")
        if not ejecutable:
            return
        try:
            trabajo, archivo = self._carpetas()
            proceso = subprocess.Popen(
                self.armar_comando(ejecutable, archivo),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                **self._opciones(trabajo),
            )
        except OSError:
            return
        with self._candado:
            if self._tibio is None:
                self._tibio, proceso = proceso, None
        if proceso is not None:  # otro hilo ya dejó uno
            _terminar(proceso)

    def enfriar(self) -> None:
        """Cierra el proceso precalentado que no se usó (al apagarse el asistente)."""
        with self._candado:
            proceso, self._tibio = self._tibio, None
        if proceso is not None:
            _terminar(proceso)

    def cerrar(self) -> None:
        self.enfriar()
        base, self._base = self._base, None
        self._instrucciones_escritas = None
        if base is not None:
            shutil.rmtree(base, ignore_errors=True)

    def responder(self, pedido: str, ruta_captura: Path) -> str:
        simulado = diagnostico.simulacion(os.environ.get("GAUCHADA_SIMULAR"))
        if simulado is not None:
            # Para probar cada caso sin llamar a Claude ni gastar el cupo.
            raise ErrorDelMotor(TipoDeError(simulado.tipo), "simulado", simulado.vuelve_a)
        ejecutable = self.ejecutable or shutil.which("claude")
        if not ejecutable:
            raise ErrorDelMotor(TipoDeError.SIN_SESION, "no se encontró el programa claude")
        try:
            trabajo, archivo = self._carpetas()
        except OSError as e:
            raise ErrorDelMotor(TipoDeError.FALLA, f"no se pudo preparar la carpeta: {e}") from e
        comando = self.armar_comando(ejecutable, archivo)
        try:
            proceso = self._ejecutar(
                comando,
                input=armar_mensaje(pedido, ruta_captura),
                capture_output=True,
                timeout=self.tiempo_limite,
                **self._opciones(trabajo),
            )
        except subprocess.TimeoutExpired as e:
            raise self._error_de_conexion_o(TipoDeError.DEMORA, "tiempo límite") from e
        except FileNotFoundError as e:
            raise ErrorDelMotor(TipoDeError.SIN_SESION, f"no está el programa claude: {e}") from e
        except OSError as e:
            raise ErrorDelMotor(TipoDeError.FALLA, f"no se pudo arrancar claude: {e}") from e
        salida = resultado_de_la_salida((proceso.stdout or b"").decode("utf-8", errors="replace"))
        errores = (proceso.stderr or b"").decode("utf-8", errors="replace")
        motivo = diagnostico.diagnosticar(salida, errores, proceso.returncode)
        if motivo is not None:
            raise ErrorDelMotor(TipoDeError(motivo.tipo), f"código de salida {proceso.returncode}", motivo.vuelve_a)
        if proceso.returncode != 0:
            # claude puede terminar con código distinto de 0 y aun así explicar el error en la
            # salida; igual se trata como falla.
            raise self._error_de_conexion_o(TipoDeError.FALLA, f"código de salida {proceso.returncode}")
        try:
            return leer_salida_json(salida)
        except ErrorDelMotor as e:
            raise self._error_de_conexion_o(e.tipo, e.detalle) from e

    # --- cancelar (T02) ---

    def cancelar(self) -> None:
        """Termina el proceso de claude en curso, si hay uno. Se puede llamar desde otro hilo.

        Si no hay ninguno corriendo no hace nada: lo que todavía no arrancó lo frena
        quien llama (ver `activacion.MotorVigilado`).
        """
        with self._candado:
            proceso = self._proceso
            if proceso is None or proceso.poll() is not None:
                return
            self._cancelado = True
        _terminar(proceso)

    def _correr_cancelable(self, comando, *, timeout=None, capture_output=False, **opciones):
        """Como `subprocess.run`, pero guarda el proceso para poder cancelarlo."""
        if capture_output:
            opciones["stdout"] = subprocess.PIPE
            opciones["stderr"] = subprocess.PIPE
        entrada = opciones.pop("input", None)
        if entrada is not None:
            opciones["stdin"] = subprocess.PIPE
        with self._candado:
            self._cancelado = False
            proceso, self._tibio = self._tibio, None
            if proceso is not None and proceso.poll() is not None:
                proceso = None  # el precalentado se murió: se arranca uno nuevo
            if proceso is None:
                proceso = subprocess.Popen(comando, **opciones)
            self._proceso = proceso
        try:
            try:
                salida, errores, codigo = _leer_hasta_la_respuesta(proceso, entrada, timeout)
            except subprocess.TimeoutExpired:
                _terminar(proceso)
                proceso.communicate()
                raise
        finally:
            with self._candado:
                self._proceso = None
                cancelado, self._cancelado = self._cancelado, False
        if cancelado:
            raise ErrorDelMotor(TipoDeError.FALLA, "cancelado")
        return subprocess.CompletedProcess(comando, codigo, salida, errores)


def texto_del_asistente(renglon: str) -> str | None:
    """De un renglón de `stream-json`, el texto de la respuesta del modelo. None si no lo es.

    Los avisos que arma el propio claude (sin cupo, sin sesión, error de la API) no cuentan:
    esos se diagnostican con el renglón del resultado, como siempre.
    """
    if '"assistant"' not in renglon:
        return None
    try:
        datos = json.loads(renglon)
    except json.JSONDecodeError:
        return None
    if not isinstance(datos, dict) or datos.get("type") != "assistant" or datos.get("error"):
        return None
    mensaje = datos.get("message")
    if not isinstance(mensaje, dict) or mensaje.get("model") == "<synthetic>":
        return None
    partes = mensaje.get("content")
    if not isinstance(partes, list):
        return None
    texto = "".join(p.get("text", "") for p in partes if isinstance(p, dict) and p.get("type") == "text")
    return texto if texto.strip() else None


def _leer_hasta_la_respuesta(proceso: subprocess.Popen, entrada: bytes | None, timeout: float | None):
    """Manda el pedido y devuelve (salida, errores, código) apenas llega la respuesta del modelo.

    claude tarda cerca de un segundo más en cerrar después de contestar: no se lo espera. Si en
    vez de una respuesta llega un error, se lee todo hasta el final, como hace `communicate`.
    """
    import queue

    renglones: queue.Queue[bytes | None] = queue.Queue()
    errores: list[bytes] = []

    def leer_salida() -> None:
        try:
            for renglon in proceso.stdout:
                renglones.put(renglon)
        except (OSError, ValueError):
            pass
        renglones.put(None)

    def leer_errores() -> None:
        try:
            errores.append(proceso.stderr.read())
        except (OSError, ValueError):
            pass

    def mandar() -> None:
        try:
            if entrada is not None:
                proceso.stdin.write(entrada)
            proceso.stdin.close()
        except (OSError, ValueError):
            pass

    hilos = [threading.Thread(target=f, daemon=True) for f in (leer_salida, leer_errores)]
    if proceso.stdin is not None:
        hilos.append(threading.Thread(target=mandar, daemon=True))
    for hilo in hilos:
        hilo.start()
    limite = None if timeout is None else time.monotonic() + timeout
    leidos: list[bytes] = []
    while True:
        try:
            renglon = renglones.get(timeout=None if limite is None else max(0.0, limite - time.monotonic()))
        except queue.Empty:
            raise subprocess.TimeoutExpired(proceso.args, timeout) from None
        if renglon is None:
            break
        leidos.append(renglon)
        texto = texto_del_asistente(renglon.decode("utf-8", errors="replace"))
        if texto is not None:
            # Ya está la respuesta: el proceso termina solo, en segundo plano.
            threading.Thread(target=_despedir, args=(proceso,), daemon=True).start()
            listo = json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": texto})
            return listo.encode("utf-8"), b"", 0
    try:
        proceso.wait(timeout=5)
    except subprocess.TimeoutExpired:
        _terminar(proceso)
    hilos[1].join(timeout=2)
    return b"".join(leidos), b"".join(errores), proceso.returncode


def _despedir(proceso: subprocess.Popen) -> None:
    """Deja que un claude que ya contestó cierre solo; si no cierra, lo termina."""
    try:
        proceso.wait(timeout=10)
    except subprocess.TimeoutExpired:
        _terminar(proceso)


def _terminar(proceso: subprocess.Popen) -> None:
    """Termina el proceso y los que haya abierto."""
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/PID", str(proceso.pid), "/T", "/F"],
                capture_output=True,
                timeout=5,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
    try:
        proceso.kill()
    except OSError:
        pass


class MotorDeMentira:
    """Motor para tests: devuelve una respuesta fija o levanta un error."""

    def __init__(self, respuesta: str = 'mensaje "Hola"\nlisto', error: ErrorDelMotor | None = None):
        self.respuesta = respuesta
        self.error = error
        self.llamadas: list[tuple[str, Path]] = []

    def responder(self, pedido: str, ruta_captura: Path) -> str:
        self.llamadas.append((pedido, ruta_captura))
        if self.error:
            raise self.error
        return self.respuesta
