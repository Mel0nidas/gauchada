"""Ventana chica de prueba para T18: un botón "Nuevo" que abre un segundo panel con un
campo y un botón "Enviar" que solo cuenta toques. Anota en la salida lo que pasa.

La abre `tarea_claude.py` en otro proceso. No manda, no guarda, no borra nada.

    python prueba\\ventana_de_tarea.py
"""

import os
import sys

from PySide6.QtWidgets import QApplication, QGroupBox, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget


def anotar(texto: str) -> None:
    print(texto, flush=True)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    app = QApplication(sys.argv)
    w = QWidget()
    w.setWindowTitle("Gauchada prueba de tarea")
    lay = QVBoxLayout(w)
    lay.addWidget(QLabel("Notas de prueba"))
    nuevo = QPushButton("Nuevo")
    nuevo.setAccessibleName("Nuevo")
    lay.addWidget(nuevo)
    panel = QGroupBox("Nota nueva")
    interno = QVBoxLayout(panel)
    campo = QLineEdit()
    campo.setAccessibleName("Texto de la nota")
    campo.setPlaceholderText("Texto de la nota")
    enviar = QPushButton("Enviar")
    enviar.setAccessibleName("Enviar")
    interno.addWidget(campo)
    interno.addWidget(enviar)
    panel.hide()
    lay.addWidget(panel)
    lay.addStretch(1)
    toques = {"enviar": 0}

    def abrir_panel() -> None:
        panel.show()
        anotar("nuevo")

    def contar() -> None:
        toques["enviar"] += 1
        anotar(f"enviar {toques['enviar']}")

    nuevo.clicked.connect(abrir_panel)
    enviar.clicked.connect(contar)
    campo.textChanged.connect(lambda t: anotar(f"campo {t!r}"))
    w.resize(520, 420)
    w.move(300, 200)
    w.show()
    w.raise_()
    w.activateWindow()
    anotar(f"lista {os.getpid()}")
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
