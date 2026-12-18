"""Prueba real de T15: la confirmación frena un clic sobre "Enviar" hasta el Sí.

Activa GAUCHADA_CLIC=1 solo dentro de este proceso. Abre `ventana_enviar.py` (un botón
"Enviar" que solo cuenta los clics) en otro proceso y usa las piezas de verdad: la
lectura de elementos de Windows, el programa de adelante, el ejecutor y el clic.
Hace como mucho UN clic real. Cierra la ventana que abrió (por su PID).

    python prueba\\confirmacion_punta_a_punta.py [--seco]

Con --seco hace todo menos el clic. No toques el mouse mientras corre.
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

os.environ["GAUCHADA_CLIC"] = "1"  # solo en esta prueba

from gauchada import _ventanas_windows  # noqa: E402
from gauchada.acciones import Accion, Ejecutor  # noqa: E402
from gauchada.clic import Clicador, SistemaWindows  # noqa: E402
from gauchada.confirmacion import es_de_mensajes, leer_ventana_de_adelante  # noqa: E402
from gauchada.elementos import leer_pantalla  # noqa: E402
from gauchada.marcas import Escala  # noqa: E402
from gauchada.programas import Programas, armar_catalogo  # noqa: E402

user32 = ctypes.windll.user32
AQUI = Path(__file__).parent


def escala_actual() -> Escala:
    w, h = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    return Escala(w, h, w, h)


def ventanas_de(pid: int) -> list[int]:
    encontradas = []
    FIRMA = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cada(hwnd, _):
        p = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd):
            encontradas.append(hwnd)
        return True

    user32.EnumWindows(FIRMA(cada), 0)
    return encontradas


def main() -> None:
    if "--seco" in sys.argv:
        SistemaWindows.tocar = lambda self, x, y, tipo: print(f"(seco) tocaría {tipo} en {x},{y}")
    proceso = subprocess.Popen([sys.executable, str(AQUI / "ventana_enviar.py")], stdout=subprocess.PIPE, text=True, encoding="utf-8")
    eventos: list[str] = []
    threading.Thread(target=lambda: [eventos.append(l.strip()) for l in proceso.stdout], daemon=True).start()
    try:
        fin = time.monotonic() + 15
        while not any(e.startswith("lista") for e in eventos) and time.monotonic() < fin:
            time.sleep(0.1)
        time.sleep(0.8)
        pid = int(next(e for e in eventos if e.startswith("lista")).split()[1])
        hwnd = ventanas_de(pid)[0]
        programas = Programas(leer_catalogo=lambda: armar_catalogo([], []), listar=lambda: [], navegador=lambda: ("", ""), existe=lambda h: False)
        ejecutor = Ejecutor(programas, clicador=Clicador())

        def preparar():
            adelante = _ventanas_windows.traer_adelante(hwnd)
            time.sleep(0.5)
            escala = escala_actual()
            elementos = leer_pantalla(escala)
            boton = next((e for e in elementos if e.nombre == "Enviar"), None)
            if boton is None:
                raise SystemExit(f"No encontré Enviar (adelante={adelante}, {leer_ventana_de_adelante()}, {[e.nombre for e in elementos][:20]})")
            return escala, elementos, boton

        def enviados() -> int:
            return sum(1 for e in eventos if e.startswith("enviado"))

        # 1. El modelo manda tocar "Enviar" sin pedir confirmación: no se toca, se pregunta.
        escala, elementos, boton = preparar()
        ventana = leer_ventana_de_adelante()
        print(f"Adelante: {ventana} (¿de mensajes? {es_de_mensajes(ventana)})")
        informe = ejecutor.ejecutar([Accion("clic", f"#{boton.numero}")], elementos, escala)
        time.sleep(0.6)
        p = informe.confirmacion
        print(f"1. sin confirmar -> {informe.hechas[-1].resultado}; pregunta={p.pregunta if p else None!r}; clics={enviados()}")

        # 2. La persona dice que sí: se toca una vez.
        _ventanas_windows.traer_adelante(hwnd)
        time.sleep(0.5)
        if "--ver" in sys.argv:
            nuevos = leer_pantalla(escala)
            print("   antes:", p.ventana, [e for e in p.elementos if e.nombre == "Enviar"])
            print("   ahora:", leer_ventana_de_adelante(), [e for e in nuevos if e.nombre == "Enviar"])
        hecho = ejecutor.ejecutar_confirmada(p)
        time.sleep(0.8)
        print(f"2. sí -> {hecho.hechas[-1].resultado} {hecho.hechas[-1].detalle!r}; adelante ahora: {leer_ventana_de_adelante()}; clics={enviados()}")

        # 3. Otro sí con la misma confirmación: no se toca.
        hecho = ejecutor.ejecutar_confirmada(p)
        time.sleep(0.6)
        print(f"3. segundo sí -> {hecho.hechas[-1].resultado}; clics={enviados()}")

        # 4. Se pregunta de nuevo y la ventana se mueve antes del sí: no se toca.
        escala, elementos, boton = preparar()
        p = ejecutor.ejecutar([Accion("clic", f"#{boton.numero}")], elementos, escala, confirmar={0: "¿Le mando a Prueba Uno?"}).confirmacion
        print(f"4. pregunta del modelo: {p.pregunta!r}")
        r = wintypes.RECT()
        user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(r))
        user32.SetWindowPos(wintypes.HWND(hwnd), None, r.left + 250, r.top + 60, 0, 0, 0x0001 | 0x0004 | 0x0010)
        time.sleep(0.5)
        hecho = ejecutor.ejecutar_confirmada(p)
        time.sleep(0.6)
        print(f"4. sí con la ventana movida -> {hecho.hechas[-1].resultado} {hecho.mensaje_de_error!r}; clics={enviados()}")
    finally:
        proceso.terminate()
        try:
            proceso.wait(5)
        except subprocess.TimeoutExpired:
            proceso.kill()


if __name__ == "__main__":
    main()
