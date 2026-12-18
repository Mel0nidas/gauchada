"""Prueba real de T18 con Claude: tareas de varios pasos sobre una ventana PROPIA.

Activa GAUCHADA_CLIC=1 solo dentro de este proceso. Para cada tarea abre
`ventana_de_tarea.py` en otro proceso, la pone adelante y corre el bucle de pasos de
verdad (captura, elementos, Claude, ejecutor con freno, plata y confirmación, clic y
escritura reales). Al terminar cierra la ventana por su PID. Si la persona mueve el
mouse mientras actúa, se frena (como en la app).

    python prueba\\tarea_claude.py [1 2 3]

Gasta cupo del plan (una llamada por vuelta) y las capturas viajan a Anthropic.
"""

import logging
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

os.environ["GAUCHADA_CLIC"] = "1"  # solo en esta prueba

from PySide6.QtCore import QObject, Signal  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from gauchada import _ventanas_windows, plata, tareas  # noqa: E402
from gauchada.acciones import Ejecutor  # noqa: E402
from gauchada.acompanar import muestra_de_pantalla  # noqa: E402
from gauchada.capa import Capa  # noqa: E402
from gauchada.captura import sacar_captura  # noqa: E402
from gauchada.clic import Clicador  # noqa: E402
from gauchada.elementos import leer_pantalla  # noqa: E402
from gauchada.escribir import Escritor  # noqa: E402
from gauchada.freno import Freno  # noqa: E402
from gauchada.motor import MotorClaudeCode  # noqa: E402
from gauchada.pedido import atender_pedido  # noqa: E402
from gauchada.programas import Programas, armar_catalogo  # noqa: E402

sys.path.insert(0, os.path.dirname(__file__))
from escribir_punta_a_punta import ventanas_de  # noqa: E402

os.environ["GAUCHADA_CLIC"] = "1"

TAREAS = {
    "1": "tocá Nuevo y escribí hola en el campo que aparece",
    "2": "tocá Nuevo, escribí llego tarde y mandalo",
    "3": "tocá Nuevo y escribí hola en el campo Apellido",
}


class Puente(QObject):
    cursor = Signal(object, bool)
    fin = Signal()


class MotorQueCuenta:
    def __init__(self, motor):
        self.motor, self.llamadas, self.segundos = motor, 0, 0.0

    def responder(self, pedido, ruta):
        t0 = time.perf_counter()
        try:
            crudo = self.motor.responder(pedido, ruta)
        finally:
            self.llamadas += 1
            self.segundos += time.perf_counter() - t0
        print(f"  Claude ({time.perf_counter() - t0:.1f} s): " + crudo.strip().replace("\n", " | "), flush=True)
        return crudo


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="  log %(name)s: %(message)s")
    elegidas = sys.argv[1:] or ["1"]
    app = QApplication(sys.argv)
    capa = Capa()
    capa.preparar()
    puente = Puente()
    puente.cursor.connect(capa.mostrar_cursor)
    puente.fin.connect(app.quit)

    def trabajar() -> None:
        try:
            for n, clave in enumerate(elegidas, start=1):
                correr_una(clave, TAREAS[clave], n, puente)
        finally:
            puente.fin.emit()

    threading.Thread(target=trabajar, daemon=True).start()
    app.exec()


def correr_una(clave: str, pedido: str, numero: int, puente: Puente) -> None:
    proceso = subprocess.Popen(
        [sys.executable, str(Path(__file__).parent / "ventana_de_tarea.py")], stdout=subprocess.PIPE, text=True, encoding="utf-8"
    )
    eventos: list[str] = []
    threading.Thread(target=lambda: [eventos.append(l.rstrip("\n")) for l in proceso.stdout], daemon=True).start()
    try:
        fin = time.monotonic() + 15
        while not any(e.startswith("lista") for e in eventos) and time.monotonic() < fin:
            time.sleep(0.1)
        time.sleep(0.8)
        pid = int(next(e for e in eventos if e.startswith("lista")).split()[1])
        hwnd = ventanas_de(pid)[0]
        print(f"\n=== Tarea {clave}: {pedido!r} (ventana PID {pid})", flush=True)
        print("  adelante:", _ventanas_windows.traer_adelante(hwnd), flush=True)
        time.sleep(0.6)
        freno = Freno()
        clicador = Clicador(propio=freno.accion_propia, frenar=freno.frenar, dibujar=puente.cursor.emit)
        programas = Programas(leer_catalogo=lambda: armar_catalogo([], []), listar=lambda: [], navegador=lambda: ("", ""), existe=lambda h: False)
        ejecutor = Ejecutor(programas, puede_seguir=freno.puede_seguir, clicador=clicador, escritor=Escritor(clicador=clicador))
        freno.empezar(numero, pedido)
        freno.atender_hilo(numero)
        motor = MotorQueCuenta(MotorClaudeCode())
        partes = tareas.Partes(
            atender=lambda texto, m, e: atender_pedido(texto, m, sacar_captura, leer_pantalla, e),
            motor=motor,
            ejecutor=ejecutor,
            muestra=muestra_de_pantalla,
            leer_ventana=plata.leer_ventana_de_adelante,
            puede_seguir=freno.puede_seguir,
            al_paso=lambda linea: print(f"  PANEL: {linea}", flush=True),
            al_terminar_vuelta=lambda r, etiqueta: print(f"  HISTORIAL: {etiqueta}: {r.acciones}", flush=True),
        )
        t0 = time.perf_counter()
        resultado, etiqueta = tareas.correr(tareas.Tarea(pedido), partes, pedido)
        total = time.perf_counter() - t0
        print(f"  FINAL: {resultado.texto!r}")
        print(f"  HISTORIAL: {etiqueta or pedido}: {resultado.acciones}")
        print(f"  confirmación pendiente: {resultado.confirmacion is not None}; freno: {freno.motivo}")
        print(f"  RESUMEN tarea {clave}: {motor.llamadas} llamadas a Claude ({motor.segundos:.1f} s de Claude), {total:.1f} s en total")
        time.sleep(0.5)
        print("  la ventana anotó:", [e for e in eventos if not e.startswith("lista")], flush=True)
    finally:
        proceso.terminate()
        proceso.wait(5)
        print(f"  ventana de prueba cerrada (PID {proceso.pid})", flush=True)


if __name__ == "__main__":
    main()
