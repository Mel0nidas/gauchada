"""T19: corregirlo en el medio de una tarea. Sin ventanas.

Acá se decide, en un solo lugar, qué es lo que dijo o escribió la persona: freno, "seguí",
corrección, respuesta (a una pregunta o a una confirmación), ruido o pedido nuevo.
La ventana solo pregunta `decidir(texto, situacion)` y hace lo que le dice.

Las palabras de freno, de "seguí" y el relleno siguen en `freno.py` (T11; las usa también
la confirmación de T15). Las palabras nuevas de este ticket están acá abajo, juntas.

Mientras el asistente trabaja (`Situacion(trabajando=True)`):

- "pará", "no", "¡no, no!", "no toques nada": freno total, como siempre (T11).
- Empieza con un freno o con una palabra de corrección ("no, a Juan Gómez", "mejor llamá a
  María", "perdón, a Gómez", "en vez de Juan, a Pedro", "Gauchada, a María") y trae algo
  más: CORRECCIÓN. Se frena ya (igual que el freno: antes de la próxima acción) y se retoma
  la misma tarea con la indicación nueva, sin esperar un "seguí".
- Ante la duda entre freno y corrección, gana frenar; si además quedó texto útil, es
  corrección (el modelo la recibe con sus palabras y, si no queda clara, pregunta).
- Ruido de fondo (el criterio, con la palabra del dueño: "si duda que pregunte"):
  - una frase sin palabras útiles ("eh", "bueno", "mmm", "ok") o que el reconocedor no
    pudo pasar a texto: se ignora (una tos o un "ajá" no frenan la tarea);
  - una frase sin freno ni palabra de corrección al principio ("abrime el correo", la tele
    hablando): no parece dirigida al asistente y se ignora, como en T11;
  - una frase que nombra un freno o una corrección pero no al principio ("él no es mi
    hermano"), o que es muy larga (más de `MAXIMO_DE_PALABRAS`): DUDA. Se frena (como hoy:
    ya nombraba un freno) y se pregunta por escrito "¿Me dijiste algo?" con lo que se oyó.

Escuchando, después de un freno en el medio de una tarea:

- "seguí" retoma (T11). "pará" o "no" solos: frena (sigue frenado).
- Lo que empieza con freno o corrección y trae algo más ("no, a Juan Gómez", escrito en la
  caja después de que tocar el teclado frenó la tarea): corrección de esa tarea.
- Si se preguntó "¿Me dijiste algo?": "sí" aplica lo que se había oído; cualquier otra
  frase con palabras útiles es la corrección; "seguí" sigue como antes.
- Lo demás: pedido nuevo, como siempre.

Antes que todo eso: con una confirmación pendiente, lo que dice la persona es la respuesta
a la confirmación (T15, lo decide `confirmacion.py`); con una pregunta del modelo pendiente
(T08) o en una mirada de seguimiento (T07), es la respuesta.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

from gauchada.confirmacion import es_solo_si
from gauchada.freno import PALABRAS_DE_FRENO, PALABRAS_DE_SEGUIR, RELLENO, es_seguir, es_solo_freno, normalizar

# --- las palabras de este ticket (sin acentos y en minúscula, como en freno.py) ---

# Al principio de la frase dicen "me equivoqué, es otra cosa".
MARCADORES_DE_CORRECCION = frozenset(
    {
        "mejor", "perdon", "perdona", "perdoname", "disculpa", "disculpame",
        "digo", "corrijo", "correccion", "cambia", "cambialo", "cambiala", "cambio",
        "equivoque", "equivocado", "equivocada", "quise",
        "vez", "lugar", "sea", "decir",
        # "pero" y "era" no: la tele empieza muchas frases así.
    }
)
# Dos palabras al principio que también son corrección: "en vez de…", "o sea…".
FRASES_DE_CORRECCION = frozenset({("en", "vez"), ("en", "lugar"), ("o", "sea")})
# El nombre del asistente al principio: le están hablando a él.
NOMBRE = "gauchada"
# Después de un "no", piden no hacer nada más: "no toques nada" es freno, no corrección.
NO_HAGAS = frozenset(
    {
        "toques", "toque", "sigas", "siga", "hagas", "haga", "mandes", "mande", "envies", "envie",
        "llames", "llame", "escribas", "escriba", "abras", "abra", "borres", "borre", "aprietes",
        "apriete", "muevas", "mueva", "cambies", "compres", "pagues", "cierres", "cierre", "sigues",
    }
)
# No dicen nada por sí solas.
VACIAS = frozenset(
    {
        "el", "los", "las", "de", "del", "al", "en", "y", "o", "u", "mi", "tu", "su", "es", "se", "te",
        "nadie", "esto", "ese", "esa", "aca", "alla", "aqui", "asi", "tampoco", "nunca", "nos",
    }
)
# Ruidos y muletillas que el reconocedor devuelve como palabra.
MULETILLAS = frozenset({"mm", "mmm", "hm", "hmm", "ah", "ahh", "eh", "ehh", "uh", "um", "em", "emm", "aja", "aha", "oh", "este"})

MAXIMO_DE_PALABRAS = 15  # una corrección es corta; más largo parece la tele o una charla: se pregunta

_NO_UTILES = PALABRAS_DE_FRENO | PALABRAS_DE_SEGUIR | RELLENO | MARCADORES_DE_CORRECCION | NO_HAGAS | VACIAS | MULETILLAS
_AL_PRINCIPIO = RELLENO | MULETILLAS  # lo que se saltea para ver con qué empieza la frase


# --- la decisión ---


class Que(Enum):
    FRENAR = "frenar"  # freno total: espera un "seguí" o un pedido nuevo
    SEGUIR = "seguir"  # retomar lo frenado
    CORREGIR = "corregir"  # frenar lo que hace y retomar la misma tarea con la indicación nueva
    DUDA = "duda"  # frenar y preguntar "¿Me dijiste algo?"
    IGNORAR = "ignorar"  # no parece dirigido al asistente: no cambia nada
    PEDIDO = "pedido"  # pedido nuevo
    RESPUESTA = "respuesta"  # respuesta a una pregunta del modelo o mirada de seguimiento
    CONFIRMACION = "confirmación"  # hay una confirmación pendiente: la contesta confirmacion.py


@dataclass(frozen=True)
class Situacion:
    """Lo que hace falta saber para decidir."""

    trabajando: bool = False  # hay una tarea en curso
    frenado: bool = False
    tarea: bool = False  # hay una tarea frenada que se puede corregir
    dudando: str | None = None  # se preguntó "¿Me dijiste algo?" por esto que se oyó
    confirmacion: bool = False  # hay una confirmación con Sí y No pendiente (T15)
    pregunta: bool = False  # el modelo hizo una pregunta y se espera la respuesta (T08)
    seguimiento: bool = False  # mirada de seguimiento del asistente (T07, T12)


@dataclass(frozen=True)
class Decision:
    que: Que
    texto: str = ""  # CORREGIR: la indicación con las palabras de la persona; DUDA: lo que se oyó


def decidir(texto: str, situacion: Situacion) -> Decision:
    """Qué hacer con lo que dijo o escribió la persona. Nunca levanta."""
    texto = " ".join(str(texto or "").split())
    s = situacion
    if s.trabajando:
        return _mientras_trabaja(texto)
    if s.confirmacion:
        return Decision(Que.CONFIRMACION)
    if s.seguimiento or s.pregunta:
        return Decision(Que.RESPUESTA)
    if es_solo_freno(texto):
        return Decision(Que.FRENAR)
    if s.frenado and s.tarea and s.dudando is not None:
        if es_seguir(texto):
            return Decision(Que.SEGUIR)
        if es_solo_si(texto):
            return Decision(Que.CORREGIR, s.dudando)  # "sí, era para vos": lo que se había oído
        if utiles(texto):
            return Decision(Que.CORREGIR, texto)
    if s.frenado and es_seguir(texto):
        return Decision(Que.SEGUIR)
    if s.frenado and s.tarea and es_correccion(texto):
        return Decision(Que.CORREGIR, texto)
    return Decision(Que.PEDIDO)


def _mientras_trabaja(texto: str) -> Decision:
    palabras = normalizar(texto)
    if not palabras:
        return Decision(Que.IGNORAR)
    nombra_freno = any(p in PALABRAS_DE_FRENO for p in palabras)
    if not utiles(texto):
        # "pará", "no, no", "no toques nada" frenan; "eh", "seguí", "ok" no cambian nada.
        return Decision(Que.FRENAR if nombra_freno else Que.IGNORAR)
    dirigida = _empieza_dirigida(palabras)
    if dirigida and len(palabras) <= MAXIMO_DE_PALABRAS:
        return Decision(Que.CORREGIR, texto)
    if nombra_freno or dirigida:
        return Decision(Que.DUDA, texto)  # si duda, frena y pregunta
    return Decision(Que.IGNORAR)


def utiles(texto: str) -> list[str]:
    """Las palabras que dicen algo: ni freno, ni "seguí", ni relleno, ni muletillas."""
    return [p for p in normalizar(texto) if p not in _NO_UTILES and len(p) >= 2]


def es_correccion(texto: str) -> bool:
    """Empieza con un freno o una corrección, trae algo más y es corta: "no, a Juan Gómez"."""
    palabras = normalizar(texto)
    return bool(utiles(texto)) and _empieza_dirigida(palabras) and len(palabras) <= MAXIMO_DE_PALABRAS


def _empieza_dirigida(palabras: list[str]) -> bool:
    if NOMBRE in palabras[:2]:
        return True
    i = 0
    while i < len(palabras) and palabras[i] in _AL_PRINCIPIO:
        i += 1
    resto = palabras[i:]
    if not resto:
        return False
    if resto[0] in PALABRAS_DE_FRENO or resto[0] in MARCADORES_DE_CORRECCION:
        return True
    return tuple(resto[:2]) in FRASES_DE_CORRECCION


# --- lo que se muestra ---

_PALABRA = re.compile(r"\w+")
_SALTEAR = PALABRAS_DE_FRENO | RELLENO | MARCADORES_DE_CORRECCION | VACIAS | MULETILLAS | {NOMBRE}


def lo_nuevo(texto: str) -> str:
    """La indicación sin el "no," o el "mejor" del principio, con las palabras de la persona:
    "no, a Juan Gómez" → "Juan Gómez"; "mejor llamá a María" → "llamá a María"."""
    texto = " ".join(str(texto or "").split())
    for m in _PALABRA.finditer(texto):
        if any(p not in _SALTEAR for p in normalizar(m.group(0))):
            return texto[m.start() :].strip(" ,.;:!?¡¿")
    return texto.strip(" ,.;:!?¡¿")
