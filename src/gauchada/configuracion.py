"""Configuración que deja el familiar: notas, nombre y teléfono.

Se guarda en un archivo JSON legible en `%LOCALAPPDATA%\\Gauchada\\configuracion.json`.
Si el archivo no existe o está roto, se usan valores vacíos y el asistente sigue andando.
La ruta se puede pasar a mano (para los tests).
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass, replace
from pathlib import Path

log = logging.getLogger(__name__)

NOMBRE_ARCHIVO = "configuracion.json"
LARGO_MAXIMO_NOTAS = 2000  # caracteres
LARGO_MAXIMO_NOMBRE = 80
LARGO_MAXIMO_TELEFONO = 40
LARGO_MAXIMO_SITIOS = 2000  # T16


@dataclass
class Configuracion:
    notas: str = ""
    nombre_familiar: str = ""
    telefono_familiar: str = ""
    aviso_historial_visto: bool = False  # T21: la persona asistida ya leyó el aviso del historial
    # T16: bancos, billeteras y pagos que agrega el familiar (uno por renglón; ver plata.py).
    sitios_de_plata: str = ""
    # Opción: letra y botones grandes, pensado para personas mayores (ver estilo.py).
    modo_mayores: bool = False
    # Opción: que el asistente haga clic y escriba (apagado: solo marca, abre y busca).
    puede_actuar: bool = False
    # La pantalla donde trabaja el asistente, por su nombre de Windows ("" = la principal).
    pantalla: str = ""

    def recortada(self) -> "Configuracion":
        """Copia con cada campo limpio y dentro de su largo máximo."""
        return Configuracion(
            notas=self.notas.strip()[:LARGO_MAXIMO_NOTAS],
            nombre_familiar=" ".join(self.nombre_familiar.split())[:LARGO_MAXIMO_NOMBRE],
            telefono_familiar=" ".join(self.telefono_familiar.split())[:LARGO_MAXIMO_TELEFONO],
            aviso_historial_visto=self.aviso_historial_visto is True,
            sitios_de_plata=self.sitios_de_plata.strip()[:LARGO_MAXIMO_SITIOS],  # T16
            modo_mayores=self.modo_mayores is True,
            puede_actuar=self.puede_actuar is True,
            pantalla=self.pantalla.strip()[:64] if isinstance(self.pantalla, str) else "",
        )


def carpeta_por_defecto() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Gauchada"


def ruta_por_defecto() -> Path:
    return carpeta_por_defecto() / NOMBRE_ARCHIVO


def cargar(ruta: Path | None = None) -> Configuracion:
    """Lee la configuración. Nunca levanta: ante cualquier problema, valores vacíos."""
    ruta = ruta or ruta_por_defecto()
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return Configuracion()
    except (OSError, ValueError) as e:
        log.warning("No se pudo leer la configuración (%s); se usan valores vacíos.", e)
        return Configuracion()
    if not isinstance(datos, dict):
        log.warning("Configuración con forma inesperada; se usan valores vacíos.")
        return Configuracion()
    valores = {}
    for campo in ("notas", "nombre_familiar", "telefono_familiar", "sitios_de_plata", "pantalla"):  # T16: sitios
        valor = datos.get(campo, "")
        valores[campo] = valor if isinstance(valor, str) else ""
    valores["aviso_historial_visto"] = datos.get("aviso_historial_visto") is True
    valores["modo_mayores"] = datos.get("modo_mayores") is True
    valores["puede_actuar"] = datos.get("puede_actuar") is True
    return Configuracion(**valores).recortada()


def guardar(configuracion: Configuracion, ruta: Path | None = None) -> Configuracion:
    """Guarda la configuración (recortada) y devuelve lo que quedó guardado."""
    ruta = ruta or ruta_por_defecto()
    limpia = configuracion.recortada()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_name(ruta.name + ".nuevo")
    temporal.write_text(json.dumps(asdict(limpia), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporal, ruta)
    return limpia


def aviso_historial_visto(ruta: Path | None = None) -> bool:
    return cargar(ruta).aviso_historial_visto


def marcar_aviso_historial_visto(ruta: Path | None = None) -> None:
    """Deja anotado que la persona asistida ya vio el aviso. Nunca levanta."""
    try:
        guardar(replace(cargar(ruta), aviso_historial_visto=True), ruta)
    except OSError:
        log.exception("No se pudo guardar que se vio el aviso del historial")
