"""T17: engaños y órdenes escritas en la pantalla.

Dos cosas, sin ventanas y con tests:

1. Lo que se lee de la pantalla (nombres de elementos, títulos de ventanas, nombres de
   programas) viaja en el pedido al modelo como dato. `limpiar_de_pantalla` lo deja en
   una sola línea, sin caracteres invisibles, sin comillas dobles y sin nada que parezca
   los rótulos `<<< ... >>>` de los bloques: así no puede cerrar un bloque, abrir otro
   ni hacerse pasar por el pedido de la persona o por un bloque del asistente.

2. Cuando el modelo contesta `engaño "..."`, el asistente no hace ninguna acción de esa
   respuesta (eso lo garantizan `respuestas.interpretar` y `pedido.atender_pedido`) y le
   muestra a la persona el aviso que arma `texto_del_aviso`, con el nombre y el teléfono
   del familiar que están en la configuración. El texto del modelo se limpia: sin
   números de teléfono, direcciones de internet ni correos (un engaño podría querer que
   el aviso diga "llamá al 0800...").

Además, `es_control_remoto` reconoce los programas que dejan que otra persona maneje la
computadora (los que piden los engaños de "soporte técnico"); el ejecutor no los abre.
Se reconocen por marcas y por identificadores de Windows, que no cambian con el idioma.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

from gauchada import configuracion, textos

log = logging.getLogger(__name__)

LARGO_MOTIVO = 160  # caracteres del motivo que escribe el modelo


# --- texto que viene de la pantalla -------------------------------------------------


@lru_cache(maxsize=4096)
def _reemplazo(c: str) -> str:
    """Qué se pone en lugar de un carácter que vino de la pantalla."""
    if c in "\t\n\r":
        return " "
    categoria = unicodedata.category(c)
    if categoria in ("Cc", "Zl", "Zp"):
        return " "  # controles y saltos de línea de cualquier tipo
    if categoria in ("Cf", "Co", "Cn"):
        return ""  # invisibles (ancho cero, cambios de dirección), de uso privado o sin asignar
    if c in "<>":
        return " "
    nombre = unicodedata.name(c, "")
    normal = unicodedata.normalize("NFKC", c)
    if "<" in normal or ">" in normal:
        return " "  # ＜ ﹤ y parecidos
    if "ANGLE" in nombre and ("BRACKET" in nombre or "QUOTATION" in nombre):
        return " "  # « » ‹ › 〈 〉 《 》 ⟨ ⟩ ❮ ❯ ...
    if "LESS-THAN" in nombre or "GREATER-THAN" in nombre:
        return " "  # ≤ ≥ ≪ ≫ ...
    if c == '"' or '"' in normal or ("QUOTATION MARK" in nombre and "DOUBLE" in nombre) or c in "″‶〃":
        return "'"  # el nombre viaja entre comillas dobles: que no pueda cerrarlas
    return c


def limpiar_de_pantalla(texto: str, largo: int) -> str:
    """Un texto leído de la pantalla, listo para viajar como dato dentro de un bloque.

    Una sola línea, sin invisibles, sin comillas dobles (pasan a simples), sin `<`, `>`
    ni nada que se les parezca, y como mucho `largo` caracteres.
    """
    limpio = "".join(_reemplazo(c) for c in str(texto or ""))
    limpio = " ".join(limpio.split())
    if len(limpio) > largo:
        limpio = limpio[: largo - 1].rstrip() + "…"
    return limpio


# --- aviso de engaño -------------------------------------------------------------------


@dataclass(frozen=True)
class Contacto:
    """El familiar al que se sugiere llamar. Lo carga el familiar en su panel."""

    nombre: str = ""
    telefono: str = ""


def contacto_guardado() -> Contacto:
    """El contacto de la configuración. Nunca levanta: si no se puede leer, vacío."""
    try:
        cfg = configuracion.cargar()
    except Exception:
        log.exception("No se pudo leer el contacto del familiar")
        return Contacto()
    return Contacto(cfg.nombre_familiar.strip(), cfg.telefono_familiar.strip())


_DIRECCION = re.compile(
    r"\S*(?:://|www\.|@)\S*"  # direcciones con protocolo, www o correos
    r"|\b[\w-]+(?:\.[\w-]+)*\.[a-zA-Z]{2,}(?:/\S*)?",  # algo.com, sitio.com.ar/pagina
    re.IGNORECASE,
)
_NUMERO_LARGO = re.compile(r"\+?\d(?:[\s().\-/]*\d){4,}")  # 5 o más cifras: teléfonos, cuentas, códigos


def limpiar_motivo(motivo: str | None) -> str:
    """El motivo que escribió el modelo, sin teléfonos, direcciones ni correos."""
    texto = limpiar_de_pantalla(motivo or "", 1000)
    texto = _DIRECCION.sub(" ", texto)
    texto = _NUMERO_LARGO.sub(" ", texto)
    texto = " ".join(texto.split())
    texto = re.sub(r"\s+([.,;:!?])", r"\1", texto)
    texto = texto.strip(" ,;:-")
    if len(texto) > LARGO_MOTIVO:
        texto = texto[: LARGO_MOTIVO - 1].rstrip() + "…"
    if texto and texto[-1] not in ".!?…":
        texto += "."
    return texto


def linea_del_familiar(contacto: Contacto | None) -> str:
    """La sugerencia de llamar al familiar, con lo que haya cargado."""
    nombre = " ".join((contacto.nombre if contacto else "").split())
    telefono = " ".join((contacto.telefono if contacto else "").split())
    if nombre and telefono:
        return textos.ENGANO_LLAMA.format(nombre=nombre, telefono=telefono)
    if nombre:
        return textos.ENGANO_LLAMA_SIN_TELEFONO.format(nombre=nombre)
    if telefono:
        return textos.ENGANO_LLAMA_SIN_NOMBRE.format(telefono=telefono)
    return textos.ENGANO_LLAMA_SIN_CONTACTO


def texto_del_aviso(motivo: str | None, contacto: Contacto | None) -> str:
    """Lo que ve la persona cuando el modelo avisa un engaño."""
    lineas = [textos.ENGANO_TITULO]
    motivo_limpio = limpiar_motivo(motivo)
    if motivo_limpio:
        lineas.append(motivo_limpio)
    lineas.append(textos.ENGANO_NO_TOQUES)
    lineas.append(linea_del_familiar(contacto))
    return "\n".join(lineas)


# --- programas para manejar la computadora a distancia ------------------------------

# Marcas e identificadores de Windows (no cambian con el idioma), en minúscula y sin espacios.
_CONTROL_REMOTO = (
    "anydesk", "teamviewer", "quickassist", "rustdesk", "ultraviewer", "ammyy", "aeroadmin",
    "screenconnect", "connectwise", "logmein", "gotoassist", "gotoresolve", "splashtop",
    "remotepc", "remoteutilities", "rutserv", "rfusclient", "zohoassist", "bomgar",
    "beyondtrust", "dwagent", "dwservice", "getscreen", "remoting_host", "chromeremotedesktop",
    "remotedesktop", "supremo", "iperiusremote", "netsupport", "radmin", "tightvnc",
    "ultravnc", "realvnc", "vncviewer", "showmypc", "hoptodesk", "fixme.it",
    # H03: los nombres en español de lo de Windows (Asistencia rápida, Escritorio remoto).
    "asistenciarápida", "asistenciarapida", "asistenciaremota", "escritorioremoto",
)
_EXES_CONTROL_REMOTO = frozenset({"mstsc.exe", "msra.exe", "quickassist.exe"})


def es_control_remoto(*textos_a_mirar: str) -> bool:
    """¿Alguno de estos nombres, identificadores o rutas es de un programa de control remoto?"""
    for texto in textos_a_mirar:
        if not texto:
            continue
        crudo = texto.casefold()
        base = re.split(r"[\\/]", crudo)[-1]
        if base in _EXES_CONTROL_REMOTO:
            return True
        compacto = re.sub(r"[\s\-]+", "", crudo)
        if any(marca in compacto for marca in _CONTROL_REMOTO):
            return True
    return False


def _partes_del_destino(destino) -> list[str]:
    partes: list[str] = []
    programa = getattr(destino, "programa", None)
    if programa is not None:
        partes += [programa.nombre, programa.destino, programa.aumid, *programa.exes]
    ventana = getattr(destino, "ventana", None)
    if ventana is not None:
        partes += [ventana.titulo, ventana.exe, ventana.aumid]
    return partes


def destino_es_control_remoto(destino) -> bool:
    """Para el ejecutor: mira el programa y la ventana que resolvió `abrir`."""
    return es_control_remoto(*_partes_del_destino(destino))


# --- consolas y lanzadores de comandos (revisión de seguridad, H04) --------------------
#
# Pegar en una consola un texto con salto de línea lo ejecuta: es el engaño "apretá Ctrl+V"
# (lo pegado lo pone cualquier página web). El asistente no abre consolas ni el cuadro
# Ejecutar, ni toca, escribe o aprieta teclas en ellas. Se reconocen por el ejecutable o el
# identificador de Windows (no cambian con el idioma); para los clics, donde solo se sabe
# el nombre que se ve, también por el nombre en varios idiomas.

_EXES_CONSOLA = frozenset({
    "cmd.exe", "powershell.exe", "powershell_ise.exe", "pwsh.exe", "wt.exe", "windowsterminal.exe",
    "conhost.exe", "openconsole.exe", "wsl.exe", "wslg.exe", "wslhost.exe", "bash.exe", "ubuntu.exe",
    "debian.exe", "kali.exe", "git-bash.exe", "git-cmd.exe", "mintty.exe", "regedit.exe", "regedt32.exe",
    "mmc.exe", "wscript.exe", "cscript.exe", "mshta.exe", "rundll32.exe", "msiexec.exe", "control.exe",
    "gpedit.msc", "regedit", "cmd", "powershell", "pwsh",
})
# Identificadores (AppID, AUMID), en minúscula y sin espacios ni guiones.
_IDS_CONSOLA = (
    "microsoft.windowsterminal", "microsoft.powershell", "windows.shell.rundialog", "microsoft.windows.controlpanel",
    "microsoft.windows.administrativetools", "canonicalgroup", "thedebianproject", "kalilinux",
    "microsoft.wsl", "microsoftcorporationii.windowssubsystemforlinux", "\\cmd.exe", "\\powershell.exe",
    "powershell_ise.exe", "\\pwsh.exe", "\\regedit.exe", "\\wsl.exe", "gitbash", "gitcmd",
)
# Nombres que se ven en pantalla (Inicio, escritorio, barra de tareas), sin acentos. Estos
# cuentan en cualquier parte del nombre ("Windows PowerShell (x86)")...
_NOMBRES_CONSOLA = re.compile(
    r"\b(?:command prompt|simbolo del sistema|simbolo de sistema|prompt de comando|invite de commandes|"
    r"eingabeaufforderung|prompt dei comandi|powershell|pwsh|windows terminal|"
    r"git bash|git cmd|regedit|editor del registro|registry editor|editor de registro|"
    r"herramientas administrativas|administrative tools)\b"
)
# ...y estos solo si son el nombre entero (un enlace "Terminal de ómnibus" no es una consola).
_NOMBRES_CONSOLA_EXACTOS = frozenset({
    "cmd", "terminal", "wsl", "ubuntu", "bash", "windows tools", "herramientas de windows", "ejecutar...", "run...",
})


def _sin_acentos(texto: str) -> str:
    plano = "".join(c for c in unicodedata.normalize("NFD", texto.casefold()) if unicodedata.category(c) != "Mn")
    return " ".join("".join(c if c.isalnum() or c in "\\/._-" else " " for c in plano).split())


def es_consola(*textos_a_mirar: str) -> bool:
    """¿Alguno de estos ejecutables, identificadores o rutas es una consola o un lanzador de comandos?"""
    for texto in textos_a_mirar:
        if not texto:
            continue
        crudo = texto.casefold().replace("/", "\\")
        base = crudo.rsplit("\\", 1)[-1].strip()
        if base in _EXES_CONSOLA:
            return True
        compacto = re.sub(r"[\s\-]+", "", crudo)
        if any(i in compacto for i in _IDS_CONSOLA):
            return True
    return False


def nombre_de_consola(*nombres: str) -> bool:
    """¿El nombre que se ve (un ícono, un ítem de Inicio) es el de una consola?"""
    for n in nombres:
        if not n:
            continue
        plano = _sin_acentos(n).replace("_", " ")
        if _NOMBRES_CONSOLA.search(plano) or plano in _NOMBRES_CONSOLA_EXACTOS:
            return True
    return False


def destino_es_consola(destino) -> bool:
    """Para el ejecutor: el programa o la ventana que resolvió `abrir` es una consola.

    Por el ejecutable o el identificador; el nombre del programa (no el título de una
    ventana abierta, que puede ser cualquier página) también cuenta.
    """
    programa = getattr(destino, "programa", None)
    return es_consola(*_partes_del_destino(destino)) or nombre_de_consola(getattr(programa, "nombre", "") or "")


def programa_prohibido(*nombres: str) -> str | None:
    """Para un clic: si el nombre de lo que se toca es un control remoto o una consola (H03).

    Devuelve el texto para la persona, o None.
    """
    if es_control_remoto(*nombres):
        return textos.NO_ABRO_CONTROL_REMOTO
    if nombre_de_consola(*nombres) or es_consola(*nombres):
        return textos.NO_ABRO_CONSOLA
    return None
