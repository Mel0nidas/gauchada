"""Lista las pantallas como las ve Gauchada y cómo las ve Qt."""
import sys

from PySide6.QtWidgets import QApplication

from gauchada import pantalla

app = QApplication(sys.argv)
for i, p in enumerate(pantalla.listar(), 1):
    print(i, p)
print("escritorio entero:", pantalla.escritorio())
for q in app.screens():
    g = q.geometry()
    print("Qt:", q.name(), (g.x(), g.y(), g.width(), g.height()), "zoom", q.devicePixelRatio())
for n in (1, 2):
    ps = pantalla.listar()
    if n <= len(ps):
        pantalla.elegir(ps[n - 1].nombre)
        print("elegida", n, "-> Qt", pantalla.qt().name(), "| foto", pantalla.agarrar().size)
