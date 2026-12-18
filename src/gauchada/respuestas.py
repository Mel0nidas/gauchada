"""Interpreta el idioma de respuestas de Claude (ver tickets/LEEME.md).

Para T01 solo se reconocen `mensaje "..."` y `listo`. Toda otra línea se descarta
y se anota en el log local; nunca se ejecuta algo a medias.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

from gauchada import textos

log = logging.getLogger(__name__)

_MENSAJE = re.compile(r'^mensaje\s+"(.*)"$')
_LISTO = re.compile(r"^listo$")


@dataclass
class Respuesta:
    mensajes: list[str] = field(default_factory=list)
    listo: bool = False
    descartadas: list[str] = field(default_factory=list)

    @property
    def tiene_ordenes(self) -> bool:
        return bool(self.mensajes) or self.listo


def interpretar(texto: str) -> Respuesta:
    """Separa las líneas reconocidas de las que no."""
    respuesta = Respuesta()
    for cruda in texto.splitlines():
        linea = cruda.strip()
        if not linea:
            continue
        if m := _MENSAJE.match(linea):
            contenido = m.group(1).strip()
            if contenido:
                respuesta.mensajes.append(contenido)
            else:
                respuesta.descartadas.append(linea)
        elif _LISTO.match(linea):
            respuesta.listo = True
        else:
            respuesta.descartadas.append(linea)
    for linea in respuesta.descartadas:
        log.warning("Línea descartada de la respuesta: %r", linea)
    return respuesta


def texto_para_mostrar(texto: str) -> str:
    """Lo que se le muestra a la persona a partir de la respuesta cruda.

    Si no vino ninguna línea válida, se muestra el texto crudo.
    """
    respuesta = interpretar(texto)
    if respuesta.mensajes:
        return "\n".join(respuesta.mensajes)
    if respuesta.listo:
        return textos.LISTO
    crudo = texto.strip()
    return crudo if crudo else textos.FALLA
