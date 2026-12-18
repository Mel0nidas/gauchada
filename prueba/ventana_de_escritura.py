"""Ventana chica de prueba para T13: campos donde se puede escribir, y anota lo que reciben.

La abre `escribir_punta_a_punta.py` en otro proceso (el asistente nunca escribe en sus
propias ventanas). Cada vez que cambia el texto de un campo, lo anota en la salida. Las
teclas que no son letras (Enter, Tab, Escape) también se anotan, para ver que el
asistente nunca las manda. No manda, no guarda, no borra nada.

    python prueba\\ventana_de_escritura.py [--ciclar]

Con --ciclar pasa el foco de un campo al otro cada segundo (para mirar qué informa Windows).
"""

import os
import sys

from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtWidgets import QApplication, QLabel, QLineEdit, QPlainTextEdit, QVBoxLayout, QWidget


def anotar(texto: str) -> None:
    print(texto, flush=True)


class Teclas(QObject):
    """Anota las teclas especiales que llegan a un campo."""

    ESPECIALES = {0x01000004: "Enter", 0x01000005: "Enter", 0x01000001: "Tab", 0x01000000: "Escape"}

    def __init__(self, nombre: str) -> None:
        super().__init__()
        self.nombre = nombre

    def eventFilter(self, objeto, evento) -> bool:  # noqa: N802
        if evento.type() == QEvent.KeyPress and evento.key() in self.ESPECIALES:
            anotar(f"tecla {self.nombre} {self.ESPECIALES[evento.key()]}")
        return False


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # acentos y emojis, en cualquier idioma de Windows
    app = QApplication(sys.argv)
    w = QWidget()
    w.setWindowTitle("Gauchada prueba de escritura")
    lay = QVBoxLayout(w)
    lay.addWidget(QLabel("Prueba de escritura"))
    campo = QLineEdit()
    campo.setAccessibleName("Campo nombre")
    clave = QLineEdit()
    clave.setAccessibleName("Campo clave")
    clave.setEchoMode(QLineEdit.Password)
    area = QPlainTextEdit()
    area.setAccessibleName("Area notas")
    filtros = []
    for nombre, widget in (("campo", campo), ("clave", clave), ("area", area)):
        f = Teclas(nombre)
        filtros.append(f)
        widget.installEventFilter(f)
    campo.textChanged.connect(lambda t: anotar(f"campo {t!r}"))
    clave.textChanged.connect(lambda t: anotar(f"clave {len(t)} letras"))
    area.textChanged.connect(lambda: anotar(f"area {area.toPlainText()!r}"))
    for x in (campo, clave, area):
        lay.addWidget(x)
    w.resize(420, 320)
    w.move(300, 200)
    w.show()
    w.raise_()
    w.activateWindow()
    anotar(f"lista {os.getpid()}")
    if "--ciclar" in sys.argv:
        orden = [("campo", campo), ("clave", clave), ("area", area)]
        i = [0]

        def siguiente():
            nombre, widget = orden[i[0] % len(orden)]
            widget.setFocus()
            anotar(f"foco {nombre}")
            i[0] += 1

        t = QTimer()
        t.timeout.connect(siguiente)
        t.start(1200)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
