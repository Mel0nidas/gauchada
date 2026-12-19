"""T16: pantallas de plata (banco, billetera, pago o compra). Ahí el asistente solo explica y marca.

Decisión del dueño: en una pantalla de banco, billetera, pago o compra el asistente no
toca nada. Un error ahí cuesta plata.

Qué garantiza el código (no las instrucciones al modelo):

- `decidir` dice si la ventana de adelante es una pantalla de plata con lo que el
  asistente ya sabe en la computadora, sin mandar nada afuera: el programa (ejecutable e
  identificador de Windows), el título de la ventana, la dirección de la página si es un
  navegador y se pudo leer, y los nombres de los elementos leídos de Windows.
- El ejecutor (`acciones.Ejecutor.ejecutar`) consulta `Guardia.mirar` antes de CADA
  acción, salvo las de `NO_TOCAN_LA_PANTALLA` (abrir un programa o traer una ventana
  adelante, y buscar en internet). Es una lista de las que se permiten, no de las que se
  prohíben: cualquier tipo de acción nuevo (escribir, teclas, desplazarse...) queda
  bloqueado en una pantalla de plata sin tocar este módulo.
- Ante la duda, plata: si no se puede saber qué ventana está adelante, o si algo falla
  al mirar, se trata como pantalla de plata y no se actúa.
- Durante una acción (el viaje del cursor, por ejemplo) `Guardia.sigue_igual` revisa,
  cada vez que la acción consulta el freno, que la ventana de adelante sea la misma y
  que su título y programa no sean de plata. Si cambió, la acción se corta.

Criterio (para no bloquear todo):

- Alcanza siempre, en cualquier programa: el programa es de banco o billetera; la
  dirección es de un dominio de la lista, el nombre del sitio dice banco, bank, pago,
  wallet o checkout, o tiene un tramo de pago (`/checkout`, `/pagar`, `pay.`...); el título nombra un banco, billetera o pasarela (o "home banking"); hay un
  campo de tarjeta, código de seguridad, CBU o CVU; hay un botón o enlace corto que dice
  pagar, comprar, transferir (en español, inglés o portugués).
- Las palabras sueltas de pago en el título ("pagar", "pago", "banco", "checkout") y los
  campos de importe, monto, vencimiento o alias cuentan solo en un navegador (o en un
  programa que no se sabe cuál es). En un programa común (el Bloc de notas con
  "pagar la luz.txt") el título habla de lo que hay escrito, no de una pantalla de pago:
  ahí no bloquean. En un programa común hacen falta dos campos de esos distintos.
- Los nombres de bancos que aparecen en elementos (un resultado de búsqueda, la barra de
  tareas con la ventana del banco abierta) NO cuentan: traer el banco adelante está
  permitido; tocarlo, no.

La dirección de la página: solo se lee el valor de la barra de direcciones del navegador,
identificada por su clase o su identificador de automatización, que no cambian con el
idioma (`OmniboxViewViews` en Chrome, Edge, Brave, Opera y Vivaldi; `urlbar-input` en
Firefox), y nunca si es un campo de contraseña. Nunca se lee el valor de ningún otro
campo. La dirección no viaja al modelo ni queda en el historial ni en el registro.

La lista de bancos, billeteras y pasarelas está acá (un solo lugar). El familiar la puede
ampliar desde su panel (`configuracion.sitios_de_plata`); nunca achicar.
"""

from __future__ import annotations

import logging
import os
import re
import sys
import threading
import unicodedata
from dataclasses import dataclass
from typing import Callable, Iterable
from urllib.parse import urlsplit

from gauchada import configuracion, textos
from gauchada.elementos import Elemento
from gauchada.marcas import Escala, Marca
from gauchada.programas import Ventana

log = logging.getLogger(__name__)

# Las únicas acciones que se hacen aunque adelante haya una pantalla de plata: no la tocan.
# abrir: lanza un programa o trae adelante una ventana (también la del banco: traerla
# está permitido, tocarla no). buscar: abre la búsqueda en el navegador.
NO_TOCAN_LA_PANTALLA = frozenset({"abrir", "buscar", "sonido"})  # sonido: teclas de volumen y música

TIEMPO_LIMITE_DIRECCION = 1.0  # segundos para leer la barra de direcciones

# --- la lista: bancos, billeteras y pasarelas de pago de Argentina (y algunas de afuera) ---

# Dominios: cuentan también sus subdominios (onlinebanking.bancogalicia.com.ar).
DOMINIOS = frozenset({
    # bancos
    "bna.com.ar", "bancoprovincia.com.ar", "bancociudad.com.ar", "bancogalicia.com", "bancogalicia.com.ar",
    "galicia.ar", "santander.com.ar", "bbva.com.ar", "macro.com.ar", "hsbc.com.ar", "icbc.com.ar",
    "supervielle.com.ar", "bancopatagonia.com.ar", "bancocredicoop.coop", "credicoop.coop", "comafi.com.ar",
    "hipotecario.com.ar", "bancor.com.ar", "bancodelapampa.com.ar", "bancosantafe.com.ar", "bersa.com.ar",
    "bancosanjuan.com", "bancodecorrientes.com.ar", "bancochubut.com.ar", "bancotdf.com.ar", "bpn.com.ar",
    "bancosantacruz.com", "nbch.com.ar", "bancoformosa.com.ar", "bancodelsol.com", "brubank.com",
    "reba.com.ar", "bind.com.ar", "bancodevalores.com", "openbank.com.ar", "bancomasventas.com.ar",
    "bancoroela.com.ar", "bancomariva.com.ar", "bancopiano.com.ar", "bancomeridian.com", "bibank.com.ar",
    "bancodecomercio.com.ar", "bancovoii.com", "bancosaenz.com.ar", "wilobank.com", "itau.com.ar",
    # redes, home banking y pago de servicios
    "redlink.com.ar", "link.com.ar", "banelco.com.ar", "pagomiscuentas.com", "interbanking.com.ar",
    "pagofacil.com.ar", "rapipago.com.ar", "cobroexpress.com.ar",
    # billeteras
    "mercadopago.com", "mercadopago.com.ar", "uala.com.ar", "naranjax.com", "naranja.com",
    "personalpay.com.ar", "modo.com.ar", "cuentadni.com.ar", "prex.com.ar", "lemon.me", "belo.app",
    "astropay.com", "paypal.com", "claropay.com.ar", "takenos.com", "wise.com", "payoneer.com",
    "skrill.com", "airtm.com", "westernunion.com", "moneygram.com",
    # pasarelas y tarjetas
    "todopago.com.ar", "payway.com.ar", "decidir.com", "prismamediosdepago.com", "mobbex.com",
    "getnet.com.ar", "pagos360.com", "dlocal.com", "dlocalgo.com", "checkout.stripe.com", "buy.stripe.com",
    "pay.google.com", "visa.com.ar", "mastercard.com.ar", "americanexpress.com", "americanexpress.com.ar",
    "cabal.coop",
    # cripto e inversiones
    "buenbit.com", "ripio.com", "binance.com", "letsbit.io", "fiwind.io", "satoshitango.com", "bitso.com",
    "cocos.capital", "invertironline.com", "balanz.com", "bullmarketbrokers.com", "portfoliopersonal.com",
})

# Nombres que, si están en el título de la ventana (o el nombre de la página), alcanzan.
# Sin tildes ni mayúsculas; se buscan como palabras enteras.
NOMBRES = frozenset({
    "home banking", "homebanking", "online banking", "banca online", "banca en linea", "banca electronica",
    "internet banking", "e banking", "ebanking", "mobile banking",
    "banco nacion", "banco de la nacion", "bna", "banco provincia", "bapro", "cuenta dni", "banco ciudad",
    "banco galicia", "santander", "bbva", "banco macro", "hsbc", "icbc", "supervielle", "banco patagonia",
    "credicoop", "banco comafi", "comafi", "banco hipotecario", "bancor", "banco de cordoba",
    "banco de la pampa", "banco santa fe", "banco de santa fe", "banco entre rios", "bersa",
    "banco san juan", "banco de corrientes", "banco del chubut", "banco de tierra del fuego", "bpn",
    "banco del sol", "brubank", "banco industrial", "banco de valores", "openbank", "banco del chaco",
    "mercado pago", "mercadopago", "uala", "naranja x", "tarjeta naranja", "personal pay", "prex",
    "lemon cash", "astropay", "paypal", "buenbit", "claro pay", "pago facil", "pagofacil", "rapipago",
    "todo pago", "todopago", "payway", "mobbex", "getnet", "pago mis cuentas", "pagomiscuentas", "banelco",
    "red link", "interbanking", "western union", "moneygram", "binance", "american express", "amex",
    "payoneer", "skrill", "airtm", "letsbit", "fiwind", "takenos", "cocos capital", "invertir online",
    "balanz", "bull market", "portfolio personal",
})

# Programas de Windows (el nombre del ejecutable sin ".exe", sin espacios ni signos).
PROGRAMAS = frozenset({
    "mercadopago", "uala", "brubank", "naranjax", "homebanking", "paypal", "binance", "exodus", "electrum",
    "ledgerlive", "trezorsuite", "atomicwallet", "bitcoinqt", "trustwallet", "westernunion",
})

NAVEGADORES = frozenset({
    "chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe", "launcher.exe", "vivaldi.exe",
    "iexplore.exe", "waterfox.exe", "librewolf.exe", "arc.exe", "browser.exe", "chromium.exe",
    "thorium.exe", "floorp.exe", "zen.exe", "yandex.exe",
})

# Tramos de una dirección que indican una pantalla de pago (en el camino o en el sitio).
_TRAMOS_DE_PAGO = frozenset({
    "checkout", "pago", "pagos", "pagar", "payment", "payments", "pay", "pagamento", "pagamentos",
    "transferencia", "transferencias", "transferir", "transfer", "transfers", "billetera", "wallet",
    "homebanking", "onlinebanking",
})

# Pedazos del nombre del sitio que delatan un banco o un pago aunque no esté en la lista
# (bancodelsol.com, e-bank.ejemplo, pagos.algo.com). Se buscan dentro del nombre, sin separar.
_EN_EL_SITIO = ("banco", "banca", "bank", "pago", "checkout", "wallet", "billetera")

# Palabras de un botón, enlace o menú corto que hacen algo con plata.
_VERBOS = frozenset({
    "pagar", "paga", "pago", "pagos", "pay", "checkout", "comprar", "compra", "buy", "transferir",
    "transferi", "transfer", "transferencia", "pagamento", "donar", "donate", "doar", "depositar", "deposit",
})
_VERBOS_FRASES = ("place order", "check out", "enviar dinero", "enviar plata", "send money", "enviar dinheiro")

# Nombres de campos que alcanzan solos en cualquier programa.
_CAMPOS_FUERTES = (
    "tarjeta", "card", "cartao", "cvv", "cvv2", "cvc", "cvc2", "codigo de seguridad", "security code",
    "codigo de seguranca", "cbu", "cvu", "numero de cuenta", "account number", "iban", "routing number",
)
# Nombres de campos que cuentan en el navegador (en otro programa, hacen falta dos distintos).
_CAMPOS_DEBILES = (
    "importe", "monto", "amount", "valor", "quantia", "vencimiento", "vence", "expiracion", "expiration",
    "expiry", "validade", "titular", "cardholder", "alias", "beneficiario", "cuotas", "installments",
    "parcelas",
)
# Palabras del título que cuentan en el navegador.
_TITULO_NAVEGADOR = frozenset({
    "pagar", "pago", "pagos", "pay", "payment", "payments", "checkout", "pagamento", "pagamentos",
    "transferir", "transferencia", "transferencias", "transfer", "comprar", "compra", "banco", "bank",
    "banking", "billetera", "wallet", "carteira", "tarjeta", "tarjetas", "cartao", "cuotas",
})

_TIPOS_ACCION = ("botón", "enlace", "menú")
_TIPOS_CAMPO = ("campo", "lista desplegable")
_TIPOS_TITULO = ("área de texto",)  # el nombre de un documento (en el navegador, el título de la página)
CORTO_PALABRAS = 5
CORTO_LETRAS = 40

# --- motivos (sin datos de la persona: van al registro) ---
NO_SE_SABE = "no se sabe qué ventana está adelante"
FALLO = "falló al mirar la pantalla"
POR_PROGRAMA = "programa de banco o billetera"
POR_DOMINIO = "dirección de banco, billetera o pago"
POR_TRAMO = "dirección de una pantalla de pago"
POR_TITULO = "título de banco, billetera o pago"
POR_CAMPO = "campo de tarjeta, código o cuenta"
POR_BOTON = "botón de pagar, comprar o transferir"
POR_CAMPOS_DEBILES = "campos de importe, vencimiento o alias"
NADA = ""


@dataclass(frozen=True)
class Veredicto:
    es_plata: bool
    motivo: str = NADA
    hwnd: int = 0  # la ventana que se miró (0 si no se supo)


@dataclass(frozen=True)
class ListaDelFamiliar:
    """Lo que agregó el familiar: dominios y nombres (normalizados)."""

    dominios: frozenset[str] = frozenset()
    nombres: frozenset[str] = frozenset()


# --- texto ---


def normalizar(texto: str | None) -> str:
    """Minúsculas, sin tildes, solo letras y números separados por un espacio."""
    t = unicodedata.normalize("NFKD", str(texto or "").casefold())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[^0-9a-z]+", " ", t)
    return " ".join(t.split())


def _compacto(texto: str | None) -> str:
    return normalizar(texto).replace(" ", "")


def _tiene_frase(texto_normal: str, frases: Iterable[str]) -> bool:
    relleno = f" {texto_normal} "
    return any(f and f" {f} " in relleno for f in frases)


def _sin_frases(texto_normal: str, frases: Iterable[str]) -> str:
    relleno = f" {texto_normal} "
    for f in sorted(frases, key=len, reverse=True):
        if f:
            relleno = relleno.replace(f" {f} ", "  ")
    return " ".join(relleno.split())


def _palabras(texto_normal: str) -> set[str]:
    return set(texto_normal.split())


_DOMINIO = re.compile(r"^(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*[a-z0-9]$")


def leer_lista_del_familiar(texto: str | None) -> ListaDelFamiliar:
    """Un renglón por sitio o programa: una dirección (bancodelsol.com) o un nombre (Banco del Sol)."""
    dominios: set[str] = set()
    nombres: set[str] = set()
    for renglon in str(texto or "").splitlines():
        crudo = renglon.strip().casefold()
        if not crudo:
            continue
        host = _host(crudo)
        if host and _DOMINIO.match(host) and " " not in crudo:
            dominios.add(host[4:] if host.startswith("www.") else host)
            continue
        nombre = normalizar(crudo)
        if len(nombre) >= 3:
            nombres.add(nombre)
    return ListaDelFamiliar(frozenset(dominios), frozenset(nombres))


def lista_guardada() -> ListaDelFamiliar:
    """La lista del familiar de la configuración. Nunca levanta: si no se puede leer, vacía."""
    try:
        return leer_lista_del_familiar(configuracion.cargar().sitios_de_plata)
    except Exception:
        log.exception("No se pudo leer la lista de sitios de plata del familiar")
        return ListaDelFamiliar()


# --- direcciones ---


def _host(direccion: str) -> str | None:
    """El sitio de una dirección ("www.bna.com.ar"), o None si no parece una dirección."""
    d = (direccion or "").strip()
    if not d or any(c.isspace() for c in d):
        return None
    if "://" not in d:
        d = "http://" + d
    try:
        host = urlsplit(d).hostname
    except ValueError:
        return None
    if not host or "." not in host:
        return None
    return host.casefold().rstrip(".")


def es_dominio_de(host: str, dominios: Iterable[str]) -> bool:
    return any(host == d or host.endswith("." + d) for d in dominios)


def motivo_de_direccion(direccion: str | None, extra: ListaDelFamiliar = ListaDelFamiliar()) -> str:
    """POR_DOMINIO, POR_TRAMO o NADA."""
    host = _host(direccion or "")
    if host is None:
        return NADA
    if es_dominio_de(host, DOMINIOS) or es_dominio_de(host, extra.dominios):
        return POR_DOMINIO
    if any(p in host for p in _EN_EL_SITIO):
        return POR_TRAMO
    minuscula = direccion.casefold()
    resto = minuscula.split(host, 1)[-1] if host in minuscula else minuscula
    tramos = _palabras(normalizar(host)) | _palabras(normalizar(resto))
    if tramos & _TRAMOS_DE_PAGO:
        return POR_TRAMO
    return NADA


# --- programas y títulos ---


def es_navegador(ventana: Ventana) -> bool:
    """Un navegador conocido. Si no se sabe qué programa es (sin ejecutable), también: ante la duda."""
    exe = (ventana.exe or "").replace("/", "\\").rsplit("\\", 1)[-1].casefold()
    return not exe or exe in NAVEGADORES


def es_programa_de_plata(ventana: Ventana, extra: ListaDelFamiliar = ListaDelFamiliar()) -> bool:
    base = (ventana.exe or "").replace("/", "\\").rsplit("\\", 1)[-1]
    if base.casefold().endswith(".exe"):
        base = base[:-4]
    base = _compacto(base)
    aumid = _compacto(ventana.aumid)
    if base and base in PROGRAMAS:
        return True
    if aumid and any(len(p) >= 6 and p in aumid for p in PROGRAMAS):
        return True
    for nombre in extra.nombres:
        clave = nombre.replace(" ", "")
        if len(clave) >= 4 and (clave == base or clave in aumid):
            return True
    return False


def titulo_es_de_plata(titulo_normal: str, navegador: bool, extra: ListaDelFamiliar = ListaDelFamiliar()) -> bool:
    if _tiene_frase(titulo_normal, NOMBRES) or _tiene_frase(titulo_normal, extra.nombres):
        return True
    return navegador and bool(_palabras(titulo_normal) & _TITULO_NAVEGADOR)


# --- elementos ---


def _es_corto(nombre_normal: str, nombre: str) -> bool:
    return 0 < len(nombre_normal.split()) <= CORTO_PALABRAS and len(nombre.strip()) <= CORTO_LETRAS


def motivo_de_elementos(elementos: Iterable[Elemento], navegador: bool, extra: ListaDelFamiliar = ListaDelFamiliar()) -> str:
    debiles: set[str] = set()
    for e in elementos:
        n = normalizar(e.nombre)
        if not n:
            continue
        if e.tipo in _TIPOS_CAMPO:
            if _tiene_frase(n, _CAMPOS_FUERTES):
                return POR_CAMPO
            debiles.update(f for f in _CAMPOS_DEBILES if _tiene_frase(n, (f,)))
        elif e.tipo in _TIPOS_ACCION:
            # Sin los nombres de marcas: un ícono "Mercado Pago" en la barra de tareas no es pagar.
            verbo = _sin_frases(n, NOMBRES)
            if _es_corto(n, e.nombre) and (_palabras(verbo) & _VERBOS or _tiene_frase(verbo, _VERBOS_FRASES)):
                return POR_BOTON
        elif e.tipo in _TIPOS_TITULO:
            if titulo_es_de_plata(n, navegador, extra):
                return POR_TITULO
    if debiles and (navegador or len(debiles) >= 2):
        return POR_CAMPOS_DEBILES
    return NADA


# --- la decisión ---


def decidir(
    ventana: Ventana | None,
    direccion: str | None,
    elementos: Iterable[Elemento],
    extra: ListaDelFamiliar = ListaDelFamiliar(),
) -> Veredicto:
    """¿La pantalla es de plata? Pura: sin Windows. `ventana` None = no se sabe: plata."""
    if ventana is None:
        return Veredicto(True, NO_SE_SABE)
    navegador = es_navegador(ventana) or direccion is not None
    if es_programa_de_plata(ventana, extra):
        return Veredicto(True, POR_PROGRAMA, ventana.hwnd)
    motivo = motivo_de_direccion(direccion, extra)
    if motivo:
        return Veredicto(True, motivo, ventana.hwnd)
    if titulo_es_de_plata(normalizar(ventana.titulo), navegador, extra):
        return Veredicto(True, POR_TITULO, ventana.hwnd)
    motivo = motivo_de_elementos(elementos, navegador, extra)
    if motivo:
        return Veredicto(True, motivo, ventana.hwnd)
    return Veredicto(False, NADA, ventana.hwnd)


class Guardia:
    """Mira la ventana de adelante y decide. Lo usan el ejecutor (antes de cada acción) y el pedido.

    Los lectores se buscan al llamar (no al crear) para que los tests puedan cambiarlos.
    """

    def __init__(
        self,
        leer_ventana: Callable[[], Ventana | None] | None = None,
        leer_dir: Callable[[int], str | None] | None = None,
        lista: Callable[[], ListaDelFamiliar] | None = None,
    ) -> None:
        self._leer_ventana = leer_ventana
        self._leer_dir = leer_dir
        self._lista = lista
        self._extra = ListaDelFamiliar()

    def _ventana(self) -> Ventana | None:
        return (self._leer_ventana or leer_ventana_de_adelante)()

    def mirar(self, elementos: Iterable[Elemento] = ()) -> Veredicto:
        """Nunca levanta: si algo falla, es plata (no se actúa)."""
        try:
            ventana = self._ventana()
            if ventana is None:
                veredicto = Veredicto(True, NO_SE_SABE)
            else:
                self._extra = (self._lista or lista_guardada)()
                direccion = None
                if es_navegador(ventana):
                    direccion = (self._leer_dir or leer_direccion)(ventana.hwnd)
                veredicto = decidir(ventana, direccion, list(elementos or []), self._extra)
        except Exception:
            log.exception("No se pudo mirar si la pantalla es de plata: se trata como si lo fuera")
            veredicto = Veredicto(True, FALLO)
        if veredicto.es_plata:
            log.info("Pantalla de plata (%s): no se hacen acciones que la toquen", veredicto.motivo)
        return veredicto

    def sigue_igual(self, antes: Veredicto) -> bool:
        """Durante una acción: la misma ventana adelante y su título o programa no son de plata.

        Barato (sin leer elementos ni la dirección). Nunca levanta: ante un error, False.
        """
        try:
            ventana = self._ventana()
            if ventana is None or not antes.hwnd or ventana.hwnd != antes.hwnd:
                return False
            return not decidir(ventana, None, (), self._extra).es_plata
        except Exception:
            log.exception("No se pudo revisar la ventana de adelante durante la acción")
            return False


# --- lo que ve la persona y lo que lee el modelo ---

_OBJETIVO = re.compile(r"^\s*(#\s*\d+|\d+(?:[.,]\d+)?\s+\d+(?:[.,]\d+)?)")


def marca_para(tipo: str, objetivo: str, elementos: list[Elemento], escala: Escala | None) -> Marca | None:
    """La marca del lugar que el modelo quería tocar (`#N` o `X Y` al principio), o None."""
    if escala is None:
        return None
    m = _OBJETIVO.match(objetivo or "")
    if not m:
        return None
    from gauchada.clic import marca_del_destino, ubicar

    destino = ubicar(m.group(1), elementos, escala)
    if destino is None:
        return None
    return marca_del_destino(destino, escala, textos.ETIQUETA_CLIC.get(tipo, textos.PLATA_ETIQUETA))


def texto_para_la_persona(marca: Marca | None) -> str:
    return textos.PLATA_NO_TOCO if marca is not None else textos.PLATA_NO_TOCO_SIN_MARCA


AVISO_AL_MODELO = (
    "<<< Aviso del asistente: la ventana de adelante es (o puede ser) de banco, billetera, pago o compra. "
    "Acá no uses ninguna acción que toque la pantalla (ni clic, ni escribir, ni teclas, ni desplazarte): "
    "el asistente no las va a hacer. Explicá y marcá los pasos para que los haga la persona, y decile "
    "que en esta pantalla no tocás nada. >>>"
)


def agregar_aviso(pedido: str, veredicto: Veredicto) -> str:
    """El pedido con la línea para el modelo, si la pantalla es de plata."""
    if not veredicto.es_plata:
        return pedido
    return f"{pedido}\n\n{AVISO_AL_MODELO}\n"


# --- Windows -------------------------------------------------------------------------


_GA_ROOTOWNER = 3


def leer_ventana_de_adelante() -> Ventana | None:
    """La ventana que la persona tiene adelante (salteando las del asistente), o None.

    Si la de adelante es un globito o ventanita de otra (el "¿Traducir esta página?" del
    navegador, un menú, un aviso), se mira la ventana dueña: la del banco sigue siendo la
    del banco aunque tenga un globito encima.
    """
    if sys.platform != "win32":
        return None
    try:
        from gauchada import _ventanas_windows as w
        from gauchada.elementos import ventana_de_adelante

        hwnd = ventana_de_adelante(os.getpid())
        if not hwnd:
            return None
        w.user32.GetAncestor.argtypes = [w.wintypes.HWND, w.ctypes.c_uint]
        w.user32.GetAncestor.restype = w.wintypes.HWND
        hwnd = w.user32.GetAncestor(hwnd, _GA_ROOTOWNER) or hwnd
        pid = w._pid(hwnd)
        if not pid:
            return None
        titulo = w._texto(w.user32.GetWindowTextW, hwnd)
        exe, aumid = w._datos_del_proceso(pid)
        if exe.endswith("\\applicationframehost.exe"):
            hijo = w._proceso_de_app_moderna(hwnd, pid)
            exe, aumid = w._datos_del_proceso(hijo) if hijo else ("", "")
        return Ventana(int(hwnd), titulo, exe, aumid)
    except Exception:
        log.exception("No se pudo leer la ventana de adelante")
        return None


CLASE_CHROMIUM = "OmniboxViewViews"  # Chrome, Edge, Brave, Opera, Vivaldi: no cambia con el idioma
ID_FIREFOX = "urlbar-input"


def leer_direccion(hwnd: int, tiempo_limite: float = TIEMPO_LIMITE_DIRECCION) -> str | None:
    """El valor de la barra de direcciones de esa ventana del navegador, o None. Nunca levanta.

    Solo ese campo (por clase o identificador, nunca por nombre), y nunca si es de contraseña.
    """
    if sys.platform != "win32" or not hwnd:
        return None
    caja: list[str | None] = []
    terminado = threading.Event()

    def trabajar() -> None:
        try:
            if "comtypes" not in sys.modules:
                sys.coinit_flags = 0
            import comtypes

            comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
            try:
                caja.append(_leer_direccion(hwnd))
            finally:
                comtypes.CoUninitialize()
        except Exception:
            log.warning("No se pudo leer la barra de direcciones", exc_info=True)
        finally:
            terminado.set()

    threading.Thread(target=trabajar, name="gauchada-direccion", daemon=True).start()
    if not terminado.wait(tiempo_limite) or not caja:
        return None
    return caja[0]


def _leer_direccion(hwnd: int) -> str | None:
    from gauchada.elementos import _uia

    U, uia = _uia()
    raiz = uia.ElementFromHandle(hwnd)
    es_campo = uia.CreatePropertyCondition(U.UIA_ControlTypePropertyId, 50004)
    sin_clave = uia.CreatePropertyCondition(U.UIA_IsPasswordPropertyId, False)
    cual = uia.CreateOrCondition(
        uia.CreatePropertyCondition(U.UIA_ClassNamePropertyId, CLASE_CHROMIUM),
        uia.CreatePropertyCondition(U.UIA_AutomationIdPropertyId, ID_FIREFOX),
    )
    condicion = uia.CreateAndCondition(uia.CreateAndCondition(es_campo, sin_clave), cual)
    pedido = uia.CreateCacheRequest()
    for propiedad in (
        U.UIA_ClassNamePropertyId,
        U.UIA_AutomationIdPropertyId,
        U.UIA_IsPasswordPropertyId,
        U.UIA_ValueValuePropertyId,
    ):
        pedido.AddProperty(propiedad)
    pedido.AutomationElementMode = U.AutomationElementMode_None
    el = raiz.FindFirstBuildCache(U.TreeScope_Descendants, condicion, pedido)
    if not el:
        return None
    # Otra vez, por las dudas: que sea la barra de direcciones y no un campo de contraseña.
    if el.CachedIsPassword or (el.CachedClassName != CLASE_CHROMIUM and el.CachedAutomationId != ID_FIREFOX):
        return None
    valor = el.GetCachedPropertyValue(U.UIA_ValueValuePropertyId)
    return str(valor) if valor else None
