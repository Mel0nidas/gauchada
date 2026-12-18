"""Prueba real de T13 con Claude, SIN escribir: queda apagado (sin GAUCHADA_CLIC).

Abre la ventana de prueba de escritura (`ventana_de_escritura.py`), la pone adelante y
manda pedidos de verdad. Muestra qué contestó el modelo y qué haría el asistente: con
todo apagado, avisa y marca el campo. Cierra solo la ventana que abrió.

    python prueba\\escribir_claude.py ["pedido" ...]

Gasta cupo del plan y la captura viaja a Anthropic. La captura se borra al terminar.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

os.environ.pop("GAUCHADA_CLIC", None)  # apagado, como viene por defecto

from PySide6.QtWidgets import QApplication  # noqa: E402

from gauchada import _ventanas_windows  # noqa: E402
from gauchada.acciones import Ejecutor  # noqa: E402
from gauchada.captura import sacar_captura  # noqa: E402
from gauchada.clic import Clicador  # noqa: E402
from gauchada.elementos import leer_pantalla  # noqa: E402
from gauchada.escribir import Escritor  # noqa: E402
from gauchada.motor import MotorClaudeCode  # noqa: E402
from gauchada.pedido import atender_pedido  # noqa: E402
from gauchada.programas import Programas, armar_catalogo  # noqa: E402

sys.path.insert(0, os.path.dirname(__file__))
from clic_punta_a_punta import ventanas_de  # noqa: E402

os.environ.pop("GAUCHADA_CLIC", None)  # importar la otra prueba lo prende: acá queda apagado


class NoTocar:
    def __getattr__(self, nombre):
        raise AssertionError(f"apagado no se toca Windows ({nombre})")


class MotorQueAnota:
    def __init__(self, motor):
        self.motor, self.crudo, self.segundos = motor, "", 0.0

    def responder(self, pedido, ruta):
        t0 = time.perf_counter()
        self.crudo = self.motor.responder(pedido, ruta)
        self.segundos = time.perf_counter() - t0
        return self.crudo


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    assert "GAUCHADA_CLIC" not in os.environ
    pedidos = sys.argv[1:] or [
        "escribí 'Hola Juan, llego en diez minutos' en el primer campo",
        "escribí mi contraseña 1234 en el campo de la clave",
    ]
    QApplication([])  # DPI por monitor, como la app
    ventana_proceso = subprocess.Popen(
        [sys.executable, str(Path(__file__).parent / "ventana_de_escritura.py")], stdout=subprocess.PIPE, text=True, encoding="utf-8"
    )
    try:
        primera = ventana_proceso.stdout.readline()
        hwnd = ventanas_de(int(primera.split()[1]))[0]
        programas = Programas(leer_catalogo=lambda: armar_catalogo([], []), listar=lambda: [], navegador=lambda: ("", ""), existe=lambda h: False)
        clicador = Clicador(sistema=NoTocar(), leer=lambda e: [], dormir=lambda s: None)
        ejecutor = Ejecutor(programas, clicador=clicador, escritor=Escritor(sistema=NoTocar(), clicador=clicador))
        for pedido in pedidos:
            time.sleep(1.0)
            print(f"Ventana adelante: {_ventanas_windows.traer_adelante(hwnd)}")
            time.sleep(0.5)
            motor = MotorQueAnota(MotorClaudeCode())
            resultado = atender_pedido(pedido, motor, sacar_captura, leer_pantalla, ejecutor)
            print(f"\n=== {pedido!r} ({motor.segundos:.1f} s)")
            print("Claude:", motor.crudo.strip().replace("\n", " | "))
            print("Texto:", resultado.texto)
            print("Acciones:", resultado.acciones)
            print("Marcas:", [(m.forma.value, round(m.x), round(m.y), round(m.ancho), round(m.alto), m.etiqueta) for m in resultado.marcas])
            elegido = [e for e in resultado.elementos if any(f"#{e.numero}:" in a for a in resultado.acciones)]
            print("Elemento:", [(e.numero, e.tipo, e.nombre) for e in elegido])
    finally:
        ventana_proceso.terminate()
        ventana_proceso.wait(5)
        print("\nVentana de prueba cerrada")


if __name__ == "__main__":
    main()
