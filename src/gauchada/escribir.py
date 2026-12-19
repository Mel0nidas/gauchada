"""T13: escribir, desplazarse y usar atajos de teclado.

Tres acciones nuevas, todas por el ejecutor único (`acciones.Ejecutor`):

- `escribir #N "texto"`: toca el campo N con el cursor propio (el clic de T12), se fija
  que el foco quedó en ese mismo campo y escribe el texto de a poco.
- `bajar` / `subir`: mueve la ruedita del mouse sobre la ventana de adelante, unos pocos
  toques.
- `atajo "ctrl+c"`: aprieta un atajo de una lista cerrada y corta (copiar, pegar,
  deshacer, cerrar pestaña).

Seguridad (en el código, no solo en las instrucciones al modelo):
- Apagado por defecto, con el mismo interruptor del clic (`clic.clic_activado()`, la
  variable `GAUCHADA_CLIC=1`). Apagado no se manda ninguna tecla ni se mueve la ruedita:
  la persona ve qué hacer y, al escribir, una marca en el campo.
- Nunca se escribe en un campo de contraseña: ni si el campo elegido lo es, ni si al
  tocarlo o en cualquier tramo el foco está en uno. Tampoco se aprieta un atajo con el
  foco en una contraseña.
- Nunca Enter ni ninguna tecla que envíe, confirme o cierre: los atajos son una lista
  cerrada (`ATAJOS`); todo lo demás se rechaza. El texto se escribe como caracteres
  (Unicode), nunca como teclas especiales, y se le sacan los saltos de línea, los
  tabuladores y todo carácter de control antes de escribir (`limpiar_texto`).
- Antes de escribir se verifica que el foco quedó en el campo pedido y que se puede
  escribir ahí (no una página web entera ni algo de solo lectura). En cada tramo se
  vuelve a mirar: si el foco se fue a otro lado o cambió la ventana de adelante, se para.
- Nunca en ventanas del asistente.
- Entre tramo y tramo se sale de `propio()` (el `freno.accion_propia()` de T11) y se
  consulta `puede_seguir()`: si la persona toca el teclado o el mouse, se frena.
- No depende del idioma ni de la distribución del teclado: el texto va como Unicode y
  los atajos como teclas virtuales de Windows (la tecla C es la C en cualquier teclado).

Mandar lo escrito (Enter, el botón de enviar) es de T15. Las contraseñas, de T14.
"""

from __future__ import annotations

import contextlib
import logging
import os
import re
import sys
import threading
import time
import unicodedata
from dataclasses import dataclass
from typing import Callable

from gauchada import textos
from gauchada.clic import Clicador, Hecho, Rechazo, clic_activado, mismo_elemento, propio_con, ubicar
from gauchada.elementos import CAMPO_DE_CONTRASENA, Elemento, limpiar_nombre, marca_de_elemento, nombre_de_tipo
from gauchada.enganos import es_consola  # H04
from gauchada.marcas import Escala

from gauchada import pantalla

log = logging.getLogger(__name__)

LARGO_MAXIMO = 500  # caracteres que se escriben como mucho de una vez
TRAMO = 4  # caracteres por tramo: entre tramo y tramo se consulta el freno y se mira el foco
PAUSA_LETRA = 0.03  # segundos entre letra y letra: se ve escribir, no aparece todo de golpe
PAUSA_LETRA_RAPIDA = 0.006  # fuera del modo para personas mayores
ESPERA_FOCO = 0.25  # segundos que se espera después de tocar el campo, antes de mirar el foco
TOQUES_DE_RUEDA = 4  # "un poco": cada toque de la ruedita son unas 3 líneas
PAUSA_RUEDA = 0.12
TIPOS_PARA_ESCRIBIR = ("campo", "área de texto", "lista desplegable")


def escritura_activada(entorno: dict | None = None) -> bool:
    """Mismo interruptor que el clic: solo con GAUCHADA_CLIC=1."""
    return clic_activado(entorno)


# --- el texto (sin Windows) ---

# Lo que cortaría una línea: se vuelve un espacio (así nunca "aprieta Enter" escribiendo).
_CORTES = {"\r", "\n", "\t", "\v", "\f", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029"}
# Marcas invisibles de dirección del texto: pueden esconder lo que se escribe.
_DIRECCION = {chr(c) for c in (*range(0x202A, 0x202F), *range(0x2066, 0x206A), 0x200E, 0x200F, 0x061C)}


def limpiar_texto(texto: str) -> str:
    """El texto tal como se va a escribir: en una sola línea y sin caracteres de control.

    - Saltos de línea y tabuladores se vuelven espacios (nunca Enter ni Tab).
    - Se sacan los demás caracteres de control, las marcas de dirección y los pedazos
      sueltos de caracteres rotos.
    - Acentos, eñes, signos del español y emojis quedan como están.
    """
    texto = unicodedata.normalize("NFC", texto)
    salida = []
    for c in texto:
        if c in _CORTES:
            salida.append(" ")
        elif c in _DIRECCION or unicodedata.category(c) in ("Cc", "Cs"):
            continue
        else:
            salida.append(c)
    return re.sub(r" {2,}", " ", "".join(salida)).strip()


def tramos(texto: str, largo: int = TRAMO) -> list[str]:
    return [texto[i : i + largo] for i in range(0, len(texto), largo)]


def unidades_utf16(caracter: str) -> list[int]:
    """Lo que se le manda a Windows por cada carácter (los emojis van en dos partes)."""
    datos = caracter.encode("utf-16-le")
    return [int.from_bytes(datos[i : i + 2], "little") for i in range(0, len(datos), 2)]


def corto(texto: str, largo: int = 80) -> str:
    return texto if len(texto) <= largo else texto[: largo - 1] + "…"


# --- los atajos (sin Windows) ---

VK_CONTROL = 0x11
VK_END = 0x23
VK_PACKET = 0xE7  # así anota Windows las letras que se mandan como Unicode
_LADOS_DE_CTRL = (0xA2, 0xA3)  # Windows también marca el Ctrl izquierdo o derecho


def _con_calma() -> bool:
    from gauchada.clic import _con_calma as con_calma

    return con_calma()


@dataclass(frozen=True)
class Atajo:
    nombre: str  # para la persona y el historial: "copiar"
    teclas: tuple[int, ...]  # teclas virtuales de Windows, en el orden en que se aprietan
    para_ver: str  # cómo lo hace la persona: "Ctrl y C"
    solo_navegador: bool = False


# La lista cerrada. Todo lo que no esté acá se rechaza: Enter, Tab, Alt+F4, Ctrl+Enter,
# Ctrl+S, Supr, etc. Ninguno de estos envía, confirma ni cierra un programa.
ATAJOS: dict[str, Atajo] = {
    "ctrl+c": Atajo("copiar", (VK_CONTROL, 0x43), "Ctrl y C"),
    "ctrl+v": Atajo("pegar", (VK_CONTROL, 0x56), "Ctrl y V"),
    "ctrl+z": Atajo("deshacer", (VK_CONTROL, 0x5A), "Ctrl y Z"),
    # Cerrar pestaña solo en un navegador: en otros programas Ctrl+W cierra la ventana o el documento.
    "ctrl+w": Atajo("cerrar pestaña", (VK_CONTROL, 0x57), "Ctrl y W", solo_navegador=True),
}
_POR_NOMBRE = {
    "copiar": "ctrl+c",
    "pegar": "ctrl+v",
    "deshacer": "ctrl+z",
    "cerrar pestaña": "ctrl+w",
    "cerrar pestana": "ctrl+w",
}
_MODIFICADORES = {"control": "ctrl", "ctl": "ctrl", "strg": "ctrl"}

# Por el nombre del ejecutable, que no cambia con el idioma.
NAVEGADORES = frozenset(
    {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe", "vivaldi.exe", "iexplore.exe"}
)


def normalizar_atajo(texto: str) -> str | None:
    """La clave del atajo en `ATAJOS` ("Control + C" → "ctrl+c"), o None si no está permitido."""
    crudo = " ".join(unicodedata.normalize("NFC", texto).lower().split())
    if crudo in _POR_NOMBRE:
        return _POR_NOMBRE[crudo]
    partes = [p.strip() for p in re.split(r"[+\-]", crudo.replace(" ", ""))]
    if len(partes) != 2 or not all(partes):
        return None
    partes = [_MODIFICADORES.get(p, p) for p in partes]
    if partes[1] == "ctrl":  # "c+ctrl"
        partes.reverse()
    clave = "+".join(partes)
    return clave if clave in ATAJOS else None


def es_navegador(ejecutable: str | None) -> bool:
    if not ejecutable:
        return False
    return ejecutable.replace("/", "\\").rsplit("\\", 1)[-1].lower() in NAVEGADORES


# --- el foco (sin Windows) ---


@dataclass(frozen=True)
class Foco:
    """El elemento que tiene el foco del teclado (lo que Windows informa). Nunca su valor."""

    tipo_de_control: int
    nombre: str
    x: int
    y: int
    ancho: int
    alto: int
    pid: int
    contrasena: bool
    editable: bool  # admite escribir: tiene valor y no es de solo lectura

    @property
    def tipo(self) -> str | None:
        return nombre_de_tipo(self.tipo_de_control, self.contrasena)

    def como_elemento(self) -> Elemento:
        return Elemento(self.tipo or "", limpiar_nombre(self.nombre), self.x, self.y, self.ancho, self.alto)


def _adentro(chico: Elemento, grande: Elemento, tolerancia: int = 4) -> bool:
    return (
        chico.x >= grande.x - tolerancia
        and chico.y >= grande.y - tolerancia
        and chico.x + chico.ancho <= grande.x + grande.ancho + tolerancia
        and chico.y + chico.alto <= grande.y + grande.alto + tolerancia
    )


def _se_tocan(a: Foco, b: Foco) -> bool:
    return a.x < b.x + b.ancho and b.x < a.x + a.ancho and a.y < b.y + b.alto and b.y < a.y + a.alto


def revisar_foco(objetivo: Elemento, foco: Foco | None, propio: int) -> Rechazo | None:
    """Si se puede escribir: el foco está en el campo pedido (o en el campo de adentro de él)."""
    if foco is None:
        return Rechazo.CAMBIO  # no se pudo leer: no se escribe
    if foco.contrasena:
        return Rechazo.CONTRASENA
    if foco.pid == propio:
        return Rechazo.PROPIA
    if not foco.editable or foco.tipo not in TIPOS_PARA_ESCRIBIR:
        return Rechazo.SIN_ELEMENTO
    elemento = foco.como_elemento()
    if mismo_elemento(objetivo, elemento):
        return None
    # Una lista desplegable donde se escribe tiene un campo adentro: el foco queda en el campo.
    if objetivo.tipo == "lista desplegable" and elemento.tipo == "campo" and _adentro(elemento, objetivo):
        return None
    return Rechazo.CAMBIO


def sigue_igual(inicial: Foco, ahora: Foco | None, propio: int) -> Rechazo | None:
    """Entre tramo y tramo: el foco sigue en el mismo campo.

    Mismo programa, mismo tipo y nombre, se puede escribir y el rectángulo se sigue
    tocando con el de antes (un campo de mensaje puede crecer mientras se escribe).
    """
    if ahora is None:
        return Rechazo.CAMBIO
    if ahora.contrasena:
        return Rechazo.CONTRASENA
    if ahora.pid == propio:
        return Rechazo.PROPIA
    if (
        not ahora.editable
        or ahora.pid != inicial.pid
        or ahora.tipo_de_control != inicial.tipo_de_control
        or limpiar_nombre(ahora.nombre) != limpiar_nombre(inicial.nombre)
        or not _se_tocan(ahora, inicial)
    ):
        return Rechazo.CAMBIO
    return None


# --- el que escribe ---


class Escritor:
    """Escribe, desplaza y aprieta atajos. Usa el `Clicador` de T12 para tocar el campo.

    - `sistema`: lo que toca Windows (ver `TecladoWindows`); en los tests, uno de mentira.
    - `clicador`: el del ejecutor. De él se toman `propio`, `frenar` y `dibujar`, que
      cablea la ventana (así no hay que cablear nada más).
    - `activado`: si se escribe de verdad (por defecto, la variable de entorno).
    """

    def __init__(
        self,
        sistema: "TecladoWindows | None" = None,
        clicador: Clicador | None = None,
        dormir: Callable[[float], None] = time.sleep,
        activado: Callable[[], bool] = escritura_activada,
        propio_pid: int | None = None,
    ) -> None:
        self.sistema = sistema or TecladoWindows()
        self.clicador = clicador or Clicador()
        self.dormir = dormir
        self.activado = activado
        self.propio_pid = os.getpid() if propio_pid is None else propio_pid

    def _propio(self, teclas: frozenset[int]) -> contextlib.AbstractContextManager:
        # H12: se le dice al freno qué teclas inyecta esta acción; las demás son de la persona.
        return propio_con(self.clicador.propio, teclas)

    # --- escribir ---

    def escribir(
        self,
        objetivo: str,
        texto: str,
        elementos: list[Elemento],
        escala: Escala | None,
        puede_seguir: Callable[[], bool],
    ) -> Hecho:
        limpio = limpiar_texto(texto)
        if not limpio:
            return Hecho("fallo", textos.ESCRIBIR_NO_PUDE, detalle="texto vacío")
        if len(limpio) > LARGO_MAXIMO:
            return Hecho("fallo", textos.ESCRIBIR_MUY_LARGO, detalle=f"{len(limpio)} caracteres")
        destino = ubicar(objetivo, elementos, escala)
        if destino is None or escala is None or destino.elemento is None or not destino.por_numero:
            return Hecho("no_encontrado", textos.ESCRIBIR_NO_PUDE, detalle="no está en la lista")
        campo = destino.elemento
        marca = marca_de_elemento(campo, escala, textos.ETIQUETA_ESCRIBIR)
        if campo.tipo == CAMPO_DE_CONTRASENA:
            return Hecho("contrasena", textos.ESCRIBIR_CONTRASENA, marca, "contraseña")
        if campo.tipo not in TIPOS_PARA_ESCRIBIR:
            return Hecho("duda", textos.ESCRIBIR_DUDA, marca, f"no es para escribir: {campo.tipo}")
        if not self.activado():
            # Apagado: no se toca ni se escribe nada. Se marca el campo y se dice qué escribir.
            return Hecho("apagado", textos.ESCRIBIR_APAGADO.format(texto=corto(limpio)), marca)

        # Tocar el campo con el cursor propio: el clic de T12, con todas sus revisiones.
        tocado = self.clicador.hacer("clic", objetivo, elementos, escala, puede_seguir)
        if tocado.resultado != "clic":
            if tocado.resultado == "contrasena":
                return Hecho("contrasena", textos.ESCRIBIR_CONTRASENA, marca, tocado.detalle)
            return tocado
        self.dormir(ESPERA_FOCO)
        inicial = self._foco()
        rechazo = revisar_foco(campo, inicial, self.propio_pid)
        if rechazo is not None:
            return self._no_escribe(rechazo, marca, 0, len(limpio))
        ventana = self.sistema.ventana_activa()
        if not ventana:
            return self._no_escribe(Rechazo.CAMBIO, marca, 0, len(limpio))
        if es_consola(self.sistema.ejecutable_de(ventana)):  # H04: nunca se escribe en una consola
            return Hecho("rechazado", textos.NO_TOCO_CONSOLA, None, "escribir en una consola")

        # Al final de lo que ya hay en el campo (el toque pudo dejar el cursor en el medio).
        if not puede_seguir():
            return Hecho("frenado", textos.FRENADO, detalle="antes de escribir")
        with self._propio(frozenset({VK_CONTROL, *_LADOS_DE_CTRL, VK_END})):
            self.sistema.teclas((VK_CONTROL, VK_END))

        escritas = 0
        for tramo in tramos(limpio):
            if not puede_seguir():
                return Hecho("frenado", textos.FRENADO, detalle=f"escribió {escritas} de {len(limpio)}")
            rechazo = self._revisar_tramo(inicial, ventana)
            if rechazo is not None:
                return self._no_escribe(rechazo, None, escritas, len(limpio))
            with self._propio(frozenset({VK_PACKET})):
                self.sistema.escribir(tramo, PAUSA_LETRA if _con_calma() else PAUSA_LETRA_RAPIDA)
            escritas += len(tramo)
        return Hecho("escrito", None, detalle=f"{escritas} caracteres")

    def _foco(self) -> Foco | None:
        try:
            return self.sistema.foco()
        except Exception:
            log.exception("No se pudo leer el foco")
            return None

    def _revisar_tramo(self, inicial: Foco, ventana: int) -> Rechazo | None:
        try:
            if self.sistema.ventana_activa() != ventana:
                return Rechazo.CAMBIO
        except Exception:
            log.exception("No se pudo ver la ventana de adelante")
            return Rechazo.CAMBIO
        return sigue_igual(inicial, self._foco(), self.propio_pid)

    def _no_escribe(self, rechazo: Rechazo, marca, escritas: int, total: int) -> Hecho:
        detalle = f"{rechazo.value}; escribió {escritas} de {total}"
        log.info("No se escribe: %s", detalle)
        if rechazo is Rechazo.CONTRASENA:
            return Hecho("contrasena", textos.ESCRIBIR_CONTRASENA, marca, detalle)
        if escritas:
            return Hecho("cortado", textos.ESCRIBIR_CORTADO, None, detalle)
        if rechazo is Rechazo.SIN_ELEMENTO:
            return Hecho("duda", textos.ESCRIBIR_DUDA, marca, detalle)
        return Hecho("no_escrito", textos.ESCRIBIR_NO_PUDE, None, detalle)

    # --- desplazarse ---

    def desplazar(self, hacia: str, puede_seguir: Callable[[], bool]) -> Hecho:
        if hacia not in ("bajar", "subir"):
            return Hecho("fallo", textos.DESPLAZAR_NO_PUDE, detalle="dirección desconocida")
        if not self.activado():
            texto = textos.BAJAR_APAGADO if hacia == "bajar" else textos.SUBIR_APAGADO
            return Hecho("apagado", texto)
        ventana = self.sistema.ventana_de_adelante()
        rect = self.sistema.rect(ventana) if ventana else None
        if not ventana or rect is None:
            return Hecho("fallo", textos.DESPLAZAR_NO_PUDE, detalle="sin ventana adelante")
        izq, arr, der, aba = rect
        ancho, alto = self.sistema.pantalla()
        # El centro de lo que se ve de la ventana en la pantalla principal.
        izq, arr, der, aba = max(izq, 0), max(arr, 0), min(der, ancho), min(aba, alto)
        if der - izq < 10 or aba - arr < 10:
            return Hecho("fallo", textos.DESPLAZAR_NO_PUDE, detalle="ventana fuera de la pantalla")
        x, y = (izq + der) // 2, (arr + aba) // 2
        sistema_clic = self.clicador.sistema
        if sistema_clic.propia_en(x, y):
            return Hecho("fallo", textos.DESPLAZAR_NO_PUDE, detalle="ventana del asistente encima")
        if sistema_clic.proceso_en(x, y) != self.sistema.pid_de(ventana):
            return Hecho("fallo", textos.DESPLAZAR_NO_PUDE, detalle="otro programa encima")
        # Adelante, así la ruedita le llega aunque Windows esté configurado para mover
        # solo la ventana activa.
        if not self.sistema.traer_adelante(ventana):
            return Hecho("fallo", textos.DESPLAZAR_NO_PUDE, detalle="no se pudo traer la ventana")
        paso = -1 if hacia == "bajar" else 1  # la ruedita hacia uno es bajar
        try:
            for toque in range(TOQUES_DE_RUEDA):
                if not puede_seguir():
                    return Hecho("frenado", textos.FRENADO, detalle=f"{toque} de {TOQUES_DE_RUEDA}")
                self.clicador.dibujar((x, y), False)
                with self._propio(frozenset()):  # la ruedita no es una tecla
                    self.sistema.rueda(x, y, paso)
                self.dormir(PAUSA_RUEDA)
        finally:
            self.clicador.dibujar(None, False)
        return Hecho("desplazado", None, detalle=hacia)

    # --- atajos ---

    def atajo(self, pedido: str, puede_seguir: Callable[[], bool]) -> Hecho:
        clave = normalizar_atajo(pedido)
        if clave is None:
            log.warning("Atajo rechazado (no está en la lista): %r", pedido)
            return Hecho("rechazado", textos.ATAJO_NO, detalle=corto(pedido, 20))
        atajo = ATAJOS[clave]
        if not self.activado():
            return Hecho("apagado", textos.ATAJO_APAGADO.format(nombre=atajo.nombre, teclas=atajo.para_ver))
        ventana = self.sistema.ventana_de_adelante()
        if not ventana:
            return Hecho("fallo", textos.ATAJO_NO_PUDE, detalle="sin ventana adelante")
        ejecutable = self.sistema.ejecutable_de(ventana)
        if es_consola(ejecutable):  # H04: en una consola, pegar ejecuta lo pegado
            return Hecho("rechazado", textos.NO_TOCO_CONSOLA, detalle=f"{atajo.nombre} en una consola")
        if atajo.solo_navegador and not es_navegador(ejecutable):
            return Hecho("rechazado", textos.ATAJO_SOLO_NAVEGADOR, detalle=atajo.nombre)
        if not self.sistema.traer_adelante(ventana):
            return Hecho("fallo", textos.ATAJO_NO_PUDE, detalle="no se pudo traer la ventana")
        foco = self._foco()
        if foco is not None and foco.contrasena:
            return Hecho("contrasena", textos.ATAJO_CONTRASENA, detalle=atajo.nombre)
        if foco is None or foco.pid == self.propio_pid or self.sistema.ventana_activa() != ventana:
            return Hecho("fallo", textos.ATAJO_NO_PUDE, detalle="el foco no está en la ventana")
        if not puede_seguir():
            return Hecho("frenado", textos.FRENADO)
        with self._propio(frozenset({*atajo.teclas, *_LADOS_DE_CTRL})):
            self.sistema.teclas(atajo.teclas)
        return Hecho("atajo", None, detalle=atajo.nombre)


# --- Windows ---

_KEYEVENTF_EXTENDEDKEY = 0x0001
_KEYEVENTF_KEYUP = 0x0002
_KEYEVENTF_UNICODE = 0x0004
_MOUSEEVENTF_MOVE = 0x0001
_MOUSEEVENTF_WHEEL = 0x0800
_MOUSEEVENTF_ABSOLUTE = 0x8000
_WHEEL_DELTA = 120
_EXTENDIDAS = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E}  # RePág, AvPág, Fin, Inicio, flechas…
ESPERA_WINDOWS = 0.05  # que Windows procese lo mandado antes de salir de `propio()`
TIEMPO_FOCO = 1.0  # segundos para leer el foco


class TecladoWindows:
    """Lo que toca Windows para escribir, desplazarse y los atajos. Nada se hace al crearlo."""

    def ventana_de_adelante(self) -> int:
        """La ventana que la persona tiene adelante, salteando las del asistente."""
        if sys.platform != "win32":
            return 0
        from gauchada.elementos import ventana_de_adelante

        return ventana_de_adelante(os.getpid())

    def ventana_activa(self) -> int:
        if sys.platform != "win32":
            return 0
        import ctypes

        return ctypes.windll.user32.GetForegroundWindow() or 0

    def traer_adelante(self, hwnd: int) -> bool:
        """La trae adelante (recupera el foco que tenía) y espera a que quede activa."""
        if sys.platform != "win32":
            return False
        from gauchada.programas import traer_adelante

        if self.ventana_activa() != hwnd:
            traer_adelante(hwnd)
        fin = time.monotonic() + 0.8
        while time.monotonic() < fin:
            if self.ventana_activa() == hwnd:
                time.sleep(0.15)  # que el programa termine de poner el foco donde estaba
                return True
            time.sleep(0.03)
        return False

    def pid_de(self, hwnd: int) -> int:
        if sys.platform != "win32" or not hwnd:
            return 0
        import ctypes
        from ctypes import wintypes

        pid = wintypes.DWORD()
        ctypes.windll.user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
        return pid.value

    def ejecutable_de(self, hwnd: int) -> str:
        if sys.platform != "win32" or not hwnd:
            return ""
        from gauchada import _ventanas_windows

        try:
            ejecutable, _ = _ventanas_windows._datos_del_proceso(self.pid_de(hwnd))
            return ejecutable or ""
        except Exception:
            log.exception("No se pudo saber el programa de la ventana")
            return ""

    def rect(self, hwnd: int) -> tuple[int, int, int, int] | None:
        if sys.platform != "win32" or not hwnd:
            return None
        import ctypes
        from ctypes import wintypes

        r = wintypes.RECT()
        if not ctypes.windll.user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(r)):
            return None
        ox, oy = pantalla.activa().x, pantalla.activa().y
        return r.left - ox, r.top - oy, r.right - ox, r.bottom - oy

    def pantalla(self) -> tuple[int, int]:
        if sys.platform != "win32":
            return 0, 0
        import ctypes

        activa = pantalla.activa()
        return activa.ancho, activa.alto

    def foco(self, tiempo_limite: float = TIEMPO_FOCO) -> Foco | None:
        """El elemento con el foco del teclado, por UI Automation. Nunca lee su valor.

        Se lee en un hilo aparte (con su propio COM), con tiempo límite. None si no se pudo.
        """
        if sys.platform != "win32":
            return None
        caja: list[Foco | None] = []
        terminado = threading.Event()

        def trabajar() -> None:
            try:
                if "comtypes" not in sys.modules:
                    sys.coinit_flags = 0
                import comtypes

                comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
                try:
                    caja.append(_leer_foco())
                finally:
                    comtypes.CoUninitialize()
            except Exception:
                log.exception("No se pudo leer el foco")
            finally:
                terminado.set()

        threading.Thread(target=trabajar, name="gauchada-foco", daemon=True).start()
        if not terminado.wait(tiempo_limite) or not caja:
            return None
        return caja[0]

    def escribir(self, texto: str, pausa: float) -> None:
        """Escribe cada carácter como Unicode (no depende de la distribución del teclado)."""
        for caracter in texto:
            eventos = []
            for unidad in unidades_utf16(caracter):
                eventos.append(_tecla(0, unidad, _KEYEVENTF_UNICODE))
                eventos.append(_tecla(0, unidad, _KEYEVENTF_UNICODE | _KEYEVENTF_KEYUP))
            _mandar(eventos)
            time.sleep(pausa)
        time.sleep(ESPERA_WINDOWS)

    def teclas(self, teclas: tuple[int, ...]) -> None:
        """Aprieta las teclas en orden y las suelta al revés (Ctrl, C, suelta C, suelta Ctrl)."""
        import ctypes

        mapear = ctypes.windll.user32.MapVirtualKeyW
        eventos = []
        for vk in teclas:
            eventos.append(_tecla(vk, mapear(vk, 0), _KEYEVENTF_EXTENDEDKEY if vk in _EXTENDIDAS else 0))
        for vk in reversed(teclas):
            extra = _KEYEVENTF_EXTENDEDKEY if vk in _EXTENDIDAS else 0
            eventos.append(_tecla(vk, mapear(vk, 0), extra | _KEYEVENTF_KEYUP))
        _mandar(eventos)
        time.sleep(ESPERA_WINDOWS)

    def rueda(self, x: int, y: int, toques: int) -> None:
        """Pone el mouse en el punto, mueve la ruedita y lo devuelve a donde estaba la persona."""
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        antes = wintypes.POINT()
        tenia = bool(user32.GetCursorPos(ctypes.byref(antes)))
        dx, dy, extra = pantalla.movida_absoluta(x, y)
        eventos = [_raton(dx, dy, _MOUSEEVENTF_MOVE | _MOUSEEVENTF_ABSOLUTE | extra)]
        eventos.append(_raton(0, 0, _MOUSEEVENTF_WHEEL, (toques * _WHEEL_DELTA) & 0xFFFFFFFF))
        if tenia:
            dx, dy, extra = pantalla.movida_absoluta(*pantalla.a_local(antes.x, antes.y))
            eventos.append(_raton(dx, dy, _MOUSEEVENTF_MOVE | _MOUSEEVENTF_ABSOLUTE | extra))
        _mandar(eventos)
        fin = time.monotonic() + 0.5
        ahora = wintypes.POINT()
        while tenia and time.monotonic() < fin:
            user32.GetCursorPos(ctypes.byref(ahora))
            if (ahora.x, ahora.y) == (antes.x, antes.y):
                break
            time.sleep(0.01)
        time.sleep(ESPERA_WINDOWS)


def _leer_foco() -> Foco | None:
    from gauchada.elementos import _uia

    U, uia = _uia()
    pedido = uia.CreateCacheRequest()
    for propiedad in (
        U.UIA_NamePropertyId,
        U.UIA_ControlTypePropertyId,
        U.UIA_BoundingRectanglePropertyId,
        U.UIA_IsPasswordPropertyId,
        U.UIA_ProcessIdPropertyId,
        U.UIA_IsValuePatternAvailablePropertyId,
        U.UIA_ValueIsReadOnlyPropertyId,
    ):
        pedido.AddProperty(propiedad)  # nunca el valor
    pedido.AutomationElementMode = U.AutomationElementMode_None
    el = uia.GetFocusedElementBuildCache(pedido)
    if el is None:
        return None
    r = el.CachedBoundingRectangle
    con_valor = bool(el.GetCachedPropertyValue(U.UIA_IsValuePatternAvailablePropertyId))
    solo_lectura = el.GetCachedPropertyValue(U.UIA_ValueIsReadOnlyPropertyId)
    return Foco(
        tipo_de_control=int(el.CachedControlType),
        nombre=str(el.CachedName or ""),
        x=r.left - pantalla.activa().x,
        y=r.top - pantalla.activa().y,
        ancho=r.right - r.left,
        alto=r.bottom - r.top,
        pid=int(el.CachedProcessId),
        contrasena=bool(el.CachedIsPassword),
        editable=con_valor and solo_lectura is False,
    )


def _absoluto(x: int, y: int, ancho: int, alto: int) -> tuple[int, int]:
    return int((x + 0.5) * 65536 / max(1, ancho)), int((y + 0.5) * 65536 / max(1, alto))


def _estructuras():
    import ctypes
    from ctypes import wintypes

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class _UNION(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("relleno", ctypes.c_byte * 32)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _UNION)]

    return MOUSEINPUT, KEYBDINPUT, INPUT


def _tecla(vk: int, scan: int, banderas: int) -> tuple:
    return ("tecla", vk, scan, banderas)


def _raton(dx: int, dy: int, banderas: int, dato: int = 0) -> tuple:
    return ("raton", dx, dy, banderas, dato)


def _mandar(eventos: list[tuple]) -> None:
    import ctypes

    MOUSEINPUT, KEYBDINPUT, INPUT = _estructuras()
    entradas = (INPUT * len(eventos))()
    for i, evento in enumerate(eventos):
        if evento[0] == "tecla":
            _, vk, scan, banderas = evento
            entradas[i].type = 1  # INPUT_KEYBOARD
            entradas[i].u.ki = KEYBDINPUT(vk, scan, banderas, 0, 0)
        else:
            _, dx, dy, banderas, dato = evento
            entradas[i].type = 0  # INPUT_MOUSE
            entradas[i].u.mi = MOUSEINPUT(dx, dy, dato, banderas, 0, 0)
    mandados = ctypes.windll.user32.SendInput(len(eventos), entradas, ctypes.sizeof(INPUT))
    if mandados != len(eventos):
        raise OSError("Windows no dejó escribir")
