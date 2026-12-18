"""Prueba real de T19 con Claude: una tarea corregida en el medio, sobre una ventana PROPIA.

Usa el asistente entero (ventana.Asistente: panel, freno real, ejecutor con clic y escritura
reales, historial), sin micrófono: la corrección entra por el mismo camino que la voz
(`_oir_trabajando`) o, en la 2, escrita en la caja después de que el teclado frenó la tarea.
Activa GAUCHADA_CLIC=1 solo dentro de este proceso y usa un LOCALAPPDATA propio. Abre
`ventana_de_tarea.py` en otro proceso y la cierra por su PID. No abre programas ni el
navegador (abrir y buscar están anulados acá).

    python prueba\\correccion_claude.py [1 2]

1. "tocá Nuevo y escribí hola en el campo que aparece"; mientras piensa el paso 2, se le
   dice "no, escribí chau en vez de hola".
2. Lo mismo, pero frenada como cuando la persona toca el teclado y corregida por escrito:
   "no, mejor escribí buen día".

La segunda llamada a Claude de cada tarea (la que la corrección corta) no se hace: el
motor de la prueba espera a que la corrección la cancele. Gasta cupo del plan.
"""

import logging
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

os.environ["GAUCHADA_CLIC"] = "1"  # solo en esta prueba
os.environ["LOCALAPPDATA"] = str(Path(tempfile.gettempdir()) / "gauchada-t19-prueba-real")

from PySide6.QtCore import QObject, Qt, Signal  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from gauchada import _ventanas_windows  # noqa: E402
from gauchada.acciones import Ejecutor  # noqa: E402
from gauchada.activacion import Estado  # noqa: E402
from gauchada.motor import ErrorDelMotor, MotorClaudeCode, TipoDeError  # noqa: E402
from gauchada.programas import Programas, armar_catalogo  # noqa: E402
from gauchada import ventana  # noqa: E402

sys.path.insert(0, os.path.dirname(__file__))
from escribir_punta_a_punta import ventanas_de  # noqa: E402

os.environ["GAUCHADA_CLIC"] = "1"

PEDIDO = "tocá Nuevo y escribí hola en el campo que aparece"
TAREAS = {
    "1": ("voz", "no, escribí chau en vez de hola"),
    "2": ("escrito", "no, mejor escribí buen día"),
}


class Puente(QObject):
    hacer = Signal(object)


class MotorDePrueba:
    """Claude de verdad, salvo la llamada `cortar`: ahí avisa y espera a que la corrección la cancele."""

    def __init__(self, cortar: int = 2):
        self.motor = MotorClaudeCode()
        self.cortar = cortar
        self.llamadas = 0  # las que fueron a Claude
        self.pedidos = 0
        self.segundos = 0.0
        self.llego_al_corte = threading.Event()
        self.cancelado = threading.Event()

    def responder(self, pedido, ruta):
        self.pedidos += 1
        if self.pedidos == self.cortar:
            self.llego_al_corte.set()
            self.cancelado.wait(30)
            print("  (la llamada que se cortó no fue a Claude)", flush=True)
            raise ErrorDelMotor(TipoDeError.FALLA, "cancelado por la corrección")
        if "La persona corrigió" in pedido:
            linea = next(l for l in pedido.splitlines() if l.startswith("La persona corrigió"))
            print(f"  AL MODELO: {linea}", flush=True)
        t0 = time.perf_counter()
        try:
            crudo = self.motor.responder(pedido, ruta)
        finally:
            self.llamadas += 1
            self.segundos += time.perf_counter() - t0
        print(f"  Claude ({time.perf_counter() - t0:.1f} s): " + crudo.strip().replace("\n", " | "), flush=True)
        return crudo

    def cancelar(self):
        self.cancelado.set()
        self.motor.cancelar()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="  log %(name)s: %(message)s")
    elegidas = sys.argv[1:] or ["1"]
    app = QApplication(sys.argv)
    puente = Puente()
    puente.hacer.connect(lambda f: f(), Qt.QueuedConnection)

    def en_la_ventana(f, esperar=True):
        hecho = threading.Event()
        caja = {}

        def correr():
            try:
                caja["r"] = f()
            finally:
                hecho.set()

        puente.hacer.emit(correr)
        if esperar:
            hecho.wait(10)
        return caja.get("r")

    def trabajar() -> None:
        try:
            for clave in elegidas:
                correr_una(clave, en_la_ventana)
        finally:
            en_la_ventana(app.quit, esperar=False)

    threading.Thread(target=trabajar, daemon=True).start()
    app.exec()


def correr_una(clave: str, en_la_ventana) -> None:
    como, correccion = TAREAS[clave]
    proceso = subprocess.Popen(
        [sys.executable, str(Path(__file__).parent / "ventana_de_tarea.py")], stdout=subprocess.PIPE, text=True, encoding="utf-8"
    )
    eventos: list[str] = []
    threading.Thread(target=lambda: [eventos.append(l.rstrip("\n")) for l in proceso.stdout], daemon=True).start()
    asistente = None
    try:
        fin = time.monotonic() + 15
        while not any(e.startswith("lista") for e in eventos) and time.monotonic() < fin:
            time.sleep(0.1)
        time.sleep(0.8)
        pid = int(next(e for e in eventos if e.startswith("lista")).split()[1])
        hwnd = ventanas_de(pid)[0]
        print(f"\n=== Tarea {clave} ({como}): {PEDIDO!r} → corrección {correccion!r} (ventana PID {pid})", flush=True)

        def nada(*_a, **_k):
            raise OSError("en esta prueba no se abre nada")

        programas = Programas(leer_catalogo=lambda: armar_catalogo([], []), listar=lambda: [], navegador=lambda: ("", ""), existe=lambda h: False)
        ejecutor = Ejecutor(programas, lanzar=nada, traer=lambda h: False, abrir_busqueda=nada)
        motor = MotorDePrueba()

        def armar():
            a = ventana.Asistente(motor, ejecutor)
            a.voz.cargar = lambda: None  # sin micrófono ni modelo de voz
            a._aviso_visto = True
            a.avisador.paso.connect(lambda _n, linea: print(f"  PANEL paso: {linea}", flush=True))
            a.mostrar()
            a._tocar_boton()
            return a

        asistente = en_la_ventana(armar)
        time.sleep(0.5)
        print("  adelante:", _ventanas_windows.traer_adelante(hwnd), flush=True)
        time.sleep(0.6)
        t0 = time.perf_counter()
        en_la_ventana(lambda: asistente._mandar_pedido(PEDIDO))
        if not motor.llego_al_corte.wait(90):
            print("  NO llegó al paso 2: la tarea terminó antes", flush=True)
        else:
            time.sleep(0.3)
            if como == "voz":
                en_la_ventana(lambda: asistente._oir_trabajando(correccion))
            else:
                en_la_ventana(lambda: asistente._frenar("mouse o teclado"))  # empezó a escribir en la caja
                print(f"  PANEL tras frenar: {asistente.panel.mensaje.text()!r}", flush=True)
                time.sleep(1.0)
                en_la_ventana(lambda: asistente._mandar_pedido(correccion))
            print(f"  PANEL línea: {asistente.panel.linea_de_paso.text()!r}", flush=True)
        fin = time.monotonic() + 120
        while time.monotonic() < fin:
            time.sleep(0.3)
            if en_la_ventana(lambda: asistente.activacion.estado) is Estado.ESCUCHANDO and motor.cancelado.is_set():
                break
        time.sleep(0.5)
        print(f"  FINAL: {en_la_ventana(lambda: asistente.panel.mensaje.text())!r}")
        print(f"  freno: {asistente.freno.motivo}; confirmación pendiente: {asistente.confirmaciones.pendiente is not None}")
        for _dia, entradas in asistente.historial.leer():
            for e in reversed(entradas):
                print(f"  HISTORIAL: {e.pedido} | {e.mensaje} | {e.acciones}")
        print(f"  RESUMEN tarea {clave}: {motor.llamadas} llamadas a Claude ({motor.segundos:.1f} s de Claude), {time.perf_counter() - t0:.1f} s en total")
        print("  la ventana anotó:", [e for e in eventos if not e.startswith("lista")], flush=True)
    finally:
        if asistente is not None:
            def cerrar():
                asistente._apagar(asistente.activacion.apagar())
                asistente.historial.borrar_todo()
                for w in (asistente.boton, asistente.panel, asistente.capa):
                    w.close()

            en_la_ventana(cerrar)
        proceso.terminate()
        proceso.wait(5)
        print(f"  ventana de prueba cerrada (PID {proceso.pid})", flush=True)


if __name__ == "__main__":
    main()
