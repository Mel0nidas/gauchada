"""Prueba real de la marca por elementos (T06), sin mostrar ventanas.

Uso (desde la raíz, con el entorno virtual, con el Bloc de notas abierto):
    .venv\\Scripts\\python.exe prueba\\marca_elemento_punta_a_punta.py ["pedido"] [--sin-lista]

Trae el Bloc de notas adelante, pide por defecto "marcame el menú Archivo" y
comprueba que vuelva `marca #N` y que el recuadro, pasado a la pantalla, coincida
con el rectángulo que da UI Automation. Con --sin-lista manda el pedido solo con la
captura (para comparar el tiempo y la precisión de las coordenadas).

Gasta cupo del plan y la captura viaja a Anthropic. La captura se borra al terminar.
"""

import ctypes
import sys
import time
from ctypes import wintypes

from PySide6.QtWidgets import QApplication

from gauchada.captura import sacar_captura
from gauchada.elementos import leer_pantalla
from gauchada.marcas import Rect, a_pantalla
from gauchada.motor import MotorClaudeCode
from gauchada.pedido import atender_pedido


class MotorQueAnota:
    def __init__(self, motor):
        self.motor = motor
        self.crudo = ""
        self.segundos = 0.0
        self.largo_pedido = 0

    def responder(self, pedido, ruta):
        self.largo_pedido = len(pedido)
        inicio = time.perf_counter()
        self.crudo = self.motor.responder(pedido, ruta)
        self.segundos = time.perf_counter() - inicio
        return self.crudo


def traer_bloc_de_notas() -> int:
    user32 = ctypes.windll.user32
    encontrada = [0]
    firma = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cada_una(hwnd, _):
        titulo = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, titulo, 256)
        if user32.IsWindowVisible(hwnd) and titulo.value.endswith(("Notepad", "Bloc de notas")):
            encontrada[0] = hwnd
            return False
        return True

    user32.EnumWindows(firma(cada_una), 0)
    hwnd = encontrada[0]
    if hwnd:
        # Windows no deja traer ventanas adelante desde atrás sin una tecla de por medio.
        user32.keybd_event(0x12, 0, 0, 0)
        user32.keybd_event(0x12, 0, 2, 0)
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.5)
    return hwnd


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    sin_lista = "--sin-lista" in sys.argv
    pedido = args[0] if args else "marcame el menú Archivo"
    app = QApplication([])  # activa el DPI por monitor, como la app
    pantalla_qt = app.primaryScreen()
    g = pantalla_qt.geometry()
    pantalla = Rect(g.x(), g.y(), g.width(), g.height())
    zoom = pantalla_qt.devicePixelRatio()
    hwnd = traer_bloc_de_notas()
    print(f"Bloc de notas adelante: {bool(hwnd) and ctypes.windll.user32.GetForegroundWindow() == hwnd}")

    lectura = {"segundos": 0.0}

    def leer(escala):
        inicio = time.perf_counter()
        elementos = leer_pantalla(escala)
        lectura["segundos"] = time.perf_counter() - inicio
        return elementos

    motor = MotorQueAnota(MotorClaudeCode())
    inicio = time.perf_counter()
    resultado = atender_pedido(pedido, motor, sacar_captura, None if sin_lista else leer)
    total = time.perf_counter() - inicio
    print(f"pedido: {pedido}  (con lista: {not sin_lista})")
    print(f"respuesta cruda:\n{motor.crudo}")
    print(f"se muestra: {resultado.texto}")
    print(f"elementos en el pedido: {len(resultado.elementos)}; largo del pedido: {motor.largo_pedido} caracteres")
    print(f"zoom: {zoom}  pantalla lógica: {pantalla}")
    for marca in resultado.marcas:
        r = a_pantalla(marca, resultado.escala, pantalla).rect
        print(f"marca -> lógicos ({r.x:.1f}, {r.y:.1f}, {r.ancho:.1f}x{r.alto:.1f}) etiqueta {marca.etiqueta!r}")
        candidatos = [e for e in resultado.elementos if e.nombre in ("File", "Archivo") and e.tipo == "menú"]
        for e in candidatos:
            esperado = Rect(e.x / zoom, e.y / zoom, e.ancho / zoom, e.alto / zoom)
            dif = max(abs(r.x - esperado.x), abs(r.y - esperado.y), abs(r.ancho - esperado.ancho), abs(r.alto - esperado.alto))
            print(f"  UI Automation #{e.numero} {e.nombre!r}: físicos ({e.x},{e.y},{e.ancho}x{e.alto}) -> lógicos "
                  f"({esperado.x:.1f}, {esperado.y:.1f}, {esperado.ancho:.1f}x{esperado.alto:.1f}); diferencia máx {dif:.2f} px")
    if not resultado.marcas:
        print("NO VOLVIÓ NINGUNA MARCA")
    print(f"segundos: total {total:.2f}, lectura de elementos {lectura['segundos']:.2f}, Claude {motor.segundos:.2f}")


if __name__ == "__main__":
    main()
