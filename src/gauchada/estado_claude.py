"""¿Está Claude Code instalado y con la sesión iniciada? Para el panel del familiar.

- Instalado: existe el programa `claude` y `claude --version` contesta.
- Sesión: `claude auth status --json`, el comando de estado del propio Claude Code.
  De su respuesta se usa solo el campo `loggedIn`; el resto se descarta sin
  guardarlo ni mostrarlo. Nunca se abren los archivos de credenciales.
- Si no se puede saber, el panel ofrece "Probar": un pedido mínimo a Claude.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from enum import Enum
from typing import Callable

from gauchada.motor import ErrorDelMotor, entorno_limpio, leer_salida_json

log = logging.getLogger(__name__)

TIEMPO_LIMITE_ESTADO = 20  # segundos
TIEMPO_LIMITE_PRUEBA = 60

Buscar = Callable[[str], "str | None"]
Ejecutar = Callable[..., subprocess.CompletedProcess]


class Estado(Enum):
    LISTO = "listo"
    NO_INSTALADO = "no_instalado"
    SIN_SESION = "sin_sesion"
    NO_SE_SABE = "no_se_sabe"


@dataclass
class ResultadoEstado:
    estado: Estado
    version: str = ""


TEXTOS = {
    Estado.LISTO: "Claude Code está instalado y con la sesión iniciada.",
    Estado.NO_INSTALADO: (
        "Claude Code no está instalado (no encuentro el programa «claude»).\n"
        "Qué hacer: instalarlo desde https://claude.com/claude-code, abrir una terminal "
        "nueva y escribir «claude» para iniciar sesión. Después tocá «Volver a comprobar»."
    ),
    Estado.SIN_SESION: (
        "Claude Code está instalado pero no tiene la sesión iniciada.\n"
        "Qué hacer: abrir una terminal, escribir «claude auth login» (o «claude» y después "
        "/login) y entrar con la cuenta de Claude. Después tocá «Volver a comprobar»."
    ),
    Estado.NO_SE_SABE: (
        "No pude comprobar si Claude Code tiene la sesión iniciada.\n"
        "Tocá «Probar» para hacerle un pedido mínimo a Claude (gasta un poquito del cupo)."
    ),
}


def _opciones_de_proceso(carpeta: str) -> dict:
    opciones = {
        "stdin": subprocess.DEVNULL,
        "capture_output": True,
        "cwd": carpeta,
        "env": entorno_limpio(dict(os.environ)),
    }
    if os.name == "nt":
        opciones["creationflags"] = subprocess.CREATE_NO_WINDOW
    return opciones


def _correr(ejecutar: Ejecutar, comando: list[str], tiempo_limite: float) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory(prefix="gauchada-estado-") as carpeta:
        return ejecutar(comando, timeout=tiempo_limite, **_opciones_de_proceso(carpeta))


def leer_sesion(salida: str) -> bool | None:
    """Saca `loggedIn` de `claude auth status --json`. None si no se entiende."""
    try:
        datos = json.loads(salida)
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(datos, dict):
        return None
    valor = datos.get("loggedIn")
    return valor if isinstance(valor, bool) else None


def comprobar(buscar: Buscar = shutil.which, ejecutar: Ejecutar = subprocess.run) -> ResultadoEstado:
    ejecutable = buscar("claude")
    if not ejecutable:
        return ResultadoEstado(Estado.NO_INSTALADO)
    try:
        proceso = _correr(ejecutar, [ejecutable, "--version"], TIEMPO_LIMITE_ESTADO)
    except (OSError, subprocess.TimeoutExpired) as e:
        log.warning("claude --version no anduvo: %s", e)
        return ResultadoEstado(Estado.NO_INSTALADO)
    if proceso.returncode != 0:
        return ResultadoEstado(Estado.NO_INSTALADO)
    version = (proceso.stdout or b"").decode("utf-8", errors="replace").strip().splitlines()
    version = version[0][:80] if version else ""
    try:
        proceso = _correr(ejecutar, [ejecutable, "auth", "status", "--json"], TIEMPO_LIMITE_ESTADO)
    except (OSError, subprocess.TimeoutExpired) as e:
        log.warning("claude auth status no anduvo: %s", e)
        return ResultadoEstado(Estado.NO_SE_SABE, version)
    sesion = leer_sesion((proceso.stdout or b"").decode("utf-8", errors="replace"))
    if sesion is True:
        return ResultadoEstado(Estado.LISTO, version)
    if sesion is False:
        return ResultadoEstado(Estado.SIN_SESION, version)
    return ResultadoEstado(Estado.NO_SE_SABE, version)


def probar(buscar: Buscar = shutil.which, ejecutar: Ejecutar = subprocess.run) -> bool:
    """Pedido mínimo a Claude, sin herramientas. True si contestó bien."""
    ejecutable = buscar("claude")
    if not ejecutable:
        return False
    comando = [
        ejecutable,
        "-p", "Respondé solamente: ok",
        "--model", "haiku",
        "--tools", "",
        "--strict-mcp-config",
        "--disable-slash-commands",
        "--no-session-persistence",
        "--setting-sources", "project",
        "--output-format", "json",
    ]
    try:
        proceso = _correr(ejecutar, comando, TIEMPO_LIMITE_PRUEBA)
    except (OSError, subprocess.TimeoutExpired) as e:
        log.warning("La prueba con claude no anduvo: %s", e)
        return False
    if proceso.returncode != 0:
        return False
    try:
        leer_salida_json((proceso.stdout or b"").decode("utf-8", errors="replace"))
    except ErrorDelMotor:
        return False
    return True
