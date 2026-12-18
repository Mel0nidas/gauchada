"""Prueba real sin ventana: captura + pedido a Claude por la sesión local.

Uso (desde la raíz, con el entorno virtual):
    .venv\\Scripts\\python.exe prueba\\punta_a_punta.py "¿qué programa tengo abierto?"

Gasta cupo del plan y la captura viaja a Anthropic. La captura se borra al terminar.
Imprime lo que se le mostraría a la persona, la respuesta cruda y los segundos.
"""

import sys
import tempfile
import time
from pathlib import Path

from gauchada.captura import activar_dpi, sacar_captura
from gauchada.motor import ErrorDelMotor, MotorClaudeCode
from gauchada.pedido import mensaje_de_error
from gauchada.respuestas import texto_para_mostrar


def main() -> None:
    pedido = sys.argv[1] if len(sys.argv) > 1 else "¿qué programa tengo abierto?"
    activar_dpi()
    motor = MotorClaudeCode()
    with tempfile.TemporaryDirectory(prefix="gauchada-captura-") as carpeta:
        inicio = time.perf_counter()
        ruta = sacar_captura(Path(carpeta) / "pantalla.jpg")
        captura_s = time.perf_counter() - inicio
        try:
            crudo = motor.responder(pedido, ruta)
            mostrar = texto_para_mostrar(crudo)
        except ErrorDelMotor as e:
            crudo = f"<error {e.tipo.value}: {e.detalle}>"
            mostrar = mensaje_de_error(e)
        total = time.perf_counter() - inicio
    print(f"pedido: {pedido}")
    print(f"respuesta cruda:\n{crudo}")
    print(f"se muestra: {mostrar}")
    print(f"segundos: captura {captura_s:.2f}, total {total:.2f}")


if __name__ == "__main__":
    main()
