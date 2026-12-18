"""Buscar en internet (T10).

`buscar "texto"` abre en el navegador predeterminado de la persona una dirección de
búsqueda fija con el texto como único parámetro.

Seguridad: el texto que manda el modelo es solo el texto de la búsqueda.
- Se limpia (sin caracteres de control ni saltos de línea, espacios simples, largo acotado).
- Se codifica entero como el parámetro `q` de `DIRECCION_DE_BUSQUEDA`: comillas, &, |, %,
  barras, "http://..." o rutas quedan como letras de la búsqueda, nunca como otra
  dirección, otro parámetro, una ruta o un comando.
- La dirección final se vuelve a revisar antes de abrirla (empieza con la dirección fija y
  solo tiene caracteres seguros) y se abre con Windows como cualquier enlace, sin armar
  argumentos para ningún programa. No se instala ni se configura nada.
- Privacidad: a la dirección no se le agrega nada más que el texto pedido (ni idioma, ni
  identificadores, ni datos de la pantalla).
"""

from __future__ import annotations

import os
import re
import sys
import unicodedata
from urllib.parse import quote_plus

DIRECCION_DE_BUSQUEDA = "https://www.google.com/search?q="
LARGO_MAXIMO = 200

# Lo único que puede quedar después de la dirección fija: lo que deja quote_plus.
_CODIFICADO = re.compile(r"^[A-Za-z0-9_.~%+-]+$")


def limpiar_busqueda(texto: str) -> str:
    """El texto como se va a buscar: sin caracteres de control, con espacios simples y acotado.

    Devuelve "" si no queda nada para buscar.
    """
    if not isinstance(texto, str):
        return ""
    partes = []
    for c in texto:
        categoria = unicodedata.category(c)
        if categoria == "Cc" or categoria.startswith("Z"):
            partes.append(" ")  # saltos de línea, tabs y espacios raros: un espacio
        elif categoria.startswith("C"):
            continue  # invisibles, sin asignar o sueltos: afuera
        else:
            partes.append(c)
    limpio = " ".join("".join(partes).split())
    if len(limpio) > LARGO_MAXIMO:
        limpio = limpio[:LARGO_MAXIMO].rstrip()
    return limpio


def direccion_de_busqueda(texto: str) -> str:
    """La dirección de búsqueda para ese texto. Levanta ValueError si no hay nada que buscar."""
    limpio = limpiar_busqueda(texto)
    if not limpio:
        raise ValueError("no hay nada para buscar")
    codificado = quote_plus(limpio, safe="", encoding="utf-8")
    if not _CODIFICADO.match(codificado):  # no debería pasar nunca; por las dudas
        raise ValueError("la búsqueda quedó mal codificada")
    return DIRECCION_DE_BUSQUEDA + codificado


def es_direccion_de_busqueda(direccion: str) -> bool:
    """True solo para direcciones armadas por `direccion_de_busqueda`."""
    if not isinstance(direccion, str) or not direccion.startswith(DIRECCION_DE_BUSQUEDA):
        return False
    return bool(_CODIFICADO.match(direccion[len(DIRECCION_DE_BUSQUEDA):]))


def abrir_direccion(direccion: str) -> None:
    """Abre la dirección en el navegador predeterminado. Levanta OSError si no se pudo."""
    if not es_direccion_de_busqueda(direccion):
        raise ValueError("solo se abren direcciones de búsqueda")
    if sys.platform != "win32":
        raise OSError("solo en Windows")
    os.startfile(direccion)  # type: ignore[attr-defined]
