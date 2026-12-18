"""El Motor: la única pieza que habla con el modelo.

Interfaz chica: `responder(pedido, ruta_captura) -> str` (texto crudo en el idioma
de respuestas). Si algo sale mal levanta `ErrorDelMotor` con un tipo.
Se puede cambiar `MotorClaudeCode` por otro (por ejemplo, con clave de API)
sin tocar el resto.

Nunca se leen ni se muestran las credenciales de Claude Code: se llama al
programa `claude` y él usa la sesión que ya está iniciada.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import tempfile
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


def armar_pedido(pedido: str, ruta_captura: Path) -> str:
    return (
        f"Pedido de la persona: {pedido}\n"
        f"Captura de su pantalla: {ruta_captura}\n"
        "Leé la captura con Read y respondé con el idioma de respuestas."
    )


def entorno_limpio(entorno: dict[str, str]) -> dict[str, str]:
    """Copia del entorno sin las variables que empiezan con CLAUDE o ANTHROPIC."""
    return {
        k: v
        for k, v in entorno.items()
        if not k.upper().startswith(("CLAUDE", "ANTHROPIC"))
    }


def sin_textos_largos(comando: list[str], carpeta: Path) -> tuple[list[str], bytes]:
    """Saca de la línea de comando los dos textos largos. Devuelve el comando corto y el pedido.

    El pedido (lo que sigue a `-p`) se devuelve aparte, para mandarlo por la entrada estándar.
    Las instrucciones (`--system-prompt`) se guardan en `carpeta`, que no es ninguna de las
    carpetas que el modelo puede leer, y se pasan con `--system-prompt-file`.
    """
    corto = list(comando)
    lugar = corto.index("-p")
    pedido = corto.pop(lugar + 1)
    if "--system-prompt" in corto:
        lugar = corto.index("--system-prompt")
        archivo = carpeta / "instrucciones.txt"
        archivo.write_text(corto[lugar + 1], encoding="utf-8")
        corto[lugar : lugar + 2] = ["--system-prompt-file", str(archivo)]
    return corto, pedido.encode("utf-8")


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
        self._ejecutar = self._correr_cancelable if ejecutar is subprocess.run else ejecutar
        self._proceso: subprocess.Popen | None = None
        self._cancelado = False
        self._candado = threading.Lock()
        self._hay_internet = comprobar_internet
        self.instrucciones = instrucciones if instrucciones is not None else leer_instrucciones()

    def armar_comando(self, pedido: str, ruta_captura: Path, ejecutable: str) -> list[str]:
        """El comando de Claude Code. Revisión de seguridad (H11): el modelo solo puede leer
        la carpeta de la captura (una carpeta temporal que no tiene nada más).

        - `--tools Read`: la única herramienta que existe es leer archivos.
        - Sin `--allowedTools Read` (que dejaba leer cualquier archivo sin preguntar): leer
          dentro de los directorios de trabajo no necesita permiso; fuera de ellos, sí.
        - `--permission-prompts none`: lo que pediría permiso se niega solo (nadie contesta).
        - `--restricted`: confina las herramientas de archivos a los directorios de trabajo
          (la carpeta vacía donde corre y `--add-dir`, la de la captura) e ignora los
          archivos de configuración del usuario.
        """
        return [
            ejecutable,
            "-p",
            armar_pedido(pedido, ruta_captura),
            "--model", self.modelo,
            "--tools", "Read",
            "--add-dir", str(ruta_captura.parent),
            "--restricted",
            "--permission-prompts", "none",
            "--strict-mcp-config",
            "--disable-slash-commands",
            "--no-session-persistence",
            "--system-prompt", self.instrucciones,
            "--output-format", "json",
        ]

    def _error_de_conexion_o(self, tipo: TipoDeError, detalle: str) -> ErrorDelMotor:
        if not self._hay_internet():
            return ErrorDelMotor(TipoDeError.SIN_INTERNET, detalle)
        return ErrorDelMotor(tipo, detalle)

    def responder(self, pedido: str, ruta_captura: Path) -> str:
        simulado = diagnostico.simulacion(os.environ.get("GAUCHADA_SIMULAR"))
        if simulado is not None:
            # Para probar cada caso sin llamar a Claude ni gastar el cupo.
            raise ErrorDelMotor(TipoDeError(simulado.tipo), "simulado", simulado.vuelve_a)
        ejecutable = self.ejecutable or shutil.which("claude")
        if not ejecutable:
            raise ErrorDelMotor(TipoDeError.SIN_SESION, "no se encontró el programa claude")
        comando = self.armar_comando(pedido, ruta_captura, ejecutable)
        opciones = {}
        if os.name == "nt":
            opciones["creationflags"] = subprocess.CREATE_NO_WINDOW
        with (
            tempfile.TemporaryDirectory(prefix="gauchada-trabajo-") as carpeta_vacia,
            tempfile.TemporaryDirectory(prefix="gauchada-instrucciones-") as carpeta_instrucciones,
        ):
            # Windows no acepta una línea de comando de más de unos 32.000 caracteres, y las
            # instrucciones más el pedido (con la lista de lo que hay en pantalla) la pasan.
            # Las instrucciones van en un archivo aparte y el pedido entra por la entrada estándar.
            comando, entrada = sin_textos_largos(comando, Path(carpeta_instrucciones))
            try:
                proceso = self._ejecutar(
                    comando,
                    input=entrada,
                    capture_output=True,
                    cwd=carpeta_vacia,
                    env=entorno_limpio(dict(os.environ)),
                    timeout=self.tiempo_limite,
                    **opciones,
                )
            except subprocess.TimeoutExpired as e:
                raise self._error_de_conexion_o(TipoDeError.DEMORA, "tiempo límite") from e
            except FileNotFoundError as e:
                raise ErrorDelMotor(TipoDeError.SIN_SESION, f"no está el programa claude: {e}") from e
            except OSError as e:
                raise ErrorDelMotor(TipoDeError.FALLA, f"no se pudo arrancar claude: {e}") from e
        salida = (proceso.stdout or b"").decode("utf-8", errors="replace")
        errores = (proceso.stderr or b"").decode("utf-8", errors="replace")
        motivo = diagnostico.diagnosticar(salida, errores, proceso.returncode)
        if motivo is not None:
            raise ErrorDelMotor(TipoDeError(motivo.tipo), f"código de salida {proceso.returncode}", motivo.vuelve_a)
        if proceso.returncode != 0:
            # Con salida JSON, claude puede terminar con código distinto de 0 y aun así
            # explicar el error en la salida; igual se trata como falla.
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
            proceso = subprocess.Popen(comando, **opciones)
            self._proceso = proceso
        try:
            try:
                salida, errores = proceso.communicate(entrada, timeout=timeout)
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
        return subprocess.CompletedProcess(comando, proceso.returncode, salida, errores)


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
