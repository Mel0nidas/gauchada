"""Prueba real de buscar en internet (T10).

Uso (desde la raíz, con el entorno virtual):
    .venv\\Scripts\\python.exe prueba\\buscar_punta_a_punta.py            (abre UNA búsqueda de verdad)
    .venv\\Scripts\\python.exe prueba\\buscar_punta_a_punta.py claude     (3 pedidos reales, sin abrir nada)

Sin argumento: por el camino real del ejecutor abre "pronóstico del tiempo" en el navegador
predeterminado. Queda una pestaña abierta: la prueba no la cierra.

Con "claude": manda tres pedidos reales a Claude (gasta cupo y la captura viaja a
Anthropic) y muestra qué contestó y qué se habría abierto. No abre el navegador ni
programas: el abridor y el lanzador son de mentira.
"""

import sys
import time
from urllib.parse import parse_qs, urlsplit

from PySide6.QtWidgets import QApplication

from gauchada.acciones import Accion, Ejecutor
from gauchada.captura import sacar_captura
from gauchada.motor import MotorClaudeCode
from gauchada.pedido import atender_pedido
from gauchada.programas import MotorConProgramas, Programas


class Anotador:
    def __init__(self):
        self.cosas = []

    def __call__(self, cosa):
        self.cosas.append(cosa)


class MotorQueAnota:
    def __init__(self, motor):
        self.motor = motor
        self.crudo = ""
        self.segundos = 0.0

    def responder(self, pedido, ruta):
        inicio = time.perf_counter()
        try:
            self.crudo = self.motor.responder(pedido, ruta)
        finally:
            self.segundos = time.perf_counter() - inicio
        return self.crudo

    def __getattr__(self, nombre):
        return getattr(self.motor, nombre)


def de_verdad() -> None:
    ejecutor = Ejecutor(Programas(leer_catalogo=lambda: []))
    t = time.perf_counter()
    informe = ejecutor.ejecutar([Accion("buscar", "pronóstico del tiempo")])
    print(f"buscar: {informe.hechas[-1].resultado} ({time.perf_counter() - t:.2f} s) error={informe.mensaje_de_error}")


def con_claude() -> None:
    programas = Programas()
    busquedas, lanzados = Anotador(), Anotador()
    ejecutor = Ejecutor(programas, lanzar=lanzados, traer=lambda h: True, abrir_busqueda=busquedas)
    pedidos = [
        "buscame el horario de la farmasia de turno",
        "fijate en internet una receta de empanadas salteñas",
        "entrá a internet",  # tiene que abrir el navegador, no buscar
    ]
    for pedido in pedidos:
        busquedas.cosas.clear()
        lanzados.cosas.clear()
        base = MotorQueAnota(MotorClaudeCode())
        t = time.perf_counter()
        resultado = atender_pedido(pedido, MotorConProgramas(base, programas), sacar_captura, ejecutor=ejecutor)
        print(f"\npedido: {pedido}")
        print(f"respuesta cruda:\n{base.crudo}")
        print(f"se muestra: {resultado.texto}")
        print(f"segundos: claude {base.segundos:.2f}, total {time.perf_counter() - t:.2f}")
        for d in busquedas.cosas:
            print(f"se habría buscado: {parse_qs(urlsplit(d).query)['q'][0]!r}  ({d})")
        for p in lanzados.cosas:
            print(f"se habría abierto: {p.nombre}")


def main() -> None:
    app = QApplication([])  # noqa: F841  (DPI por monitor, como la app)
    if len(sys.argv) > 1 and sys.argv[1] == "claude":
        con_claude()
    else:
        de_verdad()


if __name__ == "__main__":
    main()
