"""Atajos: pedidos tan claros que se hacen al instante, sin mirar la pantalla ni llamar al modelo.

- "abrime X", cuando X es exactamente el nombre de un programa instalado o de una ventana abierta.
- Volumen y música: "subí el volumen", "pausá la música", "siguiente tema".
- "buscame X en internet".
- "¿qué hora es?", "¿qué día es hoy?": se contesta con el reloj de la computadora.

Las acciones salen por el mismo `Ejecutor` de siempre, así que valen las mismas reglas
(consolas y control remoto bloqueados, freno). Cualquier duda: no hay atajo y el pedido sigue
el camino normal, con el modelo.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from gauchada import textos
from gauchada.acciones import Accion
from gauchada.programas import normalizar

_INICIO = r"^(?:che )?(?:gauchada )?(?:por favor )?"
# Como llega dictado: muletillas adelante y el voseo mal escrito ("abrí" sale "hablas", "abras", "abrir"...).
_MULETILLAS = r"(?:(?:ok|okey|bueno|dale|a ver|eh|hola|mira|escucha|escuchame),? )*"
_PEDIR = r"(?:(?:quiero|necesito|quisiera) que (?:me )?|(?:podes|podrias|puedes|podrias por favor) (?:me )?|(?:agarra|agarre|anda|veni) y (?:me )?|me )?"
_FIN = r"(?: por favor| porfa)?[.!?]*$"
_ABRIR = re.compile(
    _INICIO
    + _MULETILLAS
    + _PEDIR
    + r"(?:abrime|abrir|abrilo|abri|abre|abreme|abras|abra|abris|abrieras|hablas|habras|habri|open|quiero abrir|necesito abrir|anda a|pasame a|pasa a|volve a|mostrame|traeme|trae)\s+"
    r"(?:el |la |los |las |mi |mis |un |una |al |a |the )?(?:programa |aplicacion |app |ventana (?:de |del )?)?"
    r"(.+?)(?: por favor)?[.!?]*$"
)
_LO_QUE_SUENA = r"(?: (?:la |el |de |esta |este |ese |esa )?(?:musica|cancion|tema|video|pelicula|peli|radio|podcast|audio))"
_SONIDO: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("subir", re.compile(_INICIO + r"(?:(?:subi|subime|sube|subile|aumenta|levanta)(?: un poco| un poquito)? (?:el |al )?volumen|mas (?:volumen|fuerte|alto))" + _FIN)),
    ("bajar", re.compile(_INICIO + r"(?:(?:baja|bajame|bajale|bajá)(?: un poco| un poquito)? (?:el |al )?volumen|menos volumen|mas (?:bajo|bajito|despacio))" + _FIN)),
    ("silenciar", re.compile(_INICIO + r"(?:silencia|silencialo|silenciar|silencio|mutea|mutealo|saca(?:le)? el sonido|sin sonido)" + _FIN)),
    ("pausa", re.compile(_INICIO + r"(?:(?:pausa|pausalo|pausala|pone pausa|pone(?:le)? pausa|poneme pausa)" + _LO_QUE_SUENA + r"?|(?:para|frena|corta|deten)" + _LO_QUE_SUENA + r"|(?:dale |pone |poneme |ponele )?play|(?:segui|seguir|reanuda|continua)(?: con)?" + _LO_QUE_SUENA + r")" + _FIN)),
    ("siguiente", re.compile(_INICIO + r"(?:(?:siguiente|proxima|proximo|otra|otro) (?:cancion|tema)|(?:pasa|pasame|saltea|salta|cambia|cambiame)(?: de| la| el| este| esta)? (?:cancion|tema)|pone(?:me)? (?:la|el) (?:siguiente|proxima|proximo)(?: cancion| tema)?)" + _FIN)),
    ("anterior", re.compile(_INICIO + r"(?:(?:cancion|tema) anterior|(?:la|el) anterior|(?:volve|anda|pone|poneme)(?: a)? (?:la|el|al) (?:cancion |tema )?anterior)" + _FIN)),
)
_BUSCAR = re.compile(
    _INICIO
    + r"(?:buscame|busca|buscar|buscalo|googlea|googleame|fijate|averigua|averiguame)\s+(.+?)\s+en (?:internet|google|la web|la red)"
    + _FIN
)
_HORA = re.compile(_INICIO + r"(?:me decis |decime |sabes )?que hora (?:es|son|tenes)" + _FIN)
_DIA = re.compile(_INICIO + r"(?:me decis |decime |sabes )?(?:que (?:dia|fecha) es(?: hoy)?|a cuanto estamos|que dia es hoy)" + _FIN)

Buscar = Callable[[str], object]  # programas.Programas.buscar


@dataclass(frozen=True)
class Directa:
    """Lo que se hace sin el modelo: una acción, o solo un texto para la persona."""

    texto: str
    accion: Accion | None = None

    @property
    def tipo(self) -> str:
        return self.accion.tipo if self.accion is not None else "respuesta"


def _simple(pedido: str) -> str | None:
    """El pedido normalizado, si es una sola línea corta. Si no, None."""
    if not pedido or "\n" in pedido.strip() or len(pedido) > 80:
        return None
    return normalizar(pedido).strip("¿¡ ")


def abrir_directo(pedido: str, buscar: Buscar | None, parecido: Buscar | None = None) -> Accion | None:
    """Si el pedido es solo "abrime <nombre exacto>", la acción de abrirlo. Si no, None."""
    texto = _simple(pedido)
    if buscar is None or texto is None:
        return None
    m = _ABRIR.match(texto)
    if m is None:
        return None
    nombre = m.group(1).strip()
    if not nombre or " y " in f" {nombre} " or "," in nombre:
        return None  # "abrime Spotify y poné música" es más que abrir
    try:
        destino = buscar(nombre)
        if destino is None and parecido is not None:
            destino = parecido(nombre)  # "guasap" por WhatsApp, "chrome" por Google Chrome
    except Exception:
        return None
    if destino is None:
        return None
    programa = getattr(destino, "programa", None)
    ventana = getattr(destino, "ventana", None)
    objetivo = programa.nombre if programa is not None else getattr(ventana, "titulo", "")
    return Accion("abrir", objetivo) if objetivo else None


def sonido_directo(pedido: str) -> Accion | None:
    texto = _simple(pedido)
    if texto is None:
        return None
    for cual, patron in _SONIDO:
        if patron.match(texto):
            return Accion("sonido", cual)
    return None


def buscar_directo(pedido: str) -> Accion | None:
    """ "Buscame X en internet": la búsqueda con las palabras de la persona, tal cual las dijo."""
    if _simple(pedido) is None:
        return None
    crudo = " ".join(pedido.split())
    m = re.match(
        r"^(?:che\s+)?(?:por favor\s+)?\S+\s+(.+?)\s+en\s+(?:internet|google|la web|la red)(?:\s+por favor|\s+porfa)?[.!?]*$",
        crudo,
        re.IGNORECASE,
    )
    if _BUSCAR.match(normalizar(pedido).strip("¿¡ ")) is None or m is None:
        return None
    que = m.group(1).strip(" \"'")
    if not que or " y " in f" {normalizar(que)} " and len(que) > 60:
        return None
    return Accion("buscar", que)


def hora_directa(pedido: str, ahora: Callable[[], datetime] = datetime.now) -> str | None:
    texto = _simple(pedido)
    if texto is None:
        return None
    momento = ahora()
    if _HORA.match(texto):
        return ("Es la " if momento.hour in (1, 13) else "Son las ") + f"{momento.hour}:{momento.minute:02d}."
    if _DIA.match(texto):
        return f"Hoy es {textos.DIAS[momento.weekday()]} {momento.day} de {textos.MESES[momento.month - 1]} de {momento.year}."
    return None


def directo(
    pedido: str, buscar: Buscar | None, ahora: Callable[[], datetime] = datetime.now, parecido: Buscar | None = None
) -> Directa | None:
    """El atajo que le corresponde al pedido, o None si tiene que ir al modelo."""
    accion = abrir_directo(pedido, buscar, parecido)
    if accion is not None:
        return Directa(textos.ATAJO_ABRI.format(nombre=accion.objetivo), accion)
    accion = sonido_directo(pedido)
    if accion is not None:
        return Directa(textos.ATAJO_SONIDO[accion.objetivo], accion)
    accion = buscar_directo(pedido)
    if accion is not None:
        return Directa(textos.ATAJO_BUSCAR, accion)
    texto = hora_directa(pedido, ahora)
    return Directa(texto) if texto is not None else None
