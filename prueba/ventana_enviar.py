"""Ventana de prueba para T15: un botón "Enviar" que solo cuenta los clics.

La abre `confirmacion_punta_a_punta.py` en otro proceso. No manda nada a nadie: solo
anota en la salida cuántas veces la tocaron.
"""

import os
import sys

from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QVBoxLayout, QWidget


def main() -> None:
    app = QApplication(sys.argv)
    w = QWidget()
    w.setWindowTitle("Gauchada prueba de confirmacion")
    lay = QVBoxLayout(w)
    lay.addWidget(QLabel("Prueba: este boton no manda nada, solo cuenta."))
    enviar = QPushButton("Enviar")
    veces = [0]

    def tocado() -> None:
        veces[0] += 1
        print(f"enviado {veces[0]}", flush=True)

    enviar.clicked.connect(tocado)
    lay.addWidget(enviar)
    w.resize(360, 200)
    w.move(300, 200)
    w.show()
    w.raise_()
    w.activateWindow()
    print(f"lista {os.getpid()}", flush=True)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
