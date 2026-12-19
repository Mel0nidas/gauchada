"""La pantalla donde trabaja el asistente, cuando la computadora tiene más de una.

Todo el programa piensa en UNA pantalla que empieza en (0, 0): la captura, los elementos, las
marcas y los clics usan esas coordenadas. Este módulo dice cuál pantalla es y hace la cuenta
entre sus coordenadas y las del escritorio entero de Windows (píxeles físicos), donde las
otras pantallas quedan a los costados, incluso con números negativos.

Sin elegir nada, es la pantalla principal y todo queda como siempre.
"""
from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Pantalla:
    nombre: str  # el de Windows: "\\\\.\\DISPLAY2". No cambia con el idioma.
    x: int
    y: int
    ancho: int
    alto: int
    principal: bool = False

    def contiene(self, x: float, y: float) -> bool:
        return self.x <= x < self.x + self.ancho and self.y <= y < self.y + self.alto

    def toca(self, izquierda: float, arriba: float, derecha: float, abajo: float) -> bool:
        return derecha > self.x and abajo > self.y and izquierda < self.x + self.ancho and arriba < self.y + self.alto


_activa: Pantalla | None = None


def listar() -> list[Pantalla]:
    """Las pantallas conectadas, la principal primero y después de izquierda a derecha."""
    if sys.platform != "win32":
        return []
    import ctypes
    from ctypes import wintypes

    class MONITORINFOEXW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", wintypes.RECT),
            ("rcWork", wintypes.RECT),
            ("dwFlags", wintypes.DWORD),
            ("szDevice", wintypes.WCHAR * 32),
        ]

    user32 = ctypes.windll.user32
    encontradas: list[Pantalla] = []
    FIRMA = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HANDLE, wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

    def cada_una(monitor, _hdc, _rect, _dato):
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(MONITORINFOEXW)
        if user32.GetMonitorInfoW(wintypes.HANDLE(monitor), ctypes.byref(info)):
            r = info.rcMonitor
            encontradas.append(Pantalla(info.szDevice, r.left, r.top, r.right - r.left, r.bottom - r.top, bool(info.dwFlags & 1)))
        return True

    try:
        user32.EnumDisplayMonitors(None, None, FIRMA(cada_una), 0)
    except Exception:
        log.exception("No se pudieron listar las pantallas")
        return []
    return sorted(encontradas, key=lambda p: (not p.principal, p.x, p.y))


def _principal() -> Pantalla:
    for p in listar():
        if p.principal:
            return p
    if sys.platform == "win32":
        import ctypes

        m = ctypes.windll.user32.GetSystemMetrics
        return Pantalla("", 0, 0, m(0), m(1), True)
    return Pantalla("", 0, 0, 1920, 1080, True)


_revisada = 0.0
CADA_CUANTO_REVISAR = 1.0  # segundos


def activa() -> Pantalla:
    """La pantalla elegida; si no se eligió ninguna (o ya no está), la principal.

    Se vuelve a comprobar contra Windows cada segundo: si la pantalla elegida se apagó, se
    desenchufó o cambió de lugar o tamaño, se usa lo que hay ahora. Trabajar con medidas viejas
    correría las zonas de contraseña que se tapan en la captura.
    """
    global _activa, _revisada
    import time

    ahora = time.monotonic()
    if _activa is None:
        _activa, _revisada = _principal(), ahora
    elif ahora - _revisada >= CADA_CUANTO_REVISAR:
        _revisada = ahora
        actuales = listar()
        if actuales:
            misma = next((p for p in actuales if p.nombre == _activa.nombre), None)
            nueva = misma or next((p for p in actuales if p.principal), actuales[0])
            if nueva != _activa:
                log.warning("Cambiaron las pantallas: el asistente pasa a %s (%dx%d en %d,%d)", nueva.nombre or "principal", nueva.ancho, nueva.alto, nueva.x, nueva.y)
                _activa = nueva
    return _activa


def elegir(nombre: str | None) -> Pantalla:
    """Elige la pantalla por su nombre de Windows. Si no existe, queda la principal."""
    global _activa
    elegida = next((p for p in listar() if p.nombre == nombre), None) if nombre else None
    global _revisada
    import time

    _activa, _revisada = elegida or _principal(), time.monotonic()
    log.info("Pantalla del asistente: %s (%dx%d en %d,%d)", _activa.nombre or "principal", _activa.ancho, _activa.alto, _activa.x, _activa.y)
    return _activa


def poner(pantalla: Pantalla | None) -> None:
    """Para las pruebas: fija la pantalla activa (None = volver a preguntarle a Windows)."""
    global _activa, _revisada
    import time

    _activa, _revisada = pantalla, time.monotonic()


def hay_varias() -> bool:
    return len(listar()) > 1


def a_escritorio(x: float, y: float) -> tuple[int, int]:
    """De un punto de la pantalla del asistente a uno del escritorio entero."""
    p = activa()
    return int(round(x)) + p.x, int(round(y)) + p.y


def a_local(x: float, y: float) -> tuple[int, int]:
    """De un punto del escritorio entero a uno de la pantalla del asistente."""
    p = activa()
    return int(round(x)) - p.x, int(round(y)) - p.y


def caja() -> tuple[int, int, int, int]:
    """(izquierda, arriba, derecha, abajo) de la pantalla del asistente en el escritorio entero."""
    p = activa()
    return p.x, p.y, p.x + p.ancho, p.y + p.alto


def escritorio() -> tuple[int, int, int, int]:
    """(x, y, ancho, alto) del escritorio entero de Windows (todas las pantallas juntas)."""
    if sys.platform != "win32":
        p = activa()
        return p.x, p.y, p.ancho, p.alto
    import ctypes

    m = ctypes.windll.user32.GetSystemMetrics
    return m(76), m(77), max(1, m(78)), max(1, m(79))


MOUSEEVENTF_VIRTUALDESK = 0x4000


def movida_absoluta(x: float, y: float) -> tuple[int, int, int]:
    """Para mandar el mouse a un punto de la pantalla del asistente: (dx, dy, bandera extra).

    Windows pide el punto en una escala de 0 a 65535 sobre el escritorio entero.
    """
    ex, ey, ancho, alto = escritorio()
    X, Y = a_escritorio(x, y)
    return int((X - ex + 0.5) * 65536 / ancho), int((Y - ey + 0.5) * 65536 / alto), MOUSEEVENTF_VIRTUALDESK


def agarrar():
    """Una foto de la pantalla del asistente (y solo de esa)."""
    from PIL import ImageGrab

    p = activa()
    if p.principal:
        return ImageGrab.grab()
    return ImageGrab.grab(bbox=caja(), all_screens=True)


def ventana_en_la_activa(hwnd: int) -> bool:
    """Si la mayor parte de la ventana está en la pantalla del asistente. Ante la duda, sí."""
    if sys.platform != "win32" or not hwnd:
        return True
    try:
        import ctypes
        from ctypes import wintypes

        r = wintypes.RECT()
        if not ctypes.windll.user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(r)):
            return True
        return activa().contiene((r.left + r.right) / 2, (r.top + r.bottom) / 2)
    except Exception:
        return True


def traer_ventana(hwnd: int) -> bool:
    """Si la ventana está en otra pantalla, la mueve a la del asistente. Devuelve si la movió."""
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        if user32.IsIconic(wintypes.HWND(hwnd)):
            user32.ShowWindow(wintypes.HWND(hwnd), 9)  # minimizada no tiene lugar: primero se la restaura
        if ventana_en_la_activa(hwnd):
            return False
        p = activa()
        maximizada = bool(user32.IsZoomed(wintypes.HWND(hwnd)))
        if maximizada:
            user32.ShowWindow(wintypes.HWND(hwnd), 9)  # SW_RESTORE: una ventana maximizada no se deja mover
        r = wintypes.RECT()
        user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(r))
        ancho = min(r.right - r.left, p.ancho - 80)
        alto = min(r.bottom - r.top, p.alto - 120)
        x = p.x + (p.ancho - ancho) // 2
        y = p.y + max(40, (p.alto - alto) // 2 - 20)
        user32.SetWindowPos(wintypes.HWND(hwnd), None, x, y, ancho, alto, 0x0004 | 0x0010)  # sin cambiar el orden ni activar
        if maximizada:
            user32.ShowWindow(wintypes.HWND(hwnd), 3)  # SW_MAXIMIZE, ya en la pantalla nueva
        log.info("Se trajo una ventana desde otra pantalla")
        return True
    except Exception:
        log.exception("No se pudo traer la ventana a la pantalla del asistente")
        return False


def traer_cuando_aparezca(buscar_ventana, segundos: float = 12.0) -> None:
    """Después de abrir un programa: cuando aparece su ventana, si cayó en otra pantalla se la trae.

    `buscar_ventana()` devuelve el identificador de la ventana del programa, o None si todavía
    no está. Se mira en segundo plano por unos segundos. Con una sola pantalla no hace nada.
    """
    if sys.platform != "win32" or not hay_varias():
        return
    import threading
    import time

    def vigilar() -> None:
        fin = time.monotonic() + segundos
        while time.monotonic() < fin:
            time.sleep(0.25)
            try:
                hwnd = buscar_ventana()
                if hwnd:
                    time.sleep(0.3)  # que termine de armarse antes de moverla
                    traer_ventana(hwnd)
                    return
            except Exception:
                log.exception("No se pudo seguir a la ventana recién abierta")
                return

    threading.Thread(target=vigilar, name="gauchada-traer-ventana", daemon=True).start()


def qt_de(p: Pantalla):
    """La pantalla de Qt que corresponde a una de Windows (por nombre; si no, por tamaño y lugar)."""
    from PySide6.QtGui import QGuiApplication

    todas = QGuiApplication.screens()
    for q in todas:
        if p.nombre and q.name() == p.nombre:
            return q

    def distancia(q) -> float:
        g, zoom = q.geometry(), q.devicePixelRatio() or 1.0
        tamano = abs(g.width() * zoom - p.ancho) + abs(g.height() * zoom - p.alto)
        return tamano * 10 + abs(g.x() - p.x) + abs(g.y() - p.y)

    return min(todas, key=distancia) if todas else QGuiApplication.primaryScreen()


def qt():
    """La pantalla de Qt donde van las ventanas del asistente."""
    p = activa()
    if p.principal:
        from PySide6.QtGui import QGuiApplication

        return QGuiApplication.primaryScreen()
    return qt_de(p)
