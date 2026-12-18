"""Prueba real de T12 con Claude, SIN clics: el clic queda apagado (sin GAUCHADA_CLIC).

Abre un Bloc de notas propio, lo pone adelante y manda pedidos de verdad. Muestra qué
contestó el modelo y qué haría el asistente: con el clic apagado, avisa y marca.
Cierra solo el Bloc de notas que abrió (por PID).

    python prueba\\clic_claude.py ["pedido" ...]

Gasta cupo del plan y la captura viaja a Anthropic. La captura se borra al terminar.
"""

import os
import subprocess
import sys
import time

os.environ.pop("GAUCHADA_CLIC", None)  # apagado, como viene por defecto

from PySide6.QtWidgets import QApplication  # noqa: E402

from gauchada import _ventanas_windows  # noqa: E402
from gauchada.acciones import Ejecutor  # noqa: E402
from gauchada.captura import sacar_captura  # noqa: E402
from gauchada.clic import Clicador  # noqa: E402
from gauchada.elementos import leer_pantalla  # noqa: E402
from gauchada.motor import MotorClaudeCode  # noqa: E402
from gauchada.pedido import atender_pedido  # noqa: E402
from gauchada.programas import Programas, armar_catalogo  # noqa: E402

sys.path.insert(0, os.path.dirname(__file__))
from clic_punta_a_punta import _ventanas_de_bloc, pid_de  # noqa: E402
os.environ.pop("GAUCHADA_CLIC", None)  # importar la otra prueba lo prende: acá queda apagado


class NoTocar:
    def __getattr__(self, nombre):
        raise AssertionError(f"con el clic apagado no se toca Windows ({nombre})")


class MotorQueAnota:
    def __init__(self, motor):
        self.motor, self.crudo, self.segundos = motor, "", 0.0

    def responder(self, pedido, ruta):
        t0 = time.perf_counter()
        self.crudo = self.motor.responder(pedido, ruta)
        self.segundos = time.perf_counter() - t0
        return self.crudo


def main() -> None:
    assert "GAUCHADA_CLIC" not in os.environ
    pedidos = [a for a in sys.argv[1:]] or ["abrí el menú Archivo", "marcame dónde está el menú Archivo"]
    QApplication([])  # DPI por monitor, como la app
    antes = {pid_de(h) for h in _ventanas_de_bloc()}
    subprocess.Popen(["notepad.exe"])
    ventana = None
    fin = time.monotonic() + 10
    while ventana is None and time.monotonic() < fin:
        time.sleep(0.3)
        nuevas = [h for h in _ventanas_de_bloc() if pid_de(h) not in antes]
        ventana = nuevas[0] if nuevas else None
    if ventana is None:
        print("No apareció el Bloc de notas")
        return
    pid = pid_de(ventana)
    try:
        programas = Programas(leer_catalogo=lambda: armar_catalogo([], []), listar=lambda: [], navegador=lambda: ("", ""), existe=lambda h: False)
        ejecutor = Ejecutor(programas, clicador=Clicador(sistema=NoTocar(), leer=lambda e: [], dormir=lambda s: None))
        for pedido in pedidos:
            time.sleep(1.0)
            print(f"Bloc adelante: {_ventanas_windows.traer_adelante(ventana)}")
            time.sleep(0.5)
            motor = MotorQueAnota(MotorClaudeCode())
            resultado = atender_pedido(pedido, motor, sacar_captura, leer_pantalla, ejecutor)
            print(f"\n=== {pedido!r} ({motor.segundos:.1f} s)")
            print("Claude:", motor.crudo.strip().replace("\n", " | "))
            print("Texto:", resultado.texto)
            print("Acciones:", resultado.acciones)
            print("Marcas:", [(m.forma.value, round(m.x), round(m.y), round(m.ancho), round(m.alto), m.etiqueta) for m in resultado.marcas])
            elegido = [e for e in resultado.elementos if any(f"#{e.numero}" in a for a in resultado.acciones)]
            print("Elemento:", [(e.numero, e.tipo, e.nombre) for e in elegido])
    finally:
        try:
            os.kill(pid, 15)
            print(f"\nBloc de notas cerrado (PID {pid})")
        except OSError as e:
            print(f"No se pudo cerrar el Bloc de notas: {e}")


if __name__ == "__main__":
    main()
