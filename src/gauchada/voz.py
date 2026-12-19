"""El pedido por voz (T03): fin de frase, voz a texto y el oído que los junta.

Sin ventanas. Tres piezas:

- `FinDeFrase`: recibe el audio de a pedacitos y avisa cuando la persona terminó
  de hablar (una pausa de silencio). Pura, se prueba con audio sintético.
- `Transcriptor`: pasa el audio a texto. La de verdad (`TranscriptorParakeet`)
  usa un modelo abierto que corre en la propia máquina: el audio no sale de la
  computadora. Para tests hay una de mentira.
- `Oido`: abre el micrófono, le pasa el audio a `FinDeFrase` y, cuando termina la
  frase, cierra el micrófono y pasa la frase a texto en su propio hilo.

El modelo se baja una vez con `python -m gauchada --bajar-voz` a
`%LOCALAPPDATA%\\Gauchada\\modelos`. Si no está, el asistente anda solo con la caja.
"""

from __future__ import annotations

import hashlib
import logging
import os
import queue
import shutil
import tarfile
import threading
import time
import urllib.request
from collections import deque
from enum import Enum
from pathlib import Path
from typing import Callable, Protocol

import numpy as np

log = logging.getLogger(__name__)

TASA = 16000  # muestras por segundo: lo que espera el modelo
CUADRO = 480  # 30 ms por cuadro


# --- fin de frase ---


class FinDeFrase:
    """Detecta el fin de una frase por silencio, mirando la energía del audio.

    El piso de ruido se mide al abrir (los primeros calibracion segundos) y
    después se va ajustando solo: baja rápido y sube despacio (más despacio
    todavía mientras la persona habla), así un ruido parejo (un ventilador, la
    tele baja) no cuenta como voz.
    Hay voz cuando la energía supera el piso por `factor` y un mínimo absoluto.

    Uso: llamar `agregar(audio)` con cada pedazo (float32, mono, 16 kHz).
    Devuelve el audio de la frase cuando terminó, o None mientras tanto.
    `hay_voz` dice si en el último pedazo se escuchó voz.
    """

    def __init__(
        self,
        tasa: int = TASA,
        silencio_fin: float = 1.3,  # pausa que marca el fin de una frase corta (una orden)
        silencio_fin_largo: float = 1.9,  # en una frase larga la persona para a pensar: se espera más
        frase_larga: float = 2.8,  # segundos hablando desde los que la frase cuenta como larga
        voz_minima: float = 0.3,  # menos voz que esto es un ruido suelto, no una frase
        arranque: float = 0.15,  # voz seguida que hace falta para empezar la frase
        largo_maximo: float = 25.0,  # una frase más larga se corta acá
        previo: float = 0.3,  # audio que se guarda de antes de que empiece la voz
        umbral_minimo: float = 0.004,
        factor: float = 3.0,
        calibracion: float = 0.3,
    ) -> None:
        self.tasa = tasa
        cuadros = lambda segundos: max(1, int(round(segundos * tasa / CUADRO)))  # noqa: E731
        self._fin = cuadros(silencio_fin)
        self._fin_largo = max(self._fin, cuadros(silencio_fin_largo))
        self._frase_larga = cuadros(frase_larga)
        self._voz_minima = cuadros(voz_minima)
        self._arranque = cuadros(arranque)
        self._maximo = cuadros(largo_maximo)
        self._previo: deque[np.ndarray] = deque(maxlen=cuadros(previo) + self._arranque)
        self.umbral_minimo = umbral_minimo
        self.factor = factor
        self.piso = umbral_minimo / factor  # hasta medirlo, se supone silencio
        self._calibrar = cuadros(calibracion) if calibracion > 0 else 0
        self._medidas: list[float] = []
        self._resto = np.zeros(0, dtype=np.float32)
        self._frase: list[np.ndarray] = []
        self._en_frase = False
        self._seguidos = 0  # cuadros de voz seguidos antes de empezar
        self._silencio = 0  # cuadros de silencio seguidos dentro de la frase
        self._con_voz = 0  # cuadros con voz dentro de la frase
        self.hay_voz = False

    @property
    def en_frase(self) -> bool:
        return self._en_frase

    def es_voz(self, cuadro: np.ndarray) -> bool:
        energia = float(np.sqrt(np.mean(np.square(cuadro, dtype=np.float64))))
        if len(self._medidas) < self._calibrar:
            # Al abrir: se mide el ruido de la sala. Si la persona ya está
            # hablando, el piso queda alto y baja rápido en la primera pausa.
            self._medidas.append(energia)
            self.piso = max(float(np.median(self._medidas)), 1e-5)
            return False
        voz = energia > max(self.umbral_minimo, self.piso * self.factor)
        if energia < self.piso:
            self.piso = 0.5 * self.piso + 0.5 * energia  # baja rápido
        else:
            # Sube despacio: en 1,5 s sin voz; en 10 s mientras habla.
            self.piso += (energia - self.piso) * (0.003 if self._en_frase else 0.02)
        self.piso = max(self.piso, 1e-5)
        return voz

    def agregar(self, audio: np.ndarray) -> np.ndarray | None:
        audio = np.concatenate([self._resto, np.asarray(audio, dtype=np.float32).reshape(-1)])
        enteros = len(audio) // CUADRO
        self._resto = audio[enteros * CUADRO :]
        self.hay_voz = False
        for i in range(enteros):
            terminada = self._cuadro(audio[i * CUADRO : (i + 1) * CUADRO])
            if terminada is not None:
                self._resto = np.zeros(0, dtype=np.float32)
                return terminada
        return None

    def _cuadro(self, cuadro: np.ndarray) -> np.ndarray | None:
        voz = self.es_voz(cuadro)
        self.hay_voz = self.hay_voz or voz
        if not self._en_frase:
            self._previo.append(cuadro)
            self._seguidos = self._seguidos + 1 if voz else 0
            if self._seguidos >= self._arranque:
                self._en_frase = True
                self._frase = list(self._previo)
                self._previo.clear()
                self._con_voz = self._seguidos
                self._silencio = 0
            return None
        self._frase.append(cuadro)
        if voz:
            self._con_voz += 1
            self._silencio = 0
        else:
            self._silencio += 1
        hablado = len(self._frase) - self._silencio  # lo que dura la frase hasta la última voz
        fin = self._fin_largo if hablado >= self._frase_larga else self._fin
        if self._silencio >= fin or len(self._frase) >= self._maximo:
            return self._cerrar_frase()
        return None

    def _cerrar_frase(self) -> np.ndarray | None:
        frase, con_voz = self._frase, self._con_voz
        self._en_frase = False
        self._frase = []
        self._seguidos = self._con_voz = self._silencio = 0
        if con_voz < self._voz_minima:
            return None  # un golpe o un ruido corto: se sigue escuchando
        return np.concatenate(frase)


# --- voz a texto ---


class SinModelo(Exception):
    """El modelo de voz a texto no está bajado."""


class Transcriptor(Protocol):
    def transcribir(self, audio: np.ndarray) -> str:
        """Audio float32 mono a 16 kHz → texto (vacío si no se entendió nada)."""
        ...


class TranscriptorDeMentira:
    """Para tests: devuelve los textos que se le dieron, en orden."""

    def __init__(self, *textos: str) -> None:
        self.textos = list(textos)
        self.recibidos: list[np.ndarray] = []

    def transcribir(self, audio: np.ndarray) -> str:
        self.recibidos.append(audio)
        return self.textos.pop(0) if self.textos else ""


# El modelo: Parakeet TDT 0.6B v3 (NVIDIA, licencia CC-BY-4.0), convertido a ONNX
# con int8 por el proyecto sherpa-onnx. Entiende 25 idiomas europeos, español incluido.
NOMBRE_MODELO = "parakeet-tdt-0.6b-v3-int8"
URL_MODELO = (
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
    "sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8.tar.bz2"
)
SHA256_MODELO = "a2bc508667e1016024d4a335627c1f3d866a0b9e70a2279fed299b18e756e3d1"
BYTES_MODELO = 488_251_891  # lo que se baja; ya abierto ocupa unos 670 MB
ARCHIVOS_MODELO = ("encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt")


def carpeta_modelos() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Gauchada" / "modelos"


def carpeta_modelo() -> Path:
    return carpeta_modelos() / NOMBRE_MODELO


def modelo_bajado(carpeta: Path | None = None) -> bool:
    carpeta = carpeta or carpeta_modelo()
    return all((carpeta / nombre).is_file() for nombre in ARCHIVOS_MODELO)


class TranscriptorParakeet:
    """Voz a texto en la propia máquina, con sherpa-onnx. Cargar tarda unos segundos."""

    def __init__(self, carpeta: Path | None = None, hilos: int | None = None) -> None:
        carpeta = carpeta or carpeta_modelo()
        if not modelo_bajado(carpeta):
            raise SinModelo(str(carpeta))
        import sherpa_onnx  # pesado: solo si hay modelo

        self._reconocedor = sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=str(carpeta / "encoder.int8.onnx"),
            decoder=str(carpeta / "decoder.int8.onnx"),
            joiner=str(carpeta / "joiner.int8.onnx"),
            tokens=str(carpeta / "tokens.txt"),
            num_threads=hilos or max(1, min(8, (os.cpu_count() or 2) // 2)),
            model_type="nemo_transducer",
        )

    def transcribir(self, audio: np.ndarray) -> str:
        flujo = self._reconocedor.create_stream()
        flujo.accept_waveform(TASA, np.asarray(audio, dtype=np.float32))
        self._reconocedor.decode_stream(flujo)
        return flujo.result.text.strip()


def bajar_modelo(
    url: str = URL_MODELO,
    sha256: str = SHA256_MODELO,
    destino: Path | None = None,
    avance: Callable[[int, int], None] | None = None,
) -> Path:
    """Baja el modelo una vez, comprueba que sea el archivo esperado y lo deja listo."""
    destino = destino or carpeta_modelo()
    if modelo_bajado(destino):
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.parent / (destino.name + ".tar.bz2.parcial")
    suma = hashlib.sha256()
    with urllib.request.urlopen(url, timeout=60) as respuesta, open(parcial, "wb") as archivo:
        total = int(respuesta.headers.get("Content-Length") or 0)
        leido = 0
        while bloque := respuesta.read(1 << 20):
            archivo.write(bloque)
            suma.update(bloque)
            leido += len(bloque)
            if avance:
                avance(leido, total)
    try:
        if suma.hexdigest() != sha256:
            raise ValueError("El archivo bajado no es el esperado (no coincide la suma).")
        temporal = destino.parent / (destino.name + ".abriendo")
        shutil.rmtree(temporal, ignore_errors=True)
        temporal.mkdir()
        with tarfile.open(parcial, "r:bz2") as tar:
            for miembro in tar.getmembers():
                nombre = Path(miembro.name).name
                if miembro.isfile() and nombre in ARCHIVOS_MODELO:
                    miembro.name = nombre
                    tar.extract(miembro, temporal, filter="data")
        if not modelo_bajado(temporal):
            raise ValueError("Al archivo bajado le faltan partes del modelo.")
        shutil.rmtree(destino, ignore_errors=True)
        temporal.rename(destino)
    finally:
        parcial.unlink(missing_ok=True)
    return destino


def bajar_desde_consola() -> int:
    """`python -m gauchada --bajar-voz`."""
    if modelo_bajado():
        print(f"La voz ya está bajada en {carpeta_modelo()}.")
        return 0
    print(f"Bajando el modelo de voz a texto (unos {BYTES_MODELO // 1_000_000} MB) a {carpeta_modelo()}…")
    ultimo = [-1]

    def avance(leido: int, total: int) -> None:
        por = int(leido * 100 / (total or BYTES_MODELO))
        if por != ultimo[0] and por % 5 == 0:
            ultimo[0] = por
            print(f"  {por}%", flush=True)

    try:
        bajar_modelo(avance=avance)
    except Exception as error:  # noqa: BLE001
        print(f"No se pudo bajar la voz: {error}")
        return 1
    print("Listo: ya se le puede hablar a Gauchada.")
    return 0


# --- el oído: micrófono + fin de frase + voz a texto ---


class EstadoVoz(Enum):
    CARGANDO = "cargando"  # el modelo se está cargando
    LISTA = "lista"
    SIN_MODELO = "sin_modelo"  # no está bajado
    FALLA = "falla"  # está bajado pero no carga


class Evento(Enum):
    HABLANDO = "hablando"  # se escucha voz (cuenta como uso)
    ENTENDI = "entendi"  # llega el texto del pedido
    NO_ENTENDI = "no_entendi"  # hubo una frase pero no salió texto
    SIN_MICROFONO = "sin_microfono"


# Recibe el evento y, para ENTENDI, el texto. Se llama desde otros hilos.
Avisar = Callable[[Evento, str], None]


class Microfono(Protocol):
    def cerrar(self) -> None: ...


# Abre el micrófono y llama a `entregar(audio)` con cada pedazo. Falla si no hay micrófono.
AbrirMicrofono = Callable[[Callable[[np.ndarray], None]], Microfono]


class SinMicrofono(Exception):
    pass


class _MicrofonoReal:
    def __init__(self, entregar: Callable[[np.ndarray], None]) -> None:
        import sounddevice as sd

        try:
            sd.query_devices(kind="input")
            self._flujo = sd.InputStream(
                samplerate=TASA,
                channels=1,
                dtype="float32",
                blocksize=TASA // 10,
                callback=lambda datos, *_: entregar(datos[:, 0].copy()),
            )
            self._flujo.start()
        except Exception as error:  # sin dispositivo, ocupado o sin permiso
            raise SinMicrofono(str(error)) from error

    def cerrar(self) -> None:
        try:
            self._flujo.stop()
            self._flujo.close()
        except Exception:  # noqa: BLE001
            log.exception("No se pudo cerrar el micrófono")


def abrir_microfono_real(entregar: Callable[[np.ndarray], None]) -> Microfono:
    return _MicrofonoReal(entregar)


class Oido:
    """Junta micrófono, fin de frase y voz a texto. Lo maneja la ventana:

    - `cargar()` una vez al arrancar: carga el modelo en otro hilo.
    - `abrir()` cuando la activación está escuchando; `cerrar()` en cualquier otro caso.
    - Avisa por `avisar` (desde otro hilo). Tras una frase, el micrófono queda
      cerrado; si hay que seguir escuchando, la ventana vuelve a llamar `abrir()`.
    """

    def __init__(
        self,
        avisar: Avisar,
        cargar_transcriptor: Callable[[], Transcriptor] = TranscriptorParakeet,
        abrir_microfono: AbrirMicrofono = abrir_microfono_real,
        nuevo_detector: Callable[[], FinDeFrase] = FinDeFrase,
    ) -> None:
        self._avisar = avisar
        self._cargar_transcriptor = cargar_transcriptor
        self._abrir_microfono = abrir_microfono
        self._nuevo_detector = nuevo_detector
        self.estado = EstadoVoz.CARGANDO
        self._transcriptor: Transcriptor | None = None
        self._candado = threading.Lock()
        self._vuelta = 0  # cada apertura tiene su número; lo de una vuelta vieja se descarta
        self._microfono: Microfono | None = None
        self._cola: queue.Queue | None = None

    # --- carga ---

    def cargar(self, en_hilo: bool = True, al_terminar: Callable[[], None] | None = None) -> None:
        """Carga el modelo una sola vez. `al_terminar` se llama desde el hilo de carga."""

        def cargar_y_avisar() -> None:
            self._cargar()
            if al_terminar is not None:
                al_terminar()

        if en_hilo:
            threading.Thread(target=cargar_y_avisar, name="gauchada-voz-carga", daemon=True).start()
        else:
            cargar_y_avisar()

    def _cargar(self) -> None:
        inicio = time.perf_counter()
        try:
            transcriptor = self._cargar_transcriptor()
        except SinModelo:
            log.info("No está bajado el modelo de voz: solo se puede escribir")
            self.estado = EstadoVoz.SIN_MODELO
        except Exception:
            log.exception("No se pudo cargar el modelo de voz")
            self.estado = EstadoVoz.FALLA
        else:
            self._transcriptor = transcriptor
            self.estado = EstadoVoz.LISTA
            log.info("Modelo de voz cargado en %.1f s", time.perf_counter() - inicio)

    # --- micrófono ---

    @property
    def abierto(self) -> bool:
        return self._microfono is not None

    def abrir(self) -> bool:
        """Abre el micrófono si se puede. Devuelve True si quedó abierto.

        Si no hay micrófono, avisa SIN_MICROFONO (desde este mismo hilo).
        """
        with self._candado:
            if self.estado is not EstadoVoz.LISTA:
                return False
            if self._microfono is not None:
                return True
            self._vuelta += 1
            vuelta = self._vuelta
            cola: queue.Queue = queue.Queue()
            try:
                self._microfono = self._abrir_microfono(cola.put)
            except SinMicrofono as error:
                log.warning("No hay micrófono: %s", error)
                self._microfono = None
                falta = True
            else:
                falta = False
                self._cola = cola
        if falta:
            self._avisar(Evento.SIN_MICROFONO, "")
            return False
        threading.Thread(
            target=self._escuchar, args=(vuelta, cola), name="gauchada-voz", daemon=True
        ).start()
        return True

    def cerrar(self) -> None:
        with self._candado:
            self._vuelta += 1  # lo que esté en camino ya no vale
            microfono, self._microfono = self._microfono, None
            cola, self._cola = self._cola, None
        if microfono is not None:
            microfono.cerrar()
        if cola is not None:
            cola.put(None)  # despierta al hilo para que termine

    def _vigente(self, vuelta: int) -> bool:
        with self._candado:
            return vuelta == self._vuelta

    def _escuchar(self, vuelta: int, cola: queue.Queue) -> None:
        """Escucha hasta tener el pedido entero. Si lo dicho quedó a medias ("Quiero que…"),
        sigue escuchando y lo junta con lo que venga, en vez de mandar media oración."""
        detector = self._nuevo_detector()
        ultimo_aviso = 0.0
        partes: list[str] = []
        callado = 0  # muestras desde la última parte entendida sin que se entienda otra
        intentos = 0  # frases pasadas a texto, con o sin palabras
        aguante = 0.0  # segundos que se espera la continuación
        while True:
            try:
                pedazo = cola.get(timeout=1.0 if partes else None)
            except queue.Empty:
                break  # el micrófono dejó de mandar: se usa lo que hay
            if pedazo is None or not self._vigente(vuelta):
                return
            frase = detector.agregar(pedazo)
            if detector.hay_voz and time.monotonic() - ultimo_aviso > 1.0:
                ultimo_aviso = time.monotonic()
                self._avisar(Evento.HABLANDO, "")
            if frase is None:
                if not partes:
                    continue
                callado += len(pedazo)
                # Mientras habla se lo deja terminar, pero con un tope: un ruido de fondo
                # (una tele, un ventilador) no puede dejar el micrófono abierto.
                if callado >= (aguante + (TOPE_HABLANDO if detector.en_frase else 0.0)) * TASA:
                    break
                continue
            inicio = time.perf_counter()
            try:
                texto = self._transcriptor.transcribir(frase).strip() if self._transcriptor else ""
            except Exception:
                log.exception("Falló la voz a texto")
                texto = ""
            log.info("Voz a texto: %.1f s de audio en %.2f s", len(frase) / TASA, time.perf_counter() - inicio)
            if not self._vigente(vuelta):
                return  # se apagó mientras se pasaba a texto
            intentos += 1
            if not _tiene_palabras(texto):
                if not partes or intentos >= MAXIMO_DE_PARTES:
                    break
                continue  # un ruido en la espera: no la alarga
            partes.append(texto)
            aguante = espera_de_continuacion(" ".join(partes)) if intentos < MAXIMO_DE_PARTES else 0.0
            if aguante <= 0:
                break
            callado = 0
            log.info("La frase quedó a medias: se sigue escuchando hasta %.1f s", aguante)
        # Terminó el pedido: se cierra el micrófono.
        with self._candado:
            if vuelta != self._vuelta:
                return
            microfono, self._microfono = self._microfono, None
            self._cola = None
        if microfono is not None:
            microfono.cerrar()
        texto = " ".join(partes)
        if _tiene_palabras(texto):
            self._avisar(Evento.ENTENDI, texto)
        else:
            self._avisar(Evento.NO_ENTENDI, "")


MAXIMO_DE_PARTES = 4
TOPE_HABLANDO = 12.0  # segundos de más que se le da a quien retomó la frase
# Palabras con las que una oración no termina: si lo dicho acaba así, falta el resto.
_COLGADAS = frozenset(
    "que y e o u ni de del a al para por con sin en el la los las un una unos unas mi tu su lo le me te se "
    "pero porque si cuando como donde eh este esta ese esa em mm entonces o sea quiero necesito".split()
)


def espera_de_continuacion(texto: str) -> float:
    """Segundos que conviene seguir escuchando después de esto. 0 = la oración está entera.

    El reconocedor pone punto cuando la oración cierra. Si termina en una palabra que pide más
    ("quiero que", "y", "eh") casi seguro falta; si solo falta el punto, puede faltar.
    """
    limpio = texto.strip()
    if not limpio:
        return 0.0
    palabras = "".join(c if c.isalnum() else " " for c in limpio.lower()).split()
    if palabras and palabras[-1] in _COLGADAS:
        return 3.0
    if limpio[-1] not in ".?!":
        return 1.2
    return 0.0


def _tiene_palabras(texto: str) -> bool:
    return any(c.isalnum() for c in texto)
