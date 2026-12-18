"""Interpreta el idioma de respuestas de Claude (ver tickets/LEEME.md).

Se reconocen `mensaje "..."`, `listo` y las marcas `marca recuadro X Y ANCHO ALTO "etiqueta"`
y `marca circulo X Y RADIO "etiqueta"` (píxeles de la captura). Toda otra línea se descarta
y se anota en el log local; nunca se ejecuta algo a medias.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

from gauchada import textos
from gauchada.acciones import Accion
from gauchada.marcas import Marca

log = logging.getLogger(__name__)

_MENSAJE = re.compile(r'^mensaje\s+"(.*)"$')
_LISTO = re.compile(r"^listo$")
_NUM = r"(\d+(?:[.,]\d+)?)"
_RECUADRO = re.compile(rf'^marca\s+recuadro\s+{_NUM}\s+{_NUM}\s+{_NUM}\s+{_NUM}(?:\s+"(.*)")?$')
_CIRCULO = re.compile(rf'^marca\s+c[ií]rculo\s+{_NUM}\s+{_NUM}\s+{_NUM}(?:\s+"(.*)")?$')
_ABRIR = re.compile(r'^abrir\s+"(.*)"$')  # T09


def _numero(texto: str) -> float:
    return float(texto.replace(",", "."))


@dataclass
class Respuesta:
    mensajes: list[str] = field(default_factory=list)
    listo: bool = False
    marcas: list[Marca] = field(default_factory=list)
    descartadas: list[str] = field(default_factory=list)
    acciones: list[Accion] = field(default_factory=list)  # T09: en orden, las ejecuta acciones.Ejecutor

    @property
    def tiene_ordenes(self) -> bool:
        return bool(self.mensajes) or bool(self.marcas) or self.listo or bool(self.acciones)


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
        elif m := _RECUADRO.match(linea):
            x, y, ancho, alto = (_numero(g) for g in m.groups()[:4])
            if ancho > 0 and alto > 0:
                respuesta.marcas.append(Marca.recuadro(x, y, ancho, alto, (m.group(5) or "").strip()))
            else:
                respuesta.descartadas.append(linea)
        elif m := _CIRCULO.match(linea):
            x, y, radio = (_numero(g) for g in m.groups()[:3])
            if radio > 0:
                respuesta.marcas.append(Marca.circulo(x, y, radio, (m.group(4) or "").strip()))
            else:
                respuesta.descartadas.append(linea)
        elif m := _ABRIR.match(linea):
            objetivo = m.group(1).strip()
            if objetivo:
                respuesta.acciones.append(Accion("abrir", objetivo))
            else:
                respuesta.descartadas.append(linea)
        else:
            respuesta.descartadas.append(linea)
    for linea in respuesta.descartadas:
        log.warning("Línea descartada de la respuesta: %r", linea)
    return respuesta


def texto_para_mostrar(texto: str) -> str:
    """Lo que se le muestra a la persona a partir de la respuesta cruda.

    Si no vino ninguna línea válida, se muestra el texto crudo.
    """
    return texto_de(interpretar(texto), texto)


def texto_de(respuesta: Respuesta, texto: str) -> str:
    """Como `texto_para_mostrar`, con la respuesta ya interpretada."""
    if respuesta.mensajes:
        return "\n".join(respuesta.mensajes)
    if respuesta.marcas:
        return textos.MIRA_LA_MARCA
    if respuesta.acciones or respuesta.listo:
        return textos.LISTO
    crudo = texto.strip()
    return crudo if crudo else textos.FALLA
