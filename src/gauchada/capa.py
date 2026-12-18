"""La capa: una ventana transparente sobre toda la pantalla principal donde se dibujan las marcas.

Deja pasar los clics: la persona sigue usando la computadora a través de ella.
Las cuentas (dónde va cada marca) están en `marcas.py`; acá solo se dibuja.

T05: mientras hay marcas, un sondeo liviano mira el botón del mouse. Si la persona
hace clic sobre una marca (o cerca), esa marca se borra: ya hizo el paso. El clic
no se toca: sigue llegando al programa de abajo.
"""

from __future__ import annotations

import logging
import sys

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QFontMetricsF,
    QGuiApplication,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import QApplication, QWidget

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
    RADIO_INSIGNIA,
    DetectorDeClics,
    PedidoDeEtiqueta,
    cabeza_de_flecha,
    insignia_de_paso,
    marca_tocada,
    mover,
    ubicar_etiquetas,
    unir,
)

log = logging.getLogger(__name__)

# Como Skydive: trazo blanco con contorno oscuro fino, se ve sobre fondo claro y oscuro.
COLOR_MARCA = "#ffffff"
COLOR_BORDE = "#0d0d0d"
TRAZO = 7  # píxeles lógicos
TRAZO_BORDE = 12
AIRE = 8  # margen alrededor de lo marcado, para no taparlo
LETRA_ETIQUETA = 22  # puntos
RELLENO_ETIQUETA = 16
LETRA_PASO = 26  # puntos: el número del paso, bien grande
LARGO_PUNTA = 38  # la punta de la flecha
ANCHO_PUNTA = 36
SONDEO_MS = 30  # cada cuánto se mira el botón del mouse mientras hay marcas
# T12: el cursor del asistente. Grande y de otro color que las marcas y que el mouse de Windows.
COLOR_CURSOR = "#0d0d0d"  # un punto negro con aro blanco
RADIO_CURSOR = 13
COLOR_BRILLO = "#3b9dff"  # el borde celeste de la pantalla mientras el asistente está activo
ANCHO_BRILLO = 34
ESCALA_CURSOR = 1.6
# La flecha, con la punta en (0, 0), en píxeles lógicos antes de agrandarla.
FLECHA_CURSOR = ((0, 0), (0, 34), (9, 26), (15, 40), (22, 37), (16, 24), (27, 24))
RADIO_TOQUE = 30  # el anillo que se ve cuando toca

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
    tocada = Signal()  # T07: la persona tocó una marca (hizo el paso)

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
        self.cursor: tuple[float, float] | None = None  # T12: punta del cursor propio, en la ventana
        self.tocando = False  # T12: dibujar el anillo del toque
        self.excluida = False
        # T05: ver si la persona hizo el paso (clic sobre una marca).
        self._detector = DetectorDeClics()
        self._sondeo = QTimer(self)
        self._sondeo.setInterval(SONDEO_MS)
        self._sondeo.timeout.connect(self._sondear)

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
        self.marcas = [mover(m, -pantalla.x, -pantalla.y) for m in convertidas if m is not None]
        if len(self.marcas) < len(marcas):
            log.warning("Se descartaron %d marcas fuera de la captura", len(marcas) - len(self.marcas))
        if not self.marcas:
            self.borrar()
            return
        self.update()
        self.show()
        self.raise_()
        self._empezar_sondeo()

    def borrar(self) -> None:
        self._sondeo.stop()
        self.marcas = []
        self.cursor = None  # T12
        self.hide()
        self.update()

    # --- T12: el cursor propio ---

    def mostrar_cursor(self, punto, tocando: bool = False) -> None:
        """Pone el cursor del asistente en `punto` (píxeles físicos de la pantalla principal).

        None lo esconde. Si no quedan marcas ni cursor, la capa se esconde.
        """
        antes = self.cursor
        if punto is None:
            self.cursor = None
            self.tocando = False
            if not self.marcas:
                self.hide()
            self._repintar_cursor(antes)
            return
        if self.cursor is None:
            self._ajustar_a_pantalla()
        ratio = QGuiApplication.primaryScreen().devicePixelRatio() or 1.0
        self.cursor = (punto[0] / ratio - self.x(), punto[1] / ratio - self.y())
        self.tocando = tocando
        self._repintar_cursor(antes)
        self._repintar_cursor(self.cursor)
        if not self.isVisible():
            self.show()
        self.raise_()

    # --- T05: la persona hizo el paso ---

    def _empezar_sondeo(self) -> None:
        if sys.platform != "win32" or QGuiApplication.platformName() == "offscreen":
            return
        self._detector.reiniciar()
        self._sondeo.start()

    def _sondear(self) -> None:
        if not self.marcas:
            self._sondeo.stop()
            return
        if not self._detector.ver(_boton_principal_apretado()):
            return
        global_ = QCursor.pos()
        propia = QApplication.widgetAt(global_)
        if propia is not None and propia.window() is not self:
            return  # clic en el panel o el botón del asistente: no es hacer el paso
        self.tocar(global_.x() - self.x(), global_.y() - self.y())

    def tocar(self, x: float, y: float) -> bool:
        """La persona hizo clic en (x, y) de la ventana: borra la marca tocada. Devuelve si borró."""
        indice = marca_tocada(self.marcas, x, y)
        if indice is None:
            return False
        tocada = self.marcas.pop(indice)
        log.info("La persona tocó la marca %s %r: se borra", tocada.forma.value, tocada.etiqueta or tocada.numero)
        if self.marcas:
            self.update()
        else:
            self.borrar()
        self.tocada.emit()
        return True

    def paintEvent(self, _evento) -> None:  # noqa: N802 (nombre de Qt)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(self.rect(), Qt.transparent)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        lienzo = Rect(0, 0, self.width(), self.height())
        # Que el trazo entero quede dentro de la pantalla, aunque lo marcado esté en el borde.
        adentro = agrandar(lienzo, -TRAZO_BORDE / 2)
        letra = QFont("Segoe UI", LETRA_ETIQUETA, QFont.Bold)
        medidas = QFontMetricsF(letra)
        textos: list[str] = []
        pedidos: list[PedidoDeEtiqueta] = []
        for marca in self.marcas:
            if marca.forma is Forma.FLECHA:
                zona_etiqueta, lejos_de = self._dibujar_flecha(p, marca, lienzo)
            elif marca.forma is Forma.PASO:
                zona_etiqueta, lejos_de = self._dibujar_paso(p, marca, adentro, lienzo), None
            else:
                zona = agrandar(marca.rect, AIRE)
                zona = correr_adentro(zona, adentro) if marca.forma is Forma.CIRCULO else recortar(zona, adentro)
                self._dibujar_forma(p, marca.forma, zona)
                zona_etiqueta, lejos_de = agrandar(zona, TRAZO_BORDE / 2), None
            if marca.etiqueta:
                texto = medidas.elidedText(
                    marca.etiqueta, Qt.ElideRight, max(50.0, lienzo.ancho - 4 * RELLENO_ETIQUETA)
                )
                ancho = medidas.horizontalAdvance(texto) + 2 * RELLENO_ETIQUETA
                alto = medidas.height() + RELLENO_ETIQUETA
                textos.append(texto)
                pedidos.append(PedidoDeEtiqueta(zona_etiqueta, ancho, alto, lejos_de))
        # Las etiquetas van al final, encima de todo, ubicadas juntas para que no se pisen.
        for texto, lugar in zip(textos, ubicar_etiquetas(pedidos, lienzo, separacion=6)):
            self._dibujar_caja_de_etiqueta(p, texto, lugar, letra)
        if self.cursor is not None:  # T12: el cursor propio, encima de todo
            self._dibujar_cursor(p, *self.cursor)
        p.end()

    def _repintar_cursor(self, punto) -> None:
        """Repinta solo la zona del cursor: repintar toda la pantalla en cada tramo es pesado."""
        if punto is None:
            return
        margen = RADIO_TOQUE + 12
        lado = 2 * margen
        self.update(int(punto[0] - margen), int(punto[1] - margen), int(lado), int(lado))

    def _dibujar_cursor(self, p: QPainter, x: float, y: float) -> None:
        if self.tocando:
            for color, ancho in ((COLOR_BORDE, 9), ("#ffffff", 5)):
                p.setPen(QPen(QColor(color), ancho))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QPointF(x, y), RADIO_TOQUE, RADIO_TOQUE)
        p.setPen(QPen(QColor(0, 0, 0, 70), 9))  # halo oscuro, para fondos claros
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(x, y), RADIO_CURSOR, RADIO_CURSOR)
        p.setPen(QPen(QColor("#ffffff"), 5))
        p.setBrush(QColor(COLOR_CURSOR))
        p.drawEllipse(QPointF(x, y), RADIO_CURSOR, RADIO_CURSOR)

    def _dibujar_flecha(self, p: QPainter, marca: MarcaEnPantalla, lienzo: Rect):
        """Palo con borde negro y punta llena. Devuelve dónde va la etiqueta: junto a la cola."""
        hasta = marca.rect.centro
        desde = marca.desde or hasta
        base, izquierda, derecha = cabeza_de_flecha(desde, hasta, LARGO_PUNTA, ANCHO_PUNTA)
        for color, ancho in ((COLOR_BORDE, TRAZO_BORDE), (COLOR_MARCA, TRAZO)):
            lapiz = QPen(QColor(color), ancho)
            lapiz.setCapStyle(Qt.RoundCap)
            p.setPen(lapiz)
            p.drawLine(QPointF(*desde), QPointF(*base))
        lapiz = QPen(QColor(COLOR_BORDE), 4)
        lapiz.setJoinStyle(Qt.RoundJoin)
        p.setPen(lapiz)
        p.setBrush(QColor(COLOR_MARCA))
        p.drawPolygon(QPolygonF([QPointF(*hasta), QPointF(*izquierda), QPointF(*derecha)]))
        r = TRAZO_BORDE / 2
        return Rect(desde[0] - r, desde[1] - r, 2 * r, 2 * r), hasta

    def _dibujar_paso(self, p: QPainter, marca: MarcaEnPantalla, adentro: Rect, lienzo: Rect) -> Rect:
        """Anillo alrededor del punto y un círculo lleno con el número. Devuelve la zona que ocupa."""
        anillo = correr_adentro(marca.rect, adentro)
        self._dibujar_forma(p, Forma.CIRCULO, anillo)
        cx, cy = insignia_de_paso(anillo, RADIO_INSIGNIA + 2, lienzo)
        r = RADIO_INSIGNIA
        p.setPen(QPen(QColor(COLOR_MARCA), 4))
        p.setBrush(QColor(COLOR_BORDE))
        p.drawEllipse(QPointF(cx, cy), r, r)
        p.setFont(QFont("Segoe UI", LETRA_PASO, QFont.Bold))
        p.setPen(QColor(COLOR_MARCA))
        p.drawText(QRectF(cx - r, cy - r, 2 * r, 2 * r), Qt.AlignCenter, str(marca.numero))
        insignia = Rect(cx - r - 2, cy - r - 2, 2 * r + 4, 2 * r + 4)
        return unir(agrandar(anillo, TRAZO_BORDE / 2), insignia)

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

    def _dibujar_caja_de_etiqueta(self, p: QPainter, texto: str, lugar: Rect, letra: QFont) -> None:
        caja = QRectF(lugar.x, lugar.y, lugar.ancho, lugar.alto)
        camino = QPainterPath()
        radio = min(18.0, caja.height() / 2)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 45))  # sombra
        p.drawRoundedRect(caja.adjusted(-2, 1, 2, 5), radio + 2, radio + 2)
        camino.addRoundedRect(caja, radio, radio)
        p.setPen(QPen(QColor(0, 0, 0, 90), 1.5))
        p.setBrush(QColor(COLOR_MARCA))
        p.drawPath(camino)
        p.setFont(letra)
        p.setPen(QColor(COLOR_BORDE))
        p.drawText(caja, Qt.AlignCenter, texto)


class Brillo(QWidget):
    """Un borde celeste suave en toda la pantalla mientras el asistente está activo (como Skydive).

    Deja pasar los clics y no sale en las capturas. Es solo un aviso de "estoy prendido".
    """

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
        self.excluido = False

    def preparar(self) -> bool:
        g = _geometria_pantalla()
        self.setGeometry(int(g.x), int(g.y), int(g.ancho), int(g.alto))
        hwnd = int(self.winId())
        _dejar_pasar_clics(hwnd)
        self.excluido = excluir_de_capturas(hwnd)
        return self.excluido

    def mostrar(self, si: bool) -> None:
        if si and not self.excluido:
            return  # si saliera en las capturas, el modelo lo vería: mejor sin brillo
        if si == self.isVisible():
            return
        if si:
            g = _geometria_pantalla()
            self.setGeometry(int(g.x), int(g.y), int(g.ancho), int(g.alto))
            self.show()
        else:
            self.hide()

    def paintEvent(self, _evento) -> None:  # noqa: N802 (nombre de Qt)
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(self.rect(), Qt.transparent)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        ancho, alto, b = self.width(), self.height(), ANCHO_BRILLO
        fuerte, nada = QColor(COLOR_BRILLO), QColor(COLOR_BRILLO)
        fuerte.setAlpha(120)
        nada.setAlpha(0)
        for zona, desde, hasta in (
            (QRectF(0, 0, ancho, b), QPointF(0, 0), QPointF(0, b)),
            (QRectF(0, alto - b, ancho, b), QPointF(0, alto), QPointF(0, alto - b)),
            (QRectF(0, 0, b, alto), QPointF(0, 0), QPointF(b, 0)),
            (QRectF(ancho - b, 0, b, alto), QPointF(ancho, 0), QPointF(ancho - b, 0)),
        ):
            degrade = QLinearGradient(desde, hasta)
            degrade.setColorAt(0, fuerte)
            degrade.setColorAt(1, nada)
            p.fillRect(zona, degrade)
        p.end()


_VK_LBUTTON = 0x01
_VK_RBUTTON = 0x02
_SM_SWAPBUTTON = 23


def _boton_principal_apretado() -> bool:
    """Si el botón principal del mouse está apretado (o se apretó desde la última mirada).

    Solo lee el estado del botón; no intercepta nada. Respeta el mouse para zurdos.
    """
    if sys.platform != "win32":
        return False
    import ctypes

    user32 = ctypes.windll.user32
    tecla = _VK_RBUTTON if user32.GetSystemMetrics(_SM_SWAPBUTTON) else _VK_LBUTTON
    return bool(user32.GetAsyncKeyState(tecla) & 0x8001)
