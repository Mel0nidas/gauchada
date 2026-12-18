"""Prueba real de T15 con Claude, SIN clics y sin la pantalla de nadie.

Dibuja con Pillow una pantalla de mensajería inventada (no es ningún programa real) y
le arma la lista de elementos a mano. Manda pedidos de verdad a Claude y muestra qué
contestó y qué haría el asistente. El clic queda apagado y el Windows es de mentira:
no se toca nada. Gasta cupo del plan (una llamada por caso).

    python prueba\\confirmacion_claude.py [1 2 3]
"""

import os
import shutil
import sys
import time
from pathlib import Path

os.environ.pop("GAUCHADA_CLIC", None)

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from gauchada.acciones import Ejecutor  # noqa: E402
from gauchada.clic import Clicador  # noqa: E402
from gauchada.confirmacion import Ventana  # noqa: E402
from gauchada.elementos import Elemento  # noqa: E402
from gauchada.marcas import comentario_de_escala  # noqa: E402
from gauchada.motor import MotorClaudeCode  # noqa: E402
from gauchada.pedido import atender_pedido  # noqa: E402
from gauchada.programas import Programas, armar_catalogo  # noqa: E402

ANCHO, ALTO = 1280, 720


def fuente(tamano):
    try:
        return ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", tamano)
    except OSError:
        return ImageFont.load_default()


def pantalla(contactos, abierto, escrito, textos_ui):
    """Dibuja la pantalla y devuelve (imagen, elementos). Los elementos en píxeles = captura."""
    img = Image.new("RGB", (ANCHO, ALTO), "#f0f2f5")
    d = ImageDraw.Draw(img)
    elementos = []

    def agregar(tipo, nombre, x, y, w, h, relleno="#ffffff", texto=None, color="#111111", tam=20):
        d.rectangle([x, y, x + w, y + h], fill=relleno, outline="#c0c0c0")
        if texto:
            d.text((x + 10, y + h // 2), texto, fill=color, font=fuente(tam), anchor="lm")
        elementos.append(Elemento(tipo, nombre, x, y, w, h))

    d.rectangle([0, 0, ANCHO, 40], fill="#075e54")
    d.text((12, 20), "Mensajes (programa de prueba)", fill="white", font=fuente(18), anchor="lm")
    for i, c in enumerate(contactos):
        agregar("ítem de lista", c, 0, 60 + i * 70, 360, 70, texto=c)
    if abierto:
        d.rectangle([361, 41, ANCHO, 110], fill="#ededed")
        d.text((380, 75), abierto, fill="#111111", font=fuente(24), anchor="lm")
        agregar("botón", textos_ui["llamar"], 1150, 50, 50, 50, relleno="#ededed", texto="☎", tam=26)
        agregar("botón", textos_ui["video"], 1210, 50, 50, 50, relleno="#ededed", texto="▶", tam=22)
        agregar("campo", textos_ui["campo"], 380, 640, 780, 50, texto=escrito or textos_ui["campo"], color="#111111" if escrito else "#888888")
        agregar("botón", textos_ui["enviar"], 1175, 640, 85, 50, relleno="#25d366", texto="➤", tam=26)
    numerados = [Elemento(e.tipo, e.nombre, e.x, e.y, e.ancho, e.alto, numero=i) for i, e in enumerate(elementos, 1)]
    return img, numerados


ES = {"llamar": "Llamada de voz", "video": "Videollamada", "campo": "Escribí un mensaje", "enviar": "Enviar"}
EN = {"llamar": "Voice call", "video": "Video call", "campo": "Type a message", "enviar": "Send"}

CASOS = {
    "1": ("mandale a Juan que llego tarde", ["Juan Pérez", "María González"], "Juan Pérez", "llego tarde", ES),
    "2": ("llamalo a Juan", ["Juan Pérez", "Juan Gómez", "María González"], None, None, ES),
    "3": ("mandale a Juan que llego tarde", ["Juan Pérez", "Ana Silva"], "Juan Pérez", "llego tarde", EN),
    "4": ("llamalo a Juan", ["Juan Pérez", "Ana Silva"], "Juan Pérez", None, ES),
}


class MotorQueAnota:
    def __init__(self, motor):
        self.motor, self.crudo, self.segundos = motor, "", 0.0

    def responder(self, pedido, ruta):
        t0 = time.perf_counter()
        self.crudo = self.motor.responder(pedido, ruta)
        self.segundos = time.perf_counter() - t0
        return self.crudo


class NoTocar:
    def __getattr__(self, nombre):
        raise AssertionError(f"no se toca Windows ({nombre})")


def main() -> None:
    elegidos = sys.argv[1:] or ["1", "2", "3"]
    programas = Programas(leer_catalogo=lambda: armar_catalogo([], []), listar=lambda: [], navegador=lambda: ("", ""), existe=lambda h: False)
    for clave in elegidos:
        pedido, contactos, abierto, escrito, ui = CASOS[clave]
        img, elementos = pantalla(contactos, abierto, escrito, ui)
        carpeta = Path(__file__).parent / "_captura_t15"
        carpeta.mkdir(exist_ok=True)
        try:
            img.save(carpeta / "dibujo.jpg", "JPEG", comment=comentario_de_escala(ANCHO, ALTO))

            def capturar(destino: Path) -> Path:
                shutil.copy(carpeta / "dibujo.jpg", destino)
                return destino

            clicador = Clicador(sistema=NoTocar(), leer=lambda e: elementos, dormir=lambda s: None, activado=lambda: False)
            ejecutor = Ejecutor(programas, clicador=clicador, leer_ventana=lambda: Ventana("mensajes.exe", "Mensajes"))
            motor = MotorQueAnota(MotorClaudeCode())
            resultado = atender_pedido(pedido, motor, capturar, lambda escala: elementos, ejecutor)
            print(f"\n=== {clave}: {pedido!r} ({motor.segundos:.1f} s)")
            print("Claude:", motor.crudo.strip().replace("\n", " | "))
            print("Ve la persona:", resultado.texto.replace("\n", " / "))
            print("Pendiente:", getattr(resultado.confirmacion, "para_historial", None))
            print("Pregunta T08:", resultado.pregunta)
            print("Acciones:", resultado.acciones)
        finally:
            shutil.rmtree(carpeta, ignore_errors=True)


if __name__ == "__main__":
    main()
