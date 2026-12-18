"""Atender un pedido: captura, Motor, interpretación y mensaje para la persona.

Sin ventanas: la ventana solo llama a `atender_pedido` desde un hilo aparte.
"""

from __future__ import annotations

import logging
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from gauchada import diagnostico, textos
from gauchada.elementos import Elemento, LeerElementos, agregar_elementos, resolver
from gauchada.marcas import Escala, Marca, medir_captura
from gauchada.motor import ErrorDelMotor, Motor, TipoDeError
from gauchada.respuestas import interpretar, texto_de

log = logging.getLogger(__name__)

Capturar = Callable[[Path], Path]

_MENSAJES_DE_ERROR = {
    TipoDeError.SIN_INTERNET: textos.SIN_INTERNET,
    TipoDeError.DEMORA: textos.DEMORA,
    TipoDeError.FALLA: textos.FALLA,
}


@dataclass
class Resultado:
    """Lo que vuelve de un pedido: el texto para el panel y las marcas para la capa.

    Las marcas están en píxeles de la captura; `escala` dice de qué captura son.
    Si no hay escala, no hay marcas.
    """

    texto: str
    marcas: list[Marca] = field(default_factory=list)
    escala: Escala | None = None
    # T06: los elementos leídos de Windows junto con la captura (rectángulos en píxeles físicos).
    elementos: list[Elemento] = field(default_factory=list)


def mensaje_de_error(error: ErrorDelMotor, familiar: str | None = None) -> str:
    if error.tipo is TipoDeError.SIN_SESION:
        return diagnostico.texto_sin_sesion(familiar)
    if error.tipo is TipoDeError.SIN_CUPO:
        return diagnostico.texto_sin_cupo(getattr(error, "vuelve_a", None), familiar)
    return _MENSAJES_DE_ERROR.get(error.tipo, textos.FALLA)


def atender_pedido(
    pedido: str, motor: Motor, capturar: Capturar, leer_elementos: LeerElementos | None = None
) -> Resultado:
    """Devuelve siempre un resultado para mostrarle a la persona; nunca levanta.

    Con `leer_elementos`, justo después de la captura se leen los elementos de la
    pantalla y viajan en el pedido (T06); si no hay, el pedido sale solo con la captura.
    """
    pedido = pedido.strip()
    if not pedido:
        return Resultado(textos.PEDIDO_VACIO)
    carpeta = Path(tempfile.mkdtemp(prefix="gauchada-captura-"))
    try:
        try:
            ruta = capturar(carpeta / "pantalla.jpg")
        except Exception:
            log.exception("No se pudo sacar la captura")
            return Resultado(textos.SIN_CAPTURA)
        escala: Escala | None
        try:
            escala = medir_captura(ruta)
        except Exception:
            log.warning("No se pudo medir la captura; no se van a dibujar marcas")
            escala = None
        elementos: list[Elemento] = []
        if leer_elementos is not None and escala is not None:
            try:
                elementos = leer_elementos(escala)
            except Exception:
                log.exception("No se pudieron leer los elementos; el pedido sale solo con la captura")
        try:
            crudo = motor.responder(agregar_elementos(pedido, elementos, escala), ruta)
        except ErrorDelMotor as e:
            log.warning("El motor falló: %s", e)
            return Resultado(mensaje_de_error(e))
        except Exception:
            log.exception("Error inesperado en el motor")
            return Resultado(textos.FALLA)
        respuesta = interpretar(crudo)
        if respuesta.marcas_elemento:
            marcas, perdidas = resolver(respuesta.marcas_elemento, elementos, escala)
            respuesta.marcas.extend(marcas)
            for numero in perdidas:
                log.warning("Se descarta la marca sobre el elemento #%d: no está en la lista", numero)
                respuesta.descartadas.append(f"marca #{numero}")
            respuesta.marcas_elemento = []
            if not respuesta.marcas and not respuesta.mensajes:
                return Resultado(textos.FALLA, elementos=elementos)
        if respuesta.marcas and escala is None:
            # Sin saber el tamaño de la captura no se puede ubicar la marca: mejor no dibujarla.
            log.warning("Se descartan %d marcas por no tener la escala", len(respuesta.marcas))
            if not respuesta.mensajes:
                return Resultado(textos.FALLA)
            respuesta.marcas = []
        return Resultado(texto_de(respuesta, crudo), respuesta.marcas, escala, elementos)
    finally:
        shutil.rmtree(carpeta, ignore_errors=True)
