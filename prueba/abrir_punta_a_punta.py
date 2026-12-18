"""Prueba real de abrir programas (T09).

Uso (desde la raíz, con el entorno virtual):
    .venv\\Scripts\\python.exe prueba\\abrir_punta_a_punta.py            (sin Claude)
    .venv\\Scripts\\python.exe prueba\\abrir_punta_a_punta.py claude     (+ 3 pedidos reales)

Sin Claude: arma el catálogo real (muestra solo cuántos programas y cuánto tardó), abre la
Calculadora y el Bloc de notas por el camino real del ejecutor, los vuelve a pedir para
comprobar que los trae adelante en vez de abrir otro (también minimizados), y cierra solo
las ventanas que abrió.

Con "claude": además, "abrime la calculadora", "abrime el Fotochop 3000" y el primero sin
la lista de programas, para medir cuánto suma la lista. Gasta cupo y la captura viaja a
Anthropic. Las capturas se borran al terminar.
"""

import ctypes
import sys
import time

from PySide6.QtWidgets import QApplication

from gauchada.acciones import Accion, Ejecutor
from gauchada.captura import sacar_captura
from gauchada.motor import MotorClaudeCode
from gauchada.pedido import atender_pedido
from gauchada.programas import MotorConProgramas, Programas, listar_ventanas, normalizar, ventana_de

WM_CLOSE = 0x0010
SW_MINIMIZE = 6
user32 = ctypes.windll.user32


def buscar_programa(catalogo, *nombres):
    claves = {normalizar(n) for n in nombres}
    return next((p for p in catalogo if normalizar(p.nombre) in claves), None)


def esperar_ventana(programa, segundos=10.0):
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        v = ventana_de(programa, listar_ventanas())
        if v is not None:
            return v
        time.sleep(0.3)
    return None


def de_programa(programa):
    return [v for v in listar_ventanas() if ventana_de(programa, [v]) is not None]


def cerrar(hwnds):
    for h in hwnds:
        user32.PostMessageW(ctypes.c_void_p(h), WM_CLOSE, 0, 0)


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


def sin_claude(programas, ejecutor, abiertas):
    inicio = time.perf_counter()
    catalogo = programas.catalogo()
    print(f"catálogo: {len(catalogo)} programas en {time.perf_counter() - inicio:.2f} s")
    inicio = time.perf_counter()
    lista = programas.texto_para_el_pedido()
    print(f"lista para el pedido: {len(lista)} caracteres, {time.perf_counter() - inicio:.3f} s")

    for nombres in (("Calculadora", "Calculator"), ("Bloc de notas", "Notepad")):
        programa = buscar_programa(catalogo, *nombres)
        if programa is None:
            print(f"NO ESTÁ EN EL CATÁLOGO: {nombres}")
            continue
        antes = {v.hwnd for v in de_programa(programa)}
        if antes:
            print(f"{programa.nombre}: ya había {len(antes)} ventana(s) abierta(s); se prueba igual")
        t = time.perf_counter()
        informe = ejecutor.ejecutar([Accion("abrir", programa.nombre)])
        print(f"abrir {programa.nombre!r}: {informe.hechas[-1].resultado} ({time.perf_counter() - t:.2f} s)"
              f" error={informe.mensaje_de_error}")
        v = esperar_ventana(programa)
        nuevas = {x.hwnd for x in de_programa(programa)} - antes
        abiertas.extend(nuevas)
        print(f"  ventana: {'sí' if v else 'NO'}; nuevas: {len(nuevas)}")
        time.sleep(1.0)
        # Segunda vez: tiene que traerla, no abrir otra.
        cuantas = len(de_programa(programa))
        informe = ejecutor.ejecutar([Accion("abrir", programa.nombre)])
        time.sleep(1.5)
        print(f"  otra vez: {informe.hechas[-1].resultado}; ventanas antes {cuantas}, después {len(de_programa(programa))};"
              f" adelante: {user32.GetForegroundWindow() == informe_hwnd(informe)}")
        # Minimizada: la tiene que restaurar.
        if v is not None:
            user32.ShowWindow(ctypes.c_void_p(v.hwnd), SW_MINIMIZE)
            time.sleep(1.0)
            informe = ejecutor.ejecutar([Accion("abrir", programa.nombre)])
            time.sleep(1.0)
            print(f"  minimizada: {informe.hechas[-1].resultado}; restaurada: {not user32.IsIconic(ctypes.c_void_p(v.hwnd))};"
                  f" ventanas: {len(de_programa(programa))}")


def informe_hwnd(informe):
    for v in listar_ventanas():
        if v.titulo == informe.hechas[-1].detalle:
            return v.hwnd
    return None


def con_claude(programas, ejecutor, abiertas):
    calculadora = buscar_programa(programas.catalogo(), "Calculadora", "Calculator")
    antes = {v.hwnd for v in de_programa(calculadora)} if calculadora else set()
    casos = [
        ("abrime la calculadora", True),
        ("abrime el Fotochop 3000", True),
        ("abrime la calculadora", False),  # sin la lista: solo para medir el tiempo
    ]
    for pedido, con_lista in casos:
        base = MotorQueAnota(MotorClaudeCode())
        motor = MotorConProgramas(base, programas) if con_lista else base
        t = time.perf_counter()
        resultado = atender_pedido(pedido, motor, sacar_captura, ejecutor=ejecutor if con_lista else None)
        total = time.perf_counter() - t
        print(f"\npedido: {pedido} ({'con' if con_lista else 'SIN'} lista)")
        print(f"respuesta cruda:\n{base.crudo}")
        print(f"se muestra: {resultado.texto}")
        print(f"segundos: claude {base.segundos:.2f}, total {total:.2f}")
        if con_lista and ejecutor.registro:
            print(f"última acción: {ejecutor.registro[-1].accion} -> {ejecutor.registro[-1].resultado}")
        time.sleep(2.0)
    if calculadora:
        esperar_ventana(calculadora, 5)
        abiertas.extend({v.hwnd for v in de_programa(calculadora)} - antes)


def main() -> None:
    app = QApplication([])  # noqa: F841  (DPI por monitor, como la app)
    programas = Programas()
    ejecutor = Ejecutor(programas)
    abiertas: list[int] = []
    try:
        sin_claude(programas, ejecutor, abiertas)
        if len(sys.argv) > 1 and sys.argv[1] == "claude":
            cerrar(abiertas)
            time.sleep(1.5)
            abiertas.clear()
            con_claude(programas, ejecutor, abiertas)
    finally:
        time.sleep(1.0)
        cerrar(abiertas)
        print(f"\ncerradas {len(abiertas)} ventana(s) que abrió la prueba")


if __name__ == "__main__":
    main()
