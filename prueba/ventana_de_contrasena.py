"""Ventana Qt de prueba para T14: un campo de contraseña con un secreto inventado.

    python prueba\\ventana_de_contrasena.py

El secreto es "Zx9-secreto-de-prueba" (inventado, no es de nadie). Por la entrada estándar:
"mostrar" pasa el campo a texto visible, "ocultar" lo vuelve a contraseña, "mover X Y" mueve
la ventana. Anota "lista PID" al arrancar.
"""

import os
import sys
import threading

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

SECRETO = "Zx9-secreto-de-prueba"


class Ordenes(QObject):
    llego = Signal(str)


def main() -> None:
    app = QApplication(sys.argv)
    w = QWidget()
    w.setWindowTitle("Gauchada prueba de contraseña")
    lay = QVBoxLayout(w)
    lay.addWidget(QLabel("Ingresar (ventana de prueba)"))
    usuario = QLineEdit("juan.prueba")
    usuario.setAccessibleName("Usuario")
    clave = QLineEdit(SECRETO)
    clave.setAccessibleName("Clave")
    clave.setEchoMode(QLineEdit.Password)
    clave.setStyleSheet("font-size: 22px")
    for x in (usuario, clave, QPushButton("Ingresar")):
        lay.addWidget(x)
    w.resize(460, 240)
    w.move(320, 220)
    w.show()
    w.raise_()
    w.activateWindow()
    ordenes = Ordenes()

    def atender(orden: str) -> None:
        partes = orden.split()
        if not partes:
            return
        if partes[0] == "mostrar":
            clave.setEchoMode(QLineEdit.Normal)
        elif partes[0] == "ocultar":
            clave.setEchoMode(QLineEdit.Password)
        elif partes[0] == "mover":
            w.move(int(partes[1]), int(partes[2]))
        elif partes[0] == "salir":
            app.quit()
        print(f"hecho {orden}", flush=True)

    ordenes.llego.connect(atender)

    def leer() -> None:
        for linea in sys.stdin:
            ordenes.llego.emit(linea.strip())

    threading.Thread(target=leer, daemon=True).start()
    print(f"lista {os.getpid()}", flush=True)
    app.exec()


if __name__ == "__main__":
    main()
