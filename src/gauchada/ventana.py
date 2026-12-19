"""Ventanas del asistente: el botón de llamada y la caja del pedido con el mensaje.

Toda la lógica vive en `pedido.py`; acá solo se muestra y se espera.
"""

from __future__ import annotations

import logging
import os
import shutil
import signal
import sys
import tempfile
import threading
import time
from dataclasses import replace  # T15
from pathlib import Path

from PySide6.QtCore import QObject, QPoint, QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QGuiApplication,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
    QRegion,
)
from PySide6.QtWidgets import (
    QApplication,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from gauchada import animacion, atajos, estilo, textos
from gauchada.memoria import Memoria
from gauchada.activacion import Activacion, Estado, MotorVigilado, captura_vigilada
from gauchada.capa import Brillo, Capa
from gauchada.captura import excluir_de_capturas, sacar_captura
from gauchada.motor import Motor, MotorClaudeCode
from gauchada.pedido import atender_pedido
from gauchada import pantalla as pantallas
from gauchada.adelanto import Adelanto
from gauchada.elementos import leer_pantalla
from gauchada.elementos import despertar as despertar_pantalla
from gauchada.notas import MotorConNotas
from gauchada.panel_familiar import conectar_al_boton
from gauchada import configuracion
from gauchada.historial import Historial
from gauchada.acciones import Ejecutor
from gauchada.programas import MotorConProgramas, Programas
from gauchada.voz_ventana import VozDelPanel
from gauchada.conversacion import Conversacion
from gauchada.acompanar import CADA_CUANTO, Acompanamiento, Decision, Vigia, muestra_de_pantalla
from gauchada.freno import Freno, VigiaDelMouse, pedido_para_seguir  # T19: la decisión pasó a correccion.py
from gauchada.clic import pedido_para_reintentar  # T12
from gauchada.confirmacion import Confirmaciones, Decision as DecisionDeConfirmacion, es_solo_si  # T15
from gauchada.pedido import hacer_confirmada  # T15
from gauchada import plata, tareas  # T18
from gauchada import plata  # T18: lee la ventana de adelante (programa, título, hwnd)
from gauchada import correccion  # T19: freno, seguí, corrección, respuesta o ruido
from gauchada.correccion import Que  # T19
from gauchada.contrasenas import para_mostrar  # T19: la línea de "Cambio" no repite una clave
from gauchada.enganos import limpiar_de_pantalla  # T19

ESPERA_HILO_VIEJO = 10.0  # T19: segundos que una corrección espera a que termine lo que quedó a medias

log = logging.getLogger(__name__)

MARGEN = 24
LETRA_MENSAJE = 22  # puntos
LETRA_CAJA = 20

# Aspecto tomado de Skydive: píldora de vidrio celeste, burbujas blancas, tinta casi negra.
AZUL = "#0b57d0"
NEGRO = "#0d0d0d"
BLANCO = "#ffffff"
VERDE = "#0a7a2f"
ROJO = "#c00000"  # T17: aviso de engaño
AMARILLO_CLARO = "#fff4c2"
VIDRIO_ARRIBA = "#f4f9ff"
VIDRIO_ABAJO = "#cfe5ff"
VIDRIO_BORDE = "#9cc4f5"
CELESTE_CAJA = "#eef5ff"
RADIO_PANEL = 26
SOMBRA = 14  # aire alrededor de cada ventana para la sombra

# T02: la píldora de llamada. Cada estado tiene su texto; activa, muestra el botón de frenar.
ANCHO_PILDORA = 330  # la píldora en reposo
ANCHO_MAXIMO = 680  # hasta dónde se estira para mostrar lo que dijo la persona
ALTO_PILDORA = 68
ANCHO_BOTON = ANCHO_MAXIMO + 2 * SOMBRA  # la ventana tiene el ancho máximo; la píldora se estira adentro
IZQUIERDA_TEXTO = 66  # el texto empieza después de la esfera
DICHO_A_LA_VISTA = 2.4  # segundos que la píldora muestra lo que dijo la persona antes de "Pensando"
ALTO_BOTON = ALTO_PILDORA + 2 * SOMBRA
_ASPECTO = {
    Estado.APAGADO: textos.BOTON_APAGADO,
    Estado.ESCUCHANDO: textos.BOTON_ESCUCHANDO,
    Estado.TRABAJANDO: textos.BOTON_TRABAJANDO,
}

_GWL_EXSTYLE = -20
_WS_EX_NOACTIVATE = 0x08000000


def _no_activar(hwnd: int) -> None:
    """Que tocar el botón no le saque el foco al programa que se está usando."""
    if sys.platform != "win32":
        return
    import ctypes

    user32 = ctypes.windll.user32
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
    estilo = user32.GetWindowLongPtrW(ctypes.c_void_p(hwnd), _GWL_EXSTYLE)
    user32.SetWindowLongPtrW(ctypes.c_void_p(hwnd), _GWL_EXSTYLE, estilo | _WS_EX_NOACTIVATE)


_BANDERAS_ENCIMA = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool


class BotonDeLlamada(QWidget):
    """La píldora. Como en Skydive: se estira para mostrar lo que dijo la persona, el micrófono
    se mueve mientras escucha y un brillo la recorre mientras piensa."""

    tocado = Signal()
    cambio = Signal(object)  # el estado nuevo: lo usa el brillo del borde de la pantalla

    def __init__(self) -> None:
        super().__init__(None, _BANDERAS_ENCIMA | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.e = estilo.actual()
        self.k = self.e.escala_pildora  # todo se dibuja en "píxeles de diseño" y se escala
        self.setFixedSize(round(ANCHO_BOTON * self.k), round(ALTO_BOTON * self.k))
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Llamame si necesitás ayuda")
        self.estado = Estado.APAGADO
        # Movimiento.
        self.reloj = time.monotonic  # se puede cambiar para dibujar un instante dado
        self.dicho = ""  # lo que dijo la persona, para mostrarlo un momento
        self._dicho_desde = 0.0
        self._estado_desde = self.reloj()
        self._ancho = float(ANCHO_PILDORA)
        self._letra = QFont("Segoe UI", 18, QFont.DemiBold)
        self._cuadro = QTimer(self)
        self._cuadro.setInterval(animacion.CUADRO_MS)
        self._cuadro.timeout.connect(self._avanzar)

    # --- qué se muestra ---

    def _mostrando_dicho(self) -> bool:
        return (
            animacion.activas()
            and bool(self.dicho)
            and self.estado is Estado.TRABAJANDO
            and self.reloj() - self._dicho_desde < DICHO_A_LA_VISTA
        )

    def texto(self) -> str:
        return self.dicho if self._mostrando_dicho() else _ASPECTO[self.estado]

    def _ancho_meta(self) -> float:
        activo = self.estado is not Estado.APAGADO
        justo = IZQUIERDA_TEXTO + QFontMetricsF(self._letra).horizontalAdvance(self.texto()) + (150 if activo else 84)
        return float(max(ANCHO_PILDORA, min(ANCHO_MAXIMO, justo)))

    def caja(self) -> QRectF:
        """Dónde está la píldora, en píxeles de diseño."""
        return QRectF((self.width() / self.k - self._ancho) / 2, SOMBRA, self._ancho, ALTO_PILDORA)

    def _avanzar(self) -> None:
        meta = self._ancho_meta()
        self._ancho += (meta - self._ancho) * 0.28  # se estira con un poco de elástico
        quieto = abs(meta - self._ancho) < 0.5
        if quieto:
            self._ancho = meta
        if quieto and self.estado is Estado.APAGADO and self.reloj() - self._estado_desde > 0.5:
            self._cuadro.stop()
        self.update()

    def paintEvent(self, _evento) -> None:  # noqa: N802 (nombre de Qt)
        vivo = animacion.activas()
        if not vivo:
            self._ancho = self._ancho_meta()
        ahora = self.reloj()
        desde_estado = ahora - self._estado_desde if vivo else 10.0
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(self.k, self.k)
        caja = self.caja()
        radio = ALTO_PILDORA / 2
        activo = self.estado is not Estado.APAGADO
        # Sombra suave: varias pasadas cada vez más grandes y más claras.
        p.setPen(Qt.NoPen)
        for i in range(SOMBRA, 0, -2):
            p.setBrush(QColor(20, 60, 120, 5))
            p.drawRoundedRect(caja.adjusted(-i, -i + 3, i, i + 3), radio + i, radio + i)
        if vivo and self.estado is Estado.ESCUCHANDO:  # un halo celeste que late: "te estoy escuchando"
            late = animacion.onda(ahora, 1.6)
            halo = QColor(AZUL)
            halo.setAlpha(int(26 + 34 * late))
            p.setBrush(halo)
            crece = 3 + 5 * late
            p.drawRoundedRect(caja.adjusted(-crece, -crece, crece, crece), radio + crece, radio + crece)
        vidrio = QLinearGradient(caja.topLeft(), caja.bottomLeft())
        vidrio.setColorAt(0, QColor(VIDRIO_ARRIBA))
        vidrio.setColorAt(1, QColor(VIDRIO_ABAJO))
        p.setPen(QPen(QColor(AZUL if activo else VIDRIO_BORDE), 3 if activo else 1.5))
        p.setBrush(vidrio)
        p.drawRoundedRect(caja, radio, radio)
        if vivo and self.estado is Estado.TRABAJANDO:  # un brillo que la recorre mientras piensa
            contorno = QPainterPath()
            contorno.addRoundedRect(caja.adjusted(2, 2, -2, -2), radio - 2, radio - 2)
            p.save()
            p.setClipPath(contorno)
            x = caja.left() - 140 + (caja.width() + 280) * ((ahora % 1.9) / 1.9)
            banda = QLinearGradient(QPointF(x - 70, 0), QPointF(x + 70, 0))
            banda.setColorAt(0, QColor(255, 255, 255, 0))
            banda.setColorAt(0.5, QColor(255, 255, 255, 190))
            banda.setColorAt(1, QColor(255, 255, 255, 0))
            p.fillRect(QRectF(x - 70, caja.top(), 140, caja.height()), banda)
            p.restore()
        self._dibujar_esfera(p, caja.left() + 36, caja.center().y(), ahora if vivo else None)
        # El texto: el estado, o lo que dijo la persona.
        texto = self.texto()
        medidas = QFontMetricsF(self._letra)
        lugar = caja.adjusted(IZQUIERDA_TEXTO, 0, -(150 if activo else 66), 0)
        tinta = QColor(NEGRO)
        if vivo:
            tinta.setAlphaF(max(0.0, min(1.0, animacion.tramo(desde_estado, 0.0, 0.22))))
        p.setPen(tinta)
        p.setFont(self._letra)
        visible = medidas.elidedText(texto, Qt.ElideRight, lugar.width())
        p.drawText(lugar, Qt.AlignVCenter | Qt.AlignLeft, visible)
        if vivo and self.estado is Estado.TRABAJANDO and not self._mostrando_dicho():
            x = lugar.left() + medidas.horizontalAdvance(visible) + 10  # tres puntitos que saltan
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(NEGRO))
            for i in range(3):
                salto = max(0.0, animacion.onda(ahora, 1.0, -i * 0.16) - 0.5) * 2
                p.drawEllipse(QPointF(x + i * 11, caja.center().y() + 7 - 9 * salto), 3.2, 3.2)
        # A la derecha: el micrófono y, mientras está activo, el botón negro de frenar.
        cy = caja.center().y()
        x_freno = caja.right() - 12 - 22
        x_micro = x_freno - 66 if activo else caja.right() - 38
        if vivo and self.estado is Estado.ESCUCHANDO:  # barritas de sonido a los lados del micrófono
            lapiz = QPen(QColor(AZUL), 3.4)
            lapiz.setCapStyle(Qt.RoundCap)
            p.setPen(lapiz)
            for i, lado in enumerate((-30, -21, 21, 30)):
                alto = 4 + 11 * animacion.onda(ahora, 0.62 + 0.11 * i, i * 0.27)
                p.drawLine(QPointF(x_micro + lado, cy - alto), QPointF(x_micro + lado, cy + alto))
        self._dibujar_microfono(p, x_micro, cy)
        if activo:
            crece = animacion.rebote(animacion.tramo(desde_estado, 0.05, 0.3)) if vivo else 1.0
            p.save()
            p.translate(x_freno, cy)
            p.scale(max(crece, 0.01), max(crece, 0.01))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(NEGRO))
            p.drawEllipse(QPointF(0, 0), 22, 22)
            p.setBrush(QColor(BLANCO))
            p.drawRoundedRect(QRectF(-8, -8, 16, 16), 3, 3)
            p.restore()

    def _dibujar_esfera(self, p: QPainter, cx: float, cy: float, ahora: float | None) -> None:
        """La esfera de Gauchada: celeste a violeta. Late mientras escucha y gira un arco mientras piensa."""
        r = 16.0
        if ahora is not None and self.estado is Estado.ESCUCHANDO:
            r += 2.2 * animacion.onda(ahora, 1.6)
        if self.estado is Estado.APAGADO:
            r = 14.0
        halo = QRadialGradient(QPointF(cx, cy), r + 9)
        halo.setColorAt(0.55, QColor(99, 102, 241, 70 if self.estado is not Estado.APAGADO else 30))
        halo.setColorAt(1, QColor(99, 102, 241, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QPointF(cx, cy), r + 9, r + 9)
        cuerpo = QRadialGradient(QPointF(cx - r * 0.35, cy - r * 0.4), r * 1.7)
        cuerpo.setColorAt(0, QColor("#a5d8ff"))
        cuerpo.setColorAt(0.45, QColor("#3b82f6"))
        cuerpo.setColorAt(1, QColor("#7c3aed"))
        p.setBrush(cuerpo)
        p.drawEllipse(QPointF(cx, cy), r, r)
        p.setBrush(QColor(255, 255, 255, 150))  # el reflejo
        p.drawEllipse(QPointF(cx - r * 0.32, cy - r * 0.38), r * 0.26, r * 0.2)
        if ahora is not None and self.estado is Estado.TRABAJANDO:
            lapiz = QPen(QColor("#ffffff"), 3)
            lapiz.setCapStyle(Qt.RoundCap)
            p.setPen(lapiz)
            p.setBrush(Qt.NoBrush)
            giro = int(-((ahora % 1.1) / 1.1) * 360 * 16)
            p.drawArc(QRectF(cx - r + 5, cy - r + 5, 2 * r - 10, 2 * r - 10), giro, 110 * 16)

    def _dibujar_microfono(self, p: QPainter, cx: float, cy: float) -> None:
        lapiz = QPen(QColor(NEGRO), 2.6)
        lapiz.setCapStyle(Qt.RoundCap)
        p.setPen(lapiz)
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(cx - 5.5, cy - 15, 11, 20), 5.5, 5.5)  # la cápsula
        p.drawArc(QRectF(cx - 11, cy - 9, 22, 20), 180 * 16, 180 * 16)  # el arco de abajo
        p.drawLine(QPointF(cx, cy + 11), QPointF(cx, cy + 17))  # el pie

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.LeftButton:
            self.tocado.emit()

    def mostrar_estado(self, estado: Estado) -> None:
        if estado is not self.estado:
            self._estado_desde = self.reloj()
        if estado is not Estado.TRABAJANDO:
            self.dicho = ""
        self.estado = estado
        if animacion.activas():
            self._cuadro.start()
        self.update()
        self.cambio.emit(estado)

    def mostrar_dicho(self, texto: str) -> None:
        """Lo que dijo la persona: la píldora se estira y lo muestra un momento, antes de "Pensando"."""
        self.dicho = " ".join(texto.split())
        self._dicho_desde = self.reloj()
        self._estado_desde = self.reloj()  # el texto nuevo entra aclarándose
        if animacion.activas():
            self._cuadro.start()
        self.update()


class PanelDelPedido(QWidget):
    mandar = Signal(str)
    usado = Signal()  # la persona escribió algo: el minuto vuelve a empezar
    entendido = Signal()  # T21: la persona tocó "Entendido" en el aviso del historial
    si = Signal()  # T15: tocó Sí en la confirmación
    no = Signal()  # T15: tocó No en la confirmación

    def __init__(self) -> None:
        super().__init__(None, _BANDERAS_ENCIMA)
        self.setAttribute(Qt.WA_TranslucentBackground)  # esquinas redondas de verdad y lugar para la sombra
        self.e = e = estilo.actual()
        alto_caja = 56 if e.mayores else 36
        redondo = alto_caja // 2 - 1  # la caja y el botón, bien redondos
        self.setFixedWidth(e.ancho_panel + 2 * SOMBRA)
        # Movimiento: desde cuándo está apareciendo la burbuja y descubriéndose el mensaje.
        self._aparece_desde: float | None = None
        self._descubre_desde: float | None = None
        self._cuadro = QTimer(self)
        self._cuadro.setInterval(animacion.CUADRO_MS)
        self._cuadro.timeout.connect(self._avanzar)
        self.setStyleSheet(
            f"""
            QWidget#panel {{ background: {BLANCO}; border: 1px solid #d5dbe5; border-radius: {e.radio_panel}px; }}
            QLabel {{ color: {NEGRO}; font-size: {e.letra_mensaje}pt; background: transparent; border: none; }}
            QLineEdit {{ color: {NEGRO}; background: {CELESTE_CAJA}; font-size: {e.letra_caja}pt;
                         border: {2 if e.mayores else 1}px solid {VIDRIO_BORDE}; border-radius: {redondo}px; padding: 0px {20 if e.mayores else 14}px; }}
            QLineEdit:focus {{ border: {2 if e.mayores else 1}px solid {AZUL}; }}
            QPushButton {{ color: {BLANCO}; background: {NEGRO}; font-size: {e.letra_caja}pt; font-weight: {'bold' if e.mayores else '600'};
                           border: none; border-radius: {redondo}px; padding: 0px {26 if e.mayores else 18}px; }}
            QPushButton:disabled {{ background: #9aa3b2; }}
            """
        )
        fondo = QWidget(self)
        fondo.setObjectName("panel")
        self.fondo = fondo  # T17: cambia de aspecto con el aviso de engaño
        self.con_aviso_de_engano = False
        sombra = QGraphicsDropShadowEffect(fondo)
        sombra.setBlurRadius(2 * SOMBRA)
        sombra.setOffset(0, 3)
        sombra.setColor(QColor(20, 40, 80, 70))
        fondo.setGraphicsEffect(sombra)
        externo = QVBoxLayout(self)
        externo.setContentsMargins(SOMBRA, SOMBRA, SOMBRA, SOMBRA)
        externo.addWidget(fondo)

        self.mensaje = QLabel(textos.BIENVENIDA)
        self.mensaje.setWordWrap(True)
        self.mensaje.setTextInteractionFlags(Qt.NoTextInteraction)

        self.caja = QLineEdit()
        self.caja.setPlaceholderText(textos.AYUDA_CAJA)
        self.caja.returnPressed.connect(self._mandar)
        self.caja.textEdited.connect(lambda _texto: self.usado.emit())

        self.boton = QPushButton(textos.BOTON_MANDAR)
        self.boton.setCursor(Qt.PointingHandCursor)
        self.boton.clicked.connect(self._mandar)

        self.caja.setFixedHeight(alto_caja)
        self.boton.setFixedHeight(alto_caja)
        fila = QHBoxLayout()
        fila.addWidget(self.caja, 1)
        fila.addWidget(self.boton)

        interno = QVBoxLayout(fondo)
        interno.setContentsMargins(e.margen_panel[0], e.margen_panel[1], e.margen_panel[0], e.margen_panel[1])
        interno.setSpacing(16 if e.mayores else 12)
        interno.addWidget(self.mensaje)
        interno.addLayout(fila)

        # T21: aviso del historial con su botón "Entendido", escondido salvo la primera vez.
        self.boton_entendido = QPushButton(textos.BOTON_ENTENDIDO)
        self.boton_entendido.setCursor(Qt.PointingHandCursor)
        self.boton_entendido.clicked.connect(self.entendido.emit)
        self.boton_entendido.setFixedHeight(alto_caja)
        self.boton_entendido.hide()
        interno.addWidget(self.boton_entendido)

        # T15: la confirmación. Dos botones grandes, Sí y No, escondidos salvo cuando se pregunta.
        self.boton_si = QPushButton(textos.BOTON_SI)
        self.boton_no = QPushButton(textos.BOTON_NO)
        # En el modo para mayores, Sí verde y No rojo, enormes. En el estándar, Sí lleno y No en gris.
        if e.mayores:
            colores = ((self.boton_si, VERDE, BLANCO, self.si), (self.boton_no, ROJO, BLANCO, self.no))
        else:
            colores = ((self.boton_si, NEGRO, BLANCO, self.si), (self.boton_no, "#e9edf3", NEGRO, self.no))
        for boton, color, tinta, senal in colores:
            boton.setCursor(Qt.PointingHandCursor)
            boton.setMinimumHeight(e.alto_si_no)
            boton.setStyleSheet(
                f"QPushButton {{ color: {tinta}; background: {color}; font-size: {e.letra_si_no}pt; font-weight: bold;"
                f" border: none; border-radius: {e.alto_si_no // 2}px; padding: 4px 24px; }}"
            )
            boton.clicked.connect(senal.emit)
            boton.hide()
        self.fila_confirmacion = QHBoxLayout()
        self.fila_confirmacion.setSpacing(24 if e.mayores else 10)
        self.fila_confirmacion.addWidget(self.boton_si, 1)
        self.fila_confirmacion.addWidget(self.boton_no, 1)
        interno.insertLayout(1, self.fila_confirmacion)
        self.confirmacion_a_la_vista: int | None = None  # el número de la pregunta que muestran los botones

        # T18: en qué paso está la tarea, en una línea corta y grande. Escondida si no hay tarea.
        self.linea_de_paso = QLabel("")
        self.linea_de_paso.setWordWrap(True)
        self.linea_de_paso.setTextInteractionFlags(Qt.NoTextInteraction)
        self.linea_de_paso.setStyleSheet(
            f"color: {AZUL}; font-size: {e.letra_mensaje + (2 if e.mayores else 0)}pt; font-weight: bold;"
        )
        self.linea_de_paso.hide()
        interno.insertWidget(1, self.linea_de_paso)

    def _mandar(self) -> None:
        texto = self.caja.text().strip()
        if not texto:
            self.mostrar_mensaje(textos.PEDIDO_VACIO)
            return
        self.mandar.emit(texto)

    def mostrar_mensaje(self, texto: str) -> None:
        cambio = texto != self.mensaje.text()
        self.mensaje.setText(texto)
        self._ajustar_alto()
        if cambio:
            self._descubrir_mensaje()

    # --- movimiento ---

    def showEvent(self, evento) -> None:  # noqa: N802 (nombre de Qt)
        super().showEvent(evento)
        if animacion.activas():  # la burbuja aparece aclarándose
            self._aparece_desde = time.monotonic()
            self.setWindowOpacity(0.0)
            self._cuadro.start()

    def hideEvent(self, evento) -> None:  # noqa: N802 (nombre de Qt)
        super().hideEvent(evento)
        self._cuadro.stop()
        self._aparece_desde = self._descubre_desde = None
        self.setWindowOpacity(1.0)
        self.mensaje.clearMask()

    def _descubrir_mensaje(self) -> None:
        """Como la burbuja de Skydive, que se escribe sola: el mensaje se descubre renglón por renglón."""
        if not animacion.activas() or not self.isVisible():
            self.mensaje.clearMask()
            return
        self._descubre_desde = time.monotonic()
        self.mensaje.setMask(QRegion(0, 0, 1, 1))
        self._cuadro.start()

    def _avanzar(self) -> None:
        ahora = time.monotonic()
        sigue = False
        if self._aparece_desde is not None:
            avance = animacion.tramo(ahora - self._aparece_desde, 0, 0.2)
            self.setWindowOpacity(animacion.suave(avance))
            if avance >= 1:
                self._aparece_desde = None
            else:
                sigue = True
        if self._descubre_desde is not None:
            alto_renglon = max(1, self.mensaje.fontMetrics().lineSpacing())
            ancho, alto = self.mensaje.width(), self.mensaje.height()
            renglones = max(1, round(alto / alto_renglon))
            avance = animacion.tramo(ahora - self._descubre_desde, 0, min(1.1, 0.3 * renglones)) * renglones
            if avance >= renglones:
                self._descubre_desde = None
                self.mensaje.clearMask()
            else:
                enteros = int(avance)
                zona = QRegion(0, 0, ancho, enteros * alto_renglon)
                zona += QRegion(0, enteros * alto_renglon, int(ancho * (avance - enteros)) + 1, alto_renglon)
                self.mensaje.setMask(zona)
                sigue = True
        if not sigue:
            self._cuadro.stop()

    def _ajustar_alto(self) -> None:
        """Que el mensaje entre entero: Qt se queda corto con un texto largo que corta en renglones."""
        self.mensaje.ensurePolished()
        self.mensaje.setMinimumHeight(0)
        self.adjustSize()
        ancho = self.mensaje.width()
        if ancho > 0:
            self.mensaje.setMinimumHeight(self.mensaje.heightForWidth(ancho))
        self.adjustSize()

    def mostrar_engano(self, si: bool) -> None:
        """T17: el aviso de engaño se ve distinto: borde rojo grueso, fondo amarillo y letra en negrita."""
        self.con_aviso_de_engano = si
        self.fondo.setStyleSheet(
            f"QWidget#panel {{ background: {AMARILLO_CLARO}; border: {8 if self.e.mayores else 4}px solid {ROJO}; border-radius: {self.e.radio_panel}px; }}"
            f"QLabel {{ color: {NEGRO}; font-size: {self.e.letra_mensaje + 2}pt; font-weight: bold; }}"
            if si
            else ""
        )
        self._ajustar_alto()

    def esperando(self, si: bool) -> None:
        if si and self.con_aviso_de_engano:
            self.mostrar_engano(False)  # T17: un pedido nuevo vuelve al aspecto de siempre
        self.caja.setEnabled(not si)
        self.boton.setEnabled(not si)
        if not si:
            self.mostrar_paso(None)  # T18: terminó de trabajar
            self.caja.clear()
            self.caja.setFocus()

    def mostrar_confirmacion(self, numero: int | None) -> None:
        """T15: con un número, muestra Sí y No para esa pregunta; con None, los esconde."""
        self.confirmacion_a_la_vista = numero
        self.boton_si.setVisible(numero is not None)
        self.boton_no.setVisible(numero is not None)
        self.boton.setVisible(numero is None)  # "Mandar" se confunde con mandar el mensaje: se esconde
        self.caja.setPlaceholderText(textos.AYUDA_CAJA_CONFIRMACION if numero is not None else textos.AYUDA_CAJA)
        self._ajustar_alto()

    def mostrar_paso(self, linea: str | None) -> None:
        """T18: la línea de en qué paso está; con None, se esconde."""
        self.linea_de_paso.setText(linea or "")
        self.linea_de_paso.setVisible(bool(linea))
        self._ajustar_alto()

    def mostrar_aviso(self, si: bool) -> None:
        """T21: el aviso del historial reemplaza a la caja hasta que toque "Entendido"."""
        self.caja.setVisible(not si)
        self.boton.setVisible(not si)
        self.boton_entendido.setVisible(si)
        self.mostrar_mensaje(textos.AVISO_HISTORIAL if si else textos.BIENVENIDA)
        if si:
            self.boton_entendido.setFocus()
        else:
            self.caja.setFocus()


class _Avisador(QObject):
    """Lleva la respuesta del hilo de trabajo a la ventana."""

    respuesta = Signal(int, object)  # número de pedido y pedido.Resultado
    cursor = Signal(object, bool)  # T12: el cursor propio (punto físico o None, si está tocando)
    paso = Signal(int, str)  # T18: número de pedido y la línea de en qué paso está
    vuelta = Signal(int, object, str)  # T18: una vuelta de la tarea, para el historial
    etiqueta = Signal(int, str)  # T18: cómo anotar en el historial la última vuelta
    apartar = Signal(int, int, object)  # punto físico que se va a tocar y el aviso de "ya me corrí"


class Asistente:
    def __init__(self, motor: Motor, ejecutor: Ejecutor | None = None, vigia: VigiaDelMouse | None = None) -> None:
        self.motor = motor
        self.ejecutor = ejecutor  # T09: hace las acciones (abrir programas)
        self.boton = BotonDeLlamada()
        self.panel = PanelDelPedido()
        self.capa = Capa()
        self.brillo = Brillo()  # el borde celeste de la pantalla mientras está activo
        self.boton.cambio.connect(lambda estado: self.brillo.mostrar(estado is not Estado.APAGADO))
        self.boton.cambio.connect(lambda estado: self.brillo.respirar(estado is Estado.TRABAJANDO))
        self.avisador = _Avisador()
        self.avisador.respuesta.connect(self._llego_respuesta)
        self.boton.tocado.connect(self._tocar_boton)
        self.panel.mandar.connect(self._mandar_pedido)
        self.excluidas = False
        self.activacion = Activacion()
        self.panel.usado.connect(self.activacion.usar)
        # T03: el pedido por voz. El micrófono sigue al estado de la activación.
        # T11: el freno. El ejecutor lo consulta antes de cada acción.
        self.freno = Freno(vigia, vigente=self.activacion.vigente)
        if ejecutor is not None:
            ejecutor.puede_seguir = self.freno.puede_seguir
        # T12: el clic. Lo que mueva el mouse va dentro de `accion_propia`; el cursor propio
        # se dibuja en la capa (la señal lo lleva del hilo del pedido a la ventana).
        self.avisador.cursor.connect(self.capa.mostrar_cursor)
        self._reintentos_de_clic = 0
        clicador = getattr(ejecutor, "clicador", None)
        if clicador is not None:
            clicador.propio = self.freno.accion_propia
            clicador.frenar = self.freno.frenar
            clicador.dibujar = self.avisador.cursor.emit
            clicador.apartar = self._pedir_apartarse
            self.avisador.apartar.connect(self._apartarse)
        self.vigilancia = QTimer()  # mientras trabaja, mira seguido si la persona agarró el mouse
        self.vigilancia.setInterval(100)
        self.vigilancia.timeout.connect(self._vigilar_mouse)
        self.voz = VozDelPanel(
            self.panel, self.activacion, self._mandar_pedido, reubicar=self._ubicar, oir_trabajando=self._oir_trabajando
        )
        self.panel.mandar.connect(lambda _texto: self.voz.pedido_escrito())
        # Cada segundo se fija si pasó el minuto sin uso.
        self.reloj = QTimer()
        self.reloj.timeout.connect(self._revisar_minuto)
        self.reloj.start(1000)
        # T21: historial (al arrancar se borran los días viejos) y aviso de la primera vez.
        self.historial = Historial()
        self.historial.limpiar_viejos()
        self._pedido_en_curso: tuple[int, str] | None = None
        self._aviso_visto = False
        self.panel.entendido.connect(self._entendio_el_aviso)
        # T08: si el modelo pregunta, la respuesta de la persona sigue el mismo hilo.
        self.conversacion = Conversacion()
        self.memoria = Memoria()  # lo que pidió hace un momento, para el contexto
        # La pantalla se mira apenas se activa, mientras la persona habla: no se manda nada hasta el pedido.
        self.adelanto = Adelanto(
            lambda destino: sacar_captura(destino),
            lambda escala: leer_pantalla(escala),
            mirar_plata=lambda elementos: plata.Guardia().mirar(elementos),
        )
        self._corrido = False  # el asistente se corrió para no tapar un clic
        self._se_corrio = False
        # T07: acompañar paso a paso. Mientras hay marcas, se mira si la pantalla cambió.
        self.acompanamiento: Acompanamiento | None = None
        self.vigia: Vigia | None = None
        self._anotar_como: dict[int, str] = {}  # pedidos de seguimiento: cómo van al historial
        self.muestra = muestra_de_pantalla  # se puede cambiar para probar
        self.ahora = time.monotonic
        self.mirador = QTimer()
        self.mirador.setInterval(int(CADA_CUANTO * 1000))
        self.mirador.timeout.connect(self._mirar_si_cambio)
        self.capa.tocada.connect(self._toco_la_marca)
        # T15: la confirmación con Sí y No. Mientras hay una pendiente, "sí" y "no" son su respuesta.
        self.confirmaciones = Confirmaciones()
        self.panel.si.connect(lambda: self._tocar_confirmacion(True))
        self.panel.no.connect(lambda: self._tocar_confirmacion(False))
        # T18: tareas de varios pasos. El bucle corre en el hilo del pedido (ver tareas.py).
        self.tarea: tareas.Tarea | None = None  # la del último pedido
        self._tarea_siguiente: tareas.Tarea | None = None
        self._tarea_frenada: tareas.Tarea | None = None  # la retoma un "seguí"
        self._tarea_confirmando: tuple[int, tareas.Tarea] | None = None  # la sigue un Sí
        self.leer_ventana = lambda: plata.leer_ventana_de_adelante()  # se puede cambiar para probar
        self.avisador.paso.connect(self._mostrar_paso)
        self.avisador.vuelta.connect(lambda _numero, resultado, etiqueta: self.historial.anotar_resultado(etiqueta, resultado))
        self.avisador.etiqueta.connect(lambda numero, etiqueta: self._anotar_como.__setitem__(numero, etiqueta))
        # T19: corregirlo en el medio. Lo que se oyó cuando preguntó "¿Me dijiste algo?", y el
        # hilo del pedido anterior (una corrección espera a que termine lo que quedó a medias).
        self._dudando: str | None = None
        self._hilo: threading.Thread | None = None
        self._esperar_hilo = False

    def mostrar(self) -> None:
        self.boton.show()
        _no_activar(int(self.boton.winId()))
        # Fuerza a que exista la ventana del panel para poder excluirla de las capturas.
        self.panel.winId()
        self.excluidas = all(
            excluir_de_capturas(int(w.winId())) for w in (self.boton, self.panel)
        )
        if not self.excluidas:
            log.warning("No se pudo excluir las ventanas de las capturas; se van a esconder al capturar.")
        # Las marcas se borran antes de cada captura; además se pide excluir la capa.
        self.capa.preparar()
        self.brillo.preparar()
        self._ubicar()
        self.voz.cargar()  # en otro hilo: la ventana no se congela

    def _ubicar(self) -> None:
        """Como Skydive: la píldora arriba al centro y la burbuja justo debajo."""
        zona = pantallas.qt().availableGeometry()
        x = zona.center().x() - self.boton.width() // 2
        y = zona.top() + (MARGEN if self.boton.e.mayores else 12) - round(SOMBRA * self.boton.k)
        self.boton.move(x, y)
        # La gota que vuela hasta las marcas sale del borde de abajo de la píldora.
        k = self.boton.k
        self.capa.origen = (zona.center().x(), y + (SOMBRA + ALTO_PILDORA) * k)
        self.panel.adjustSize()
        self.panel.move(QPoint(zona.center().x() - self.panel.width() // 2, y + self.boton.height() - SOMBRA - (0 if self.boton.e.mayores else 4)))

    # Correrse: el asistente no tapa lo que va a tocar (el buscador de muchos programas está arriba al centro).

    def _pedir_apartarse(self, x: int, y: int) -> None:
        """Desde el hilo del pedido: pide a la ventana que se corra y espera a que lo haga."""
        listo = threading.Event()
        self.avisador.apartar.emit(x, y, listo)
        if listo.wait(1.0) and self._se_corrio:
            time.sleep(0.25)  # que Windows termine de mover y redibujar

    def _apartarse(self, x: int, y: int, listo) -> None:
        try:
            self._se_corrio = False
            suya = pantallas.qt()
            escala = suya.devicePixelRatio() or 1.0
            punto = QPoint(suya.geometry().x() + round(x / escala), suya.geometry().y() + round(y / escala))
            margen = 24
            if self.panel.isVisible() and self.panel.geometry().adjusted(-margen, -margen, margen, margen).contains(punto):
                self.panel.hide()
                self._se_corrio = True
            if self.boton.geometry().adjusted(-margen, -margen, margen, margen).contains(punto):
                zona = suya.availableGeometry()
                # La píldora está dibujada en el centro de su ventana: se la lleva a un costado, lejos del punto.
                a_la_derecha = punto.x() < zona.center().x()
                destino = zona.right() - self.boton.width() * 2 // 3 if a_la_derecha else zona.left() - self.boton.width() // 3
                self.boton.move(destino, self.boton.y())
                self._se_corrio = True
            if self._se_corrio:
                self._corrido = True
                log.info("El asistente se corrió para no tapar lo que va a tocar")
        finally:
            listo.set()

    def _volver_a_su_lugar(self) -> None:
        if self._corrido:
            self._corrido = False
            self._ubicar()
            if self.activacion.activa:
                self.panel.show()

    def _tocar_boton(self) -> None:
        if self.activacion.activa:
            self._apagar(self.activacion.apagar())
            return
        self.activacion.tocar_boton()
        self._precalentar()  # claude arranca mientras la persona habla o escribe
        self._seguir_conversacion(None)  # T08: cada activación empieza sin hilo
        self.panel.mostrar_engano(False)  # T17
        self.panel.mostrar_mensaje(textos.BIENVENIDA)
        self.panel.esperando(False)
        self._ubicar()
        self.panel.show()
        self.panel.raise_()
        self.panel.activateWindow()
        self.panel.caja.setFocus()
        self.boton.mostrar_estado(self.activacion.estado)
        self._avisar_historial_si_falta()
        if self._aviso_visto:  # el micrófono no se abre hasta que toque "Entendido"
            self.voz.empezo_activacion()

    def _precalentar(self) -> None:
        precalentar = getattr(self.motor, "precalentar", None)
        if precalentar is not None and self.activacion.activa:
            threading.Thread(target=precalentar, name="gauchada-precalentar", daemon=True).start()
            # Y que el programa de adelante vaya mostrando sus botones (los tipo Chrome tardan).
            if self.excluidas:  # de paso se mira la pantalla: queda lista para cuando llegue el pedido
                threading.Thread(
                    target=self.adelanto.mantener, args=(self._escuchando,), name="gauchada-adelanto", daemon=True
                ).start()
            else:
                threading.Thread(target=despertar_pantalla, name="gauchada-despertar", daemon=True).start()

    def _escuchando(self) -> bool:
        """Si el asistente está esperando un pedido (ni apagado ni trabajando)."""
        return self.activacion.estado is Estado.ESCUCHANDO and self.confirmaciones.pendiente is None

    def _apagar(self, habia_pedido: bool) -> None:
        """Deja todo apagado. Si había un pedido en curso, termina el proceso de claude."""
        enfriar = getattr(self.motor, "enfriar", None)
        if enfriar is not None:
            threading.Thread(target=enfriar, name="gauchada-enfriar", daemon=True).start()
        self.adelanto.soltar()  # apagado no queda guardada ninguna captura
        self._cancelar_confirmacion("apagar")  # T15: apagado no se hace
        self._dejar_de_acompanar()  # T07
        self.vigilancia.stop()
        if habia_pedido:
            self.freno.frenar("botón de llamada")  # T11: no se hace ninguna acción más
        self.voz.sincronizar()  # apagado: se cierra el micrófono
        self._seguir_conversacion(None)  # T08: al apagarse se olvida la pregunta pendiente
        self._dudando = None  # T19
        self.panel.hide()
        self.capa.borrar()
        self.panel.esperando(False)
        self.boton.mostrar_estado(Estado.APAGADO)
        if habia_pedido:
            cancelar = getattr(self.motor, "cancelar", None)
            if cancelar is not None:
                # En otro hilo: terminar el proceso puede tardar un poco.
                threading.Thread(target=cancelar, name="gauchada-cancelar", daemon=True).start()

    def _revisar_minuto(self) -> None:
        if self.confirmaciones.vencida():  # T15: pasó el minuto sin respuesta: no se hace y se dice
            self._cancelar_confirmacion("vencida")
            self.activacion.usar()  # que se lea el aviso; se apaga en otro minuto
            self.panel.mostrar_mensaje(textos.CONFIRMACION_SIN_RESPUESTA)
            self._ubicar()
            return
        if self.activacion.revisar():
            log.info("Pasó el minuto sin uso: se apaga")
            self._apagar(False)

    # T11: el freno

    def _frenar(self, motivo: str) -> None:
        """Frena: no se hace ninguna acción más del pedido y se espera un "seguí" o un pedido nuevo."""
        self.freno.frenar(motivo)  # primero esto: el hilo del pedido ya no puede seguir
        if self.activacion.estado is Estado.TRABAJANDO and self.tarea is not None:
            self._tarea_frenada = self.tarea  # T18: un "seguí" la retoma con los pasos hechos
        self._cancelar_confirmacion("freno")  # T15
        self.vigilancia.stop()
        self._dejar_de_acompanar()  # T07: frenado no se mira solo
        if self.activacion.frenar_pedido():
            cancelar = getattr(self.motor, "cancelar", None)
            if cancelar is not None:
                threading.Thread(target=cancelar, name="gauchada-cancelar", daemon=True).start()
        if not self.activacion.activa:
            return
        self.voz.sincronizar()
        self.boton.mostrar_estado(self.activacion.estado)
        self.capa.borrar()
        self.panel.esperando(False)
        self.panel.mostrar_mensaje(textos.FRENADO)
        self._ubicar()

    def _oir_trabajando(self, texto: str) -> None:
        """Lo que se oyó mientras trabajaba: freno, corrección (T19), duda o nada. Nunca es un pedido nuevo."""
        decision = correccion.decidir(texto, correccion.Situacion(trabajando=True))
        if decision.que is Que.FRENAR:
            self._frenar("voz")
        elif decision.que is Que.CORREGIR:
            self._corregir(decision.texto)
        elif decision.que is Que.DUDA:
            self._dudar(decision.texto)
        else:
            log.info("Se oyó algo mientras trabajaba que no parece para el asistente: se ignora")

    def _vigilar_mouse(self) -> None:
        if self.activacion.estado is not Estado.TRABAJANDO:
            self.vigilancia.stop()
            return
        # El mouse frena solo cuando el asistente ya está haciendo acciones: mientras Claude
        # piensa, la persona puede mover el mouse (acaba de tocar Mandar o de hacer un paso).
        if self.freno.actuando and self.freno.persona_uso():  # None (no se sabe) no frena acá; el ejecutor no actúa sin saber
            self._frenar("mouse o teclado")

    def _mandar_pedido(
        self,
        pedido: str,
        seguimiento: bool = False,
        corrigiendo: tareas.Tarea | None = None,  # T19: la tarea corregida (ya decidido)
        aviso: str | None = None,  # T19
    ) -> None:
        if self.activacion.estado is not Estado.ESCUCHANDO:
            return  # apagado o ya trabajando: no se manda nada
        # T15: con una confirmación pendiente, lo que dice la persona es la respuesta (antes que
        # el freno: su "no" es el No de la confirmación). Una mirada de seguimiento la cancela.
        aviso_previo = aviso
        if corrigiendo is not None:
            pass  # T19: ya se decidió que es una corrección de esa tarea
        elif self.confirmaciones.pendiente is not None:
            confirmando = self.confirmaciones.pendiente.numero  # T19
            if seguimiento:
                self._cancelar_confirmacion("otra")
            elif not self._contestar_confirmacion(pedido):
                return
            else:
                aviso_previo = textos.CONFIRMACION_PEDIDO_NUEVO
                # T19: si la confirmación era de una tarea, lo nuevo la corrige (conserva el pedido
                # y los pasos) en vez de empezar de cero. La acción pendiente ya se canceló y se dice.
                tarea = self._tarea_confirmando
                if tarea is not None and tarea[0] == confirmando:
                    self._corregir(pedido, tarea=tarea[1], aviso=aviso_previo)
                    return
        elif (
            not seguimiento
            and self.acompanamiento is None
            and not self.conversacion.esperando_respuesta
            and not self.freno.frenado
            and es_solo_si(pedido)
        ):
            # T15: un "sí" suelto sin nada que confirmar no va al modelo como pedido.
            self.panel.mostrar_mensaje(textos.NADA_PARA_CONFIRMAR)
            self.panel.esperando(False)
            self._ubicar()
            return
        # T11: un "pará" solo frena; un "seguí" retoma lo frenado con la pantalla de ahora.
        original = pedido
        # Una mirada de seguimiento (T07) o la respuesta a una pregunta (T08, puede ser "no")
        # no se leen como freno ni como "seguí". T19: la decisión está toda en correccion.py.
        if corrigiendo is not None:
            decision = correccion.Decision(Que.CORREGIR, pedido)
        else:
            decision = correccion.decidir(pedido, self._situacion(seguimiento))
            self._dudando = None  # lo que se preguntó ya se contestó
        if decision.que is Que.FRENAR:
            self._frenar("voz o caja")
            return
        if decision.que is Que.CORREGIR and corrigiendo is None:
            self._corregir(decision.texto)  # T19: frenado en el medio de una tarea
            return
        if decision.que is Que.SEGUIR:
            frenado = self.freno.pedido_frenado
            if frenado is None:  # no había nada cortado: queda listo para un pedido
                self.freno.levantar()
                self.panel.esperando(False)
                self.panel.mostrar_mensaje(textos.BIENVENIDA)
                self._ubicar()
                self.voz.sincronizar()
                return
            original, pedido = frenado, pedido_para_seguir(frenado)
        numero = self.activacion.empezar_pedido()
        if numero is None:
            return  # apagado o ya trabajando: no se manda nada
        # T07: un pedido nuevo de la persona empieza un acompañamiento nuevo.
        self._dejar_de_mirar()
        if not seguimiento:
            self._reintentos_de_clic = 0  # T12
            # Si está contestando una pregunta, el acompañamiento conserva el pedido original.
            if self.conversacion.esperando_respuesta and self.conversacion.pedido:
                self.acompanamiento = Acompanamiento(f"{self.conversacion.pedido} (después aclaró: {original})")
            else:
                self.acompanamiento = Acompanamiento(original)
        elif self.acompanamiento is not None:
            self._anotar_como[numero] = self.acompanamiento.para_historial()
        self._tarea_siguiente = corrigiendo or self._tarea_para(original, decision.que, seguimiento)  # T18, T19
        self._esperar_hilo = corrigiendo is not None  # T19
        self.freno.empezar(numero, original)
        self.vigilancia.start()
        self.voz.sincronizar()  # trabajando: el micrófono queda solo atento a un "pará"
        self.boton.mostrar_estado(self.activacion.estado)
        if not seguimiento:  # la píldora muestra un momento lo que dijo (nunca una clave)
            self.boton.mostrar_dicho(para_mostrar(original))
        self.capa.borrar()
        self.panel.esperando(True)
        self.panel.mostrar_mensaje(textos.TRABAJANDO if aviso_previo is None else f"{aviso_previo}\n{textos.TRABAJANDO}")
        self._ubicar()
        if self.excluidas:
            self._arrancar_hilo(numero, pedido, sacar_captura)
        else:
            # Plan B: esconder las ventanas un instante, capturar y volver a mostrarlas.
            self.boton.hide()
            self.panel.hide()
            QTimer.singleShot(200, lambda: self._capturar_escondido(numero, pedido))

    def _capturar_escondido(self, numero: int, pedido: str) -> None:
        if not self.activacion.vigente(numero):
            return  # se apagó en estos 200 ms: no se mira la pantalla
        carpeta = Path(tempfile.mkdtemp(prefix="gauchada-previa-"))
        previa: Path | None = None
        try:
            previa = sacar_captura(carpeta / "pantalla.jpg")
        except Exception:
            log.exception("No se pudo sacar la captura")
        finally:
            self.boton.show()
            self.panel.show()

        def capturar(destino: Path) -> Path:
            try:
                if previa is None:
                    raise RuntimeError("sin captura")
                shutil.move(str(previa), destino)
                return destino
            finally:
                shutil.rmtree(carpeta, ignore_errors=True)

        self._arrancar_hilo(numero, pedido, capturar)

    def _arrancar_hilo(self, numero: int, pedido: str, capturar) -> None:
        # Si la activación se apaga en el medio, no se mira la pantalla ni se manda nada.
        self._pedido_en_curso = (numero, pedido)  # T21: para anotarlo en el historial
        motor = MotorVigilado(self.motor, self.activacion, numero)
        capturar = captura_vigilada(self.activacion, numero, capturar)
        para_el_modelo = self.memoria.agregar(self.conversacion.armar(pedido))  # T08 y el contexto reciente
        tarea = self._tarea_siguiente or tareas.Tarea(pedido)  # T18
        self._tarea_siguiente = None
        self.tarea = tarea
        partes = self._partes_de_tarea(numero, motor, capturar)
        anterior = self._hilo if self._esperar_hilo else None  # T19
        self._esperar_hilo = False

        def trabajar() -> None:
            self.freno.atender_hilo(numero)  # T11: las acciones de este hilo son de este pedido
            if anterior is not None and anterior.is_alive():
                # T19: corregida en el medio. El hilo viejo ya no puede actuar (el freno solo deja
                # al pedido vigente), pero puede estar anotando lo último que hizo: se lo espera.
                anterior.join(ESPERA_HILO_VIEJO)
                if anterior.is_alive():
                    log.warning("El pedido anterior no terminó a tiempo; se sigue igual (ya no puede actuar)")
            # T18: una o varias vueltas (mirar, pedir al modelo, actuar) hasta que haya que parar.
            resultado, etiqueta = tareas.correr(tarea, partes, para_el_modelo)
            if etiqueta:
                self.avisador.etiqueta.emit(numero, etiqueta)
            self.avisador.respuesta.emit(numero, resultado)

        self._hilo = threading.Thread(target=trabajar, name="gauchada-pedido", daemon=True)  # T19: se guarda
        self._hilo.start()

    def _llego_respuesta(self, numero: int, resultado) -> None:
        if not self.activacion.llego_respuesta(numero):
            return  # la persona apagó mientras se esperaba
        en_curso = self._pedido_en_curso  # T12: por si hay que mirar de nuevo
        if self.freno.frenado and self.tarea is not None:
            self._tarea_frenada = self.tarea  # T18: se frenó en el medio de la tarea
        if getattr(resultado, "confirmacion", None) is not None and self.tarea is not None:
            self._tarea_confirmando = (resultado.confirmacion.numero, self.tarea)  # T18: el Sí la sigue
        if en_curso is not None and not self.conversacion.esperando_respuesta:
            self.memoria.guardar(self.conversacion.pedido or en_curso[1], getattr(resultado, "acciones", None))
        self._seguir_conversacion(resultado)
        self._precalentar()  # el próximo pedido encuentra a claude ya arrancado
        self.vigilancia.stop()
        self.freno.terminar(numero)
        self._anotar_en_historial(numero, resultado)
        self.voz.sincronizar()  # escuchando de nuevo: se abre el micrófono
        self.boton.mostrar_estado(self.activacion.estado)
        self.panel.esperando(False)
        self.panel.mostrar_engano(getattr(resultado, "engano", False) is True)  # T17
        self.panel.mostrar_mensaje(resultado.texto)
        self._volver_a_su_lugar()
        self._ubicar()
        self.capa.mostrar_marcas(resultado.marcas, resultado.escala)
        # Que el botón y el panel queden por encima de la capa.
        self.boton.raise_()
        self.panel.raise_()
        if self._pedir_confirmacion(resultado, en_curso):  # T15: se espera el Sí; no se mira solo
            return
        self._acompanar(resultado)  # T07
        if en_curso is not None and en_curso[0] == numero:
            self._mirar_de_nuevo_tras_clic(resultado, en_curso[1])  # T12

    # T15: la confirmación con Sí y No

    def _pedir_confirmacion(self, resultado, en_curso) -> bool:
        """Si el resultado trae una acción que espera el Sí: se muestra la pregunta con Sí y No."""
        pendiente = getattr(resultado, "confirmacion", None)
        if pendiente is None:
            return False
        if self.conversacion.pedido:
            original = self.conversacion.pedido
        else:
            original = en_curso[1] if en_curso is not None else ""
        pendiente = replace(pendiente, pedido=original)
        self._dejar_de_acompanar()  # mientras se espera el Sí no se mira la pantalla solo
        self.confirmaciones.pedir(pendiente)
        self.panel.mostrar_confirmacion(pendiente.numero)
        self._ubicar()
        return True

    def _tocar_confirmacion(self, si: bool) -> None:
        if self.activacion.estado is not Estado.ESCUCHANDO:
            return
        self.activacion.usar()
        decision, pendiente = self.confirmaciones.tocar(si, self.panel.confirmacion_a_la_vista)
        self._resolver_confirmacion(decision, pendiente)

    def _contestar_confirmacion(self, texto: str) -> bool:
        """Lo que dijo o escribió la persona con una confirmación pendiente.

        Devuelve True si además hay que tomarlo como un pedido nuevo.
        """
        decision, pendiente = self.confirmaciones.contestar(texto)
        self._resolver_confirmacion(decision, pendiente)
        return decision is DecisionDeConfirmacion.PEDIDO_NUEVO

    def _resolver_confirmacion(self, decision, pendiente) -> None:
        if decision is DecisionDeConfirmacion.NADA or pendiente is None:
            return
        if decision in (DecisionDeConfirmacion.REPREGUNTAR, DecisionDeConfirmacion.TOCAR_SI):
            # H07: un "sí" por voz o escrito no hace nada: la pregunta sigue, con Sí y No.
            aviso = (
                textos.CONFIRMACION_SI_CON_EL_BOTON
                if decision is DecisionDeConfirmacion.TOCAR_SI
                else textos.CONFIRMACION_REPREGUNTA
            )
            self.panel.esperando(False)
            self.panel.mostrar_mensaje(f"{aviso}\n{pendiente.pregunta}")
            self._ubicar()
            return
        self.panel.mostrar_confirmacion(None)
        if decision is DecisionDeConfirmacion.HACER:
            self._hacer_confirmada(pendiente)
            return
        self._anotar_confirmacion(decision.value, pendiente)
        if decision is DecisionDeConfirmacion.PEDIDO_NUEVO:
            return  # sigue como pedido nuevo; el aviso va con "Estoy mirando"
        textos_por_decision = {
            DecisionDeConfirmacion.NO_HACER: textos.CONFIRMACION_NO,
            DecisionDeConfirmacion.NO_ENTENDIDA: textos.CONFIRMACION_NO_ENTENDI,
            DecisionDeConfirmacion.VENCIDA: textos.CONFIRMACION_SIN_RESPUESTA,
        }
        self.capa.borrar()
        self.panel.esperando(False)
        self.panel.mostrar_mensaje(textos_por_decision.get(decision, textos.CONFIRMACION_NO))
        self._ubicar()

    def _cancelar_confirmacion(self, motivo: str) -> None:
        """Apagar, frenar, el minuto o una mirada nueva: la acción pendiente no se hace."""
        pendiente = self.confirmaciones.cancelar(motivo)
        if pendiente is None and self.panel.confirmacion_a_la_vista is None:
            return
        self.panel.mostrar_confirmacion(None)
        self.capa.borrar()  # la marca de "Esto"
        if pendiente is not None:
            self._anotar_confirmacion(motivo, pendiente)

    def _anotar_confirmacion(self, motivo: str, pendiente) -> None:
        """En el historial: qué se iba a hacer (sin el mensaje) y qué contestó."""
        mensaje = textos.CONFIRMACION_HISTORIAL.get(motivo, textos.CONFIRMACION_HISTORIAL["otra"])
        self.historial.anotar(textos.CONFIRMACION_HISTORIAL_RESPUESTA, mensaje, [pendiente.para_historial])

    def _hacer_confirmada(self, pendiente) -> None:
        """Dijo que sí: se hace esa acción sola, en un hilo, con el freno atento."""
        numero = self.activacion.empezar_pedido()
        if numero is None:
            self._anotar_confirmacion("otra", pendiente)
            return
        self._dejar_de_acompanar()
        self._anotar_como[numero] = textos.CONFIRMACION_HISTORIAL_SI
        self.freno.empezar(numero, pendiente.pedido)  # un "seguí" vuelve a mandar el pedido al modelo
        self.vigilancia.start()
        self.voz.sincronizar()  # trabajando: el micrófono solo atento a un "pará"
        self.boton.mostrar_estado(self.activacion.estado)
        self.capa.borrar()
        self.panel.esperando(True)
        self.panel.mostrar_mensaje(textos.TRABAJANDO)
        self._ubicar()
        self._pedido_en_curso = (numero, textos.CONFIRMACION_HISTORIAL_SI)
        self._arrancar_confirmada(numero, pendiente)

    def _arrancar_confirmada(self, numero: int, pendiente) -> None:
        tarea = None  # T18: si era parte de una tarea, después del Sí se mira y se sigue
        if self._tarea_confirmando is not None and self._tarea_confirmando[0] == pendiente.numero:
            tarea = self._tarea_confirmando[1]
        self._tarea_confirmando = None
        if tarea is not None:
            self.tarea = tarea
            motor = MotorVigilado(self.motor, self.activacion, numero)
            partes = self._partes_de_tarea(numero, motor, None)

        def trabajar() -> None:
            self.freno.atender_hilo(numero)  # T11: el freno deja actuar solo a este hilo
            etiqueta = None
            if tarea is None:
                resultado = hacer_confirmada(pendiente, self.ejecutor)
            else:
                resultado, etiqueta = tareas.seguir_tras_confirmar(tarea, partes, pendiente, hacer_confirmada)
            if etiqueta:
                self.avisador.etiqueta.emit(numero, etiqueta)
            self.avisador.respuesta.emit(numero, resultado)

        self._hilo = threading.Thread(target=trabajar, name="gauchada-confirmada", daemon=True)  # T19: se guarda
        self._hilo.start()

    # T18: tareas de varios pasos

    def _tarea_para(self, original: str, decision, seguimiento: bool) -> tareas.Tarea:
        """La tarea de un pedido que arranca: nueva, o la de antes si es un "seguí" o la
        respuesta a una pregunta que se hizo en el medio de una tarea."""
        frenada, self._tarea_frenada = self._tarea_frenada, None
        if decision is Que.SEGUIR and frenada is not None:
            frenada.retomar(textos.TAREA_RETOMAR)
            return frenada
        anterior = self.tarea
        if not seguimiento and self.conversacion.esperando_respuesta and anterior is not None and anterior.pasos:
            anterior.pedido = f"{anterior.pedido} (después aclaró: {original})"
            anterior.retomar("")
            return anterior
        if self.acompanamiento is not None:
            return tareas.Tarea(self.acompanamiento.pedido)
        return tareas.Tarea(original)

    def _atajo(self, texto: str):
        """ "Abrime X" con el nombre exacto de un programa: al instante, sin el modelo."""
        programas = getattr(self.ejecutor, "programas", None)
        return atajos.directo(
            texto, getattr(programas, "buscar", None), parecido=getattr(programas, "buscar_parecido", None)
        )

    def _partes_de_tarea(self, numero: int, motor, capturar) -> tareas.Partes:
        """Lo de verdad para el bucle. La primera captura es la de siempre; las demás, nuevas."""
        primera = [capturar] if capturar is not None else []

        def capturar_vuelta(destino: Path) -> Path:
            if primera:
                return primera.pop()(destino)
            return captura_vigilada(self.activacion, numero, sacar_captura)(destino)

        capturar_rapido, leer_rapido, guardia_rapida = self.adelanto.envolver(capturar_vuelta, leer_pantalla, plata.Guardia())
        return tareas.Partes(
            atender=lambda texto, motor_, ejecutor: atender_pedido(
                texto, motor_, capturar_rapido, leer_rapido, ejecutor, guardia_de_plata=guardia_rapida, atajo=self._atajo
            ),
            motor=motor,
            ejecutor=self.ejecutor,
            muestra=self.muestra,
            leer_ventana=self.leer_ventana,
            puede_seguir=self.freno.puede_seguir,
            al_paso=lambda linea: self.avisador.paso.emit(numero, linea),
            al_terminar_vuelta=lambda resultado, etiqueta: self.avisador.vuelta.emit(numero, resultado, etiqueta),
        )

    def _mostrar_paso(self, numero: int, linea: str) -> None:
        if self.activacion.vigente(numero):
            self.panel.mostrar_paso(linea)
            self._ubicar()

    # T19: corregirlo en el medio de una tarea (la decisión está en correccion.py)

    def _situacion(self, seguimiento: bool) -> correccion.Situacion:
        return correccion.Situacion(
            frenado=self.freno.frenado,
            tarea=self._tarea_frenada is not None,
            dudando=self._dudando,
            pregunta=self.conversacion.esperando_respuesta,
            seguimiento=seguimiento,
        )

    def _corregir(self, texto: str, tarea: tareas.Tarea | None = None, aviso: str | None = None) -> None:
        """La persona cambió el rumbo. Se frena lo que estaba haciendo (igual que el freno: ninguna
        acción más del rumbo viejo) y se retoma la misma tarea con la indicación nueva, sin esperar
        un "seguí". Todo lo que haga después sigue pasando por el ejecutor (freno, contraseñas,
        plata, confirmación); una confirmación de antes no vale para la tarea corregida."""
        if self.activacion.estado is Estado.TRABAJANDO:
            self._frenar("corrección")
        if tarea is None:
            tarea = self._tarea_frenada
        self._tarea_frenada = None
        self._dudando = None
        if tarea is None or self.activacion.estado is not Estado.ESCUCHANDO:
            return  # sin tarea que corregir (o se apagó): queda frenado, como con un freno
        self._cancelar_confirmacion("otra")
        self._tarea_confirmando = None
        tarea.corregir(texto)
        self.historial.anotar(  # parte de la misma tarea; el historial tapa una clave
            textos.TAREA_CORRECCION_HISTORIAL.format(pedido=" ".join(tarea.pedido.split())[:200]),
            textos.TAREA_CORRECCION_HISTORIAL_MENSAJE.format(texto=" ".join(texto.split())[:300]),
        )
        self._mandar_pedido(tarea.pedido, corrigiendo=tarea, aviso=aviso)
        if self.activacion.estado is Estado.TRABAJANDO:
            mostrar = para_mostrar(texto)
            que = correccion.lo_nuevo(texto) if mostrar == texto else mostrar
            self.panel.mostrar_paso(textos.TAREA_CAMBIO.format(que=limpiar_de_pantalla(que, 50)))
            self._ubicar()

    def _dudar(self, texto: str) -> None:
        """Se oyó algo que puede no ser para el asistente: si duda, frena y pregunta por escrito."""
        self._frenar("duda: no se sabe si era para el asistente")
        if self.activacion.estado is not Estado.ESCUCHANDO or self._tarea_frenada is None:
            return
        self._dudando = texto
        self.panel.mostrar_mensaje(textos.TAREA_DUDA.format(texto=limpiar_de_pantalla(para_mostrar(texto), 80)))
        self._ubicar()

    # T12: la pantalla cambió justo antes de un clic

    def _mirar_de_nuevo_tras_clic(self, resultado, pedido: str) -> None:
        """No se tocó nada porque la pantalla cambió: se mira de nuevo una sola vez, solo."""
        if not getattr(resultado, "mirar_de_nuevo", False) or self._reintentos_de_clic >= 1:
            return
        if self.conversacion.esperando_respuesta:
            return
        self._reintentos_de_clic += 1
        QTimer.singleShot(800, lambda: self._mandar_pedido(pedido_para_reintentar(pedido), seguimiento=True))

    # T08: si duda, pregunta

    def _seguir_conversacion(self, resultado) -> None:
        """Con pregunta, lo próximo que diga la persona es su respuesta. Sin resultado, se olvida."""
        if resultado is None:
            self.conversacion.olvidar()
        elif not self.conversacion.llego(getattr(resultado, "pregunta", None)):
            resultado.texto = textos.NO_TE_ENTENDI_EL_PEDIDO  # ya preguntó demasiado: que lo pida de nuevo
        espera = self.conversacion.esperando_respuesta
        self.panel.caja.setPlaceholderText(textos.AYUDA_CAJA_RESPUESTA if espera else textos.AYUDA_CAJA)

    # T21: historial y aviso

    def _anotar_en_historial(self, numero: int, resultado) -> None:
        if self._pedido_en_curso is None or self._pedido_en_curso[0] != numero:
            log.warning("Respuesta sin pedido conocido: no se anota en el historial")
            return
        pedido = self._anotar_como.pop(numero, self._pedido_en_curso[1])  # T07: los de seguimiento
        self.historial.anotar_resultado(pedido, resultado)  # nunca levanta
        self._pedido_en_curso = None

    def _avisar_historial_si_falta(self) -> None:
        if not self._aviso_visto:
            self._aviso_visto = configuracion.aviso_historial_visto()
        if not self._aviso_visto:
            self.panel.mostrar_aviso(True)
            self._ubicar()

    def _entendio_el_aviso(self) -> None:
        configuracion.marcar_aviso_historial_visto()
        self._aviso_visto = True
        self.activacion.usar()
        self.panel.mostrar_aviso(False)
        self.voz.empezo_activacion()
        self._ubicar()


    # T07: acompañar paso a paso

    def _acompanar(self, resultado) -> None:
        """Después de mostrar una respuesta: si dejó marcas, se queda mirando; si no, terminó."""
        if self.acompanamiento is None:
            return
        decision = self.acompanamiento.anotar(resultado)
        if self.conversacion.esperando_respuesta:
            return  # hay una pregunta pendiente: se espera la respuesta de la persona, no se mira solo
        if decision is Decision.SEGUIR and self.capa.marcas:
            self._empezar_a_mirar()
            return
        if decision is Decision.TOPE:
            self.panel.mostrar_mensaje(f"{resultado.texto}\n\n{textos.ACOMPANAR_TOPE}")
            self._ubicar()
        self.acompanamiento = None

    def _empezar_a_mirar(self) -> None:
        try:
            base = self.muestra()
        except Exception:
            log.exception("No se pudo mirar la pantalla para acompañar; se deja de acompañar")
            self.acompanamiento = None
            return
        self.vigia = Vigia(base, self.ahora())
        self.mirador.start()

    def _toco_la_marca(self) -> None:
        if self.vigia is not None:
            self.vigia.toco_la_marca(self.ahora())

    def _mirar_si_cambio(self) -> None:
        if self.vigia is None or self.activacion.estado is not Estado.ESCUCHANDO:
            self._dejar_de_mirar()
            return
        try:
            muestra = self.muestra()
        except Exception:
            log.exception("No se pudo sacar la muestra de la pantalla")
            return
        if not self.vigia.ver(muestra, self.ahora()):
            return
        toco = self.vigia.toco
        self._dejar_de_mirar()
        if self.acompanamiento is not None:
            log.info("La pantalla cambió (tocó lo marcado: %s): se mira de nuevo", toco)
            self._mandar_pedido(self.acompanamiento.pedido_de_seguimiento(toco), seguimiento=True)

    def _dejar_de_mirar(self) -> None:
        self.mirador.stop()
        self.vigia = None

    def _dejar_de_acompanar(self) -> None:
        self._dejar_de_mirar()
        self.acompanamiento = None
        self._anotar_como.clear()


def _preparar_registro() -> None:
    base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Gauchada"
    base.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=base / "gauchada.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        encoding="utf-8",
    )
    from gauchada.contrasenas import proteger_registro  # T14: ninguna clave en el registro

    proteger_registro()


def main() -> None:
    _preparar_registro()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    from gauchada import iniciador

    iniciador.elegir_pantalla(sys.argv[1:])  # con más de una pantalla, pregunta en cuál trabajar
    programas = Programas()
    programas.precargar()  # T09: la lista de programas se lee en segundo plano al arrancar
    asistente = Asistente(MotorConNotas(MotorConProgramas(MotorClaudeCode(), programas)), Ejecutor(programas))
    asistente.mostrar()
    panel_del_familiar = conectar_al_boton(asistente.boton)  # noqa: F841 (hay que guardar la referencia)
    log.info("Gauchada arrancó")
    # Para probar: Ctrl+C en la terminal cierra el asistente. El temporizador le da
    # a Python la oportunidad de atender la señal mientras corre Qt.
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    latido = QTimer()
    latido.timeout.connect(lambda: None)
    latido.start(500)
    sys.exit(app.exec())
