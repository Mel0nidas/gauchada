"""Pestaña "Historial" del panel del familiar: qué pidió la persona y qué hizo el asistente."""

from __future__ import annotations

import html
import logging
from datetime import date

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from gauchada.historial import DIAS_QUE_SE_GUARDA, Entrada, Historial

log = logging.getLogger(__name__)

_DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
_MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]

VACIO = "Todavía no hay nada en el historial."


def nombre_del_dia(dia: date, hoy: date | None = None) -> str:
    hoy = hoy or date.today()
    texto = f"{_DIAS[dia.weekday()]} {dia.day} de {_MESES[dia.month - 1]} de {dia.year}"
    if dia == hoy:
        return f"Hoy, {texto}"
    if (hoy - dia).days == 1:
        return f"Ayer, {texto}"
    return texto[0].upper() + texto[1:]


def a_html(dias: list[tuple[date, list[Entrada]]], hoy: date | None = None) -> str:
    """El historial como HTML simple para mostrar. Todo el texto va escapado."""
    if not dias:
        return f"<p>{html.escape(VACIO)}</p>"
    partes = []
    for dia, entradas in dias:
        partes.append(f"<h3>{html.escape(nombre_del_dia(dia, hoy))}</h3>")
        for e in entradas:
            hizo = "; ".join(e.acciones) or "—"
            partes.append(
                "<p style='margin-bottom:10px'>"
                f"<b>{e.momento:%H:%M}</b> · Pidió: «{html.escape(e.pedido)}»<br>"
                f"Le contestó: «{html.escape(e.mensaje)}»<br>"
                f"<i>Qué hizo: {html.escape(hizo)}</i>"
                "</p>"
            )
    return "\n".join(partes)


class SeccionHistorial(QWidget):
    def __init__(self, historial: Historial | None = None) -> None:
        super().__init__()
        self.historial = historial or Historial()
        explicacion = QLabel(
            "Lo que pidió la persona y qué hizo el asistente. Solo texto: sin capturas ni audio. "
            f"No se guardan contraseñas ni el texto de los mensajes enviados. "
            f"Se borra solo a los {DIAS_QUE_SE_GUARDA} días."
        )
        explicacion.setWordWrap(True)
        self.lista = QTextBrowser()
        self.lista.setOpenLinks(False)
        self.lista.setMinimumHeight(320)
        self.boton_actualizar = QPushButton("Actualizar")
        self.boton_actualizar.clicked.connect(self.actualizar)
        self.boton_borrar = QPushButton("Borrar historial")
        self.boton_borrar.clicked.connect(self._preguntar_borrar)
        fila = QHBoxLayout()
        fila.addWidget(self.boton_actualizar)
        fila.addStretch(1)
        fila.addWidget(self.boton_borrar)
        capa = QVBoxLayout(self)
        capa.addWidget(explicacion)
        capa.addWidget(self.lista, 1)
        capa.addLayout(fila)
        self.actualizar()

    def actualizar(self) -> None:
        try:
            dias = self.historial.leer()
        except Exception:
            log.exception("No se pudo leer el historial")
            dias = []
        self.lista.setHtml(a_html(dias))
        self.boton_borrar.setEnabled(bool(dias))

    def _preguntar_borrar(self) -> None:
        respuesta = QMessageBox.question(
            self,
            "Borrar historial",
            "¿Borrar todo el historial? No se puede recuperar.",
        )
        if respuesta == QMessageBox.Yes:
            if not self.historial.borrar_todo():
                QMessageBox.warning(self, "Borrar historial", "No se pudo borrar el historial. Mirá el log.")
            self.actualizar()
