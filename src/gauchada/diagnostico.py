"""Diagnóstico de por qué el Motor no pudo responder, y los mensajes para cada caso.

Funciones puras: reciben la salida de `claude -p ... --output-format json`
(texto de stdout, texto de stderr y código de salida) y dicen si fue
"sin sesión" o "sin cupo". Lo demás (sin internet, demora, falla) lo decide el Motor.

Qué está observado y qué es supuesto (Claude Code 2.1.332, 2026-12-18):
- Observado, sin sesión: código de salida 1 y en stdout un JSON con
  `"is_error": true`, `"subtype": "success"`, `"terminal_reason": "api_error"` y
  `"result": "Not logged in · Please run /login"`.
- Supuesto, sin cupo: no se puede ver sin agotar el plan. Por el texto que trae el
  programa, el aviso es del estilo "You've hit your session limit · resets 6pm" o
  "... · resets Dec 20, 9am (America/Buenos_Aires)". Versiones viejas decían
  "Claude AI usage limit reached|1734567890" (hora epoch). Se reconocen todas.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from gauchada import textos

SIN_SESION = "sin_sesion"
SIN_CUPO = "sin_cupo"

# Valores de GAUCHADA_SIMULAR que entiende el Motor.
SIMULACIONES = ("sin_internet", "sin_sesion", "sin_cupo", "falla", "demora")


@dataclass(frozen=True)
class Diagnostico:
    tipo: str  # SIN_SESION o SIN_CUPO (o cualquiera de SIMULACIONES, al simular)
    vuelve_a: datetime | None = None  # hora local a la que vuelve el cupo, si se sabe


# Problemas pasajeros del servidor que mencionan "límite" pero no son el cupo de la persona.
_PASAJERO = re.compile(
    r"not your usage limit|overloaded|high load|temporarily limiting|capacity",
    re.IGNORECASE,
)

_SIN_SESION = re.compile(
    r"not logged in|/login|log ?in again|authenticat|invalid api key|"
    r"oauth token|token (?:has )?expired|unauthori[sz]ed|\b401\b|"
    r"no (?:has |hay |se )?inici\w* (?:la )?sesi[oó]n|sin sesi[oó]n|iniciar sesi[oó]n",
    re.IGNORECASE,
)

_SIN_CUPO = re.compile(
    r"usage limit|rate[ _-]?limit|hit your [\w' -]*limit|limit reached|"
    r"spend limit|out of usage|credit balance|resets? at|\bresets\b|\b429\b|"
    r"l[ií]mite de uso|se restablece|sin cupo|cupo agotado",
    re.IGNORECASE,
)


def _textos_de_error(salida: str, error: str, codigo: int) -> tuple[list[str], dict | None]:
    """Junta los textos donde puede venir el motivo. Vacío si no hubo error."""
    datos = None
    try:
        cargado = json.loads(salida)
        if isinstance(cargado, dict):
            datos = cargado
    except (json.JSONDecodeError, TypeError, ValueError):
        pass
    if datos is not None:
        hubo_error = codigo != 0 or bool(datos.get("is_error")) or datos.get("subtype") not in (None, "success")
        if not hubo_error:
            return [], datos
        textos = [str(datos.get("result") or ""), str(datos.get("error") or ""), str(datos.get("errors") or "")]
    else:
        textos = [salida or ""]
    textos.append(error or "")
    return [t for t in textos if t], datos


def _buscar_epoch(datos) -> int | None:
    """Busca un campo resets_at / resetsAt (segundos epoch) en el JSON, a cualquier profundidad."""
    if isinstance(datos, dict):
        for clave, valor in datos.items():
            if clave.lower().replace("_", "") in ("resetsat", "resetat") and isinstance(valor, (int, float)):
                return int(valor)
            encontrado = _buscar_epoch(valor)
            if encontrado is not None:
                return encontrado
    elif isinstance(datos, list):
        for valor in datos:
            encontrado = _buscar_epoch(valor)
            if encontrado is not None:
                return encontrado
    return None


def diagnosticar(salida: str, error: str = "", codigo: int = 0, ahora: datetime | None = None) -> Diagnostico | None:
    """Dice si la salida de claude es "sin sesión" o "sin cupo". None si es otra cosa o no hubo error."""
    textos, datos = _textos_de_error(salida, error, codigo)
    estado = datos.get("api_error_status") if datos else None
    junto = "\n".join(textos)
    if not junto and estado is None:
        return None
    if _PASAJERO.search(junto):
        return None
    if estado == 401 or _SIN_SESION.search(junto):
        return Diagnostico(SIN_SESION)
    if estado == 429 or _SIN_CUPO.search(junto):
        epoch = _buscar_epoch(datos) if datos else None
        vuelve = datetime.fromtimestamp(epoch) if epoch else extraer_hora_de_vuelta(junto, ahora)
        return Diagnostico(SIN_CUPO, vuelve)
    return None


_MESES = {
    "jan": 1, "ene": 1, "feb": 2, "mar": 3, "apr": 4, "abr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "ago": 8, "sep": 9, "set": 9, "oct": 10, "nov": 11, "dec": 12, "dic": 12,
}

_EPOCH = re.compile(r"\|\s*(\d{10})\b")
_HORA = re.compile(
    r"(?:resets?|restablece|vuelve|reinicia)\w*\s+(?:at\s+|a\s+las?\s+|el\s+)?"
    r"(?:(?P<mes>[a-z]{3})[a-z]*\.?\s+(?P<dia>\d{1,2}),?\s+(?:at\s+)?)?"
    r"(?P<h>\d{1,2})(?::(?P<m>\d{2}))?\s*(?P<ampm>[ap]\.?\s?m\.?)?",
    re.IGNORECASE,
)


def extraer_hora_de_vuelta(texto: str, ahora: datetime | None = None) -> datetime | None:
    """Saca la hora (local) a la que vuelve el cupo. None si el texto no la trae.

    Entiende "|1734567890", "resets 6pm", "resets at 6:30pm", "resets Dec 20, 9am",
    "resets 18:00" y "se restablece a las 18". Si viene una zona horaria entre
    paréntesis se ignora: Claude Code la muestra en la hora de la computadora.
    """
    ahora = ahora or datetime.now()
    epoch = _EPOCH.search(texto)
    if epoch:
        return datetime.fromtimestamp(int(epoch.group(1)))
    m = _HORA.search(texto)
    if not m:
        return None
    hora = int(m.group("h"))
    minuto = int(m.group("m") or 0)
    ampm = (m.group("ampm") or "").lower().replace(".", "").replace(" ", "")
    if ampm == "pm" and hora < 12:
        hora += 12
    elif ampm == "am" and hora == 12:
        hora = 0
    if hora > 23 or minuto > 59:
        return None
    if m.group("mes"):
        mes = _MESES.get(m.group("mes").lower())
        if not mes:
            return None
        try:
            fecha = datetime(ahora.year, mes, int(m.group("dia")), hora, minuto)
        except ValueError:
            return None
        if fecha < ahora - timedelta(days=1):
            fecha = fecha.replace(year=ahora.year + 1)
        return fecha
    fecha = ahora.replace(hour=hora, minute=minuto, second=0, microsecond=0)
    if fecha <= ahora:
        fecha += timedelta(days=1)
    return fecha


_DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


def _a_la_hora(momento: datetime) -> str:
    h, m = momento.hour, momento.minute
    if h == 0 and m == 0:
        return "a la medianoche"
    articulo = "a la" if h == 1 else "a las"
    return f"{articulo} {h}" if m == 0 else f"{articulo} {h}:{m:02d}"


def cuando_vuelve(vuelve_a: datetime | None, ahora: datetime | None = None) -> str:
    """'a las 18', 'mañana a las 9', 'el sábado a las 9' o 'más tarde'. Hora local, 24 h."""
    if vuelve_a is None:
        return "más tarde"
    ahora = ahora or datetime.now()
    dias = (vuelve_a.date() - ahora.date()).days
    if vuelve_a <= ahora or dias > 6:
        return "más tarde"
    hora = _a_la_hora(vuelve_a)
    if dias == 0:
        return hora
    if dias == 1:
        return f"mañana {hora}"
    return f"el {_DIAS[vuelve_a.weekday()]} {hora}"


def _quien(familiar: str | None) -> str:
    familiar = (familiar or "").strip()
    return familiar or "tu familiar"


def texto_sin_sesion(familiar: str | None = None) -> str:
    return textos.SIN_SESION.format(familiar=_quien(familiar))


def texto_sin_cupo(vuelve_a: datetime | None = None, familiar: str | None = None, ahora: datetime | None = None) -> str:
    cuando = cuando_vuelve(vuelve_a, ahora)
    inicio = textos.SIN_CUPO_HOY if cuando == "más tarde" or not cuando.startswith("el ") else textos.SIN_CUPO_POR_AHORA
    return f"{inicio} " + textos.SIN_CUPO.format(cuando=cuando, familiar=_quien(familiar))


def simulacion(valor: str | None, ahora: datetime | None = None) -> Diagnostico | None:
    """Lee GAUCHADA_SIMULAR. Devuelve el caso a simular, o None si no hay que simular."""
    valor = (valor or "").strip().lower()
    if valor not in SIMULACIONES:
        return None
    if valor == SIN_CUPO:
        ahora = ahora or datetime.now()
        vuelve = (ahora + timedelta(hours=3)).replace(minute=0, second=0, microsecond=0)
        return Diagnostico(SIN_CUPO, vuelve)
    return Diagnostico(valor)
