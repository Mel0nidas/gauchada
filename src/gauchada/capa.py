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
import time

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
    QRegion,
)
from PySide6.QtWidgets import QApplication, QWidget

from gauchada import animacion, estilo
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

from gauchada import pantalla as pantallas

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
COLORES_BRILLO = ("#3b9dff", "#8b5cf6", "#ec4899", "#8b5cf6")  # el aspecto estándar
ESCALA_CURSOR = 1.6
# La flecha, con la punta en (0, 0), en píxeles lógicos antes de agrandarla.
FLECHA_CURSOR = ((0, 0), (0, 34), (9, 26), (15, 40), (22, 37), (16, 24), (27, 24))
RADIO_TOQUE = 30  # el anillo que se ve cuando toca

# Movimiento, como Skydive: una gota sale de la píldora, vuela hasta lo marcado, la marca
# se traza sola y la burbuja se escribe letra por letra. Tiempos en segundos.
VUELO = 0.45  # lo que tarda la gota en llegar
ENTRE_MARCAS = 0.22  # cada marca empieza un poco después de la anterior
TRAZADO = 0.42  # lo que tarda en trazarse un círculo o un recuadro
POR_LETRA = 0.028  # la burbuja se escribe sola
ESCRITURA_MAXIMA = 0.9
LATIDO_CADA = 2.6  # cada tanto, un anillo sale de la marca para que la mirada vuelva ahí
LATIDO_DURA = 0.8
LATIDO_CRECE = 30
COLOR_GOTA = "#cfe8ff"
RADIO_GOTA = 13
RADIO_PLUMA = 7  # el punto negro que "escribe" la burbuja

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
    g = pantallas.qt().geometry()  # la pantalla elegida para el asistente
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
        self.e = estilo.actual()
        self.marcas: list[MarcaEnPantalla] = []
        self.cursor: tuple[float, float] | None = None  # T12: punta del cursor propio, en la ventana
        self.tocando = False  # T12: dibujar el anillo del toque
        self.excluida = False
        # T05: ver si la persona hizo el paso (clic sobre una marca).
        self._detector = DetectorDeClics()
        self._sondeo = QTimer(self)
        self._sondeo.setInterval(SONDEO_MS)
        self._sondeo.timeout.connect(self._sondear)
        # Movimiento: de dónde sale la gota (el borde de abajo de la píldora, en la pantalla),
        # cuándo aparecieron las marcas y el reloj (se puede cambiar para dibujar un instante dado).
        self.origen: tuple[float, float] | None = None
        self.reloj = time.monotonic
        self._animada = False
        self._nacieron = 0.0
        self._vuelo = 0.0
        self._cuadro = QTimer(self)
        self._cuadro.setInterval(animacion.CUADRO_MS)
        self._cuadro.timeout.connect(self._avanzar)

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
        self._empezar_movimiento()
        self.update()
        self.show()
        self.raise_()
        self._empezar_sondeo()

    # --- movimiento ---

    def _empezar_movimiento(self) -> None:
        self._animada = animacion.activas()
        self._nacieron = self.reloj()
        self._vuelo = VUELO if self._animada and self.origen is not None else 0.0
        if self._animada:
            self._cuadro.start()

    def edad(self) -> float:
        """Segundos desde que aparecieron las marcas; sin movimiento, "hace mucho" (todo terminado)."""
        return self.reloj() - self._nacieron if self._animada else float("inf")

    def _edad_de(self, indice: int) -> float:
        return self.edad() - self._vuelo - indice * ENTRE_MARCAS

    def _avanzar(self) -> None:
        if not self.marcas:
            self._cuadro.stop()
            return
        asentado = self._vuelo + len(self.marcas) * ENTRE_MARCAS + TRAZADO + ESCRITURA_MAXIMA + 0.6
        if self.edad() < asentado:
            self.update()
            return
        # Ya está todo dibujado: solo se repinta alrededor de cada marca, para el latido.
        zona = QRegion()
        margen = LATIDO_CRECE + self.e.trazo_borde + 8
        for marca in self.marcas:
            r = agrandar(marca.rect, margen)
            zona += QRegion(int(r.x), int(r.y), int(r.ancho) + 1, int(r.alto) + 1)
        self.update(zona)

    def borrar(self) -> None:
        self._sondeo.stop()
        self._cuadro.stop()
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
        suya = pantallas.qt()
        ratio = suya.devicePixelRatio() or 1.0
        g = suya.geometry()  # el punto viene en píxeles reales desde la esquina de esa pantalla
        self.cursor = (punto[0] / ratio - (self.x() - g.x()), punto[1] / ratio - (self.y() - g.y()))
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
        adentro = agrandar(lienzo, -self.e.trazo_borde / 2)
        letra = QFont("Segoe UI", self.e.letra_etiqueta, QFont.Bold)
        medidas = QFontMetricsF(letra)
        textos: list[str] = []
        pedidos: list[PedidoDeEtiqueta] = []
        edades: list[float] = []
        for indice, marca in enumerate(self.marcas):
            e = self._edad_de(indice)
            if marca.forma is Forma.FLECHA:
                zona_etiqueta, lejos_de = self._dibujar_flecha(p, marca, lienzo, e)
            elif marca.forma is Forma.PASO:
                zona_etiqueta, lejos_de = self._dibujar_paso(p, marca, adentro, lienzo, e), None
            else:
                zona = agrandar(marca.rect, AIRE)
                zona = correr_adentro(zona, adentro) if marca.forma is Forma.CIRCULO else recortar(zona, adentro)
                if e > 0:
                    self._dibujar_latido(p, marca.forma, zona, e)
                    self._dibujar_forma(p, marca.forma, zona, animacion.suave(animacion.tramo(e, 0, TRAZADO)))
                zona_etiqueta, lejos_de = agrandar(zona, self.e.trazo_borde / 2), None
            if marca.etiqueta:
                edades.append(e)
                texto = medidas.elidedText(
                    marca.etiqueta, Qt.ElideRight, max(50.0, lienzo.ancho - 4 * self.e.relleno_etiqueta)
                )
                ancho = medidas.horizontalAdvance(texto) + 2 * self.e.relleno_etiqueta
                alto = medidas.height() + self.e.relleno_etiqueta
                textos.append(texto)
                pedidos.append(PedidoDeEtiqueta(zona_etiqueta, ancho, alto, lejos_de))
        # Las etiquetas van al final, encima de todo, ubicadas juntas para que no se pisen.
        for texto, lugar, e in zip(textos, ubicar_etiquetas(pedidos, lienzo, separacion=6), edades):
            self._dibujar_caja_de_etiqueta(p, texto, lugar, letra, e)
        self._dibujar_gota(p)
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

    def _dibujar_flecha(self, p: QPainter, marca: MarcaEnPantalla, lienzo: Rect, e: float = float("inf")):
        """Palo con borde negro y punta llena. Devuelve dónde va la etiqueta: junto a la cola.

        Con movimiento, el palo crece desde la cola y la punta aparece al llegar.
        """
        hasta = marca.rect.centro
        desde = marca.desde or hasta
        base, izquierda, derecha = cabeza_de_flecha(desde, hasta, LARGO_PUNTA, ANCHO_PUNTA)
        r = self.e.trazo_borde / 2
        zona = Rect(desde[0] - r, desde[1] - r, 2 * r, 2 * r)
        if e <= 0:
            return zona, hasta
        largo = animacion.suave(animacion.tramo(e, 0, 0.34))
        punta = animacion.rebote(animacion.tramo(e, 0.28, 0.24))
        fin = (desde[0] + (base[0] - desde[0]) * largo, desde[1] + (base[1] - desde[1]) * largo)
        for color, ancho in ((COLOR_BORDE, self.e.trazo_borde), (COLOR_MARCA, self.e.trazo)):
            lapiz = QPen(QColor(color), ancho)
            lapiz.setCapStyle(Qt.RoundCap)
            p.setPen(lapiz)
            p.drawLine(QPointF(*desde), QPointF(*fin))
        if punta > 0:
            def crecida(punto):
                return QPointF(base[0] + (punto[0] - base[0]) * punta, base[1] + (punto[1] - base[1]) * punta)

            lapiz = QPen(QColor(COLOR_BORDE), 4)
            lapiz.setJoinStyle(Qt.RoundJoin)
            p.setPen(lapiz)
            p.setBrush(QColor(COLOR_MARCA))
            p.drawPolygon(QPolygonF([crecida(hasta), crecida(izquierda), crecida(derecha)]))
            self._dibujar_latido(p, Forma.CIRCULO, Rect(hasta[0] - 10, hasta[1] - 10, 20, 20), e)
        return zona, hasta

    def _dibujar_paso(
        self, p: QPainter, marca: MarcaEnPantalla, adentro: Rect, lienzo: Rect, e: float = float("inf")
    ) -> Rect:
        """Anillo alrededor del punto y un círculo lleno con el número. Devuelve la zona que ocupa."""
        anillo = correr_adentro(marca.rect, adentro)
        cx, cy = insignia_de_paso(anillo, RADIO_INSIGNIA + 2, lienzo)
        r = RADIO_INSIGNIA
        insignia = Rect(cx - r - 2, cy - r - 2, 2 * r + 4, 2 * r + 4)
        zona = unir(agrandar(anillo, self.e.trazo_borde / 2), insignia)
        if e <= 0:
            return zona
        self._dibujar_latido(p, Forma.CIRCULO, anillo, e)
        self._dibujar_forma(p, Forma.CIRCULO, anillo, animacion.suave(animacion.tramo(e, 0, TRAZADO)))
        crece = animacion.rebote(animacion.tramo(e, 0.18, 0.28))  # la insignia aparece de golpe
        if crece > 0:
            p.save()
            p.translate(cx, cy)
            p.scale(crece, crece)
            p.setPen(QPen(QColor(COLOR_MARCA), 4))
            p.setBrush(QColor(COLOR_BORDE))
            p.drawEllipse(QPointF(0, 0), r, r)
            p.setFont(QFont("Segoe UI", self.e.letra_paso, QFont.Bold))
            p.setPen(QColor(COLOR_MARCA))
            p.drawText(QRectF(-r, -r, 2 * r, 2 * r), Qt.AlignCenter, str(marca.numero))
            p.restore()
        return zona

    def _dibujar_forma(self, p: QPainter, forma: Forma, zona: Rect, avance: float = 1.0) -> None:
        """El círculo o el recuadro. Con `avance` menor que 1 se ve a medio trazar, como dibujado a mano."""
        caja = QRectF(zona.x, zona.y, zona.ancho, zona.alto)
        camino = QPainterPath()
        if forma is Forma.CIRCULO:
            camino.arcMoveTo(caja, 90)
            camino.arcTo(caja, 90, -360)  # desde arriba, en el sentido del reloj
        else:
            camino.addRoundedRect(caja, 6, 6)
        largo = camino.length()
        p.setBrush(Qt.NoBrush)
        for color, ancho in ((COLOR_BORDE, self.e.trazo_borde), (COLOR_MARCA, self.e.trazo)):
            lapiz = QPen(QColor(color), ancho)
            lapiz.setJoinStyle(Qt.RoundJoin)
            if avance < 1:
                lapiz.setCapStyle(Qt.RoundCap)
                lapiz.setDashPattern([max(0.01, largo * avance / ancho), 2 * largo / ancho + 10])
            p.setPen(lapiz)
            p.drawPath(camino)

    def _dibujar_latido(self, p: QPainter, forma: Forma, zona: Rect, e: float) -> None:
        """Cada tanto, un anillo sale de la marca y se desvanece: lleva la mirada de vuelta ahí."""
        if not self._animada:
            return
        desde = TRAZADO + 0.5
        if e < desde:
            return
        fase = ((e - desde) % LATIDO_CADA) / LATIDO_DURA
        if fase >= 1:
            return
        crece = LATIDO_CRECE * animacion.suave(fase)
        caja = QRectF(zona.x - crece, zona.y - crece, zona.ancho + 2 * crece, zona.alto + 2 * crece)
        fuerza = (1 - fase) ** 1.5
        p.setBrush(Qt.NoBrush)
        for color, ancho, alfa in ((COLOR_MARCA, 9, 200), (COLOR_BRILLO, 5, 255)):  # celeste: se ve sobre claro y oscuro
            tinta = QColor(color)
            tinta.setAlpha(int(alfa * fuerza))
            p.setPen(QPen(tinta, ancho))
            if forma is Forma.CIRCULO:
                p.drawEllipse(caja)
            else:
                p.drawRoundedRect(caja, 6 + crece, 6 + crece)

    def _dibujar_caja_de_etiqueta(
        self, p: QPainter, texto: str, lugar: Rect, letra: QFont, e: float = float("inf")
    ) -> None:
        """La burbuja blanca. Con movimiento, nace de un punto y se escribe sola, con el punto negro de pluma."""
        if e <= 0.2:
            return
        medidas = QFontMetricsF(letra)
        escribe = animacion.tramo(e, 0.36, min(ESCRITURA_MAXIMA, POR_LETRA * max(1, len(texto))))
        visible = texto if escribe >= 1 else texto[: int(len(texto) * escribe)]
        ancho = lugar.ancho
        if escribe < 1:  # la burbuja crece con lo escrito
            ancho = min(lugar.ancho, 2 * self.e.relleno_etiqueta + medidas.horizontalAdvance(visible) + 3 * RADIO_PLUMA)
            ancho = max(ancho, lugar.alto)
        caja = QRectF(lugar.x, lugar.y, ancho, lugar.alto)
        p.save()
        p.setOpacity(animacion.tramo(e, 0.2, 0.16))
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
        if escribe >= 1:
            p.drawText(caja, Qt.AlignCenter, texto)
        else:
            p.drawText(caja.adjusted(self.e.relleno_etiqueta, 0, 0, 0), Qt.AlignVCenter | Qt.AlignLeft, visible)
            x = caja.x() + self.e.relleno_etiqueta + medidas.horizontalAdvance(visible) + 1.6 * RADIO_PLUMA
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(COLOR_BORDE))
            p.drawEllipse(QPointF(min(x, caja.right() - RADIO_PLUMA - 4), caja.center().y()), RADIO_PLUMA, RADIO_PLUMA)
        p.restore()

    def _dibujar_gota(self, p: QPainter) -> None:
        """La gota celeste que sale de la píldora y vuela hasta la primera marca."""
        if not self._animada or self._vuelo <= 0 or self.origen is None or not self.marcas:
            return
        avance = self.edad() / self._vuelo
        if avance >= 1.25:
            return
        primera = self.marcas[0]
        destino = primera.desde if primera.forma is Forma.FLECHA and primera.desde else primera.rect.centro
        ox, oy = self.origen[0] - self.x(), self.origen[1] - self.y()
        for atraso, alfa, radio in ((0.16, 60, 0.55), (0.08, 120, 0.78), (0.0, 255, 1.0)):  # la estela y la gota
            k = animacion.ida_y_vuelta(max(0.0, min(1.0, avance - atraso)))
            x = ox + (destino[0] - ox) * k
            y = oy + (destino[1] - oy) * k
            apaga = 1.0 if avance < 1 else max(0.0, 1 - (avance - 1) / 0.25)  # al llegar se funde en la marca
            relleno, borde = QColor(COLOR_GOTA), QColor("#ffffff")
            relleno.setAlpha(int(alfa * apaga))
            borde.setAlpha(int(alfa * apaga))
            p.setPen(QPen(borde, 3))
            p.setBrush(relleno)
            r = RADIO_GOTA * radio * (1 + 0.5 * (avance - 1) / 0.25 if avance > 1 else 1)
            p.drawEllipse(QPointF(x, y), r, r)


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
        # Movimiento: aparece y se va de a poco, y "respira" mientras el asistente piensa.
        self.nivel = 1.0  # 0 apagado, 1 prendido del todo
        self._meta = 1.0
        self.respirando = False  # pensando: late más rápido
        self.varios_colores = not estilo.actual().mayores
        self.reloj = time.monotonic
        self._cuadro = QTimer(self)
        self._cuadro.setInterval(animacion.CUADRO_MS)
        self._cuadro.timeout.connect(self._avanzar)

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
        if not animacion.activas():
            self.nivel = self._meta = 1.0
            if si == self.isVisible():
                return
            if si:
                self._ajustar()
                self.show()
            else:
                self.hide()
            return
        self._meta = 1.0 if si else 0.0
        if si and not self.isVisible():
            self.nivel = 0.0
            self._ajustar()
            self.show()
        if self.isVisible():
            self._cuadro.start()

    def respirar(self, si: bool) -> None:
        """Mientras piensa, el borde sube y baja despacio."""
        self.respirando = si
        if si and self.isVisible() and animacion.activas():
            self._cuadro.start()

    def _ajustar(self) -> None:
        g = _geometria_pantalla()
        self.setGeometry(int(g.x), int(g.y), int(g.ancho), int(g.alto))

    def _avanzar(self) -> None:
        paso = animacion.CUADRO_MS / 260  # unos 0,26 s para aparecer o irse
        if self.nivel < self._meta:
            self.nivel = min(self._meta, self.nivel + paso)
        elif self.nivel > self._meta:
            self.nivel = max(self._meta, self.nivel - paso)
        if self.nivel <= 0 and self._meta <= 0:
            self._cuadro.stop()
            self.hide()
            return
        ancho, alto, b = self.width(), self.height(), int(ANCHO_BRILLO * 1.4)
        bordes = QRegion(0, 0, ancho, b) + QRegion(0, alto - b, ancho, b)
        bordes += QRegion(0, 0, b, alto) + QRegion(ancho - b, 0, b, alto)
        self.update(bordes)

    def paintEvent(self, evento) -> None:  # noqa: N802 (nombre de Qt)
        """El borde late todo el tiempo que el asistente está prendido; más rápido mientras piensa.

        En el aspecto estándar los colores (celeste, violeta, rosa) dan la vuelta a la pantalla.
        """
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(evento.rect(), Qt.transparent)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setRenderHint(QPainter.Antialiasing, False)
        ancho, alto = self.width(), self.height()
        vivo = animacion.activas()
        ahora = self.reloj() if vivo else 0.0
        fuerza = 130 * animacion.suave(self.nivel)
        b = float(ANCHO_BRILLO)
        if vivo:
            pulso = animacion.onda(ahora, 1.1 if self.respirando else 2.4)
            fuerza *= 0.5 + 0.85 * pulso
            b *= 0.85 + 0.45 * pulso
        fuerza = int(max(0, min(255, fuerza)))
        colores = COLORES_BRILLO if self.varios_colores else (COLOR_BRILLO,)
        vuelta = 2 * (ancho + alto)
        corrido = (ahora / 9.0) % 1.0 if vivo else 0.0

        def color_en(recorrido: float) -> QColor:
            lugar = ((recorrido / vuelta + corrido) % 1.0) * len(colores)
            i = int(lugar) % len(colores)
            uno, otro, k = QColor(colores[i]), QColor(colores[(i + 1) % len(colores)]), lugar - int(lugar)
            return QColor(
                int(uno.red() + (otro.red() - uno.red()) * k),
                int(uno.green() + (otro.green() - uno.green()) * k),
                int(uno.blue() + (otro.blue() - uno.blue()) * k),
            )

        def tira(zona: QRectF, desde: QPointF, hasta: QPointF, recorrido: float) -> None:
            fuerte = color_en(recorrido)
            nada = QColor(fuerte)
            fuerte.setAlpha(fuerza)
            nada.setAlpha(0)
            degrade = QLinearGradient(desde, hasta)
            degrade.setColorAt(0, fuerte)
            degrade.setColorAt(1, nada)
            p.fillRect(zona, degrade)

        # Tiras angostas, con bordes en píxeles enteros para que no se vean las uniones.
        tramos = 96 if len(colores) > 1 else 1
        for i in range(tramos):
            x, x2 = round(i * ancho / tramos), round((i + 1) * ancho / tramos)
            y, y2 = round(i * alto / tramos), round((i + 1) * alto / tramos)
            tira(QRectF(x, 0, x2 - x, b), QPointF(0, 0), QPointF(0, b), x)  # arriba
            tira(QRectF(ancho - b, y, b, y2 - y), QPointF(ancho, 0), QPointF(ancho - b, 0), ancho + y)  # derecha
            tira(QRectF(ancho - x2, alto - b, x2 - x, b), QPointF(0, alto), QPointF(0, alto - b), ancho + alto + x)
            tira(QRectF(0, alto - y2, b, y2 - y), QPointF(0, 0), QPointF(b, 0), 2 * ancho + alto + y)  # izquierda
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
