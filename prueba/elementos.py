"""Prueba real de la lectura de elementos (T06), sin Claude.

Uso (desde la raíz, con el entorno virtual):
    .venv\\Scripts\\python.exe prueba\\elementos.py [--lista] [--veces N]

Lee los elementos de la ventana de adelante y de la barra de tareas, dice cuánto
tardó y cuántos salieron. Con --lista los muestra (no pegar esa lista en ningún
lado: es lo que hay en la pantalla).
"""

import argparse
import ctypes
import time
from collections import Counter

from gauchada.captura import activar_dpi
from gauchada.elementos import ventana_de_adelante, leer_pantalla
from gauchada.marcas import Escala


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--lista", action="store_true")
    p.add_argument("--veces", type=int, default=3)
    p.add_argument("--limite", type=float, default=5.0)
    args = p.parse_args()
    activar_dpi()
    user32 = ctypes.windll.user32
    ancho, alto = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    escala = Escala(ancho, alto, ancho, alto)
    hwnd = ventana_de_adelante(0)
    titulo = ctypes.create_unicode_buffer(200)
    user32.GetWindowTextW(hwnd, titulo, 200)
    print(f"pantalla física {ancho}x{alto}; ventana de adelante: {titulo.value!r}")
    elementos = []
    for i in range(args.veces):
        t = time.perf_counter()
        elementos = leer_pantalla(escala, tiempo_limite=args.limite)
        print(f"lectura {i + 1}: {time.perf_counter() - t:.3f} s, {len(elementos)} elementos")
    print("por tipo:", dict(Counter(e.tipo for e in elementos)))
    print("sin nombre:", sum(1 for e in elementos if not e.nombre))
    if args.lista:
        for e in elementos:
            print(f"#{e.numero} {e.tipo} {e.nombre!r} ({e.x},{e.y},{e.ancho}x{e.alto})")


if __name__ == "__main__":
    main()
