"""La capa: una ventana transparente sobre toda la pantalla principal donde se dibujan las marcas.

Deja pasar los clics: la persona sigue usando la computadora a través de ella.
Las cuentas (dónde va cada marca) están en `marcas.py`; acá solo se dibuja.
"""

from __future__ import annotations

import logging
import sys

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QGuiApplication, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from gauchada.captura import excluir_de_capturas
from gauchada.marcas import (
    Escala,
    Forma,
    Marca,
    MarcaEnPantalla,
    Rect,
    a_pantalla,
    agrandar,
    correr_adentro,
    recortar,
    ubicar_etiqueta,
)

log = logging.getLogger(__name__)

# Alto contraste: núcleo amarillo con borde negro, se ve sobre fondo claro y oscuro.
COLOR_MARCA = "#ffd400"
COLOR_BORDE = "#111111"
TRAZO = 8  # píxeles lógicos
TRAZO_BORDE = 14
AIRE = 8  # margen alrededor de lo marcado, para no taparlo
LETRA_ETIQUETA = 22  # puntos
RELLENO_ETIQUETA = 10

_GWL_EXSTYLE = -20
_WS_EX_TRANSPARENT = 0x00000020
_WS_EX_TOOLWINDOW = 0x00000080
_WS_EX_LAYERED = 0x00080000
_WS_EX_NOACTIVATE = 0x08000000


def _dejar_pasar_clics(hwnd: int) -> None:
    """Estilos de Windows para que los clics y el foco atraviesen la capa.

    Qt ya pone WS_EX_LAYERED en las ventanas translúcidas; si no estuviera, no se
    agrega (una ventana en capas sin SetLayeredWindowAttributes no se ve).
    """
    if sys.platform != "win32":
        return
    import ctypes

    user32 = ctypes.windll.user32
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
    estilo = user32.GetWindowLongPtrW(ctypes.c_void_p(hwnd), _GWL_EXSTYLE)
    if not estilo & _WS_EX_LAYERED:
        log.warning("La capa no quedó como ventana en capas; los clics podrían no atravesarla")
    nuevo = estilo | _WS_EX_TRANSPARENT | _WS_EX_NOACTIVATE | _WS_EX_TOOLWINDOW
    user32.SetWindowLongPtrW(ctypes.c_void_p(hwnd), _GWL_EXSTYLE, nuevo)


def estilo_extendido(hwnd: int) -> int:
    """Para pruebas: el estilo extendido actual de la ventana."""
    if sys.platform != "win32":
        return 0
    import ctypes

    user32 = ctypes.windll.user32
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    return user32.GetWindowLongPtrW(ctypes.c_void_p(hwnd), _GWL_EXSTYLE)


def _geometria_pantalla() -> Rect:
    g = QGuiApplication.primaryScreen().geometry()
    return Rect(g.x(), g.y(), g.width(), g.height())


class Capa(QWidget):
    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowTransparentForInput
            | Qt.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.marcas: list[MarcaEnPantalla] = []
        self.excluida = False

    def preparar(self) -> bool:
        """Crea la ventana, le pone los estilos y la saca de las capturas. Devuelve si quedó excluida."""
        self._ajustar_a_pantalla()
        hwnd = int(self.winId())
        _dejar_pasar_clics(hwnd)
        self.excluida = excluir_de_capturas(hwnd)
        if not self.excluida:
            log.warning("No se pudo excluir la capa de las capturas")
        return self.excluida

    def _ajustar_a_pantalla(self) -> Rect:
        pantalla = _geometria_pantalla()
        self.setGeometry(int(pantalla.x), int(pantalla.y), int(pantalla.ancho), int(pantalla.alto))
        return pantalla

    def mostrar_marcas(self, marcas: list[Marca], escala: Escala | None) -> None:
        """Dibuja las marcas (en píxeles de la captura) sobre la pantalla. Reemplaza las anteriores."""
        if not marcas or escala is None:
            self.borrar()
            return
        pantalla = self._ajustar_a_pantalla()
        convertidas = [a_pantalla(m, escala, pantalla) for m in marcas]
        # Pasadas a coordenadas de la ventana (la capa empieza en la esquina de la pantalla).
        self.marcas = [
            MarcaEnPantalla(
                m.forma,
                Rect(m.rect.x - pantalla.x, m.rect.y - pantalla.y, m.rect.ancho, m.rect.alto),
                m.etiqueta,
            )
            for m in convertidas
            if m is not None
        ]
        if len(self.marcas) < len(marcas):
            log.warning("Se descartaron %d marcas fuera de la captura", len(marcas) - len(self.marcas))
        if not self.marcas:
            self.borrar()
            return
        self.update()
        self.show()
        self.raise_()

    def borrar(self) -> None:
        self.marcas = []
        self.hide()
        self.update()

    def paintEvent(self, _evento) -> None:  # noqa: N802 (nombre de Qt)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(self.rect(), Qt.transparent)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        lienzo = Rect(0, 0, self.width(), self.height())
        # Que el trazo entero quede dentro de la pantalla, aunque lo marcado esté en el borde.
        adentro = agrandar(lienzo, -TRAZO_BORDE / 2)
        for marca in self.marcas:
            zona = agrandar(marca.rect, AIRE)
            zona = correr_adentro(zona, adentro) if marca.forma is Forma.CIRCULO else recortar(zona, adentro)
            self._dibujar_forma(p, marca.forma, zona)
            if marca.etiqueta:
                self._dibujar_etiqueta(p, marca.etiqueta, zona, lienzo)
        p.end()

    def _dibujar_forma(self, p: QPainter, forma: Forma, zona: Rect) -> None:
        caja = QRectF(zona.x, zona.y, zona.ancho, zona.alto)
        p.setBrush(Qt.NoBrush)
        for color, ancho in ((COLOR_BORDE, TRAZO_BORDE), (COLOR_MARCA, TRAZO)):
            lapiz = QPen(QColor(color), ancho)
            lapiz.setJoinStyle(Qt.RoundJoin)
            p.setPen(lapiz)
            if forma is Forma.CIRCULO:
                p.drawEllipse(caja)
            else:
                p.drawRoundedRect(caja, 6, 6)

    def _dibujar_etiqueta(self, p: QPainter, texto: str, zona: Rect, lienzo: Rect) -> None:
        letra = QFont("Segoe UI", LETRA_ETIQUETA, QFont.Bold)
        medidas = QFontMetricsF(letra)
        texto = medidas.elidedText(texto, Qt.ElideRight, max(50.0, lienzo.ancho - 4 * RELLENO_ETIQUETA))
        ancho = medidas.horizontalAdvance(texto) + 2 * RELLENO_ETIQUETA
        alto = medidas.height() + RELLENO_ETIQUETA
        lugar = ubicar_etiqueta(zona, ancho, alto, lienzo, separacion=TRAZO_BORDE / 2 + 6)
        caja = QRectF(lugar.x, lugar.y, lugar.ancho, lugar.alto)
        camino = QPainterPath()
        camino.addRoundedRect(caja, 8, 8)
        p.setPen(QPen(QColor(COLOR_BORDE), 3))
        p.setBrush(QColor(COLOR_MARCA))
        p.drawPath(camino)
        p.setFont(letra)
        p.setPen(QColor(COLOR_BORDE))
        p.drawText(caja, Qt.AlignCenter, texto)
