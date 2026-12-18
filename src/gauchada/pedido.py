"""Atender un pedido: captura, Motor, interpretación y mensaje para la persona.

Sin ventanas: la ventana solo llama a `atender_pedido` desde un hilo aparte.
"""

from __future__ import annotations

import logging
import shutil
import tempfile
from pathlib import Path
from typing import Callable

from gauchada import diagnostico, textos
from gauchada.motor import ErrorDelMotor, Motor, TipoDeError
from gauchada.respuestas import texto_para_mostrar

log = logging.getLogger(__name__)

Capturar = Callable[[Path], Path]

_MENSAJES_DE_ERROR = {
    TipoDeError.SIN_INTERNET: textos.SIN_INTERNET,
    TipoDeError.DEMORA: textos.DEMORA,
    TipoDeError.FALLA: textos.FALLA,
}


def mensaje_de_error(error: ErrorDelMotor, familiar: str | None = None) -> str:
    if error.tipo is TipoDeError.SIN_SESION:
        return diagnostico.texto_sin_sesion(familiar)
    if error.tipo is TipoDeError.SIN_CUPO:
        return diagnostico.texto_sin_cupo(getattr(error, "vuelve_a", None), familiar)
    return _MENSAJES_DE_ERROR.get(error.tipo, textos.FALLA)


def atender_pedido(pedido: str, motor: Motor, capturar: Capturar) -> str:
    """Devuelve siempre un texto para mostrarle a la persona; nunca levanta."""
    pedido = pedido.strip()
    if not pedido:
        return textos.PEDIDO_VACIO
    carpeta = Path(tempfile.mkdtemp(prefix="gauchada-captura-"))
    try:
        try:
            ruta = capturar(carpeta / "pantalla.jpg")
        except Exception:
            log.exception("No se pudo sacar la captura")
            return textos.SIN_CAPTURA
        try:
            crudo = motor.responder(pedido, ruta)
        except ErrorDelMotor as e:
            log.warning("El motor falló: %s", e)
            return mensaje_de_error(e)
        except Exception:
            log.exception("Error inesperado en el motor")
            return textos.FALLA
        return texto_para_mostrar(crudo)
    finally:
        shutil.rmtree(carpeta, ignore_errors=True)
