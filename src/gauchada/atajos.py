"""Atajos: pedidos tan claros que se hacen al instante, sin mirar la pantalla ni llamar al modelo.

Hoy hay uno: "abrime X", cuando X es exactamente el nombre de un programa instalado o de
una ventana abierta. La acción sale por el mismo `Ejecutor` de siempre, así que valen las
mismas reglas (consolas y control remoto bloqueados). Cualquier duda: no hay atajo y el
pedido sigue el camino normal.
"""

from __future__ import annotations

import re
from typing import Callable

from gauchada.acciones import Accion
from gauchada.programas import normalizar

_ABRIR = re.compile(
    r"^(?:che )?(?:gauchada )?(?:por favor )?"
    r"(?:abrime|abrir|abrilo|abri|abre|abreme|open|quiero abrir|necesito abrir|anda a|pasame a|pasa a|volve a|mostrame)\s+"
    r"(?:el |la |los |las |mi |mis |un |una |al |a |the )?(?:programa |aplicacion |app |ventana (?:de |del )?)?"
    r"(.+?)(?: por favor)?[.!]*$"
)

Buscar = Callable[[str], object]  # programas.Programas.buscar


def abrir_directo(pedido: str, buscar: Buscar | None) -> Accion | None:
    """Si el pedido es solo "abrime <nombre exacto>", la acción de abrirlo. Si no, None."""
    if buscar is None or not pedido or "\n" in pedido.strip() or len(pedido) > 80:
        return None
    m = _ABRIR.match(normalizar(pedido))
    if m is None:
        return None
    nombre = m.group(1).strip()
    if not nombre or " y " in f" {nombre} " or "," in nombre:
        return None  # "abrime Spotify y poné música" es más que abrir
    try:
        destino = buscar(nombre)
    except Exception:
        return None
    if destino is None:
        return None
    programa = getattr(destino, "programa", None)
    ventana = getattr(destino, "ventana", None)
    objetivo = programa.nombre if programa is not None else getattr(ventana, "titulo", "")
    return Accion("abrir", objetivo) if objetivo else None
