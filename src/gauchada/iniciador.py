"""Al arrancar, con más de una pantalla: preguntar en cuál va a trabajar el asistente.

Muestra una ventanita con un botón por pantalla y, mientras tanto, un número grande sobre cada
pantalla para saber cuál es cuál. Lo elegido queda guardado y es el botón marcado la próxima vez.
Con una sola pantalla no pregunta nada. En el modo para personas mayores tampoco: usa la guardada.
`--pantalla N` (1 = la principal) elige sin preguntar.
"""
from __future__ import annotations

import logging
from dataclasses import replace

from gauchada import configuracion, estilo, pantalla, textos

log = logging.getLogger(__name__)


def _pedida(argumentos: list[str], pantallas: list[pantalla.Pantalla]) -> pantalla.Pantalla | None:
    """La pantalla de `--pantalla N`, si está y es válida."""
    for i, argumento in enumerate(argumentos):
        valor = None
        if argumento.startswith("--pantalla="):
            valor = argumento.split("=", 1)[1]
        elif argumento == "--pantalla" and i + 1 < len(argumentos):
            valor = argumentos[i + 1]
        if valor is not None and valor.isdigit() and 1 <= int(valor) <= len(pantallas):
            return pantallas[int(valor) - 1]
    return None


def elegir_pantalla(argumentos: list[str] | None = None, preguntar=None) -> pantalla.Pantalla:
    """Deja elegida la pantalla del asistente y la devuelve. Nunca levanta."""
    try:
        pantallas = pantalla.listar()
        guardada = configuracion.cargar().pantalla
        if len(pantallas) <= 1:
            return pantalla.elegir(None)
        elegida = _pedida(argumentos or [], pantallas)
        if elegida is None:
            anterior = next((p for p in pantallas if p.nombre == guardada), pantallas[0])
            if estilo.modo_mayores():
                elegida = anterior  # a una persona mayor no se le pregunta: la que dejó el familiar
            else:
                elegida = (preguntar or _preguntar)(pantallas, anterior) or anterior
        if elegida.nombre != guardada:
            configuracion.guardar(replace(configuracion.cargar(), pantalla=elegida.nombre))
        return pantalla.elegir(elegida.nombre)
    except Exception:
        log.exception("No se pudo elegir la pantalla; queda la principal")
        return pantalla.elegir(None)


def _preguntar(pantallas: list[pantalla.Pantalla], anterior: pantalla.Pantalla) -> pantalla.Pantalla | None:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QCursor, QFont, QGuiApplication
    from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout

    de_qt = lambda p: QGuiApplication.primaryScreen() if p.principal else pantalla.qt_de(p)  # noqa: E731

    numeros = []
    for i, p in enumerate(pantallas, 1):  # un número grande en cada pantalla
        cartel = QLabel(str(i))
        cartel.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowTransparentForInput)
        cartel.setAttribute(Qt.WA_ShowWithoutActivating)
        cartel.setAlignment(Qt.AlignCenter)
        cartel.setFont(QFont("Segoe UI", 110, QFont.Bold))
        cartel.setStyleSheet("background: #111318; color: white; border-radius: 36px;")
        cartel.resize(220, 220)
        g = de_qt(p).geometry()
        cartel.move(g.x() + 48, g.y() + 48)
        cartel.show()
        numeros.append(cartel)

    dialogo = QDialog()
    dialogo.setWindowTitle("Gauchada")
    dialogo.setWindowFlag(Qt.WindowStaysOnTopHint, True)
    dialogo.setStyleSheet(
        "QDialog { background: #ffffff; } QLabel { color: #111318; }"
        "QPushButton { background: #f1f3f6; color: #111318; border: 1px solid #d9dde4; border-radius: 14px;"
        " padding: 14px 18px; font-size: 14px; text-align: left; }"
        "QPushButton:hover { background: #e6eaf0; }"
        "QPushButton:default { background: #111318; color: white; border-color: #111318; }"
    )
    caja = QVBoxLayout(dialogo)
    caja.setContentsMargins(26, 24, 26, 24)
    caja.setSpacing(10)
    titulo = QLabel(textos.INICIADOR_TITULO)
    titulo.setFont(QFont("Segoe UI", 15, QFont.DemiBold))
    ayuda = QLabel(textos.INICIADOR_AYUDA)
    ayuda.setStyleSheet("color: #5b6472; font-size: 12px;")
    caja.addWidget(titulo)
    caja.addWidget(ayuda)
    caja.addSpacing(6)
    elegida: list[pantalla.Pantalla] = []
    for i, p in enumerate(pantallas, 1):
        texto = f"{i}   ·   {textos.INICIADOR_PANTALLA.format(numero=i)}   ·   {p.ancho} × {p.alto}"
        if p.principal:
            texto += f"   ·   {textos.INICIADOR_PRINCIPAL}"
        boton = QPushButton(texto)
        boton.setCursor(Qt.PointingHandCursor)
        boton.setDefault(p == anterior)
        boton.setAutoDefault(p == anterior)
        boton.clicked.connect(lambda _=False, p=p: (elegida.append(p), dialogo.accept()))
        caja.addWidget(boton)
    dialogo.adjustSize()
    donde = (QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()).availableGeometry()
    dialogo.move(donde.center().x() - dialogo.width() // 2, donde.center().y() - dialogo.height() // 2)
    try:
        dialogo.exec()
    finally:
        for cartel in numeros:
            cartel.close()
    return elegida[0] if elegida else None
