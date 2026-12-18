"""T15: la confirmación con Sí y No antes de enviar, llamar, borrar, pagar o aceptar.

Sin ventanas. Cuatro piezas:

- Qué acciones necesitan confirmación (`necesita`). Lo decide el código, no el modelo:
  el ejecutor (`acciones.Ejecutor`) le pregunta esto antes de CADA acción, de cualquier
  tipo, y si la respuesta es sí, no la hace: la guarda como `Pendiente`.
  - Todo clic (o tecla) sobre un elemento cuyo nombre indique enviar, llamar o
    videollamar, borrar o eliminar, pagar o comprar, confirmar o aceptar, publicar o
    compartir, transferir, o cerrar sesión. Los nombres se reconocen en varios idiomas y
    por patrones: la lista está en `PATRONES`, para sumar una forma se agrega ahí.
  - Ante la duda: un clic sobre un elemento sin nombre dentro de un programa de mensajes,
    correo o llamadas (o si no se puede saber qué programa está adelante).
  - Teclas: Enter o Suprimir siempre; cualquier atajo dentro de un programa de mensajes.
    Escribir un texto que trae un salto de línea (en muchos programas, eso envía).
  - Cualquier tipo de acción que este módulo no conoce (las que se sumen después).
  Solo `abrir`, `buscar`, `bajar` y `subir` no piden nunca: no mandan nada a nadie.
- La pregunta que ve la persona (`armar_pregunta`): la que escribió el modelo con la
  orden `confirmar "..."`, limpia y corta, más una línea que arma el código con lo que
  va a tocar de verdad. Si el modelo no la pidió, la arma el código entera.
- Qué contestó la persona (`entender`): las formas de sí y de no están en `PALABRAS_SI`
  y `PALABRAS_NO`. Cualquier "no" o freno gana; para que sea sí, TODO lo que dijo tiene
  que ser sí (o relleno).
- El estado (`Confirmaciones`): una sola confirmación pendiente a la vez; el sí vale una
  sola vez, para esa acción, y dentro del minuto.

Antes de hacer la acción confirmada se comprueba que la pantalla sigue igual
(`sigue_igual`): el mismo programa adelante y el mismo elemento en el mismo lugar.
"""

from __future__ import annotations

import itertools
import logging
import os
import re
import sys
import threading
import time
import unicodedata
from dataclasses import dataclass
from enum import Enum
from typing import Callable

from gauchada import textos
from gauchada.clic import TIPOS as TIPOS_DE_CLIC, Destino, marca_del_destino, mismo_elemento, ubicar
from gauchada.elementos import Elemento
from gauchada.enganos import limpiar_de_pantalla
from gauchada.freno import PALABRAS_DE_FRENO, normalizar
from gauchada.marcas import Escala, Marca

log = logging.getLogger(__name__)

ESPERA = 60.0  # segundos que vale una confirmación: el minuto de la activación
LARGO_PREGUNTA = 160  # caracteres de la pregunta que escribe el modelo
LARGO_NOMBRE = 50  # caracteres del nombre del elemento o de la ventana en la pregunta
PALABRAS_DE_PEDIDO = 3  # una respuesta que no es sí ni no y tiene estas palabras o más es un pedido nuevo

# Acciones que nunca piden confirmación: no mandan nada a nadie ni borran nada.
SEGURAS = frozenset({"abrir", "buscar", "bajar", "subir"})
# Acciones de teclado (T13). Se revisan las teclas.
DE_TECLAS = frozenset({"atajo", "tecla", "teclas"})
DE_ESCRIBIR = frozenset({"escribir"})


# --- qué nombres piden confirmación -------------------------------------------------

# Sobre el nombre del elemento pasado a minúsculas y sin acentos. `\b` marca el borde de
# una palabra. Español, inglés, portugués, y lo común de francés, italiano y alemán.
# Para sumar una forma, se agrega acá.
PATRONES: dict[str, list[str]] = {
    "enviar": [
        r"\benvi\w*", r"\bmand(?:a|ar|alo|ala|alos|e|en|es|o|aselo|aselos)\b", r"\bsend\w*", r"\bsubmit\w*",
        r"\benvoy\w*", r"\binvi[ao]\w*", r"\babsend\w*", r"\bverstuur\w*", r"\bverzend\w*", r"\bgonder\w*",
        r"\bresend\w*", r"\breenvi\w*", r"\bforward\w*",
    ],
    "llamar": [
        r"\w*llam(?:a|ar|ada|adas|alo|ala|e|en)\b", r"\w*call\w*", r"\w*chamad\w*", r"\bligar\b", r"\bappel\w*",
        r"\banruf\w*", r"\bchiama\w*", r"\bdial\b", r"\bjoin\b", r"\bunirse\b", r"\bunirme\b",
    ],
    "borrar": [
        r"\bborr\w*", r"\belimin\w*", r"\bsuprim\w*", r"\bdelet\w*", r"\bremov\w*", r"\bquit\w*", r"\berase\w*",
        r"\btrash\b", r"\bvaci\w*", r"\bempty\b", r"\bexclu\w*", r"\bapag\w*", r"\bsupprim\w*", r"\beffac\w*",
        r"\bcancella\w*", r"\blosch\w*", r"\bentfern\w*", r"\bdescart\w*", r"\bdiscard\w*",
    ],
    "pagar": [
        r"\bpag(?:ar|a|o|ue|ues|amento|alo|ala)\b", r"\bpay\w*", r"\bpaie\w*", r"\bpayer\b", r"\bcompr(?:a|ar|as|e|alo|ala|ad\w*)\b",
        r"\bbuy\w*", r"\bpurchas\w*", r"\bcheck ?out\b", r"\border\b", r"\bdonar\b", r"\bdonacion\w*", r"\bdonat\w*",
        r"\bsuscrib\w*", r"\bsubscri\w*", r"\bassin\w*", r"\babonar\b", r"\bacheter\b", r"\bbezahl\w*",
        r"\bkauf\w*", r"\bacquist\w*", r"\bfinaliz\w*",
    ],
    "confirmar": [
        r"\bconfirm\w*", r"\bacept\w*", r"\baccept\w*", r"\baceit\w*", r"\bconcord\w*", r"\bagree\w*",
        r"\bacuerdo\b", r"\bok\b", r"\bokay\b", r"\bsi\b", r"\byes\b", r"\bsim\b", r"\boui\b", r"\bja\b",
        r"\bbestatig\w*", r"\bakzept\w*", r"\baccett\w*", r"\bconferm\w*", r"\bautori[sz]\w*",
        r"\bauthori[sz]\w*", r"\bpermit\w*", r"\ballow\w*",
    ],
    "publicar": [
        r"\bpublic\w*", r"\bpublish\w*", r"\bpost\b", r"\bpostea\w*", r"\bpostar\b", r"\bcompart\w*",
        r"\bshare\w*", r"\bpartilh\w*", r"\btwit\w*", r"\btweet\w*", r"\bretweet\w*", r"\bupload\w*",
    ],
    "transferir": [r"\btransf\w*", r"\buberweis\w*", r"\bvirement\w*"],
    "cerrar sesión": [
        r"\bcerrar (?:la )?sesion\b", r"\bsign ?out\b", r"\blog ?out\b", r"\blog ?off\b", r"\bdesconect\w*",
        r"\bdisconnect\w*", r"\bsalir\b", r"\bsair\b", r"\bterminar sessao\b", r"\bdeconnect\w*", r"\babmeld\w*",
    ],
}
# Escrituras que no tienen mayúsculas ni acentos que sacar: se buscan tal cual.
PATRONES_SIN_LATIN: dict[str, list[str]] = {
    "enviar": ["送信", "发送", "發送", "전송", "отправ", "надіслат"],
    "llamar": ["通話", "通话", "呼叫", "拨打", "позвон", "звонок", "통화"],
    "borrar": ["削除", "删除", "刪除", "삭제", "удал"],
    "pagar": ["支払", "支付", "购买", "購入", "оплат", "купить"],
}
_COMPILADOS = {
    categoria: re.compile("|".join(lista)) for categoria, lista in PATRONES.items()
}


def _sin_acentos(texto: str) -> str:
    sin = "".join(c for c in unicodedata.normalize("NFD", str(texto).lower()) if unicodedata.category(c) != "Mn")
    return " ".join("".join(c if c.isalnum() else " " for c in sin).split())


def categoria_sensible(nombre: str) -> str | None:
    """Qué indica el nombre ("enviar", "borrar"…) o None si no parece nada delicado."""
    if not nombre:
        return None
    plano = _sin_acentos(nombre)
    for categoria, patron in _COMPILADOS.items():
        if patron.search(plano):
            return categoria
    crudo = str(nombre).lower()
    for categoria, partes in PATRONES_SIN_LATIN.items():
        if any(p in crudo for p in partes):
            return categoria
    return None


# --- el programa de adelante ----------------------------------------------------------


@dataclass(frozen=True)
class Ventana:
    """El programa que está adelante: el ejecutable (sin carpeta, en minúscula) y el título."""

    programa: str
    titulo: str


# Programas de mensajes, correo o llamadas, por el nombre del ejecutable (no cambia con el idioma).
PROGRAMAS_DE_MENSAJES = (
    "whatsapp", "outlook", "olk.exe", "hxoutlook", "hxmail", "thunderbird", "mailbird", "mailclient",
    "teams", "skype", "zoom", "telegram", "signal", "discord", "messenger", "viber", "slack", "line.exe",
    "wechat", "phoneexperiencehost", "yourphone", "element", "facetime", "webex", "gotomeeting",
)
# Lo mismo en páginas web, por el título de la ventana del navegador (nombres de marca).
_TITULOS_DE_MENSAJES = re.compile(
    r"\b(?:whatsapp|gmail|outlook|hotmail|messenger|telegram|teams|skype|zoom|meet|signal|discord|"
    r"instagram|facebook|slack|viber|webex|mail|e ?mail|correo|correos|inbox|bandeja|caixa|webmail|"
    r"yahoo|proton|icloud|llamada|videollamada|call)\b"
)


def es_de_mensajes(ventana: Ventana | None) -> bool:
    """Si el programa de adelante sirve para mandar mensajes, mails o llamar.

    Si no se sabe (None), True: ante la duda, se pregunta.
    """
    if ventana is None:
        return True
    programa = ventana.programa.lower()
    if any(p in programa for p in PROGRAMAS_DE_MENSAJES):
        return True
    return bool(_TITULOS_DE_MENSAJES.search(_sin_acentos(ventana.titulo)))


def leer_ventana_de_adelante() -> Ventana | None:
    """Lee de Windows el programa y el título de la ventana de adelante (sin las del asistente).

    Solo lee. Ante cualquier error, None (y eso cuenta como programa de mensajes).
    """
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        from gauchada.elementos import ventana_de_adelante

        hwnd = ventana_de_adelante(os.getpid())
        if not hwnd:
            return None
        user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
        largo = user32.GetWindowTextLengthW(wintypes.HWND(hwnd))
        titulo = ctypes.create_unicode_buffer(max(1, largo + 1))
        user32.GetWindowTextW(wintypes.HWND(hwnd), titulo, len(titulo))
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
        if not pid.value:
            return None
        kernel32.OpenProcess.restype = wintypes.HANDLE
        proceso = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not proceso:
            return None
        try:
            ruta = ctypes.create_unicode_buffer(1024)
            tamano = wintypes.DWORD(len(ruta))
            if not kernel32.QueryFullProcessImageNameW(proceso, 0, ruta, ctypes.byref(tamano)):
                return None
        finally:
            kernel32.CloseHandle(proceso)
        programa = ruta.value.replace("/", "\\").rsplit("\\", 1)[-1].lower()
        return Ventana(programa, titulo.value)
    except Exception:
        log.exception("No se pudo leer qué programa está adelante")
        return None


# --- qué acción necesita confirmación -------------------------------------------------

_OBJETIVO = re.compile(r"^\s*(#\s*\d+|\d+(?:[.,]\d+)?\s+\d+(?:[.,]\d+)?)")
_TECLA_ENTER = frozenset({"enter", "return", "intro", "entrar", "retorno"})
_TECLA_BORRAR = frozenset({"delete", "del", "supr", "suprimir", "borrar"})
_SALTO = re.compile(r"[\r\n]|\\n|\\r|\{enter\}|<enter>|\{return\}", re.IGNORECASE)


def destino_de(accion, elementos: list[Elemento], escala: Escala | None) -> Destino | None:
    """Sobre qué elemento va la acción (`#N` o `X Y` al principio del objetivo), o None."""
    m = _OBJETIVO.match(str(getattr(accion, "objetivo", "") or ""))
    if m is None:
        return None
    try:
        return ubicar(m.group(1), elementos, escala)
    except Exception:
        log.exception("No se pudo ubicar el objetivo de la acción")
        return None


def _texto_de(accion) -> str:
    """El texto que escribiría la acción (T13 puede traerlo aparte o dentro del objetivo)."""
    texto = getattr(accion, "texto", None)
    return str(texto) if texto is not None else str(getattr(accion, "objetivo", "") or "")


def _teclas(accion) -> list[str]:
    crudo = str(getattr(accion, "teclas", None) or getattr(accion, "objetivo", "") or "")
    return [t for t in re.split(r"[\s+]+", _sin_acentos(crudo)) if t]


@dataclass(frozen=True)
class Necesidad:
    """Por qué una acción necesita confirmación y cómo decirlo sin el contenido."""

    motivo: str  # para el log: "botón 'Enviar' (enviar)", "sin nombre en un programa de mensajes"…
    que: str  # para la persona: 'el botón "Enviar"', 'las teclas ctrl+enter', "lo que te marqué"
    sin_nombre: bool = False


def _nombre_corto(texto: str) -> str:
    return limpiar_de_pantalla(texto, LARGO_NOMBRE)


def _que_elemento(elemento: Elemento) -> str:
    nombre = _nombre_corto(elemento.nombre)
    if not nombre:
        return textos.CONFIRMAR_LO_MARCADO
    return f'el {elemento.tipo} "{nombre}"' if elemento.tipo else f'"{nombre}"'


def necesita(
    accion,
    elementos: list[Elemento],
    escala: Escala | None,
    ventana: Callable[[], Ventana | None],
) -> Necesidad | None:
    """Si la acción necesita la confirmación de la persona antes de hacerse.

    `ventana()` lee el programa de adelante; se llama solo si hace falta. Ante cualquier
    error, la acción necesita confirmación.
    """
    try:
        return _necesita(accion, elementos, escala, ventana)
    except Exception:
        log.exception("No se pudo decidir si la acción necesita confirmación: se pregunta")
        return Necesidad("error al decidir", textos.CONFIRMAR_ESTO)


def _necesita(accion, elementos, escala, ventana) -> Necesidad | None:
    tipo = str(getattr(accion, "tipo", "") or "")
    if tipo in SEGURAS:
        return None
    destino = destino_de(accion, elementos, escala)
    elemento = destino.elemento if destino is not None else None
    if elemento is not None:
        categoria = categoria_sensible(elemento.nombre) or categoria_sensible(elemento.tipo)
        if categoria is not None:
            return Necesidad(f"{elemento.tipo} {elemento.nombre!r} ({categoria})", _que_elemento(elemento))
    if tipo in TIPOS_DE_CLIC:
        if elemento is None:
            # Sin un elemento conocido debajo, el clic de T12 no toca (marca y avisa).
            return None
        if not elemento.nombre.strip() and es_de_mensajes(ventana()):
            return Necesidad("sin nombre en un programa de mensajes", textos.CONFIRMAR_LO_MARCADO, sin_nombre=True)
        return None
    if tipo in DE_ESCRIBIR:
        if _SALTO.search(_texto_de(accion)):
            return Necesidad("escribir con Enter", textos.CONFIRMAR_ENTER)
        return None
    if tipo in DE_TECLAS:
        teclas = _teclas(accion)
        que = textos.CONFIRMAR_TECLAS.format(teclas=_nombre_corto("+".join(teclas)) or "?")
        if any(t in _TECLA_ENTER or t in _TECLA_BORRAR for t in teclas):
            return Necesidad("tecla Enter o Suprimir", que)
        if es_de_mensajes(ventana()):
            return Necesidad("atajo en un programa de mensajes", que)
        return None
    # Un tipo de acción que este módulo no conoce: ante la duda, se pregunta.
    return Necesidad(f"acción {tipo!r} sin revisar", textos.CONFIRMAR_ESTO)


# --- la pregunta y la acción pendiente --------------------------------------------------

_numeros = itertools.count(1)


@dataclass(frozen=True)
class Pendiente:
    """Una acción guardada sin hacer, hasta que la persona diga que sí.

    Trae la pantalla de cuando se preguntó (elementos, escala y programa de adelante)
    para hacerla sobre lo mismo y comprobar antes que nada cambió.
    """

    numero: int
    accion: object  # acciones.Accion
    pregunta: str  # lo que ve la persona
    para_historial: str  # qué se iba a hacer, sin el contenido del mensaje
    elementos: tuple[Elemento, ...]
    escala: Escala | None
    ventana: Ventana | None
    marca: Marca | None = None
    pedido: str = ""  # el pedido de la persona (lo pone la ventana), para un "seguí"


def limpiar_pregunta(texto: str | None) -> str:
    """La pregunta que escribió el modelo: una línea, sin invisibles ni rótulos, corta."""
    return limpiar_de_pantalla(texto or "", LARGO_PREGUNTA)


def _en_ventana(ventana: Ventana | None) -> str:
    if ventana is None:
        return ""
    titulo = _nombre_corto(ventana.titulo)
    return textos.CONFIRMAR_EN.format(ventana=titulo) if titulo else ""


def armar_pregunta(del_modelo: str | None, necesidad: Necesidad | None, ventana: Ventana | None) -> str:
    """Lo que ve la persona.

    - Con la pregunta del modelo: esa pregunta y, abajo, lo que va a tocar de verdad.
    - Sin pregunta del modelo: la arma el código con lo que sabe (qué, en qué ventana).
    """
    pregunta = limpiar_pregunta(del_modelo)
    if pregunta:
        if necesidad is None:
            return pregunta
        return f"{pregunta}\n{textos.CONFIRMAR_LINEA.format(que=necesidad.que)}"
    que = necesidad.que if necesidad is not None else textos.CONFIRMAR_ESTO
    return textos.CONFIRMAR_PREGUNTA.format(que=que, en=_en_ventana(ventana))


def armar_pendiente(
    accion,
    del_modelo: str | None,
    necesidad: Necesidad | None,
    elementos: list[Elemento],
    escala: Escala | None,
    ventana: Ventana | None,
) -> Pendiente:
    destino = destino_de(accion, elementos, escala)
    marca = None
    if destino is not None and escala is not None:
        marca = marca_del_destino(destino, escala, textos.ETIQUETA_CONFIRMAR)
    que = necesidad.que if necesidad is not None else ""
    tipo = str(getattr(accion, "tipo", ""))
    if destino is not None and destino.elemento is not None:
        para_historial = f"{tipo} sobre {destino.elemento.tipo} {_nombre_corto(destino.elemento.nombre)!r}"
    elif tipo in DE_TECLAS:
        para_historial = f"{tipo} {que}"
    else:
        para_historial = tipo  # sin el objetivo: podría traer el texto del mensaje
    if ventana is not None:
        para_historial += f" en {_nombre_corto(ventana.programa)}"
    return Pendiente(
        numero=next(_numeros),
        accion=accion,
        pregunta=armar_pregunta(del_modelo, necesidad, ventana),
        para_historial=para_historial,
        elementos=tuple(elementos),
        escala=escala,
        ventana=ventana,
        marca=marca,
    )


def _titulo_comparable(titulo: str) -> str:
    """El título sin números (un mensaje nuevo cambia "(2) WhatsApp" a "(3) WhatsApp")."""
    return " ".join(re.sub(r"[\d()\[\]]", " ", titulo or "").split())


def sigue_igual(pendiente: Pendiente, nuevos: list[Elemento], ventana: Ventana | None) -> bool:
    """Si la pantalla sigue como cuando se preguntó.

    - El mismo programa adelante, con el mismo título (sin contar números). Si cuando se
      preguntó no se pudo leer, tampoco ahora tiene que poder leerse otro distinto.
    - Si la acción va sobre un elemento, está el mismo (tipo, nombre y lugar) en la
      lista recién leída. Si no se pudo releer, no sigue igual.
    """
    if pendiente.ventana is not None:
        if ventana is None or ventana.programa != pendiente.ventana.programa:
            return False
        if _titulo_comparable(ventana.titulo) != _titulo_comparable(pendiente.ventana.titulo):
            return False
    elif ventana is not None:
        return False
    destino = destino_de(pendiente.accion, list(pendiente.elementos), pendiente.escala)
    if destino is not None and destino.elemento is not None:
        return any(mismo_elemento(destino.elemento, e) for e in nuevos)
    return True


# --- lo que contesta la persona ---------------------------------------------------------

# Sin acento y en minúscula. Para sumar una forma, se agrega acá.
PALABRAS_SI = frozenset(
    {
        "si", "sii", "siii", "sip", "dale", "bueno", "ok", "okay", "okey", "oka", "listo", "claro", "obvio",
        "seguro", "perfecto", "correcto", "exacto", "afirmativo", "yes", "yeah", "vale", "joya", "genial",
        "bien", "acuerdo", "supuesto", "adelante", "confirmo", "confirmado", "acepto",
        "mandalo", "mandala", "mandale", "mandaselo", "mandasela", "manda", "mandar", "mandalos",
        "envialo", "enviala", "envia", "enviar", "envialos",
        "llamalo", "llamala", "llama", "llamar", "llamale",
        "borralo", "borrala", "borra", "borrar", "eliminalo", "eliminala",
        "pagalo", "pagala", "paga", "pagar",
        "hacelo", "hacela", "hace", "hacer", "segui", "toca", "tocalo", "tocala",
    }
)
PALABRAS_NO = frozenset(
    {
        "no", "nop", "nope", "noo", "nooo", "nunca", "jamas", "negativo", "tampoco", "nada", "ninguno", "ninguna",
        "cancela", "cancelalo", "cancelala", "cancelar", "olvidate", "olvidalo", "olvida",
        "error", "equivocado", "equivocada", "equivoque",
    }
) | PALABRAS_DE_FRENO
# Palabras que pueden acompañar un sí o un no sin cambiar lo que quieren decir.
RELLENO = frozenset(
    {
        "ya", "che", "eh", "ey", "a", "ver", "por", "favor", "porfa", "lo", "la", "le", "les", "se", "selo",
        "me", "eso", "esto", "asi", "gauchada", "de", "que", "ahora", "nomas", "mejor", "esta", "todo", "y",
        "muy", "gracias", "senor", "senora", "mi", "pues", "entonces", "ahi", "mismo", "nomas", "tranqui",
    }
)


class Contesto(Enum):
    SI = "sí"
    NO = "no"
    NO_SE = "no se entendió"


def entender(texto: str) -> Contesto:
    """Sí, no o no se entendió. Cualquier "no" o freno gana; el sí tiene que ser todo sí."""
    palabras = normalizar(texto or "")
    if not palabras:
        return Contesto.NO_SE
    if any(p in PALABRAS_NO for p in palabras):
        return Contesto.NO
    if any(p in PALABRAS_SI for p in palabras) and all(p in PALABRAS_SI or p in RELLENO for p in palabras):
        return Contesto.SI
    return Contesto.NO_SE


def es_solo_si(texto: str) -> bool:
    return entender(texto) is Contesto.SI


class Decision(Enum):
    """Qué hacer con lo que contestó la persona."""

    HACER = "hacer"  # dijo que sí: se hace la acción (una sola vez)
    NO_HACER = "no hacer"  # dijo que no o frenó
    REPREGUNTAR = "repreguntar"  # no se entendió: se vuelve a preguntar (una sola vez)
    NO_ENTENDIDA = "no entendida"  # tampoco se entendió la segunda vez: no se hace
    PEDIDO_NUEVO = "pedido nuevo"  # dijo otra cosa larga: no se hace y va como pedido nuevo
    VENCIDA = "vencida"  # pasó el minuto: no se hace
    NADA = "nada"  # no había confirmación pendiente


class Confirmaciones:
    """La confirmación pendiente de la activación. Una sola a la vez.

    - `pedir(p)`: queda pendiente y empieza a correr el minuto.
    - `contestar(texto)` o `tocar(si)`: devuelve la decisión y, si es HACER, la acción
      (que deja de estar pendiente: el sí vale una sola vez).
    - `cancelar()`: un pedido nuevo, el freno, apagar: deja de estar pendiente.
    - `vencida()`: si pasó el minuto.
    """

    def __init__(self, reloj: Callable[[], float] = time.monotonic, espera: float = ESPERA) -> None:
        self._reloj = reloj
        self.espera = espera
        self._candado = threading.Lock()
        self._pendiente: Pendiente | None = None
        self._desde = 0.0
        self._no_entendidas = 0

    @property
    def pendiente(self) -> Pendiente | None:
        with self._candado:
            return self._pendiente

    def pedir(self, pendiente: Pendiente) -> None:
        with self._candado:
            self._pendiente = pendiente
            self._desde = self._reloj()
            self._no_entendidas = 0
        log.info("Confirmación pedida: %s", pendiente.para_historial)

    def vencida(self) -> bool:
        with self._candado:
            return self._pendiente is not None and self._reloj() - self._desde >= self.espera

    def cancelar(self, motivo: str) -> Pendiente | None:
        with self._candado:
            pendiente, self._pendiente = self._pendiente, None
        if pendiente is not None:
            log.info("Confirmación cancelada (%s): no se hace %s", motivo, pendiente.para_historial)
        return pendiente

    def contestar(self, texto: str) -> tuple[Decision, Pendiente | None]:
        """Lo que dijo o escribió la persona mientras hay una confirmación pendiente."""
        return self._decidir(entender(texto), len(normalizar(texto or "")))

    def tocar(self, si: bool, numero: int | None = None) -> tuple[Decision, Pendiente | None]:
        """Tocó el botón Sí o No. `numero` es el de la pregunta que estaba a la vista."""
        with self._candado:
            if self._pendiente is not None and numero is not None and numero != self._pendiente.numero:
                return Decision.NADA, None  # un botón de otra pregunta: no vale
        return self._decidir(Contesto.SI if si else Contesto.NO, 1)

    def _decidir(self, contesto: Contesto, palabras: int) -> tuple[Decision, Pendiente | None]:
        with self._candado:
            pendiente = self._pendiente
            if pendiente is None:
                return Decision.NADA, None
            if self._reloj() - self._desde >= self.espera:
                self._pendiente = None
                return Decision.VENCIDA, pendiente
            if contesto is Contesto.SI:
                self._pendiente = None  # el sí se usa una sola vez
                return Decision.HACER, pendiente
            if contesto is Contesto.NO:
                self._pendiente = None
                return Decision.NO_HACER, pendiente
            if palabras >= PALABRAS_DE_PEDIDO:
                self._pendiente = None
                return Decision.PEDIDO_NUEVO, pendiente
            if self._no_entendidas == 0:
                self._no_entendidas = 1
                self._desde = self._reloj()  # se vuelve a preguntar: otro minuto
                return Decision.REPREGUNTAR, pendiente
            self._pendiente = None
            return Decision.NO_ENTENDIDA, pendiente
