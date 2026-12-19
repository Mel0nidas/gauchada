"""Arranque con Windows: un acceso directo en la carpeta Inicio del usuario.

No pide permisos de administrador: la carpeta es del usuario. El familiar lo
instala una vez con `python -m gauchada --instalar-inicio` y lo saca con
`python -m gauchada --quitar-inicio`.

El acceso directo (.lnk) se crea con PowerShell y el objeto WScript.Shell, que
vienen con Windows; así no hace falta ninguna dependencia nueva.
"""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

NOMBRE_ACCESO = "Gauchada.lnk"
_INICIO = Path("Microsoft") / "Windows" / "Start Menu" / "Programs" / "Startup"


def carpeta_inicio(appdata: str | os.PathLike | None = None) -> Path:
    """Carpeta Inicio del usuario (%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Startup)."""
    base = appdata if appdata is not None else os.environ.get("APPDATA")
    if not base:
        raise RuntimeError("No se encontró la carpeta APPDATA del usuario.")
    return Path(base) / _INICIO


def ruta_acceso(appdata: str | os.PathLike | None = None) -> Path:
    return carpeta_inicio(appdata) / NOMBRE_ACCESO


def python_sin_consola(ejecutable: str | os.PathLike | None = None) -> Path:
    """El pythonw.exe al lado del python que corre ahora, para que no se abra una consola."""
    actual = Path(ejecutable if ejecutable is not None else sys.executable)
    if ejecutable is None and getattr(sys, "frozen", False):
        ventana = actual.with_name("Gauchada.exe")  # el descargable: el de ventana, no el de consola
        return ventana if ventana.exists() else actual
    sin_consola = actual.with_name("pythonw.exe")
    return sin_consola if sin_consola.exists() else actual


@dataclass(frozen=True)
class AccesoDirecto:
    destino: Path  # el .lnk
    programa: Path  # pythonw.exe
    argumentos: str
    carpeta_de_trabajo: Path


def armar_acceso(
    appdata: str | os.PathLike | None = None,
    ejecutable: str | os.PathLike | None = None,
    carpeta_de_trabajo: str | os.PathLike | None = None,
) -> AccesoDirecto:
    return AccesoDirecto(
        destino=ruta_acceso(appdata),
        programa=python_sin_consola(ejecutable),
        # Instalado como programa (Gauchada.exe) no hace falta "-m gauchada".
        argumentos="" if ejecutable is None and getattr(sys, "frozen", False) else "-m gauchada",
        carpeta_de_trabajo=Path(carpeta_de_trabajo if carpeta_de_trabajo is not None else Path.home()),
    )


def _comillas_ps(texto: str) -> str:
    """Texto entre comillas simples de PowerShell (la comilla simple se duplica)."""
    return "'" + str(texto).replace("'", "''") + "'"


def script_powershell(acceso: AccesoDirecto) -> str:
    return "; ".join(
        [
            "$ErrorActionPreference = 'Stop'",
            "$s = (New-Object -ComObject WScript.Shell).CreateShortcut(" + _comillas_ps(acceso.destino) + ")",
            "$s.TargetPath = " + _comillas_ps(acceso.programa),
            "$s.Arguments = " + _comillas_ps(acceso.argumentos),
            "$s.WorkingDirectory = " + _comillas_ps(acceso.carpeta_de_trabajo),
            "$s.Description = 'Gauchada: el asistente'",
            "$s.Save()",
        ]
    )


Ejecutar = Callable[..., subprocess.CompletedProcess]


def instalar(acceso: AccesoDirecto | None = None, ejecutar: Ejecutar = subprocess.run) -> Path:
    """Crea (o reemplaza) el acceso directo. Devuelve su ruta."""
    acceso = acceso or armar_acceso()
    acceso.destino.parent.mkdir(parents=True, exist_ok=True)
    ejecutar(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", script_powershell(acceso)],
        check=True,
        capture_output=True,
    )
    return acceso.destino


def quitar(destino: Path | None = None) -> bool:
    """Borra el acceso directo. Devuelve si había uno."""
    destino = destino or ruta_acceso()
    if destino.exists():
        destino.unlink()
        return True
    return False
