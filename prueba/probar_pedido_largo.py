"""Llama a Claude de verdad con un pedido tan largo como el de una pantalla real (una llamada)."""
import pathlib
import tempfile
import time

from PIL import Image, ImageDraw

from gauchada.motor import MotorClaudeCode

carpeta = pathlib.Path(tempfile.mkdtemp(prefix="gauchada-prueba-"))
captura = carpeta / "captura.png"
imagen = Image.new("RGB", (900, 500), "white")
ImageDraw.Draw(imagen).rectangle((100, 100, 300, 180), fill="#2b6cb0")
ImageDraw.Draw(imagen).text((130, 130), "Aceptar", fill="white")
imagen.save(captura)
relleno = "\n".join(f"#{n} botón «Elemento número {n}» en (10, {n})" for n in range(1, 900))
pedido = f"¿Qué dice el botón azul? Contestá con un mensaje corto.\n\nElementos de relleno, ignoralos:\n{relleno}"
motor = MotorClaudeCode()
print("instrucciones:", len(motor.instrucciones), "caracteres; pedido:", len(pedido), "caracteres")
empezo = time.time()
print(motor.responder(pedido, captura))
print(round(time.time() - empezo, 1), "s")
