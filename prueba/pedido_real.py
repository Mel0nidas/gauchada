"""Corre pedidos de verdad con el asistente entero (pantalla, Claude y acciones reales).

Uso: python prueba/pedido_real.py [--prender-clic] "pedido 1" "pedido 2" ...
No contesta confirmaciones: si el asistente pregunta Sí o No, lo muestra y corta.
"""
import logging
import sys
import time
from dataclasses import replace

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from gauchada import configuracion
from gauchada.acciones import Ejecutor
from gauchada.activacion import Estado
from gauchada.motor import MotorClaudeCode
from gauchada.notas import MotorConNotas
from gauchada.programas import MotorConProgramas, Programas
from gauchada.ventana import Asistente

args = sys.argv[1:]
if "--prender-clic" in args:
    args.remove("--prender-clic")
    configuracion.guardar(replace(configuracion.cargar(), puede_actuar=True))
print("clic y escritura:", "prendido" if configuracion.cargar().puede_actuar else "apagado")
if not args:
    sys.exit(0)
logging.basicConfig(level=logging.INFO, format="   %(asctime)s %(name)s: %(message)s", datefmt="%H:%M:%S", stream=sys.stdout)
logging.getLogger("comtypes").setLevel(logging.WARNING)
logging.getLogger("gauchada.pedido").setLevel(logging.DEBUG)
logging.getLogger("gauchada.freno").setLevel(logging.DEBUG)
app = QApplication(sys.argv)
from gauchada import iniciador

print("pantalla:", iniciador.elegir_pantalla(sys.argv[1:], preguntar=lambda pantallas, anterior: anterior))
args = [x for x in args if not x.startswith("--pantalla")]
programas = Programas()
programas.precargar()
a = Asistente(MotorConNotas(MotorConProgramas(MotorClaudeCode(), programas)), Ejecutor(programas))
a.voz.empezo_activacion = lambda: None  # sin micrófono: los pedidos van escritos
a.voz.sincronizar = lambda: None
a.mostrar()
pendientes = list(args)
estado = {"desde": None, "fin": time.monotonic() + 150 * len(args)}


def paso():
    if time.monotonic() > estado["fin"]:
        print("== se acabó el tiempo"); app.quit(); return
    if not a.activacion.activa:
        a._tocar_boton()
        estado["hablando"] = time.monotonic()  # la persona tarda un par de segundos en decir el pedido
        return
    if a.confirmaciones.pendiente is not None:
        print("== PREGUNTA SÍ/NO:", a.panel.mensaje.text().replace("\n", " | ")); app.quit(); return
    if a.activacion.estado is not Estado.ESCUCHANDO:
        return
    if estado["desde"] is not None:
        if time.monotonic() - estado["quieto"] < 4.0:  # por si mira de nuevo solo
            return
        print(f"== RESPUESTA ({time.monotonic() - estado['desde'] - 4.0:.1f} s):", a.panel.mensaje.text().replace("\n", " | "))
        estado["desde"] = None
    if not pendientes:
        app.quit(); return
    if time.monotonic() - estado.get("hablando", 0) < 2.5:
        return
    pedido = pendientes.pop(0)
    print("== PEDIDO:", pedido)
    estado["desde"] = estado["quieto"] = time.monotonic()
    a._mandar_pedido(pedido)


def vigilar():
    if a.activacion.estado is Estado.TRABAJANDO:
        estado["quieto"] = time.monotonic()


reloj = QTimer(); reloj.timeout.connect(paso); reloj.start(300)
reloj2 = QTimer(); reloj2.timeout.connect(vigilar); reloj2.start(100)
QTimer.singleShot(3000, lambda: None)
app.exec()
