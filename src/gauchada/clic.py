"""T12: hacer clic, con un cursor propio lento y visible.

El asistente toca la pantalla en lugar de la persona: clic, doble clic o clic derecho
sobre un elemento de la lista (`#N`) o, si no está en la lista, sobre un punto de la
captura (`X Y`).

Cómo se ve: un cursor del asistente, grande y de otro color, se dibuja en la capa y
va despacio, a una sola velocidad, desde donde está el mouse de la persona hasta el
lugar. Ahí hace el clic. El mouse de la persona no se mueve durante el viaje: solo
salta al lugar en el instante del clic y vuelve a donde estaba.

Seguridad (en el código, no solo en las instrucciones al modelo):
- Apagado por defecto: solo se hace un clic de verdad con la variable de entorno
  `GAUCHADA_CLIC=1`. Apagado, no se mueve el mouse ni se toca nada: el clic se vuelve
  una marca sobre el mismo lugar y la persona ve que eso todavía no lo puede hacer.
- Nunca sobre un campo de contraseña.
- Justo antes del clic se vuelven a leer los elementos de la pantalla: si el elemento
  cambió de nombre, de tipo o de lugar, no hay clic (y se mira de nuevo).
- Un clic sobre coordenadas solo si el punto cae sobre un elemento de la lista leída
  con la captura, que se verifica igual que un `#N`. Si no, no se toca: se marca.
- El punto cae dentro de la pantalla principal y nunca sobre una ventana del asistente,
  y lo que hay debajo es del programa de adelante o de la barra de tareas.
- Entre tramo y tramo del viaje se consulta el freno (`puede_seguir`): si la persona
  agarra el mouse, dice "pará" o toca el botón, no hay clic. El clic mismo va dentro
  de `propio()` (el `freno.accion_propia()` de T11) para que no se frene a sí mismo.

La confirmación antes de enviar, llamar o borrar es de T15: acá no hay nada que la
saltee, y mientras no exista el clic queda apagado por defecto.
"""

from __future__ import annotations

import contextlib
import logging
import math
import os
import re
import sys
import time
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Iterable

from gauchada import textos
from gauchada.elementos import CAMPO_DE_CONTRASENA, Elemento, marca_de_elemento
from gauchada.marcas import Escala, Marca

from gauchada import pantalla

log = logging.getLogger(__name__)

VARIABLE = "GAUCHADA_CLIC"
TIPOS = ("clic", "doble", "derecho")

VELOCIDAD = 700  # píxeles físicos por segundo: una sola velocidad, que se pueda seguir con la vista
PASO = 0.025  # segundos entre un tramo y el siguiente del viaje
PAUSA_ANTES = 0.35  # segundos quieto sobre el lugar antes de tocar, para que se vea dónde
PAUSA_DESPUES = 0.35  # segundos que se ve el toque
VELOCIDAD_RAPIDA = 2600  # fuera del modo para personas mayores: se ve adónde va, sin hacer esperar
PAUSA_RAPIDA = 0.12


def _con_calma() -> bool:
    """En el modo para personas mayores el cursor va despacio; si no, rápido."""
    try:
        from gauchada import estilo

        return estilo.modo_mayores()
    except Exception:
        return True


TOLERANCIA = 4  # píxeles que puede correrse un elemento entre la captura y el clic (redondeos)


def clic_activado(entorno: dict | None = None) -> bool:
    """Apagado por defecto. Se prende en las opciones ("que haga clic y escriba") o con GAUCHADA_CLIC=1."""
    if entorno is not None:
        return str(entorno.get(VARIABLE, "")).strip() == "1"
    if str(os.environ.get(VARIABLE, "")).strip() == "1":
        return True
    from gauchada import configuracion

    return configuracion.cargar().puede_actuar


# --- dónde tocar (sin Windows) ---

_NUMERO = re.compile(r"^#\s*(\d+)$")
_PUNTO = re.compile(r"^(\d+(?:[.,]\d+)?)\s+(\d+(?:[.,]\d+)?)$")


@dataclass(frozen=True)
class Destino:
    """Dónde tocar, en píxeles físicos de la pantalla principal, y sobre qué elemento."""

    x: int
    y: int
    elemento: Elemento | None  # el elemento de la lista que está debajo (None: ninguno)
    captura: tuple[float, float]  # el mismo punto en píxeles de la captura (para la marca)
    por_numero: bool  # vino como #N (si no, como X Y)


def _a_fisico(x: float, y: float, escala: Escala) -> tuple[int, int]:
    return round(x * escala.ancho_real / escala.ancho_imagen), round(y * escala.alto_real / escala.alto_imagen)


def _a_captura(x: float, y: float, escala: Escala) -> tuple[float, float]:
    return x * escala.ancho_imagen / escala.ancho_real, y * escala.alto_imagen / escala.alto_real


def contiene(e: Elemento, x: float, y: float) -> bool:
    return e.x <= x < e.x + e.ancho and e.y <= y < e.y + e.alto


def debajo(elementos: Iterable[Elemento], x: float, y: float) -> Elemento | None:
    """El elemento más chico que contiene el punto (el más preciso), o None."""
    candidatos = [e for e in elementos if e.ancho > 0 and e.alto > 0 and contiene(e, x, y)]
    return min(candidatos, key=lambda e: e.ancho * e.alto) if candidatos else None


def ubicar(objetivo: str, elementos: list[Elemento], escala: Escala | None) -> Destino | None:
    """Pasa `#N` o `X Y` (píxeles de la captura) a un punto físico. None si no se puede."""
    if escala is None:
        return None
    objetivo = objetivo.strip()
    if m := _NUMERO.match(objetivo):
        numero = int(m.group(1))
        elemento = next((e for e in elementos if e.numero == numero), None)
        if elemento is None or elemento.ancho <= 0 or elemento.alto <= 0:
            return None
        x, y = elemento.x + elemento.ancho // 2, elemento.y + elemento.alto // 2
        return Destino(x, y, elemento, _a_captura(x, y, escala), True)
    if m := _PUNTO.match(objetivo):
        cx, cy = (float(g.replace(",", ".")) for g in m.groups())
        x, y = _a_fisico(cx, cy, escala)
        return Destino(x, y, debajo(elementos, x, y), (cx, cy), False)
    return None


def marca_del_destino(destino: Destino, escala: Escala, etiqueta: str) -> Marca:
    """La marca que se dibuja cuando no se toca: sobre el elemento, o un círculo en el punto."""
    if destino.por_numero and destino.elemento is not None:
        return marca_de_elemento(destino.elemento, escala, etiqueta)
    radio = max(18.0, 28 * escala.factor)
    return Marca.circulo(destino.captura[0], destino.captura[1], radio, etiqueta)


def trayecto(desde: tuple[int, int], hasta: tuple[int, int], velocidad: float = VELOCIDAD, paso: float = PASO) -> list[tuple[int, int]]:
    """Los puntos del viaje del cursor, a velocidad pareja. Termina justo en `hasta`."""
    distancia = math.hypot(hasta[0] - desde[0], hasta[1] - desde[1])
    tramos = max(1, math.ceil(distancia / (velocidad * paso)))
    return [
        (round(desde[0] + (hasta[0] - desde[0]) * i / tramos), round(desde[1] + (hasta[1] - desde[1]) * i / tramos))
        for i in range(1, tramos + 1)
    ]


class Rechazo(Enum):
    """Por qué no se toca."""

    CONTRASENA = "contraseña"
    CAMBIO = "cambió"  # el elemento ya no está igual (se movió, cambió o no se pudo releer)
    FUERA = "fuera de la pantalla"
    PROPIA = "ventana del asistente"
    TAPADO = "otro programa encima"
    SIN_ELEMENTO = "no hay un elemento conocido en ese punto"


def mismo_elemento(a: Elemento, b: Elemento, tolerancia: int = TOLERANCIA) -> bool:
    return (
        a.tipo == b.tipo
        and a.nombre == b.nombre
        and abs(a.x - b.x) <= tolerancia
        and abs(a.y - b.y) <= tolerancia
        and abs(a.ancho - b.ancho) <= tolerancia
        and abs(a.alto - b.alto) <= tolerancia
    )


def revisar_antes(destino: Destino, ancho: int, alto: int) -> Rechazo | None:
    """Lo que se puede decidir antes de mover nada."""
    if not (0 <= destino.x < ancho and 0 <= destino.y < alto):
        return Rechazo.FUERA
    if destino.elemento is None:
        return Rechazo.SIN_ELEMENTO
    if destino.elemento.tipo == CAMPO_DE_CONTRASENA:
        return Rechazo.CONTRASENA
    return None


def revisar_al_tocar(
    destino: Destino,
    nuevos: list[Elemento],
    ancho: int,
    alto: int,
    propia: bool,
    proceso_en_punto: int | None,
    permitidos: set[int],
) -> Rechazo | None:
    """Lo que se revisa justo antes del clic, con los elementos recién leídos.

    - `nuevos`: la lista leída de nuevo. Vacía cuenta como "no se pudo releer": no se toca.
    - `propia`: si en el punto hay una ventana del asistente.
    - `proceso_en_punto` y `permitidos`: de qué programa es la ventana que está en el
      punto, y los programas que vale tocar (el de adelante y la barra de tareas).
    """
    previo = revisar_antes(destino, ancho, alto)
    if previo is not None:
        return previo
    if any(e.tipo == CAMPO_DE_CONTRASENA and contiene(e, destino.x, destino.y) for e in nuevos):
        return Rechazo.CONTRASENA
    if not any(mismo_elemento(destino.elemento, e) for e in nuevos):
        return Rechazo.CAMBIO
    if propia:
        return Rechazo.PROPIA
    if proceso_en_punto is None or proceso_en_punto not in permitidos:
        return Rechazo.TAPADO
    return None


def pedido_para_reintentar(pedido: str) -> str:
    """Lo que se le manda al modelo cuando la pantalla cambió justo antes del clic."""
    return (
        f"{pedido}\n\n"
        "(Iba a tocar lo que me pediste, pero la pantalla cambió justo antes y no toqué nada. "
        "Mirá cómo quedó la pantalla ahora y fijate de nuevo dónde está.)"
    )


# --- el que hace el clic ---


@dataclass(frozen=True)
class Hecho:
    """Lo que pasó con un pedido de clic."""

    resultado: str  # "clic", "apagado", "contrasena", "cambio", "frenado", "duda", "no_encontrado", "fallo"
    texto: str | None  # mensaje para la persona si no se tocó (None si salió bien)
    marca: Marca | None = None  # cuando no se toca, se marca el lugar (si se puede)
    detalle: str = ""


Dibujar = Callable[["tuple[int, int] | None", bool], None]

# H12: lo que inyecta el clic: los botones izquierdo y derecho (para zurdos están cambiados).
TECLAS_DEL_CLIC = frozenset({0x01, 0x02})


def propio_con(propio: Callable[..., contextlib.AbstractContextManager], teclas: frozenset[int]):
    """`propio(teclas)` si acepta decir qué teclas inyecta la acción (el freno de T11); si no, `propio()`."""
    try:
        return propio(teclas)
    except TypeError:
        return propio()


class Clicador:
    """Mueve el cursor propio (dibujado) y hace el clic de verdad.

    - `sistema`: lo que toca Windows (ver `SistemaWindows`); en los tests, uno de mentira.
    - `leer`: lee los elementos de la pantalla de nuevo (`elementos.leer_pantalla`).
    - `dibujar(punto, tocando)`: muestra el cursor propio en ese punto físico; None lo esconde.
      Lo cablea la ventana (la capa).
    - `propio`: el `freno.accion_propia` de T11. `frenar`: el `freno.frenar`.
    - `activado`: si se hacen clics de verdad (por defecto, la variable de entorno).
    """

    def __init__(
        self,
        sistema: "SistemaWindows | None" = None,
        leer: Callable[[Escala], list[Elemento]] | None = None,
        dibujar: Dibujar = lambda punto, tocando: None,
        propio: Callable[[], contextlib.AbstractContextManager] = contextlib.nullcontext,
        frenar: Callable[[str], object] = lambda motivo: None,
        dormir: Callable[[float], None] = time.sleep,
        activado: Callable[[], bool] = clic_activado,
    ) -> None:
        self.sistema = sistema or SistemaWindows()
        if leer is None:
            from gauchada.elementos import leer_pantalla

            leer = leer_pantalla
        self.leer = leer
        self.dibujar = dibujar
        self.propio = propio
        self.frenar = frenar
        self.dormir = dormir
        self.activado = activado
        # Antes de tocar, el asistente corre sus propias ventanas si tapan el lugar (la ventana lo conecta).
        self.apartar: Callable[[int, int], None] = lambda x, y: None

    def hacer(
        self, tipo: str, objetivo: str, elementos: list[Elemento], escala: Escala | None, puede_seguir: Callable[[], bool]
    ) -> Hecho:
        if tipo not in TIPOS:
            return Hecho("fallo", textos.CLIC_NO_PUDE, detalle="tipo desconocido")
        destino = ubicar(objetivo, elementos, escala)
        if destino is None or escala is None:
            return Hecho("no_encontrado", textos.CLIC_NO_PUDE, detalle="no está en la lista")
        etiqueta = textos.ETIQUETA_CLIC.get(tipo, "")
        if not self.activado():
            # Apagado: no se toca ni se mueve nada. Se marca el lugar para que toque la persona.
            return Hecho("apagado", textos.CLIC_APAGADO, marca_del_destino(destino, escala, etiqueta))
        rechazo = revisar_antes(destino, escala.ancho_real, escala.alto_real)
        if rechazo is not None:
            return self._no_toca(rechazo, destino, escala, etiqueta)
        try:
            try:
                self.apartar(destino.x, destino.y)
            except Exception:
                log.exception("No se pudieron correr las ventanas del asistente")
            if not self._viajar(destino, puede_seguir):
                return Hecho("frenado", textos.FRENADO)
            nuevos = self._releer(escala)
            rechazo = revisar_al_tocar(
                destino,
                nuevos,
                escala.ancho_real,
                escala.alto_real,
                self.sistema.propia_en(destino.x, destino.y),
                self.sistema.proceso_en(destino.x, destino.y),
                self.sistema.procesos_permitidos(),
            )
            if rechazo is not None:
                return self._no_toca(rechazo, destino, escala, etiqueta)
            if self._es_consola_en(destino.x, destino.y):
                # H04: en una consola no se toca nada (el botón derecho pega y Enter ejecuta).
                log.info("No se hace el clic: es una consola")
                return Hecho("bloqueado", textos.NO_TOCO_CONSOLA, None, "consola")
            if not puede_seguir():
                return Hecho("frenado", textos.FRENADO)
            if self.sistema.boton_apretado():
                # La persona tiene un botón del mouse apretado: es suyo, no se toca.
                self.frenar("mouse")
                return Hecho("frenado", textos.FRENADO)
            with propio_con(self.propio, TECLAS_DEL_CLIC):
                self.sistema.tocar(destino.x, destino.y, tipo)
            self.dibujar((destino.x, destino.y), True)
            self.dormir(PAUSA_DESPUES if _con_calma() else PAUSA_RAPIDA)
            return Hecho("clic", None, detalle=f"{destino.elemento.tipo} {destino.elemento.nombre!r}")
        finally:
            self.dibujar(None, False)

    def _viajar(self, destino: Destino, puede_seguir: Callable[[], bool]) -> bool:
        """El cursor propio va despacio hasta el lugar. Entre tramo y tramo, el freno.

        El mouse de la persona no se mueve: si lo agarra, `puede_seguir` lo ve.
        """
        calma = _con_calma()
        desde = self.sistema.posicion() or (destino.x, destino.y)
        for punto in trayecto(desde, (destino.x, destino.y), VELOCIDAD if calma else VELOCIDAD_RAPIDA):
            if not puede_seguir():
                return False
            self.dibujar(punto, False)
            self.dormir(PASO)
        self.dormir(PAUSA_ANTES if calma else PAUSA_RAPIDA)
        return puede_seguir()

    def _es_consola_en(self, x: int, y: int) -> bool:
        """Si la ventana del punto es una consola. Ante un error al mirar, sí (no se toca)."""
        mirar = getattr(self.sistema, "es_consola_en", None)
        if mirar is None:
            return False  # un sistema de mentira sin esta pregunta
        try:
            return bool(mirar(x, y))
        except Exception:
            log.exception("No se pudo ver si el punto cae en una consola: no se toca")
            return True

    def _releer(self, escala: Escala) -> list[Elemento]:
        try:
            return list(self.leer(escala))
        except Exception:
            log.exception("No se pudieron releer los elementos antes del clic")
            return []

    def _no_toca(self, rechazo: Rechazo, destino: Destino, escala: Escala, etiqueta: str) -> Hecho:
        log.info("No se hace el clic: %s", rechazo.value)
        if rechazo is Rechazo.CONTRASENA:
            return Hecho("contrasena", textos.CLIC_CONTRASENA, marca_del_destino(destino, escala, etiqueta), rechazo.value)
        if rechazo is Rechazo.CAMBIO:
            # La marca sería de la pantalla vieja: no se marca, se mira de nuevo.
            return Hecho("cambio", textos.CLIC_CAMBIO, None, rechazo.value)
        if rechazo is Rechazo.SIN_ELEMENTO:
            return Hecho("duda", textos.CLIC_DUDA, marca_del_destino(destino, escala, etiqueta), rechazo.value)
        return Hecho("fallo", textos.CLIC_NO_PUDE, None, rechazo.value)


# --- Windows ---

_BOTONES = {"clic": ("izquierdo", 1), "doble": ("izquierdo", 2), "derecho": ("derecho", 1)}
_MOUSEEVENTF_LEFTDOWN, _MOUSEEVENTF_LEFTUP = 0x0002, 0x0004
_MOUSEEVENTF_RIGHTDOWN, _MOUSEEVENTF_RIGHTUP = 0x0008, 0x0010
_SM_SWAPBUTTON = 23
_GA_ROOT = 2
_GWL_EXSTYLE = -20
_WS_EX_TRANSPARENT = 0x00000020
_VK_BOTONES = (0x01, 0x02, 0x04, 0x05, 0x06)


class SistemaWindows:
    """Lo que toca Windows. Nada se hace al crearlo."""

    def posicion(self) -> tuple[int, int] | None:
        if sys.platform != "win32":
            return None
        import ctypes
        from ctypes import wintypes

        punto = wintypes.POINT()
        if not ctypes.windll.user32.GetCursorPos(ctypes.byref(punto)):
            return None
        return pantalla.a_local(punto.x, punto.y)  # desde la esquina de la pantalla del asistente

    def boton_apretado(self) -> bool:
        if sys.platform != "win32":
            return True  # sin saber, del lado seguro
        import ctypes

        return any(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000 for vk in _VK_BOTONES)

    def proceso_en(self, x: int, y: int) -> int | None:
        """El programa dueño de la ventana que está en el punto (la de más arriba)."""
        if sys.platform != "win32":
            return None
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        user32.WindowFromPoint.restype = wintypes.HWND
        user32.WindowFromPoint.argtypes = [wintypes.POINT]
        user32.GetAncestor.restype = wintypes.HWND
        user32.GetAncestor.argtypes = [wintypes.HWND, ctypes.c_uint]
        hwnd = user32.WindowFromPoint(wintypes.POINT(*pantalla.a_escritorio(x, y)))
        if not hwnd:
            return None
        raiz = user32.GetAncestor(hwnd, _GA_ROOT) or hwnd
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(raiz, ctypes.byref(pid))
        return pid.value or None

    def es_consola_en(self, x: int, y: int) -> bool:
        """H04: si la ventana que está en el punto es de una consola (por el ejecutable)."""
        pid = self.proceso_en(x, y)
        if pid is None:
            return False  # no hay ventana: `revisar_al_tocar` ya no toca
        from gauchada import _ventanas_windows
        from gauchada.enganos import es_consola

        ejecutable, aumid = _ventanas_windows._datos_del_proceso(pid)
        return es_consola(ejecutable, aumid)

    def procesos_permitidos(self) -> set[int]:
        """El programa de adelante (salteando las ventanas del asistente) y la barra de tareas."""
        if sys.platform != "win32":
            return set()
        import ctypes
        from ctypes import wintypes

        from gauchada.elementos import barra_de_tareas, ventana_de_adelante

        user32 = ctypes.windll.user32
        permitidos: set[int] = set()
        for hwnd in (ventana_de_adelante(os.getpid()), barra_de_tareas()):
            if hwnd:
                pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
                if pid.value:
                    permitidos.add(pid.value)
        permitidos.discard(os.getpid())
        return permitidos

    def propia_en(self, x: int, y: int) -> bool:
        """Si en el punto hay una ventana visible del asistente (salvo la capa, que deja pasar los clics).

        Ante cualquier error, True (del lado seguro: no se toca).
        """
        if sys.platform != "win32":
            return True
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
            user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
            propio = os.getpid()
            encontrada = [False]
            FIRMA = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            ex, ey = pantalla.a_escritorio(x, y)  # las ventanas se miden en el escritorio entero

            def cada_una(hwnd, _):
                pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value != propio or not user32.IsWindowVisible(hwnd):
                    return True
                if user32.GetWindowLongPtrW(hwnd, _GWL_EXSTYLE) & _WS_EX_TRANSPARENT:
                    return True  # la capa: los clics la atraviesan
                r = wintypes.RECT()
                user32.GetWindowRect(hwnd, ctypes.byref(r))
                if r.left <= ex < r.right and r.top <= ey < r.bottom:
                    encontrada[0] = True
                    return False
                return True

            user32.EnumWindows(FIRMA(cada_una), 0)
            return encontrada[0] or self.proceso_en(x, y) == propio
        except Exception:
            log.exception("No se pudo ver si el punto cae en una ventana del asistente")
            return True

    def tocar(self, x: int, y: int, tipo: str) -> None:
        """Pone el mouse en el punto, hace el clic y lo devuelve a donde estaba la persona."""
        if sys.platform != "win32":
            raise OSError("solo en Windows")
        import ctypes

        user32 = ctypes.windll.user32
        boton, veces = _BOTONES[tipo]
        if user32.GetSystemMetrics(_SM_SWAPBUTTON):  # mouse para zurdos: los botones están cambiados
            boton = "derecho" if boton == "izquierdo" else "izquierdo"
        abajo, arriba = (
            (_MOUSEEVENTF_LEFTDOWN, _MOUSEEVENTF_LEFTUP)
            if boton == "izquierdo"
            else (_MOUSEEVENTF_RIGHTDOWN, _MOUSEEVENTF_RIGHTUP)
        )
        ancho, alto = 0, 0  # ya no se usan: la cuenta la hace `pantalla.movida_absoluta`
        antes = self.posicion()
        # Cada toque va en una tanda con su movida al punto, y Windows procesa las tandas en
        # orden: el clic cae en el punto aunque lo procese un poco después, y recién al final
        # el mouse vuelve a donde lo tenía la persona.
        _mandar_eventos([_movida(x, y, ancho, alto), (0, 0, abajo), (0, 0, arriba)])
        for _ in range(veces - 1):
            # El doble clic, con un respiro como el de una mano: dos toques pegados en la
            # misma tanda algunos programas los toman como dos clics sueltos.
            time.sleep(0.06)
            _mandar_eventos([_movida(x, y, ancho, alto), (0, 0, abajo), (0, 0, arriba)])
        if antes is not None:
            _mandar_eventos([_movida(*antes, ancho, alto)])
        # Esperar a que Windows haya hecho todo antes de salir de `propio()`: si no, el freno
        # vería después el clic o la vuelta del mouse como si fueran de la persona.
        fin = time.monotonic() + 0.5
        while antes is not None and self.posicion() != antes and time.monotonic() < fin:
            time.sleep(0.01)
        time.sleep(0.03)


_MOUSEEVENTF_MOVE = 0x0001
_MOUSEEVENTF_ABSOLUTE = 0x8000


def _movida(x: int, y: int, ancho: int = 0, alto: int = 0) -> tuple[int, int, int]:
    """Un movimiento a un punto exacto de la pantalla del asistente (Windows lo pide de 0 a 65535)."""
    dx, dy, extra = pantalla.movida_absoluta(x, y)
    return dx, dy, _MOUSEEVENTF_MOVE | _MOUSEEVENTF_ABSOLUTE | extra


def _mandar_eventos(eventos: list[tuple[int, int, int]]) -> None:
    import ctypes
    from ctypes import wintypes

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class _UNION(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT), ("relleno", ctypes.c_byte * 32)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _UNION)]

    entradas = (INPUT * len(eventos))()
    for i, (dx, dy, bandera) in enumerate(eventos):
        entradas[i].type = 0  # INPUT_MOUSE
        entradas[i].u.mi = MOUSEINPUT(dx, dy, 0, bandera, 0, 0)
    mandados = ctypes.windll.user32.SendInput(len(eventos), entradas, ctypes.sizeof(INPUT))
    if mandados != len(eventos):
        raise OSError("Windows no dejó hacer el clic")
