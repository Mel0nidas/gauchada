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
- Qué contestó la persona (`entender`): el sí es una frase de la lista cerrada `FRASES_SI`
  (sin signos de pregunta); el no, cualquier palabra de `PALABRAS_NO`. Cualquier "no" o
  freno gana. Por voz o escrito solo vale el No: el Sí se toca con el botón (H07).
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
from gauchada.elementos import MAXIMO as MAXIMO_DE_ELEMENTOS, Elemento
from gauchada.enganos import limpiar_de_pantalla
from gauchada.escribir import es_navegador, normalizar_atajo
from gauchada.freno import PALABRAS_DE_FRENO, normalizar
from gauchada.marcas import Escala, Marca

log = logging.getLogger(__name__)

ESPERA = 60.0  # segundos que vale una confirmación: el minuto de la activación
LARGO_PREGUNTA = 160  # caracteres de la pregunta que escribe el modelo
LARGO_NOMBRE = 50  # caracteres del nombre del elemento o de la ventana en la pregunta
PALABRAS_DE_PEDIDO = 3  # una respuesta que no es sí ni no y tiene estas palabras o más es un pedido nuevo

# Acciones que nunca piden confirmación: no mandan nada a nadie ni borran nada.
SEGURAS = frozenset({"abrir", "buscar", "bajar", "subir", "sonido"})
# sonido: teclas de volumen y música del teclado; no envían, no escriben ni tocan una ventana.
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
    # Revisión de seguridad (H03): lo que piden los engaños de "soporte técnico" un clic por vez.
    "descargar": [
        r"\bdescarg\w*", r"\bdownload\w*", r"\bbaixar\b", r"\btelecharg\w*", r"\bherunterlad\w*", r"\bscaric\w*",
        r"\bkeep\b", r"\bconservar\b", r"\bmantener\b", r"\bguardar como\b", r"\bsave as\b",
    ],
    "ejecutar": [
        r"\bejecut\w*", r"\brun\b", r"\bexecut\w*", r"\besegu[ei]\w*", r"\bausfuhr\w*", r"\blancer\b",
        r"\babrir (?:el )?archivo\b", r"\bopen file\b", r"\babrir arquivo\b", r"\bmostrar en (?:la )?carpeta\b",
        r"\bshow in folder\b",
    ],
    "instalar": [r"\w*instal\w*"],  # instalar, install, desinstalar, uninstall, reinstalar…
    # H05: bloquear, denunciar, rechazar o cortar, restablecer, reemplazar.
    "bloquear": [
        r"\bbloque(?:ar|a|as|e|en|o|alo|ala|ado|ada|ados)\b", r"\bblock\w*", r"\bbloqu(?:er|ez)\b",
        r"\bbloccar\w*", r"\bblockier\w*", r"\bsperren\b",
    ],
    "denunciar": [r"\bdenunc\w*", r"\breport\w*", r"\bsignaler\b", r"\bmelden\b", r"\bsegnala\w*"],
    "rechazar": [
        r"\brechaz\w*", r"\bdeclin\w*", r"\breject\w*", r"\brecus\w*", r"\bablehn\w*", r"\brifiut\w*",
        r"\bcolg\w*", r"\bcuelg\w*", r"\bhang ?up\b", r"\bdesligar\b", r"\braccroch\w*", r"\bauflegen\b",
    ],
    "restablecer": [
        r"\brestablec\w*", r"\breset\w*", r"\bformat(?:ear|ar|o|ea)\b", r"\bredefin\w*", r"\breinici\w*",
        r"\brestart\w*", r"\breboot\w*", r"\bshut ?down\b",
    ],
    "reemplazar": [
        r"\breemplaz\w*", r"\breplac\w*", r"\bsubstitu\w*", r"\bsustitu\w*", r"\bsobrescrib\w*", r"\boverwrit\w*",
        r"\bersetz\w*",
    ],
}
# La lista nunca va a estar completa: un botón con un nombre nuevo o un ícono sin nombre
# puede no preguntar. Por eso, además, el clic por coordenadas o sobre un contenedor en un
# navegador o un programa de mensajes pregunta siempre (ver `_necesita`).
# Escrituras que no tienen mayúsculas ni acentos que sacar: se buscan tal cual.
PATRONES_SIN_LATIN: dict[str, list[str]] = {
    "enviar": ["送信", "发送", "發送", "전송", "отправ", "надіслат"],
    "llamar": ["通話", "通话", "呼叫", "拨打", "позвон", "звонок", "통화"],
    "borrar": ["削除", "删除", "刪除", "삭제", "удал"],
    "pagar": ["支払", "支付", "购买", "購入", "оплат", "купить"],
    "descargar": ["ダウンロード", "下载", "下載", "다운로드", "скача", "загруз"],
    "instalar": ["インストール", "安装", "安裝", "설치", "установ"],
    "bloquear": ["ブロック", "屏蔽", "拉黑", "차단", "заблок"],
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
    return f'{getattr(accion, "objetivo", "") or ""} {getattr(accion, "texto", "") or ""}'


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


# H02: tipos que son un contenedor (la página entera de un navegador es un "área de texto"
# con el título de la pestaña) y la parte de la pantalla a partir de la cual un elemento
# cuenta como contenedor grande, aunque su tipo sea otro (un panel, una lista).
CONTENEDORES = frozenset({"área de texto"})
PARTE_GRANDE = 0.12
_HOJAS = frozenset({"botón", "campo", "casilla", "opción", "lista desplegable", "pestaña", "menú"})


def contenedor_grande(elemento: Elemento, escala: Escala | None) -> bool:
    """Si el elemento es un contenedor (un documento, la página) o tapa buena parte de la pantalla."""
    if elemento.tipo in CONTENEDORES:
        return True
    if escala is None:
        return False
    pantalla = max(1, escala.ancho_real * escala.alto_real)
    return elemento.ancho * elemento.alto >= PARTE_GRANDE * pantalla


def _sin_saber(motivo: str, elemento: Elemento, por_numero: bool) -> Necesidad:
    """Un clic que el código no sabe qué toca: se pregunta con la marca, sin la pregunta del modelo.

    Si cae justo sobre un elemento "hoja" con nombre (un botón, un campo), se dice cuál es;
    en un ítem de lista o una celda puede haber un ícono adentro que no está en la lista.
    """
    if elemento.nombre.strip() and elemento.tipo in _HOJAS and not por_numero:
        return Necesidad(motivo, _que_elemento(elemento))
    return Necesidad(motivo, textos.CONFIRMAR_LO_MARCADO, sin_nombre=True)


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
        # Revisión de seguridad (H02): un clic por coordenadas, o sobre un contenedor grande
        # (la página entera, un documento, un panel), no dice qué se toca de verdad: el botón
        # puede no estar en la lista (un ícono sin rol, o recortado por el tope). Con la lista
        # en el tope, siempre se pregunta; en un navegador, un programa de mensajes o si no se
        # sabe qué programa está adelante, también.
        if not destino.por_numero or contenedor_grande(elemento, escala):
            if len(elementos) >= MAXIMO_DE_ELEMENTOS:
                return _sin_saber("clic sin saber qué toca (lista en el tope)", elemento, destino.por_numero)
            v = ventana()
            if v is None or es_de_mensajes(v) or es_navegador(v.programa):
                return _sin_saber("clic sin saber qué toca (navegador o mensajes)", elemento, destino.por_numero)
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
        # H04: pegar pregunta siempre, en cualquier programa: lo copiado lo puede poner una
        # página web (el engaño "apretá Ctrl+V"). La pregunta no muestra lo copiado.
        if normalizar_atajo(str(getattr(accion, "objetivo", "") or "")) == "ctrl+v":
            return Necesidad("pegar", textos.CONFIRMAR_PEGAR)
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
    - Si el código no sabe qué es lo que se toca (un ícono sin nombre, un clic por
      coordenadas sobre la página): la pregunta del modelo NO se muestra (podría decir
      "¿Abro la foto?" y ser la videollamada); la arma el código y dice que no sabe (H06).
    """
    if necesidad is not None and necesidad.sin_nombre:
        return textos.CONFIRMAR_SIN_SABER.format(en=_en_ventana(ventana))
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
        # H07: el Sí se toca con el botón; la pregunta lo dice.
        pregunta=f"{armar_pregunta(del_modelo, necesidad, ventana)}\n{textos.CONFIRMAR_TOCA}",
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
        if not any(mismo_elemento(destino.elemento, e) for e in nuevos):
            return False
    # H13: en un programa de mensajes el título no cambia de chat en chat (WhatsApp de
    # escritorio dice siempre "WhatsApp") y el botón Enviar es igual en todos: el encabezado
    # (el nombre del contacto, arriba) tiene que seguir igual.
    if es_de_mensajes(pendiente.ventana):
        nuevos = list(nuevos)
        for viejo in encabezado(pendiente.elementos):
            if not any(mismo_elemento(viejo, e) for e in nuevos):
                return False
    return True


# Tipos que no cuentan para el encabezado: la lista de chats se reordena cuando llega un mensaje.
_NO_ENCABEZADO = frozenset({"ítem de lista", "ítem", "celda", "área de texto", "campo"})
PARTE_DE_ARRIBA = 0.2  # el encabezado está en la quinta parte de arriba de lo que se leyó


def encabezado(elementos) -> list[Elemento]:
    """Los elementos con nombre de la parte de arriba (donde va el nombre del chat abierto)."""
    con_tamano = [e for e in elementos if e.ancho > 0 and e.alto > 0]
    if not con_tamano:
        return []
    arriba = min(e.y for e in con_tamano)
    abajo = max(e.y + e.alto for e in con_tamano)
    limite = arriba + PARTE_DE_ARRIBA * (abajo - arriba)
    return [e for e in con_tamano if e.y < limite and e.nombre.strip() and e.tipo not in _NO_ENCABEZADO]


# --- lo que contesta la persona ---------------------------------------------------------

# Revisión de seguridad (H01): el Sí es una lista CERRADA y corta de frases enteras, sin
# acento y en minúscula. Todo lo que no sea exactamente una de estas (con o sin comas y
# puntos) no es Sí: "bueno", "listo", "está bien", "¿qué hace?", "sí pero…", "bueno, a ver"
# son dudas o muletillas. Cualquier signo de pregunta tampoco es Sí. Para sumar una forma,
# se agrega acá con cuidado: tiene que ser un sí que nadie diga dudando.
_SI = ("si", "sii", "siii", "sip", "si si", "dale", "si dale", "dale si", "ok", "okay", "okey", "si ok", "yes")
_IMPERATIVOS = (
    "mandalo", "mandala", "mandaselo", "mandasela", "envialo", "enviala", "hacelo", "hacela",
    "llamalo", "llamala", "borralo", "borrala", "confirmo",
)
FRASES_SI = frozenset(
    {
        *_SI,
        *_IMPERATIVOS,
        *(f"si {i}" for i in _IMPERATIVOS),
        *(f"dale {i}" for i in _IMPERATIVOS),
        "si por favor", "dale por favor", "si claro", "claro que si", "de acuerdo", "si de acuerdo",
    }
)
# Se mantiene el nombre de antes (palabras sueltas que aparecen en alguna frase del Sí).
PALABRAS_SI = frozenset(p for frase in FRASES_SI for p in frase.split())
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
    """Sí, no o no se entendió.

    Cualquier "no" o freno gana. El Sí es solo una de las frases de `FRASES_SI`, entera y
    sin signos de pregunta (H01). Todo lo demás no se entendió: no se hace nada.
    """
    texto = texto or ""
    palabras = normalizar(texto)
    if not palabras:
        return Contesto.NO_SE
    if any(p in PALABRAS_NO for p in palabras):
        return Contesto.NO
    if "?" in texto or "¿" in texto or "\uff1f" in texto:
        return Contesto.NO_SE
    if " ".join(palabras) in FRASES_SI:
        return Contesto.SI
    return Contesto.NO_SE


def es_solo_si(texto: str) -> bool:
    return entender(texto) is Contesto.SI


class Decision(Enum):
    """Qué hacer con lo que contestó la persona."""

    HACER = "hacer"  # tocó Sí: se hace la acción (una sola vez)
    NO_HACER = "no hacer"  # dijo que no o frenó
    TOCAR_SI = "tocar sí"  # dijo o escribió "sí": no alcanza, el Sí se toca con el botón (H07)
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
        """Lo que dijo o escribió la persona mientras hay una confirmación pendiente.

        Revisión de seguridad (H07): por voz o escrito solo vale el NO (y los frenos). Un
        "sí" no hace nada: el micrófono oye un "¿sí?" al atender el teléfono, un "sí, sí" a
        un cliente o la tele, y no sabe a quién le hablan. Devuelve TOCAR_SI (la pregunta
        sigue pendiente, con el mismo minuto) para que la ventana diga "tocá el botón Sí".
        """
        contesto = entender(texto)
        if contesto is Contesto.SI:
            with self._candado:
                pendiente = self._pendiente
                if pendiente is None:
                    return Decision.NADA, None
                if self._reloj() - self._desde >= self.espera:
                    self._pendiente = None
                    return Decision.VENCIDA, pendiente
                return Decision.TOCAR_SI, pendiente
        return self._decidir(contesto, len(normalizar(texto or "")))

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
