"""El freno (T11): "pará", el mouse o el botón de llamada cortan lo que está haciendo.

Sin ventanas. Tres piezas:

- Las palabras: `PALABRAS_DE_FRENO`, `PALABRAS_DE_SEGUIR` y `clasificar`, que decide si
  lo que dijo (o escribió) la persona es un freno, un "seguí" o un pedido. Es el único
  lugar donde están esas palabras: para sumar una variante, se agrega acá.
- `VigiaDelMouse`: mira el mouse y el teclado de la persona sondeando a Windows (solo lee,
  no intercepta ni se traga nada). Avisa si la persona movió el mouse, tocó un botón,
  la rueda o una tecla desde que empezó el pedido. Los movimientos que haga el propio
  asistente van dentro de `propio()` y no cuentan.
- `Freno`: el estado. Una vez frenado se queda frenado hasta un pedido nuevo o un
  "seguí"; nada lo levanta solo. `puede_seguir()` es lo que consulta el ejecutor justo
  antes de cada acción: si está frenado, si el pedido ya no vale, si la persona usó el
  mouse o el teclado, o si no se puede saber, devuelve False (del lado seguro).
"""

from __future__ import annotations

import contextlib
import logging
import math
import sys
import threading
import unicodedata
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Iterator

log = logging.getLogger(__name__)


# --- las palabras ---

# Sin acento y en minúscula: lo que dice la persona se pasa a esta forma antes de comparar.
PALABRAS_DE_FRENO = frozenset(
    {
        "para", "pare", "parar", "paralo", "parala", "parate", "parale",
        "frena", "frene", "frenar", "frenate",
        "basta", "alto", "stop",
        "espera", "espere", "esperate",
        "deten", "detente", "detenete", "detene",
        "quieto", "quieta",
        "cortala", "corta", "cortalo",
        "deja", "dejalo", "dejala",
        # "¡No, no!" o "no sigas" mientras hace algo también es frenar.
        "no", "sigas", "hagas",
    }
)
PALABRAS_DE_SEGUIR = frozenset(
    {
        "segui", "seguile", "seguir", "sigue", "siga", "seguime",
        "continua", "continuar", "continue",
        "dale",
    }
)
# Palabras que pueden acompañar a un "pará" o a un "seguí" sin cambiar lo que quieren decir.
RELLENO = frozenset(
    {
        "ya", "che", "si","ahi", "ahora", "por", "favor", "porfa", "bueno",
        "dale", "eh", "ey", "a", "ver", "un", "poco", "momento", "momentito", "que",
        "nomas", "con", "eso", "lo", "la", "le", "me", "nada", "mas", "todo",
        "gauchada", "esta", "bien", "ok", "okay",
    }
)


def normalizar(texto: str) -> list[str]:
    """Minúsculas, sin acentos ni signos: "¡Pará, PARÁ!" → ["para", "para"]."""
    sin_acentos = "".join(
        c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn"
    )
    limpio = "".join(c if c.isalnum() else " " for c in sin_acentos)
    return limpio.split()


def menciona_freno(texto: str) -> bool:
    """Si alguna palabra es de freno. Se usa mientras trabaja: ante la duda, frena."""
    return any(p in PALABRAS_DE_FRENO for p in normalizar(texto))


def es_solo_freno(texto: str) -> bool:
    """Si es solo un freno ("pará", "¡basta, che!"), no un pedido que trae la palabra
    de paso ("abrime algo para escribir")."""
    palabras = normalizar(texto)
    return (
        any(p in PALABRAS_DE_FRENO for p in palabras)
        and all(p in PALABRAS_DE_FRENO or p in RELLENO for p in palabras)
    )


def es_seguir(texto: str) -> bool:
    palabras = normalizar(texto)
    return (
        any(p in PALABRAS_DE_SEGUIR for p in palabras)
        and all(p in PALABRAS_DE_SEGUIR or p in RELLENO for p in palabras)
        and not any(p in PALABRAS_DE_FRENO for p in palabras)
    )


class Decision(Enum):
    FRENAR = "frenar"
    SEGUIR = "seguir"  # retomar el pedido frenado
    PEDIDO = "pedido"  # mandarlo como pedido nuevo
    IGNORAR = "ignorar"  # mientras trabaja, lo que no es freno no se toma como pedido


def clasificar(texto: str, trabajando: bool, frenado: bool) -> Decision:
    """Qué hacer con lo que dijo o escribió la persona.

    - Trabajando: si nombra un freno, se frena; cualquier otra cosa se ignora (nunca es
      un pedido nuevo mientras hay uno en curso).
    - Escuchando: un "pará" solo frena (no se manda). Un "seguí" retoma, si había algo
      frenado. Lo demás es un pedido.
    """
    if trabajando:
        return Decision.FRENAR if menciona_freno(texto) else Decision.IGNORAR
    if es_solo_freno(texto):
        return Decision.FRENAR
    if frenado and es_seguir(texto):
        return Decision.SEGUIR
    return Decision.PEDIDO


def pedido_para_seguir(original: str) -> str:
    """Lo que se le manda al modelo para retomar: el pedido de antes, con la pantalla nueva."""
    return (
        f"{original}\n\n"
        "(Te frené en el medio de este pedido y ahora me pidieron que sigas. "
        "Mirá cómo quedó la pantalla ahora y seguí desde ahí, sin repetir lo que ya está hecho.)"
    )


# --- el mouse y el teclado ---


@dataclass(frozen=True)
class Lectura:
    """Una mirada al mouse y al teclado.

    Las teclas son códigos de tecla virtual de Windows; los botones del mouse también
    cuentan como teclas (1 izquierdo, 2 derecho, 4 del medio, 5 y 6 los de costado).
    """

    x: int
    y: int
    apretadas: frozenset[int] = frozenset()  # teclas o botones apretados ahora
    tocadas: frozenset[int] = frozenset()  # apretados y soltados desde la mirada anterior


Leer = Callable[[], "Lectura | None"]

UMBRAL_PX = 12  # moverse menos que esto desde el principio es un temblor de la mano, no agarrar el mouse


class VigiaDelMouse:
    """Dice si la persona usó el mouse o el teclado desde `tomar_base()`.

    `persona_uso()` devuelve True (lo usó), False (no) o None (no se puede saber).
    Cuenta como uso:
    - mover el cursor más de `umbral` píxeles desde la base (no desde la mirada anterior:
      moverlo de a poquito también suma). Un temblor chico de la mano no cuenta;
    - apretar una tecla o un botón del mouse. Lo que ya estaba apretado al tomar la base
      (el Enter o el clic con que se mandó el pedido) no cuenta hasta que se suelte.

    Lo que hace el asistente va dentro de `propio()` (revisión de seguridad, H12): mientras
    tanto no se mira, y al salir se mira una vez y se separa lo propio de lo de la persona:
    - teclas: el asistente solo inyecta las de `INYECTABLES` (las letras van como VK_PACKET,
      Ctrl, las de los atajos, Fin, los botones del mouse del clic). Cualquier otra tecla
      tocada o apretada (Esc, una letra del teclado físico, el botón del medio) es de la
      persona y frena.
    - mouse: el clic y la ruedita dejan el cursor donde estaba. Si al salir está a más de
      `umbral` de la base de antes (la base NO se vuelve a tomar), la persona lo movió.
    Lo que queda ciego: que la persona apriete justo una tecla de `INYECTABLES` o un botón
    del mouse mientras el asistente hace su clic (medio segundo como mucho), o mueva el
    mouse y lo deje donde estaba. Eso lo cubren el botón de llamada y el "pará".
    """

    def __init__(self, leer: Leer | None = None, umbral: float = UMBRAL_PX) -> None:
        self._leer = leer or leer_windows
        self.umbral = umbral
        self._candado = threading.RLock()
        self._base: Lectura | None = None
        self._ignoradas: frozenset[int] = frozenset()
        self._propias = 0
        self._la_vio = False  # H12: se vio a la persona mientras el asistente actuaba
        self._declaradas: frozenset[int] = frozenset()  # H12: las teclas de la acción propia en curso

    def _mirar(self) -> Lectura | None:
        try:
            return self._leer()
        except Exception:  # noqa: BLE001
            log.exception("No se pudo mirar el mouse")
            return None

    def tomar_base(self) -> None:
        with self._candado:
            lectura = self._mirar()  # también borra las "tocadas" de antes
            self._base = lectura
            self._ignoradas = lectura.apretadas if lectura is not None else frozenset()
            self._la_vio = False

    def _mirar_al_salir(self) -> None:
        """H12: al terminar una acción propia, lo que no pudo hacer el asistente es de la persona."""
        lectura = self._mirar()  # también borra las "tocadas" de la acción propia
        if lectura is None or self._base is None:
            self._base = None  # no se puede saber: `persona_uso` da None y no se sigue
            return
        teclas = (lectura.apretadas | lectura.tocadas) - self._ignoradas - self._declaradas
        lejos = math.hypot(lectura.x - self._base.x, lectura.y - self._base.y) > self.umbral
        if teclas or lejos:
            self._la_vio = True
            log.info("Freno: la persona usó el mouse o el teclado mientras el asistente actuaba")
        # Lo propio que siga apretado (no debería) no cuenta hasta que se suelte.
        self._ignoradas = self._ignoradas | (lectura.apretadas & self._declaradas)
        self._declaradas = frozenset()

    def persona_uso(self) -> bool | None:
        with self._candado:
            if self._la_vio:
                return True
            if self._propias:
                return False  # el asistente está moviendo el mouse o escribiendo él mismo
            lectura = self._mirar()
            if lectura is None or self._base is None:
                return None
            # Lo que estaba apretado al empezar deja de ignorarse cuando se suelta.
            self._ignoradas = self._ignoradas & lectura.apretadas
            teclas = (lectura.apretadas | lectura.tocadas) - self._ignoradas
            if teclas:
                log.debug("Freno por teclas o botones (códigos): %s", sorted(teclas))
                return True
            lejos = math.hypot(lectura.x - self._base.x, lectura.y - self._base.y)
            if lejos > self.umbral:
                log.debug("Freno porque el mouse se movió %.0f píxeles", lejos)
            return lejos > self.umbral

    @contextlib.contextmanager
    def propio(self, teclas: frozenset[int] | None = None) -> Iterator[None]:
        """Para cuando el asistente mueva el cursor, haga clic o escriba (T12, T13).

        `teclas`: las que va a inyectar esta acción (si no se dice, todas las `INYECTABLES`).
        Al salir, cualquier otra tecla que aparezca es de la persona.
        """
        with self._candado:
            if not self._propias:
                self._declaradas = frozenset()
            self._declaradas = self._declaradas | (INYECTABLES if teclas is None else frozenset(teclas))
            self._propias += 1
        try:
            yield
        finally:
            with self._candado:
                self._propias -= 1
                if not self._propias:
                    self._mirar_al_salir()


# H12: las únicas teclas que inyecta el asistente (ver clic.py y escribir.py): botones
# izquierdo y derecho del mouse (pueden estar cambiados para zurdos), Ctrl (y sus lados),
# las letras de los atajos (C, V, Z, W), Fin y VK_PACKET (las letras que escribe como
# Unicode). Todo lo demás que aparezca durante una acción propia es de la persona.
INYECTABLES = frozenset({0x01, 0x02, 0x11, 0xA2, 0xA3, 0x43, 0x56, 0x5A, 0x57, 0x23, 0xE7})

_VK_TODAS = range(0x01, 0xFF)


def leer_windows() -> Lectura | None:
    """Lee el cursor y las teclas y botones apretados. Solo lee: no intercepta nada.

    None si Windows no lo deja ver (por ejemplo, con la pantalla bloqueada) o si no es
    Windows. Cada lectura borra las "tocadas" (así funciona GetAsyncKeyState).
    """
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    punto = wintypes.POINT()
    if not user32.GetCursorPos(ctypes.byref(punto)):
        return None
    apretadas, tocadas = set(), set()
    for vk in _VK_TODAS:
        estado = user32.GetAsyncKeyState(vk)
        if estado & 0x8000:
            apretadas.add(vk)
        if estado & 0x0001:
            tocadas.add(vk)
    return Lectura(punto.x, punto.y, frozenset(apretadas), frozenset(tocadas))

# --- el estado del freno ---


class Freno:
    """Lo que consulta el ejecutor antes de cada acción.

    - `empezar(numero, pedido)`: arranca un pedido (nuevo o un "seguí"). Levanta el
      freno y toma la base del mouse. Lo llama la ventana.
    - `atender_hilo(numero)`: el hilo que trabaja el pedido dice de qué pedido es.
      Un hilo que no lo dijo nunca puede seguir.
    - `frenar(motivo)`: queda frenado hasta el próximo `empezar`.
    - `puede_seguir()`: True solo si el pedido del hilo es el vigente, no está frenado y
      la persona no tocó el mouse ni el teclado. Ante cualquier duda o error, False.
    """

    def __init__(
        self,
        vigia: VigiaDelMouse | None = None,
        vigente: Callable[[int], bool] | None = None,
    ) -> None:
        self.vigia = vigia or VigiaDelMouse()
        self._vigente = vigente  # p. ej. Activacion.vigente: el pedido no se apagó
        self._candado = threading.Lock()
        self._local = threading.local()
        self._numero: int | None = None
        self._pedido: str | None = None
        self._en_curso = False
        self._actuando = False  # ya se pidió hacer la primera acción de este pedido
        self._frenado = False
        self._pedido_frenado: str | None = None
        self.motivo: str | None = None

    @property
    def frenado(self) -> bool:
        with self._candado:
            return self._frenado

    @property
    def pedido_frenado(self) -> str | None:
        """El pedido que quedó cortado, para retomarlo con un "seguí"."""
        with self._candado:
            return self._pedido_frenado if self._frenado else None

    def empezar(self, numero: int, pedido: str) -> None:
        with self._candado:
            self._numero = numero
            self._pedido = pedido
            self._en_curso = True
            self._actuando = False
            self._frenado = False
            self._pedido_frenado = None
            self.motivo = None
        self.vigia.tomar_base()

    def terminar(self, numero: int) -> None:
        """Llegó la respuesta del pedido: ya no hay nada en curso que retomar."""
        with self._candado:
            if numero == self._numero:
                self._en_curso = False

    def levantar(self) -> None:
        """La persona dijo "seguí" pero no había nada cortado: queda listo para un pedido."""
        with self._candado:
            self._frenado = False
            self._pedido_frenado = None
            self.motivo = None

    def frenar(self, motivo: str) -> bool:
        """Frena. Devuelve True si no estaba frenado."""
        with self._candado:
            ya = self._frenado
            self._frenado = True
            if self._en_curso:
                self._pedido_frenado = self._pedido
                self._en_curso = False
            elif not ya:
                self._pedido_frenado = None
            if not ya:
                self.motivo = motivo
        if not ya:
            log.info("Freno: %s", motivo)
        return not ya

    @property
    def actuando(self) -> bool:
        """True desde que se pidió la primera acción del pedido en curso."""
        with self._candado:
            return self._actuando and self._en_curso and not self._frenado

    def atender_hilo(self, numero: int) -> None:
        self._local.numero = numero

    def persona_uso(self) -> bool | None:
        try:
            return self.vigia.persona_uso()
        except Exception:  # noqa: BLE001
            log.exception("Falló la vigía del mouse")
            return None

    def puede_seguir(self) -> bool:
        try:
            numero = getattr(self._local, "numero", None)
            with self._candado:
                if numero is None or numero != self._numero or self._frenado:
                    return False
            if self._vigente is not None and not self._vigente(numero):
                self.frenar("el pedido ya no vale")
                return False
            # El mouse cuenta desde que el asistente empieza a hacer acciones, no mientras
            # Claude piensa: ahí la persona puede moverlo (tocó Mandar, o hizo un paso que se
            # le marcó). Antes de la primera acción se toma la base; si no se puede leer el
            # mouse, `persona_uso` da None y no se sigue.
            with self._candado:
                primera = not self._actuando
                self._actuando = True
            if primera:
                self.vigia.tomar_base()
            uso = self.persona_uso()
            if uso is not False:
                self.frenar("mouse o teclado" if uso else "no se puede vigilar el mouse")
                return False
            with self._candado:  # pudo frenarse mientras se miraba el mouse
                return not self._frenado and numero == self._numero
        except Exception:  # noqa: BLE001
            log.exception("Falló el freno: no se sigue")
            return False

    def accion_propia(self, teclas: frozenset[int] | None = None) -> contextlib.AbstractContextManager[None]:
        """Envolver con esto lo que mueva el mouse o escriba el asistente mismo (T12, T13).

        `teclas`: las que inyecta esta acción (H12); lo demás que pase mientras, es de la persona.
        """
        return self.vigia.propio(teclas)
