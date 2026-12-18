"""Historial: lo que pidió la persona asistida y lo que hizo el asistente, solo en texto.

Se guarda en `%LOCALAPPDATA%\\Gauchada\\historial\\`, un archivo por día (`AAAA-MM-DD.txt`),
con una entrada por línea en JSON legible. Nada de capturas ni audio.

- Los días con más de 30 días se borran solos (al arrancar y una vez por día).
- Si el pedido o el mensaje parecen traer una contraseña, se guarda un aviso en su lugar.
- Las acciones se anotan como descripciones sin contenido: nunca el texto de un mensaje
  que se escribió o se mandó ("Escribió un mensaje en WhatsApp", no lo que decía).
- Nunca falla hacia la persona: si no puede escribir, lo anota en el log y sigue.
"""

from __future__ import annotations

import json
import logging
import re
import shutil
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

from gauchada import configuracion, textos

log = logging.getLogger(__name__)

NOMBRE_CARPETA = "historial"
DIAS_QUE_SE_GUARDA = 30
LARGO_MAXIMO = 2000  # caracteres por campo
SIN_CONTRASENA = "[no se guarda: mencionaba una contraseña]"
AVISO_DE_ENGANO = "Engaño: avisó que en la pantalla parecía haber un engaño. No hizo ninguna acción."  # T17

_NOMBRE_DE_DIA = re.compile(r"^(\d{4}-\d{2}-\d{2})\.txt$")

Reloj = Callable[[], datetime]


def carpeta_por_defecto() -> Path:
    return configuracion.carpeta_por_defecto() / NOMBRE_CARPETA


# Contraseñas

_PALABRA_SECRETA = r"(?:contrasenas?|password|passwd|clave|codigo|pin)"
_PARECE_CONTRASENA = (
    # "mi contraseña es…", "la clave de gmail es…", "el código: 1234", "pin = 1234"
    re.compile(rf"\b{_PALABRA_SECRETA}\b[^.?!\n]{{0,40}}?(?:\b(?:es|era|son)\b|[:=])"),
    # "ponele la clave 1234", "el pin 4321"
    re.compile(rf"\b{_PALABRA_SECRETA}\s+\d{{3,}}"),
)


def _sin_acentos(texto: str) -> str:
    descompuesto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")


def menciona_contrasena(texto: str) -> bool:
    """¿El texto parece traer una contraseña, clave, código o pin?"""
    plano = _sin_acentos(texto)
    if any(patron.search(plano) for patron in _PARECE_CONTRASENA):
        return True
    from gauchada.contrasenas import trae_secreto  # T14: también "la del banco es 1234", "1234 es mi pin"

    return trae_secreto(texto)


def tapar_contrasenas(texto: str) -> str:
    """Devuelve el texto tal cual, o el aviso si parece traer una contraseña."""
    return SIN_CONTRASENA if menciona_contrasena(texto) else texto


# Resumen de un pedido

_ERRORES = {
    textos.SIN_INTERNET: "Error: no había internet",
    textos.DEMORA: "Error: Claude tardó demasiado",
    textos.FALLA: "Error: Claude no pudo responder",
    textos.SIN_CAPTURA: "Error: no se pudo sacar la captura de la pantalla",
    textos.PEDIDO_VACIO: "No había pedido",
}
_ERRORES_QUE_EMPIEZAN = {
    textos.SIN_SESION.split("{")[0]: "Error: Claude Code sin sesión iniciada",
    textos.SIN_CUPO_HOY: "Error: sin cupo de Claude",
    textos.SIN_CUPO_POR_AHORA: "Error: sin cupo de Claude",
}


def resumir(resultado) -> list[str]:
    """Qué hizo el asistente con un pedido, en frases cortas, a partir de su Resultado.

    Si el Resultado trae `acciones` (tickets que vienen), se suman tal cual: tienen que ser
    descripciones sin contenido.
    """
    if getattr(resultado, "engano", False) is True:  # T17: sin copiar lo que decía la pantalla
        return [AVISO_DE_ENGANO]
    texto = getattr(resultado, "texto", "") or ""
    marcas = list(getattr(resultado, "marcas", None) or [])
    resumen: list[str] = []
    error = _ERRORES.get(texto)
    if error is None:
        error = next((r for inicio, r in _ERRORES_QUE_EMPIEZAN.items() if texto.startswith(inicio)), None)
    if error:
        resumen.append(error)
    if marcas:
        resumen.append("Dibujó 1 marca" if len(marcas) == 1 else f"Dibujó {len(marcas)} marcas")
    resumen.extend(str(a) for a in (getattr(resultado, "acciones", None) or []))
    if not resumen:
        resumen.append("Solo mostró un mensaje")
    return resumen


# Entradas

@dataclass
class Entrada:
    momento: datetime
    pedido: str
    mensaje: str
    acciones: list[str] = field(default_factory=list)

    def a_linea(self) -> str:
        return json.dumps(
            {
                "momento": self.momento.isoformat(timespec="seconds"),
                "pedido": self.pedido,
                "mensaje": self.mensaje,
                "acciones": self.acciones,
            },
            ensure_ascii=False,
        )

    @classmethod
    def de_linea(cls, linea: str) -> "Entrada | None":
        try:
            datos = json.loads(linea)
            acciones = datos.get("acciones") or []
            return cls(
                momento=datetime.fromisoformat(datos["momento"]),
                pedido=str(datos.get("pedido", "")),
                mensaje=str(datos.get("mensaje", "")),
                acciones=[str(a) for a in acciones] if isinstance(acciones, list) else [],
            )
        except (ValueError, KeyError, TypeError, AttributeError):
            return None


def _limpio(texto: str) -> str:
    return tapar_contrasenas(" ".join(str(texto).split()))[:LARGO_MAXIMO]


# Revisión de seguridad (H09): lo que va entre comillas en un pedido o un mensaje suele ser
# el texto de un mensaje ("escribile 'llego tarde' a Juan"): no se guarda 30 días. Una sola
# palabra entre comillas ('Decime "seguí"') queda: no es un mensaje.
SIN_EL_TEXTO = "[…]"
_ENTRE_COMILLAS = re.compile(r'"[^"]+"|“[^”]+”|«[^»]+»|\'[^\']+\'|‘[^’]+’')


def sin_lo_citado(texto: str) -> str:
    return _ENTRE_COMILLAS.sub(lambda m: SIN_EL_TEXTO if " " in m.group(0).strip() else m.group(0), str(texto))


class Historial:
    def __init__(self, carpeta: Path | None = None, reloj: Reloj = datetime.now) -> None:
        self._carpeta = carpeta
        self._reloj = reloj
        self._ultima_limpieza: date | None = None

    @property
    def carpeta(self) -> Path:
        return self._carpeta or carpeta_por_defecto()

    def _archivo(self, dia: date) -> Path:
        return self.carpeta / f"{dia.isoformat()}.txt"

    def _dias_guardados(self) -> list[tuple[date, Path]]:
        dias = []
        try:
            archivos = list(self.carpeta.iterdir())
        except OSError:
            return []
        for archivo in archivos:
            encontrado = _NOMBRE_DE_DIA.match(archivo.name)
            if not encontrado or not archivo.is_file():
                continue
            try:
                dias.append((date.fromisoformat(encontrado.group(1)), archivo))
            except ValueError:
                continue
        return dias

    def anotar(self, pedido: str, mensaje: str, acciones: list[str] | None = None) -> bool:
        """Agrega una entrada al día de hoy. Nunca levanta; devuelve si pudo guardar."""
        try:
            ahora = self._reloj()
            if self._ultima_limpieza != ahora.date():
                self.limpiar_viejos()
            entrada = Entrada(
                momento=ahora.replace(microsecond=0),
                pedido=_limpio(sin_lo_citado(pedido)),
                mensaje=_limpio(sin_lo_citado(mensaje)),
                acciones=[_limpio(a) for a in (acciones or [])],
            )
            archivo = self._archivo(ahora.date())
            archivo.parent.mkdir(parents=True, exist_ok=True)
            with archivo.open("a", encoding="utf-8") as f:
                f.write(entrada.a_linea() + "\n")
            return True
        except Exception:
            log.exception("No se pudo anotar en el historial")
            return False

    def anotar_resultado(self, pedido: str, resultado) -> bool:
        """Anota un pedido con su Resultado (ver `pedido.Resultado`)."""
        try:
            mensaje = getattr(resultado, "texto", "")
            if getattr(resultado, "engano", False) is True:
                mensaje = textos.ENGANO_HISTORIAL  # T17: el aviso fijo, no lo que decía la pantalla
            elif getattr(resultado, "confirmacion", None) is not None:
                mensaje = textos.CONFIRMACION_HISTORIAL_PEDIDA  # T15: la pregunta puede traer el mensaje
            return self.anotar(pedido, mensaje, resumir(resultado))
        except Exception:
            log.exception("No se pudo anotar en el historial")
            return False

    def limpiar_viejos(self) -> int:
        """Borra los días con más de 30 días. Nunca levanta; devuelve cuántos borró."""
        borrados = 0
        try:
            hoy = self._reloj().date()
            self._ultima_limpieza = hoy
            limite = hoy - timedelta(days=DIAS_QUE_SE_GUARDA)
            for dia, archivo in self._dias_guardados():
                if dia < limite:
                    try:
                        archivo.unlink()
                        borrados += 1
                    except OSError:
                        log.warning("No se pudo borrar el historial viejo %s", archivo.name)
        except Exception:
            log.exception("Falló la limpieza del historial")
        if borrados:
            log.info("Se borraron %d días viejos del historial", borrados)
        return borrados

    def leer(self) -> list[tuple[date, list[Entrada]]]:
        """Días guardados, el más reciente arriba; dentro de cada día, la entrada más nueva arriba."""
        self.limpiar_viejos()
        dias = []
        for dia, archivo in sorted(self._dias_guardados(), reverse=True):
            try:
                lineas = archivo.read_text(encoding="utf-8").splitlines()
            except OSError:
                log.warning("No se pudo leer el historial %s", archivo.name)
                continue
            entradas = [e for e in (Entrada.de_linea(l) for l in lineas if l.strip()) if e]
            if entradas:
                entradas.sort(key=lambda e: e.momento, reverse=True)
                dias.append((dia, entradas))
        return dias

    def borrar_todo(self) -> bool:
        """Borra todo el historial. Devuelve si quedó vacío."""
        try:
            shutil.rmtree(self.carpeta)
        except FileNotFoundError:
            pass
        except OSError:
            log.exception("No se pudo borrar el historial")
            return False
        log.info("El familiar borró el historial")
        return True
