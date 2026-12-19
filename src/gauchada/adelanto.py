"""Mirar la pantalla por adelantado, mientras la persona habla o escribe.

Sacar la captura (con los campos de contraseña tapados) y leer los elementos lleva cerca de
un segundo. Eso se hace apenas se activa el asistente y queda guardado EN ESTA COMPUTADORA:
no se manda nada hasta que haya un pedido. Cuando llega el pedido se compara una foto chica
de la pantalla de ahora con la de ese momento: si la pantalla no cambió, se usa lo guardado;
si cambió, se mira de nuevo como siempre.

Lo que viaja es siempre la captura guardada (ya tapada), nunca la foto chica de comparar.
"""
from __future__ import annotations

import logging
import os
import shutil
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

log = logging.getLogger(__name__)

VIGENCIA = 60.0  # segundos que vale una mirada adelantada
LADO = (160, 90)  # tamaño de la foto chica con que se compara
UMBRAL_DE_GRIS = 24  # un punto cambió si su gris se movió más que esto (de 255)
CADA = 0.5  # segundos entre un vistazo y otro mientras escucha
PUNTOS_DISTINTOS = 40  # con más puntos cambiados que estos (de 14400), la pantalla es otra

Capturar = Callable[[Path], Path]
Huella = Callable[[], object]


def huella_de_pantalla() -> object | None:
    """(ventana de adelante, foto chica en grises) de la pantalla de ahora. None si no se puede."""
    try:
        from gauchada import pantalla
        from gauchada.elementos import ventana_de_adelante

        foto = pantalla.agarrar().convert("L").resize(LADO)
        return (ventana_de_adelante(os.getpid()), foto)
    except Exception:
        log.debug("No se pudo sacar la huella de la pantalla", exc_info=True)
        return None


def misma_pantalla(a: object | None, b: object | None) -> bool:
    """Si dos huellas son de la misma pantalla (misma ventana adelante y casi los mismos puntos)."""
    if a is None or b is None:
        return False
    try:
        from PIL import ImageChops

        (ventana_a, foto_a), (ventana_b, foto_b) = a, b
        if ventana_a != ventana_b or foto_a.size != foto_b.size:
            return False
        distintos = sum(ImageChops.difference(foto_a, foto_b).histogram()[UMBRAL_DE_GRIS + 1 :])
        return distintos <= PUNTOS_DISTINTOS
    except Exception:
        return False


@dataclass
class _Mirada:
    carpeta: Path
    ruta: Path
    elementos: list
    huella: object
    cuando: float
    escala: object = None
    plata: object = None  # lo que dijo la guardia de plata de esos elementos (None = no se miró)
    usada: bool = field(default=False)


class Adelanto:
    """Guarda una mirada adelantada y la entrega si la pantalla sigue igual."""

    def __init__(
        self,
        capturar: Capturar,
        leer_elementos: Callable,
        medir: Callable | None = None,
        huella: Huella = huella_de_pantalla,
        reloj: Callable[[], float] = time.monotonic,
        vigencia: float = VIGENCIA,
        mirar_plata: Callable | None = None,
    ) -> None:
        self._mirar_plata = mirar_plata  # de paso se mira si es una pantalla de banco (lleva hasta 1 s)
        self._capturar = capturar
        self._leer = leer_elementos
        self._medir = medir
        self._huella = huella
        self._reloj = reloj
        self.vigencia = vigencia
        self._candado = threading.Lock()
        self._mirada: _Mirada | None = None
        self._mirando = threading.Lock()  # una sola mirada adelantada a la vez
        self._turno = 0
        self._manteniendo = threading.Lock()

    # --- adelantar -------------------------------------------------------------

    def adelantar(self) -> bool:
        """Mira la pantalla y guarda el resultado. Se llama desde un hilo aparte. Nunca levanta."""
        with self._candado:
            self._turno += 1
            turno = self._turno
        with self._mirando:
            antes = self._huella()
            if antes is None:
                return False
            carpeta = Path(tempfile.mkdtemp(prefix="gauchada-adelanto-"))
            try:
                ruta = self._capturar(carpeta / "pantalla.jpg")
                medir = self._medir
                if medir is None:
                    from gauchada.marcas import medir_captura as medir
                escala = medir(ruta)
                elementos = list(self._leer(escala))
                veredicto = self._mirar_plata(elementos) if self._mirar_plata is not None else None
                despues = self._huella()
            except Exception:
                log.debug("No se pudo mirar por adelantado", exc_info=True)
                shutil.rmtree(carpeta, ignore_errors=True)
                return False
            if not misma_pantalla(antes, despues):  # la pantalla se estaba moviendo: no sirve
                shutil.rmtree(carpeta, ignore_errors=True)
                return False
            nueva = _Mirada(carpeta, ruta, elementos, despues, self._reloj(), escala, veredicto)
            with self._candado:
                if turno != self._turno:  # la soltaron o pidieron otra mientras tanto
                    vieja, nueva = nueva, None
                else:
                    vieja, self._mirada = self._mirada, nueva
            if vieja is not None:
                shutil.rmtree(vieja.carpeta, ignore_errors=True)
            return nueva is not None

    def mantener(self, sigue: Callable[[], bool], cada: float = CADA, dormir: Callable[[float], None] = time.sleep) -> None:
        """Mientras `sigue()` (el asistente escucha), tiene la mirada al día: si la pantalla
        cambió desde la última, mira de nuevo. Se llama desde un hilo aparte; uno solo a la vez."""
        if not self._manteniendo.acquire(blocking=False):
            return
        try:
            while sigue():
                with self._candado:
                    mirada = self._mirada
                if mirada is None or not misma_pantalla(mirada.huella, self._huella()):
                    if sigue():
                        self.adelantar()
                dormir(cada)
        except Exception:
            log.debug("Se cortó el mantenimiento de la mirada adelantada", exc_info=True)
        finally:
            self._manteniendo.release()

    def soltar(self) -> None:
        """Tira la mirada guardada (al apagarse el asistente o después de una acción)."""
        with self._candado:
            self._turno += 1
            vieja, self._mirada = self._mirada, None
        if vieja is not None:
            shutil.rmtree(vieja.carpeta, ignore_errors=True)

    # --- usar --------------------------------------------------------------------

    def _tomar(self) -> _Mirada | None:
        """La mirada guardada, si sigue valiendo. La saca: sirve para un solo pedido."""
        if not self._mirando.acquire(timeout=1.5):  # una mirada en curso termina antes que una nueva
            return None
        self._mirando.release()
        with self._candado:
            mirada, self._mirada = self._mirada, None
        if mirada is None:
            return None
        if self._reloj() - mirada.cuando > self.vigencia or not misma_pantalla(mirada.huella, self._huella()):
            shutil.rmtree(mirada.carpeta, ignore_errors=True)
            return None
        return mirada

    def envolver(self, capturar: Capturar, leer_elementos: Callable, guardia=None):
        """Una captura y una lectura de elementos que usan la mirada guardada si sirve.

        Con `guardia` (la de plata) devuelve además una guardia que contesta con lo ya mirado.
        """
        tomada: list[_Mirada] = []
        veredictos: list[object] = []

        def capturar_rapido(destino: Path) -> Path:
            tomada.clear()
            mirada = self._tomar()
            if mirada is None:
                return capturar(destino)
            try:
                shutil.move(str(mirada.ruta), destino)
            except OSError:
                shutil.rmtree(mirada.carpeta, ignore_errors=True)
                return capturar(destino)
            shutil.rmtree(mirada.carpeta, ignore_errors=True)
            tomada.append(mirada)
            log.info("Pantalla sin cambios: se usa la mirada adelantada")
            return destino

        def leer_rapido(escala):
            veredictos.clear()
            if tomada:
                mirada = tomada.pop()
                if mirada.plata is not None:
                    veredictos.append((mirada.elementos, mirada.plata))
                return mirada.elementos
            return leer_elementos(escala)

        if guardia is None:
            return capturar_rapido, leer_rapido

        class GuardiaRapida:
            def mirar(self, elementos):
                if veredictos and veredictos[0][0] is elementos:
                    return veredictos.pop()[1]  # la misma pantalla, ya mirada
                return guardia.mirar(elementos)

        return capturar_rapido, leer_rapido, GuardiaRapida()
