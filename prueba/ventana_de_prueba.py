"""Ventana chica de prueba para T12: anota en la salida cada clic que recibe.

La abre `clic_punta_a_punta.py` en otro proceso (el asistente nunca toca sus propias
ventanas). No hace nada más que contar: no manda, no borra, no guarda.
"""

import os
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QListWidget, QPushButton, QVBoxLayout, QWidget


def anotar(texto: str) -> None:
    print(texto, flush=True)


def main() -> None:
    app = QApplication(sys.argv)
    w = QWidget()
    w.setWindowTitle("Gauchada prueba de clic")
    lay = QVBoxLayout(w)
    uno = QPushButton("Boton uno")
    uno.clicked.connect(lambda: anotar("clic uno"))
    derecho = QPushButton("Boton derecho")
    derecho.setContextMenuPolicy(Qt.CustomContextMenu)
    derecho.customContextMenuRequested.connect(lambda _p: anotar("derecho"))
    derecho.clicked.connect(lambda: anotar("clic izquierdo en el boton derecho"))
    lista = QListWidget()
    lista.addItems(["Item doble", "Item otro"])
    lista.itemDoubleClicked.connect(lambda item: anotar(f"doble {item.text()}"))
    lista.itemClicked.connect(lambda item: anotar(f"clic {item.text()}"))
    for x in (uno, derecho, lista):
        lay.addWidget(x)
    w.resize(360, 300)
    w.move(300, 200)
    w.show()
    w.raise_()
    w.activateWindow()
    anotar(f"lista {os.getpid()}")
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
