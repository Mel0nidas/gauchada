"""Prueba real de la marca (T04), sin mostrar ventanas.

Uso (desde la raíz, con el entorno virtual):
    .venv\\Scripts\\python.exe prueba\\marca_punta_a_punta.py ["pedido"] [dibujo.png]

Por defecto pide "marcame dónde está el botón Inicio" y comprueba que vuelva una
marca y que, pasada a la pantalla real, caiga sobre la barra de tareas.
Si se da un archivo .png (fuera del repo), guarda ahí cómo quedaría la capa.

Gasta cupo del plan y la captura viaja a Anthropic. La captura se borra al terminar.
"""

import ctypes
import sys
import time
from ctypes import wintypes

from PySide6.QtWidgets import QApplication

from gauchada.capa import Capa
from gauchada.captura import sacar_captura
from gauchada.marcas import Rect, a_pantalla
from gauchada.motor import MotorClaudeCode
from gauchada.pedido import atender_pedido


class MotorQueAnota:
    def __init__(self, motor):
        self.motor = motor
        self.crudo = ""

    def responder(self, pedido, ruta):
        self.crudo = self.motor.responder(pedido, ruta)
        return self.crudo


def barra_de_tareas(zoom: float) -> Rect | None:
    """Rectángulo de la barra de tareas en píxeles lógicos de Qt."""
    user32 = ctypes.windll.user32
    hwnd = user32.FindWindowW("Shell_TrayWnd", None)
    if not hwnd:
        return None
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return Rect(r.left / zoom, r.top / zoom, (r.right - r.left) / zoom, (r.bottom - r.top) / zoom)


def main() -> None:
    pedido = sys.argv[1] if len(sys.argv) > 1 else "marcame dónde está el botón Inicio"
    dibujo = sys.argv[2] if len(sys.argv) > 2 else None
    app = QApplication([])  # activa el DPI por monitor, como la app
    pantalla_qt = app.primaryScreen()
    g = pantalla_qt.geometry()
    pantalla = Rect(g.x(), g.y(), g.width(), g.height())
    zoom = pantalla_qt.devicePixelRatio()
    motor = MotorQueAnota(MotorClaudeCode())
    inicio = time.perf_counter()
    resultado = atender_pedido(pedido, motor, sacar_captura)
    total = time.perf_counter() - inicio
    print(f"pedido: {pedido}")
    print(f"respuesta cruda:\n{motor.crudo}")
    print(f"se muestra: {resultado.texto}")
    print(f"escala: {resultado.escala}  pantalla lógica: {pantalla}  zoom: {zoom}")
    barra = barra_de_tareas(zoom)
    print(f"barra de tareas (lógicos): {barra}")
    for marca in resultado.marcas:
        en_pantalla = a_pantalla(marca, resultado.escala, pantalla)
        cx, cy = en_pantalla.rect.centro
        cae = barra is not None and barra.x <= cx <= barra.x + barra.ancho and barra.y <= cy <= barra.y + barra.alto
        print(f"marca {marca} -> {en_pantalla.rect}  centro=({cx:.0f}, {cy:.0f})  en la barra: {cae}")
    if not resultado.marcas:
        print("NO VOLVIÓ NINGUNA MARCA")
    print(f"segundos: total {total:.2f}")
    if dibujo and resultado.marcas:
        capa = Capa()
        capa.mostrar_marcas(resultado.marcas, resultado.escala)
        capa.hide()
        capa.grab().save(dibujo)
        print(f"dibujo de la capa: {dibujo}")


if __name__ == "__main__":
    main()
