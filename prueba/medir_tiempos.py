"""Mide dónde se va el tiempo de un pedido real (una o dos llamadas a Claude)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from gauchada import contrasenas, plata
from gauchada.captura import activar_dpi, sacar_captura
from gauchada.elementos import agregar_elementos, leer_pantalla
from gauchada.marcas import medir_captura
from gauchada.motor import MotorClaudeCode

activar_dpi()
pedido = sys.argv[1] if len(sys.argv) > 1 else "Marcame el botón de inicio de Windows"
t = time.perf_counter


def paso(nombre, desde):
    print(f"  {nombre:<28}{t() - desde:6.2f} s")


carpeta = Path(tempfile.mkdtemp(prefix="gauchada-medir-"))
total = t()
a = t(); ruta = sacar_captura(carpeta / "pantalla.jpg"); paso("captura", a)
print("     tamaño", os.path.getsize(ruta) // 1024, "KB")
a = t(); escala = medir_captura(ruta); paso("medir", a)
a = t(); elementos = leer_pantalla(escala); paso("leer elementos", a)
print("     elementos", len(elementos))
a = t(); contrasenas.tapar_elementos_en_archivo(ruta, elementos, escala); paso("tapar claves", a)
a = t(); veredicto = plata.Guardia().mirar(elementos); paso("mirar si es banco", a)
texto = plata.agregar_aviso(agregar_elementos(pedido, elementos, escala), veredicto)
print("     pedido", len(texto), "caracteres")
motor = MotorClaudeCode()
motor.precalentar()  # en la app esto pasa al tocar la píldora, mientras la persona habla
time.sleep(2.0)
total += 2.0  # esos 2 s no los espera la persona: son los que tarda en decir el pedido
a = t()
respuesta = motor.responder(texto, ruta)
paso("claude (precalentado)", a)
print("     respuesta:", respuesta[:200].replace("\n", " | "))
motor.cerrar()
paso("TOTAL", total)
shutil.rmtree(carpeta, ignore_errors=True)
