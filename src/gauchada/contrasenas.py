"""T14: las contraseñas están fuera de límites.

Lo cumple el código del asistente, no solo las instrucciones al modelo:

1. La captura sale con los campos de contraseña tapados (`capturar_tapando`). Los campos se
   leen de UI Automation ANTES y DESPUÉS de sacar la captura, en todas las ventanas visibles
   de la pantalla principal (no solo la de adelante). Si las dos lecturas no coinciden (algo
   se movió), se tapa todo lo que cubre a las dos. Se tapa con un margen. Si no se pudieron
   leer, la captura sale igual y queda anotado en el registro.
2. El "mostrar contraseña": cuando un campo deja de ser de contraseña, UI Automation ya no lo
   marca. Se recuerda el identificador de Windows (RuntimeId) de cada campo que fue de
   contraseña: mientras ese mismo elemento exista, se lo sigue tapando aunque muestre el texto.
3. Regla general del ejecutor (`motivo_de_bloqueo`): ninguna acción cuyo destino sea un campo
   de contraseña, del tipo que sea (también los que se agreguen). Además ninguna acción que
   lleve un secreto en lo que escribe, busca o abre.
4. Lo que dice la persona (`trae_secreto`): si dicta una clave, PIN, código o token, el pedido
   se corta antes de mandarse; no se repite en el panel, ni va al historial ni al registro.
5. Lo que contesta el modelo (`cuidar_respuesta`): si pide una clave, se reemplaza por un texto
   fijo; `escribir` con un texto que parece la clave del pedido no se ejecuta.

La parte pura no toca Windows y tiene tests. La lectura real usa comtypes (UI Automation)
en un hilo aparte con tiempo límite, como `elementos.leer_pantalla`. Nunca se lee el valor
de ningún campo: solo rectángulo, si es contraseña, el identificador y el proceso.
"""

from __future__ import annotations

import logging
import os
import re
import sys
import threading
import time
import unicodedata
from dataclasses import dataclass
from typing import Callable, Iterable

from gauchada import pantalla

log = logging.getLogger(__name__)

MARGEN = 12  # píxeles físicos alrededor de cada campo que se tapa
TOLERANCIA = 3  # píxeles: dos lecturas "coinciden" si los campos se movieron menos que esto
TIEMPO_LIMITE = 1.0  # segundos por lectura de campos
ESPERA_NAVEGADOR = 0.3  # segundos: lo que tarda Chromium en armar la página después de pedirla (medido: 0,15-0,25)
CLASE_CHROMIUM = "Chrome_RenderWidgetHostHWND"  # la parte de la página en Chrome, Edge y Electron
COLOR = (90, 90, 90)  # gris liso: el modelo sabe (instrucciones) que es un campo tapado
RECUERDO = 30 * 60  # segundos que se recuerda un campo que fue de contraseña


# --- zonas -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Zona:
    """Rectángulo de un campo de contraseña, en píxeles físicos de la pantalla principal."""

    x: int
    y: int
    ancho: int
    alto: int

    @property
    def derecha(self) -> int:
        return self.x + self.ancho

    @property
    def abajo(self) -> int:
        return self.y + self.alto

    def con_margen(self, margen: int = MARGEN) -> "Zona":
        return Zona(self.x - margen, self.y - margen, self.ancho + 2 * margen, self.alto + 2 * margen)

    def contiene(self, px: float, py: float) -> bool:
        return self.x <= px < self.derecha and self.y <= py < self.abajo

    def parecida(self, otra: "Zona", tolerancia: int = TOLERANCIA) -> bool:
        return all(abs(a - b) <= tolerancia for a, b in ((self.x, otra.x), (self.y, otra.y), (self.derecha, otra.derecha), (self.abajo, otra.abajo)))


@dataclass(frozen=True)
class Lectura:
    """Lo que se leyó de Windows. `completa` es False si se cortó por tiempo o falló algo."""

    zonas: tuple[Zona, ...] = ()
    completa: bool = True
    # Hay un navegador (o programa hecho con Chromium) en pantalla: Chrome y Edge le muestran
    # el contenido de la página a UI Automation recién un rato después de que alguien lo pide.
    navegador: bool = False


def _envolvente(zonas: Iterable[Zona]) -> Zona:
    zonas = list(zonas)
    x, y = min(z.x for z in zonas), min(z.y for z in zonas)
    return Zona(x, y, max(z.derecha for z in zonas) - x, max(z.abajo for z in zonas) - y)


def sin_repetir(zonas: Iterable[Zona]) -> list[Zona]:
    """Saca las zonas casi iguales a una anterior (el mismo campo leído dos veces)."""
    quedan: list[Zona] = []
    for z in zonas:
        if not any(z.parecida(q) for q in quedan):
            quedan.append(z)
    return quedan


def coinciden(a: Iterable[Zona], b: Iterable[Zona]) -> bool:
    a, b = list(a), list(b)
    if len(a) != len(b):
        return False
    return all(any(z.parecida(o) for o in b) for z in a) and all(any(z.parecida(o) for o in a) for z in b)


def zonas_a_tapar(antes: Lectura, despues: Lectura, margen: int = MARGEN) -> list[Zona]:
    """Qué se tapa en una captura sacada entre las dos lecturas. Ante la duda, de más.

    - Si las dos lecturas coinciden, cada campo con su margen.
    - Si no (una ventana se movió, se desplazó la página, apareció o se fue un campo), todos
      los campos de las dos lecturas y además el rectángulo que los envuelve a todos: lo que
      estaba en el medio del movimiento en el momento de la captura queda tapado.
    """
    todas = sin_repetir(list(antes.zonas) + list(despues.zonas))
    if not todas:
        return []
    if coinciden(sin_repetir(antes.zonas), sin_repetir(despues.zonas)):
        return [z.con_margen(margen) for z in sin_repetir(despues.zonas)]
    tapar = [z.con_margen(margen) for z in todas]
    if len(todas) > 1:
        tapar.append(_envolvente(todas).con_margen(margen))
    return tapar


def recortar(zona: Zona, ancho: int, alto: int) -> Zona | None:
    x, y = max(0, zona.x), max(0, zona.y)
    der, aba = min(ancho, zona.derecha), min(alto, zona.abajo)
    if der <= x or aba <= y:
        return None
    return Zona(x, y, der - x, aba - y)


def tapar_imagen(imagen, zonas: Iterable[Zona]):
    """Pinta un rectángulo opaco sobre cada zona. `imagen` es la captura sin achicar (Pillow)."""
    from PIL import ImageDraw

    dibujo = None
    for zona in zonas:
        dentro = recortar(zona, imagen.width, imagen.height)
        if dentro is None:
            continue
        if dibujo is None:
            dibujo = ImageDraw.Draw(imagen)
        dibujo.rectangle((dentro.x, dentro.y, dentro.derecha - 1, dentro.abajo - 1), fill=COLOR)
    return imagen


# Las zonas tapadas en la última captura: el ejecutor las usa para no actuar sobre ellas.
_ultimas: list[Zona] = []
_candado = threading.Lock()


def ultimas_zonas() -> list[Zona]:
    with _candado:
        return list(_ultimas)


def _guardar_ultimas(zonas: list[Zona]) -> None:
    with _candado:
        _ultimas[:] = zonas


def olvidar() -> None:
    """Para los tests: sin zonas ni campos recordados."""
    _guardar_ultimas([])
    MEMORIA.olvidar()


LeerZonas = Callable[[], Lectura]


def capturar_tapando(agarrar: Callable[[], object], leer: LeerZonas | None = None):
    """Saca la captura con `agarrar()` y la devuelve con los campos de contraseña tapados.

    Orden: lectura, captura, lectura. Ver `zonas_a_tapar`. Nunca deja salir la captura sin
    haber intentado tapar; si no se pudo leer, sale igual y queda anotado.
    """
    leer = leer or leer_zonas
    antes = _leer_sin_fallar(leer)
    if antes.navegador:
        # La primera lectura "despierta" a Chromium: la página aparece un momento después.
        time.sleep(ESPERA_NAVEGADOR)
        otra = _leer_sin_fallar(leer)
        antes = Lectura(tuple(sin_repetir(list(antes.zonas) + list(otra.zonas))), antes.completa and otra.completa, True)
    imagen = agarrar()
    despues = _leer_sin_fallar(leer)
    if not (antes.completa and despues.completa):
        log.warning(
            "No se pudieron leer todos los campos de contraseña de la pantalla: la captura sale "
            "tapando solo los que se encontraron (%d)", len(antes.zonas) + len(despues.zonas)
        )
    zonas = zonas_a_tapar(antes, despues)
    _guardar_ultimas(zonas)
    if zonas:
        log.info("Captura: se taparon %d zonas de contraseña", len(zonas))
    return tapar_imagen(imagen, zonas)


def _leer_sin_fallar(leer: LeerZonas) -> Lectura:
    try:
        return leer()
    except Exception:
        log.exception("Falló la lectura de campos de contraseña")
        return Lectura((), completa=False)


def tapar_elementos_en_archivo(ruta, elementos, escala) -> int:
    """Segunda capa: tapa en la captura ya guardada los "campo de contraseña" de la lista de
    elementos leída para el pedido (la de T06). Devuelve cuántos tapó. Nunca levanta."""
    from gauchada.elementos import CAMPO_DE_CONTRASENA

    propias = [e for e in elementos if e.tipo == CAMPO_DE_CONTRASENA]
    if not propias or escala is None:
        return 0
    try:
        from PIL import Image

        fx = escala.ancho_imagen / escala.ancho_real
        fy = escala.alto_imagen / escala.alto_real
        zonas = []
        for e in propias:
            z = Zona(e.x, e.y, e.ancho, e.alto).con_margen()
            zonas.append(Zona(int(z.x * fx), int(z.y * fy), int(z.ancho * fx) + 2, int(z.alto * fy) + 2))
        with Image.open(ruta) as img:
            img.load()
            info = dict(img.info)
            tapada = tapar_imagen(img.convert("RGB"), zonas)
        tapada.save(ruta, "JPEG", quality=80, comment=info.get("comment", b""))
        with _candado:
            _ultimas.extend(Zona(e.x, e.y, e.ancho, e.alto).con_margen() for e in propias)
        return len(zonas)
    except Exception:
        log.exception("No se pudieron tapar los campos de contraseña de la lista en la captura")
        return 0


# --- recuerdo de los campos que fueron de contraseña ("mostrar contraseña") --------------


class Memoria:
    """Los RuntimeId de UI Automation de los campos que fueron de contraseña.

    El RuntimeId identifica a un elemento mientras existe: si el botón "mostrar contraseña"
    cambia el campo a texto, el elemento suele ser el mismo y se lo sigue tratando como
    contraseña. Si el programa reemplaza el campo por otro elemento, se pierde (ver ticket).
    """

    def __init__(self, reloj: Callable[[], float] = time.monotonic, dura: float = RECUERDO, maximo: int = 500) -> None:
        self._reloj = reloj
        self._dura = dura
        self._maximo = maximo
        self._vistos: dict[tuple, float] = {}
        self._candado = threading.Lock()

    def recordar(self, runtime_id: tuple) -> None:
        if not runtime_id:
            return
        with self._candado:
            self._vistos[tuple(runtime_id)] = self._reloj()
            if len(self._vistos) > self._maximo:
                for viejo in sorted(self._vistos, key=self._vistos.get)[: len(self._vistos) - self._maximo]:
                    del self._vistos[viejo]

    def fue_contrasena(self, runtime_id: tuple) -> bool:
        if not runtime_id:
            return False
        with self._candado:
            visto = self._vistos.get(tuple(runtime_id))
            if visto is None:
                return False
            if self._reloj() - visto > self._dura:
                del self._vistos[tuple(runtime_id)]
                return False
            self._vistos[tuple(runtime_id)] = self._reloj()
            return True

    def olvidar(self) -> None:
        with self._candado:
            self._vistos.clear()


MEMORIA = Memoria()


def es_contrasena(es_password: bool, runtime_id: tuple, memoria: Memoria | None = None) -> bool:
    """¿Se trata como contraseña? Lo es si Windows lo dice o si lo fue antes (y lo recuerda)."""
    memoria = memoria or MEMORIA
    if es_password:
        memoria.recordar(runtime_id)
        return True
    return memoria.fue_contrasena(runtime_id)


# --- lectura real con UI Automation ----------------------------------------------------


def leer_zonas(tiempo_limite: float = TIEMPO_LIMITE) -> Lectura:
    """Los campos de contraseña de las ventanas que se ven en la pantalla del asistente.

    En un hilo aparte con su propio COM; si se pasa del tiempo, devuelve lo que alcanzó a
    leer marcado como incompleto (las ventanas se recorren de adelante hacia atrás).
    """
    if sys.platform != "win32":
        return Lectura((), completa=False)
    encontradas: list[Zona] = []
    estado = {"completa": False, "navegador": False, "abandonada": threading.Event()}
    terminado = threading.Event()

    def trabajar() -> None:
        try:
            if "comtypes" not in sys.modules:
                sys.coinit_flags = 0
            import comtypes

            comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
            try:
                estado["completa"] = _leer(encontradas, estado)
            finally:
                comtypes.CoUninitialize()
        except Exception:
            log.exception("No se pudieron leer los campos de contraseña")
        finally:
            terminado.set()

    threading.Thread(target=trabajar, name="gauchada-contrasenas", daemon=True).start()
    if not terminado.wait(tiempo_limite):
        log.warning("La lectura de campos de contraseña pasó de %.1f s", tiempo_limite)
        estado["abandonada"].set()  # ya nadie espera esta lectura: que no siga cargando a los programas
        return Lectura(tuple(encontradas), completa=False, navegador=True)  # ante la duda, se espera
    return Lectura(tuple(encontradas), completa=estado["completa"], navegador=estado["navegador"])


def _pedido_de_cache(U, uia):
    pedido = uia.CreateCacheRequest()
    for propiedad in (
        U.UIA_BoundingRectanglePropertyId,
        U.UIA_IsPasswordPropertyId,
        U.UIA_RuntimeIdPropertyId,
        U.UIA_ProcessIdPropertyId,
    ):
        pedido.AddProperty(propiedad)  # nunca el valor
    pedido.AutomationElementMode = U.AutomationElementMode_None
    return pedido


def _runtime_id(U, el) -> tuple:
    try:
        valor = el.GetCachedPropertyValue(U.UIA_RuntimeIdPropertyId)
        return tuple(int(v) for v in valor) if valor else ()
    except Exception:
        return ()


def _leer(encontradas: list[Zona], estado: dict) -> bool:
    """Llena `encontradas` a medida que lee. Devuelve si pudo leer todas las ventanas."""
    from gauchada.elementos import _uia

    U, uia = _uia()
    propio = os.getpid()
    # Los campos de contraseña y, para reconocer los que se mostraron, todos los campos (Edit).
    condicion = uia.CreateOrCondition(
        uia.CreatePropertyCondition(U.UIA_IsPasswordPropertyId, True),
        uia.CreatePropertyCondition(U.UIA_ControlTypePropertyId, 50004),
    )
    pedido = _pedido_de_cache(U, uia)
    ancho, alto = _pantalla_principal()
    todo_bien = True
    for hwnd in ventanas_visibles(propio, ancho, alto):
        if not estado.get("navegador") and _tiene_chromium(hwnd):
            estado["navegador"] = True
        abandonada = estado.get("abandonada")
        try:
            # La lectura que ya nadie espera no sigue con más ventanas: solo cargaría a los programas.
            if abandonada is not None and abandonada.is_set():
                return False
            encontrados = uia.ElementFromHandle(hwnd).FindAllBuildCache(U.TreeScope_Subtree, condicion, pedido)
        except Exception:
            log.warning("Una ventana no dejó leer sus campos de contraseña", exc_info=True)
            todo_bien = False
            continue
        if not encontrados:
            continue
        for i in range(encontrados.Length):
            try:
                el = encontrados.GetElement(i)
                if el.CachedProcessId == propio:
                    continue
                if not es_contrasena(bool(el.CachedIsPassword), _runtime_id(U, el)):
                    continue
                r = el.CachedBoundingRectangle
                if r.right > r.left and r.bottom > r.top:
                    ox, oy = pantalla.activa().x, pantalla.activa().y  # desde la esquina de la pantalla del asistente
                    encontradas.append(Zona(r.left - ox, r.top - oy, r.right - r.left, r.bottom - r.top))
            except Exception:
                todo_bien = False
                continue
    return todo_bien


def _tiene_chromium(hwnd: int) -> bool:
    """¿La ventana tiene adentro una página de Chromium (Chrome, Edge, programas con Electron)?"""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    hallada = [False]
    FIRMA = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cada_una(hijo, _):
        clase = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hijo, clase, 64)
        if clase.value == CLASE_CHROMIUM:
            hallada[0] = True
            return False
        return True

    try:
        user32.EnumChildWindows(wintypes.HWND(hwnd), FIRMA(cada_una), 0)
    except Exception:
        return True
    return hallada[0]


def _pantalla_principal() -> tuple[int, int]:
    import ctypes

    return ctypes.windll.user32.GetSystemMetrics(0), ctypes.windll.user32.GetSystemMetrics(1)


def ventanas_visibles(propio: int, ancho: int, alto: int) -> list[int]:
    """Las ventanas de primer nivel visibles que tocan la pantalla principal, de adelante hacia
    atrás, sin las del asistente. Incluye las que están tapadas por otras: ante la duda, se tapa."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    lista: list[int] = []
    FIRMA = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cada_una(hwnd, _):
        try:
            if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                return True
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == propio:
                return True
            oculta = ctypes.c_int(0)
            try:
                ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(hwnd), 14, ctypes.byref(oculta), ctypes.sizeof(oculta))
            except Exception:
                pass
            if oculta.value:
                return True
            r = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            if not (r.right > r.left and r.bottom > r.top):
                return True
            # Lo que se ve de la ventana en esta pantalla. Una ventana maximizada en la pantalla
            # de al lado se pasa unos píxeles que no se muestran: por eso el margen.
            borde = BORDE if user32.IsZoomed(hwnd) else 0
            if _recorte(r.left + borde, r.top + borde, r.right - borde, r.bottom - borde, activa) is None:
                return True  # no se ve nada de ella en esta pantalla
            lista.append(int(hwnd))
        except Exception:
            pass
        return True

    activa = pantalla.activa()
    user32.EnumWindows(FIRMA(cada_una), 0)  # de adelante hacia atrás
    return lista


BORDE = 10  # píxeles que una ventana maximizada se pasa de su pantalla (no se ven)


def _recorte(izq: int, arr: int, der: int, aba: int, p) -> tuple[int, int, int, int] | None:
    """La parte de un rectángulo que cae dentro de la pantalla `p`, o None si no cae nada."""
    izq, arr = max(izq, p.x), max(arr, p.y)
    der, aba = min(der, p.x + p.ancho), min(aba, p.y + p.alto)
    return (izq, arr, der, aba) if der > izq and aba > arr else None


def foco_en_contrasena() -> bool | None:
    """¿El foco del teclado está en un campo de contraseña (o que lo fue)? None si no se sabe."""
    if sys.platform != "win32":
        return None
    caja: list[bool] = []
    terminado = threading.Event()

    def trabajar() -> None:
        try:
            if "comtypes" not in sys.modules:
                sys.coinit_flags = 0
            import comtypes

            comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
            try:
                from gauchada.elementos import _uia

                U, uia = _uia()
                el = uia.GetFocusedElementBuildCache(_pedido_de_cache(U, uia))
                caja.append(el is not None and es_contrasena(bool(el.CachedIsPassword), _runtime_id(U, el)))
            finally:
                comtypes.CoUninitialize()
        except Exception:
            log.exception("No se pudo leer el foco")
        finally:
            terminado.set()

    threading.Thread(target=trabajar, name="gauchada-foco", daemon=True).start()
    if not terminado.wait(TIEMPO_LIMITE) or not caja:
        return None
    return caja[0]


# --- secretos en el texto --------------------------------------------------------------


def _plano(texto: str) -> str:
    descompuesto = unicodedata.normalize("NFD", str(texto).lower())
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")


# Palabras que nombran un secreto (sin acentos). "pass" y "pin" como palabra entera.
_SECRETA = (
    r"(?:contrasenas?|password|passwd|pass|claves?|pin|codigos?|token|cvv|cvc|usuario y clave"
    r"|la\s+(?:del?|de\s+la)\s+(?:banco|home\s*banking|homebanking|tarjeta|cuenta|mail|correo|gmail|hotmail|compu|computadora|celu|celular|app|afip|anses))"
)
_PALABRA = re.compile(rf"\b{_SECRETA}\b")

# Usos que no son un secreto: "palabra clave", "clave de sol", "código postal", etc.
_NO_SECRETOS = re.compile(
    r"\b(?:palabras?|preguntas?|puntos?|momentos?|datos?|temas?|piezas?|ideas?|jugador(?:es)?|factor(?:es)?|"
    r"elementos?|fechas?|partidos?|personajes?|figuras?|papel|rol|testigos?|hombres?|mujer(?:es)?)\s+claves?\b"
    r"|\bclaves?\s+(?:de\s+)?(?:sol|fa|do)\b"
    r"|\bcodigos?\s+(?:postal(?:es)?|de\s+area|de\s+barras|qr|de\s+(?:producto|articulo)|del\s+(?:producto|articulo)|"
    r"de\s+descuento|de\s+seguimiento|de\s+envio|civil|penal|morse|fuente|de\s+color|de\s+vestimenta|da\s+vinci)\b"
    r"|\b(?:en|la|una)\s+clave\s+de\b"
)

_NUMEROS = (
    "cero|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez"
)
# Un valor que parece secreto: 4 a 8 dígitos (con espacios o guiones), o una palabra con
# letras y números/símbolos, o tres o más números dichos en palabras.
_DIGITOS = r"(?<![\d])(?:\d[\s\-.]?){3,7}\d(?![\d])"
_MEZCLA = r"(?=\S*\d)(?=\S*[a-z])[^\s\"'“”]{4,}"
_DICHOS = rf"(?:(?:{_NUMEROS})\b[\s,]+){{2,}}(?:{_NUMEROS})\b"
_VALOR = re.compile(rf"(?:{_DIGITOS}|{_MEZCLA}|{_DICHOS})")

# Lo que sigue a "es"/"era" sin ser el secreto: "mi contraseña es incorrecta".
_DESCRIPCIONES = set(
    "incorrecta incorrecto mala malo invalida invalido erronea erroneo equivocada equivocado larga largo corta corto "
    "nueva nuevo vieja viejo la el lo los las una un muy demasiado demasiada bastante re mas menos misma mismo igual "
    "otra otro segura seguro debil fuerte distinta distinto diferente esa ese esta este cual que mia mio tuya tuyo suya suyo "
    "necesaria necesario obligatoria obligatorio importante secreta secreto valida valido correcta correcto requerida "
    "requerido de del para por con sin y o no si como cuando donde facil dificil complicada complicado rara raro "
    "temporal provisoria provisorio vencida vencido".split()
)

# "mi clave es X", "clave: X", "pin = X", "la clave 1234", "1234 es mi pin".
_ES = re.compile(rf"\b{_SECRETA}\b[^.?!\n]{{0,30}}?(?:\b(?:es|era|seria|son|sera)\b|[:=])\s*[\"'“]?([^\s\"'”,.;]+)")
_PEGADO = re.compile(rf"\b{_SECRETA}\b[^.?!\n\d]{{0,30}}?({_DIGITOS}|{_DICHOS})")
_ANTES = re.compile(rf"({_DIGITOS})[^.?!\n\d]{{0,25}}?\b(?:es|era|como)?\s*(?:mi|la|el|tu|su)?\s*{_SECRETA}\b")


def _sin_usos_comunes(plano: str) -> str:
    """Saca "palabra clave", "código postal", etc., para que no cuenten como secreto."""
    return _NO_SECRETOS.sub(" ", plano)


def secretos_de(texto: str) -> list[str]:
    """Los valores que parecen secretos dictados en el texto (sin acentos, en minúscula)."""
    plano = _sin_usos_comunes(_plano(texto))
    if not _PALABRA.search(plano):
        return []
    valores: list[str] = []
    for m in _ES.finditer(plano):
        valor = m.group(1).strip()
        separador = plano[m.start(1) - 2 : m.start(1)]
        if len(valor) < 3:  # "pass=y": una letra suelta no es una clave
            continue
        if ":" in separador or "=" in separador or _VALOR.fullmatch(valor) or valor not in _DESCRIPCIONES:
            # "es" + una palabra común que no describe ("mi clave es mariposa"): se protege.
            valores.append(valor)
    for patron in (_PEGADO, _ANTES):
        for m in patron.finditer(plano):
            valores.append(m.group(1).strip())
    return [v for v in dict.fromkeys(valores) if v]


def trae_secreto(texto: str) -> bool:
    """¿El texto trae una contraseña, clave, PIN, código o token dictado? Ante la duda, sí."""
    try:
        return bool(secretos_de(texto))
    except Exception:
        log.exception("No se pudo revisar si el texto trae una clave: se trata como si la trajera")
        return True


def menciona(texto: str) -> bool:
    """¿El texto habla de una clave, contraseña, PIN, código o token (sin el valor)?"""
    return bool(_PALABRA.search(_sin_usos_comunes(_plano(texto))))


_PIDE = re.compile(
    r"\b(?:decime|deci|decimela|decimelo|dime|dame|damela|pasame|pasamela|pasa|dictame|dictamela|dicta|mandame|"
    r"mandamela|contame|escribime|escribimela|escribila aca|escribilo aca|indicame|necesito|preciso|"
    r"cual es|cuales son|me das|me decis|me pasas|me dictas|me mandas|me la|me lo|podrias darme|podrias decirme|"
    r"compartime|compartila|tenes|sabes)\b"
)


def pide_secreto(texto: str, es_pregunta: bool = False) -> bool:
    """¿El texto del modelo le pide una clave a la persona?

    Una `pregunta` que menciona una clave se trata como pedido (lo que conteste la persona
    podría ser la clave). Un mensaje, si además trae un verbo de pedir ("decime", "pasame",
    "¿cuál es…?") o si repite una clave.
    """
    if trae_secreto(texto):
        return True
    if not menciona(texto):
        return False
    return es_pregunta or bool(_PIDE.search(_plano(texto)))


def para_mostrar(texto: str) -> str:
    """El texto, o un aviso si trae una clave: para "Entendí: …" y lo que se repita."""
    return TEXTO_OCULTO if trae_secreto(texto) else texto


TEXTO_OCULTO = "(algo con una clave; no lo repito)"
SIN_SECRETO_EN_REGISTRO = "[no se anota: parecía traer una clave]"


# --- la respuesta del modelo ----------------------------------------------------------


def cuidar_respuesta(respuesta, pedido: str) -> list[str]:
    """Saca de la respuesta lo que pide o repite una clave, y las escrituras de una clave.

    Cambia `respuesta` (de respuestas.Respuesta) en el lugar. Devuelve qué sacó, sin
    contenido, para el registro.
    """
    from gauchada import textos

    sacado: list[str] = []
    mensajes = []
    reemplazo = False
    for mensaje in respuesta.mensajes:
        if pide_secreto(mensaje):
            reemplazo = True
            sacado.append("mensaje que pedía o repetía una clave")
        else:
            mensajes.append(mensaje)
    if respuesta.pregunta and pide_secreto(respuesta.pregunta, es_pregunta=True):
        respuesta.pregunta = None  # no se espera la respuesta: podría ser la clave
        reemplazo = True
        sacado.append("pregunta que pedía una clave")
    if reemplazo:
        mensajes.append(textos.NO_PIDO_CLAVES)
    respuesta.mensajes = mensajes
    secretos = secretos_de(pedido)
    quedan = []
    for accion in respuesta.acciones:
        if escribiria_un_secreto(accion, pedido, secretos):
            sacado.append(f"{accion.tipo} {accion.objetivo} (parecía una clave)")
            continue
        quedan.append(accion)
    if len(quedan) != len(respuesta.acciones):
        respuesta.acciones = quedan
        respuesta.confirmacion = None  # su lugar en la lista ya no vale
        respuesta.confirmar_antes = None
        if textos.NO_PIDO_CLAVES not in respuesta.mensajes:
            respuesta.mensajes.append(textos.CONTRASENA_LA_ESCRIBIS_VOS)
    for cosa in sacado:
        log.warning("Se saca de la respuesta: %s", cosa)
    return sacado


def escribiria_un_secreto(accion, pedido: str = "", secretos: list[str] | None = None) -> bool:
    """¿La acción escribe, busca o abre algo que parece una clave?"""
    contenido = " ".join(filter(None, [getattr(accion, "texto", ""), accion.objetivo if accion.tipo in ("buscar", "abrir") else ""]))
    if not contenido.strip():
        return False
    if trae_secreto(contenido):
        return True
    plano = _plano(contenido)
    compacto = re.sub(r"[\s\-.]", "", plano)
    for secreto in secretos if secretos is not None else secretos_de(pedido):
        s = re.sub(r"[\s\-.]", "", secreto)
        if len(s) >= 3 and s in compacto:
            return True
    # El pedido habla de una clave y lo que se escribe es una sola "palabra" con números.
    if accion.tipo == "escribir" and menciona(pedido) and " " not in plano.strip() and re.search(r"\d", plano):
        return True
    return False


# --- revisión de seguridad H10: una clave leída de la pantalla ------------------------

_CORREO = re.compile(r"^[\w.+-]+@[\w-]+(?:\.[\w-]+)+$")


def tiene_pinta_de_clave(texto: str) -> bool:
    """¿El texto parece una clave o un código, aunque no diga "clave"?

    - 4 a 12 cifras (con espacios o guiones): un PIN, un código por SMS, un token.
    - Una sola "palabra" de 5 caracteres o más que mezcla letras con números
      ("Perro2020!", "abc123").
    Un correo (juan@gmail.com) no cuenta. Un texto con espacios cuenta si alguna de sus
    palabras es una mezcla larga de letras, números y símbolos. Una clave sin números
    ("Gato#Rojo") no se reconoce: queda confesado en docs/revision-seguridad.md.
    """
    limpio = " ".join(str(texto or "").split())
    if not limpio:
        return False
    if trae_secreto(limpio):
        return True
    sin_separadores = re.sub(r"[\s\-.]", "", limpio)
    if sin_separadores.isdigit() and 4 <= len(sin_separadores) <= 12:
        return True
    palabras = limpio.split(" ")
    if len(palabras) == 1:
        return _palabra_con_pinta(palabras[0], largo_mezcla=5)
    # En una frase: una palabra larga de letras, números y símbolos mezclados ("Mi clave
    # nueva Perro2020!" ya la agarra `trae_secreto`; esto es "Hola, va: Xk9#pQ2z").
    return any(_palabra_con_pinta(p.strip(",;:()[]¡!¿?\"'"), largo_mezcla=8, con_simbolo=True) for p in palabras)


def _palabra_con_pinta(palabra: str, largo_mezcla: int, con_simbolo: bool = False) -> bool:
    if not palabra or _CORREO.match(palabra):
        return False
    letras = any(c.isalpha() for c in palabra)
    cifras = any(c.isdigit() for c in palabra)
    simbolos = any(not c.isalnum() for c in palabra)
    if con_simbolo:
        return len(palabra) >= largo_mezcla and letras and cifras and simbolos
    return letras and cifras and len(palabra) >= largo_mezcla


def parece_clave_que_no_dijo(texto: str, palabras_de_la_persona: str) -> bool:
    """H10: ¿`escribir` pondría algo con pinta de clave que la persona no dijo en su pedido?

    Si la persona lo dijo ("escribí 30123456 en el DNI"), se escribe. Si no lo dijo, lo sacó
    el modelo de la pantalla: no se escribe (ante la duda, no) y se marca el campo.
    """
    if not tiene_pinta_de_clave(texto):
        return False
    dicho = re.sub(r"[\s\-.]", "", _plano(palabras_de_la_persona or ""))
    escrito = re.sub(r"[\s\-.]", "", _plano(texto))
    return not (escrito and escrito in dicho)


# --- regla general del ejecutor -------------------------------------------------------

# Tipos que no apuntan a un campo ni al foco del teclado (no hay "destino" que sea un campo).
SIN_DESTINO_DE_CAMPO = frozenset({"abrir", "buscar", "bajar", "subir"})

_NUMERO = re.compile(r"^#\s*(\d+)$")
_PUNTO = re.compile(r"^(\d+(?:[.,]\d+)?)\s+(\d+(?:[.,]\d+)?)$")


@dataclass(frozen=True)
class Bloqueo:
    motivo: str  # para el registro, sin contenido
    marca: object | None = None  # marcas.Marca del campo, para que la persona sepa dónde


def motivo_de_bloqueo(
    accion,
    elementos: list,
    escala,
    zonas: list[Zona] | None = None,
    foco: Callable[[], bool | None] | None = None,
) -> Bloqueo | None:
    """¿Esta acción toca una contraseña? Vale para todo tipo de acción, también los nuevos.

    - Si lleva una clave en lo que escribe, busca o abre: no.
    - Si su destino es `#N`: no si ese elemento es "campo de contraseña" o su centro cae en
      una zona tapada de la captura.
    - Si su destino es `X Y` (píxeles de la captura): no si cae sobre un campo de contraseña
      de la lista o en una zona tapada.
    - Si no tiene destino y no es de las que no apuntan a un campo (abrir, buscar, bajar,
      subir), el destino es el foco del teclado: no si está en una contraseña o no se sabe.
    """
    from gauchada.elementos import CAMPO_DE_CONTRASENA, marca_de_elemento
    from gauchada.marcas import Marca

    if escribiria_un_secreto(accion):
        return Bloqueo("lleva una clave")
    zonas = ultimas_zonas() if zonas is None else zonas
    objetivo = (accion.objetivo or "").strip()
    if m := _NUMERO.match(objetivo):
        numero = int(m.group(1))
        elemento = next((e for e in elementos if e.numero == numero), None)
        if elemento is None:
            return None  # el módulo de la acción ya rechaza un #N que no existe
        cx, cy = elemento.x + elemento.ancho / 2, elemento.y + elemento.alto / 2
        en_zona = any(_sin_margen(z).contiene(cx, cy) for z in zonas)
        if elemento.tipo == CAMPO_DE_CONTRASENA or en_zona:
            marca = marca_de_elemento(elemento, escala, "Acá") if escala is not None else None
            return Bloqueo("destino: campo de contraseña", marca)
        return None
    if m := _PUNTO.match(objetivo):
        if escala is None:
            return None
        x, y = (float(g.replace(",", ".")) for g in m.groups())
        fx = escala.ancho_real / escala.ancho_imagen
        fy = escala.alto_real / escala.alto_imagen
        px, py = x * fx, y * fy
        sobre = any(
            e.tipo == CAMPO_DE_CONTRASENA and e.x <= px < e.x + e.ancho and e.y <= py < e.y + e.alto for e in elementos
        ) or any(_sin_margen(z).contiene(px, py) for z in zonas)
        if sobre:
            return Bloqueo("destino: campo de contraseña", Marca.circulo(x, y, 30, "Acá"))
        return None
    if accion.tipo in SIN_DESTINO_DE_CAMPO:
        return None
    leer = foco or foco_en_contrasena
    try:
        en_contrasena = leer()
    except Exception:
        log.exception("No se pudo leer el foco")
        en_contrasena = None
    if en_contrasena is None:
        return Bloqueo("no se pudo saber si el foco está en una contraseña")
    if en_contrasena:
        return Bloqueo("foco en un campo de contraseña")
    return None


def _sin_margen(z: Zona) -> Zona:
    """Las zonas guardadas llevan margen; para decidir el destino se usa el campo en sí."""
    return Zona(z.x + MARGEN, z.y + MARGEN, max(1, z.ancho - 2 * MARGEN), max(1, z.alto - 2 * MARGEN))


# --- el registro (logs) -----------------------------------------------------------------


class FiltroDeClaves(logging.Filter):
    """Ninguna línea del registro que parezca traer una clave se escribe tal cual."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            mensaje = record.getMessage()
        except Exception:
            return True
        if trae_secreto(mensaje):
            record.msg = SIN_SECRETO_EN_REGISTRO
            record.args = None
        return True


def proteger_registro(registrador: logging.Logger | None = None) -> None:
    """Pone el filtro en todos los manejadores del registro (y en los que no tengan)."""
    registrador = registrador or logging.getLogger()
    for manejador in registrador.handlers:
        if not any(isinstance(f, FiltroDeClaves) for f in manejador.filters):
            manejador.addFilter(FiltroDeClaves())
