"""Marcas: qué se dibuja y dónde. Sin ventanas, todo puro y con tests.

Claude da las coordenadas en píxeles de la captura. La captura es la pantalla
principal entera, achicada a lado mayor `LADO_MAXIMO`. Qt dibuja en píxeles
lógicos (los físicos divididos por el zoom de Windows). Como la captura y la
capa cubren la misma pantalla, alcanza con una regla de tres por eje: así da
bien con zoom 100 %, 125 %, 150 % o el que sea.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class Forma(Enum):
    RECUADRO = "recuadro"
    CIRCULO = "circulo"
    FLECHA = "flecha"  # T05
    PASO = "paso"  # T05


@dataclass(frozen=True)
class Marca:
    """Una marca en píxeles de la captura.

    Recuadro: (x, y) es la esquina de arriba a la izquierda, con ancho y alto.
    Círculo: (x, y) es el centro y `ancho` es el radio (alto se ignora).
    Flecha: (x, y) es la cola y (ancho, alto) es la PUNTA (X2, Y2), no un tamaño.
    Paso: (x, y) es el punto a tocar y `numero` el número del paso.
    """

    forma: Forma
    x: float
    y: float
    ancho: float
    alto: float
    etiqueta: str = ""
    numero: int = 0

    @staticmethod
    def recuadro(x: float, y: float, ancho: float, alto: float, etiqueta: str = "") -> Marca:
        return Marca(Forma.RECUADRO, x, y, ancho, alto, etiqueta)

    @staticmethod
    def circulo(x: float, y: float, radio: float, etiqueta: str = "") -> Marca:
        return Marca(Forma.CIRCULO, x, y, radio, radio, etiqueta)

    @staticmethod
    def flecha(x1: float, y1: float, x2: float, y2: float, etiqueta: str = "") -> Marca:
        return Marca(Forma.FLECHA, x1, y1, x2, y2, etiqueta)

    @staticmethod
    def paso(numero: int, x: float, y: float, etiqueta: str = "") -> Marca:
        return Marca(Forma.PASO, x, y, 0, 0, etiqueta, numero)


@dataclass(frozen=True)
class Escala:
    """Tamaño de una captura: imagen que vio Claude y pantalla real (físicos)."""

    ancho_imagen: int
    alto_imagen: int
    ancho_real: int
    alto_real: int

    @property
    def factor(self) -> float:
        """Cuánto se achicó la captura (1.0 si no se achicó)."""
        return self.ancho_imagen / self.ancho_real


@dataclass(frozen=True)
class Rect:
    """Rectángulo en píxeles lógicos de Qt (los que usa la capa)."""

    x: float
    y: float
    ancho: float
    alto: float

    @property
    def centro(self) -> tuple[float, float]:
        return (self.x + self.ancho / 2, self.y + self.alto / 2)


@dataclass(frozen=True)
class MarcaEnPantalla:
    forma: Forma
    rect: Rect  # para el círculo, el cuadrado que lo encierra; flecha y paso: ver `_punto_a_pantalla`
    etiqueta: str
    numero: int = 0  # paso
    desde: tuple[float, float] | None = None  # cola de la flecha


def escala_de_imagen(ancho_real: int, alto_real: int, lado_maximo: int) -> Escala:
    """El tamaño que tendrá la captura achicada a `lado_maximo` (nunca se agranda)."""
    factor = min(1.0, lado_maximo / max(ancho_real, alto_real))
    if factor < 1.0:
        return Escala(round(ancho_real * factor), round(alto_real * factor), ancho_real, alto_real)
    return Escala(ancho_real, alto_real, ancho_real, alto_real)


def a_pantalla(marca: Marca, escala: Escala, pantalla: Rect) -> MarcaEnPantalla | None:
    """Pasa una marca de píxeles de la captura a píxeles lógicos de la pantalla.

    `pantalla` es la geometría lógica de la pantalla principal según Qt.
    Devuelve None si la marca cae entera fuera de la captura o no tiene tamaño.
    Si cae en parte afuera, se recorta al borde.
    """
    if marca.forma in (Forma.FLECHA, Forma.PASO):
        return _punto_a_pantalla(marca, escala, pantalla)
    if marca.forma is Forma.CIRCULO:
        r = marca.ancho
        x0, y0, x1, y1 = marca.x - r, marca.y - r, marca.x + r, marca.y + r
    else:
        x0, y0 = marca.x, marca.y
        x1, y1 = marca.x + marca.ancho, marca.y + marca.alto
    if x1 <= x0 or y1 <= y0:
        return None
    # Recortar a la imagen.
    x0, y0 = max(0.0, x0), max(0.0, y0)
    x1, y1 = min(float(escala.ancho_imagen), x1), min(float(escala.alto_imagen), y1)
    if x1 <= x0 or y1 <= y0:
        return None
    fx = pantalla.ancho / escala.ancho_imagen
    fy = pantalla.alto / escala.alto_imagen
    rect = Rect(
        pantalla.x + x0 * fx,
        pantalla.y + y0 * fy,
        (x1 - x0) * fx,
        (y1 - y0) * fy,
    )
    return MarcaEnPantalla(marca.forma, rect, marca.etiqueta)


def agrandar(rect: Rect, margen: float) -> Rect:
    """El mismo rectángulo con `margen` de aire alrededor, para no tapar lo marcado."""
    return Rect(rect.x - margen, rect.y - margen, rect.ancho + 2 * margen, rect.alto + 2 * margen)


def recortar(rect: Rect, limite: Rect) -> Rect:
    """La parte de `rect` que cae dentro de `limite` (para que el trazo no se corte en el borde)."""
    x0, y0 = max(rect.x, limite.x), max(rect.y, limite.y)
    x1 = min(rect.x + rect.ancho, limite.x + limite.ancho)
    y1 = min(rect.y + rect.alto, limite.y + limite.alto)
    return Rect(x0, y0, max(0.0, x1 - x0), max(0.0, y1 - y0))


def correr_adentro(rect: Rect, limite: Rect) -> Rect:
    """Mueve `rect` lo justo para que entre en `limite`, sin cambiarle el tamaño si entra.

    Para círculos: recortarlos los volvería óvalos.
    """
    ancho, alto = min(rect.ancho, limite.ancho), min(rect.alto, limite.alto)
    lado = min(ancho, alto) if rect.ancho == rect.alto else None
    if lado is not None:
        ancho = alto = lado
    x = min(max(rect.x, limite.x), limite.x + limite.ancho - ancho)
    y = min(max(rect.y, limite.y), limite.y + limite.alto - alto)
    return Rect(x, y, ancho, alto)


def ubicar_etiqueta(marca: Rect, ancho: float, alto: float, pantalla: Rect, separacion: float = 8) -> Rect:
    """Dónde va la etiqueta: arriba de la marca; si no entra, abajo; si tampoco, adentro.

    Siempre queda dentro de la pantalla.
    """
    x = marca.x + (marca.ancho - ancho) / 2
    arriba = marca.y - separacion - alto
    abajo = marca.y + marca.alto + separacion
    if arriba >= pantalla.y:
        y = arriba
    elif abajo + alto <= pantalla.y + pantalla.alto:
        y = abajo
    else:
        y = marca.y + separacion
    x = min(max(x, pantalla.x), pantalla.x + pantalla.ancho - ancho)
    y = min(max(y, pantalla.y), pantalla.y + pantalla.alto - alto)
    return Rect(x, y, ancho, alto)


_PREFIJO_COMENTARIO ="gauchada pantalla="


def comentario_de_escala(ancho_real: int, alto_real: int) -> str:
    """Lo que se guarda dentro del JPEG para saber de qué pantalla salió."""
    return f"{_PREFIJO_COMENTARIO}{ancho_real}x{alto_real}"


def leer_comentario_de_escala(comentario: str) -> tuple[int, int] | None:
    if not comentario.startswith(_PREFIJO_COMENTARIO):
        return None
    try:
        ancho, alto = comentario[len(_PREFIJO_COMENTARIO):].split("x")
        return int(ancho), int(alto)
    except ValueError:
        return None


def medir_captura(ruta: Path) -> Escala:
    """La escala de una captura guardada: su tamaño y el de la pantalla de origen.

    El tamaño de la pantalla viaja dentro del JPEG (ver `captura.sacar_captura`),
    así queda pegado a la captura aunque el archivo se mueva. Si falta, se toma
    el de la imagen. Levanta OSError si el archivo no es una imagen.
    """
    from PIL import Image

    with Image.open(ruta) as img:
        ancho, alto = img.size
        crudo = img.info.get("comment", b"")
    comentario = crudo.decode("ascii", errors="ignore") if isinstance(crudo, bytes) else str(crudo)
    real = leer_comentario_de_escala(comentario) or (ancho, alto)
    return Escala(ancho, alto, real[0], real[1])


# --- T05: flecha, paso numerado, límites, etiquetas sin pisarse y "la persona hizo el paso" ---

MAXIMO_MARCAS = 4  # más marcas a la vez confunden
MAXIMO_PALABRAS = 5  # por etiqueta
RADIO_PASO = 30  # píxeles lógicos: anillo alrededor del punto del paso
RADIO_INSIGNIA = 24  # el círculo lleno con el número del paso
ZONA_PUNTA = 30  # lo que se considera "lo señalado" alrededor de la punta de la flecha
LARGO_MINIMO_FLECHA = 70  # una flecha más corta no se ve como flecha
TOLERANCIA_TOQUE = 24  # un clic "cerca" de la marca también cuenta


def recortar_etiqueta(texto: str, maximo: int = MAXIMO_PALABRAS) -> str:
    """Deja como mucho `maximo` palabras."""
    palabras = texto.split()
    return " ".join(palabras[:maximo])


def limitar_marcas(marcas: list[Marca], maximo: int = MAXIMO_MARCAS) -> tuple[list[Marca], list[Marca]]:
    """Las primeras `maximo` marcas y las que sobran."""
    return marcas[:maximo], marcas[maximo:]


def _dentro_de_la_imagen(x: float, y: float, escala: Escala) -> bool:
    return 0 <= x <= escala.ancho_imagen and 0 <= y <= escala.alto_imagen


def _punto_a_pantalla(marca: Marca, escala: Escala, pantalla: Rect) -> MarcaEnPantalla | None:
    """Flecha y paso: se convierten puntos, no tamaños.

    Paso: `rect` es el cuadrado del anillo (radio `RADIO_PASO`) alrededor del punto.
    Flecha: `rect` es el cuadrado de radio `ZONA_PUNTA` alrededor de la punta (lo
    señalado) y `desde` es la cola. Si el punto señalado cae fuera de la captura, None.
    """
    fx = pantalla.ancho / escala.ancho_imagen
    fy = pantalla.alto / escala.alto_imagen

    def convertir(x: float, y: float) -> tuple[float, float]:
        x = min(max(x, 0.0), float(escala.ancho_imagen))
        y = min(max(y, 0.0), float(escala.alto_imagen))
        return pantalla.x + x * fx, pantalla.y + y * fy

    if marca.forma is Forma.PASO:
        if not _dentro_de_la_imagen(marca.x, marca.y, escala):
            return None
        cx, cy = convertir(marca.x, marca.y)
        r = RADIO_PASO
        return MarcaEnPantalla(Forma.PASO, Rect(cx - r, cy - r, 2 * r, 2 * r), marca.etiqueta, numero=marca.numero)
    # Flecha: (x, y) cola, (ancho, alto) punta.
    if not _dentro_de_la_imagen(marca.ancho, marca.alto, escala):
        return None
    px, py = convertir(marca.ancho, marca.alto)
    desde = convertir(marca.x, marca.y)
    desde = alargar_flecha(desde, (px, py), LARGO_MINIMO_FLECHA, pantalla)
    r = ZONA_PUNTA
    return MarcaEnPantalla(Forma.FLECHA, Rect(px - r, py - r, 2 * r, 2 * r), marca.etiqueta, desde=desde)


def mover(marca: MarcaEnPantalla, dx: float, dy: float) -> MarcaEnPantalla:
    """La misma marca corrida (para pasar de la pantalla a la ventana de la capa)."""
    r = marca.rect
    desde = None if marca.desde is None else (marca.desde[0] + dx, marca.desde[1] + dy)
    return MarcaEnPantalla(marca.forma, Rect(r.x + dx, r.y + dy, r.ancho, r.alto), marca.etiqueta, marca.numero, desde)


def _adentro(x: float, y: float, limite: Rect) -> tuple[float, float]:
    return (
        min(max(x, limite.x), limite.x + limite.ancho),
        min(max(y, limite.y), limite.y + limite.alto),
    )


def alargar_flecha(
    desde: tuple[float, float], hasta: tuple[float, float], minimo: float, limite: Rect
) -> tuple[float, float]:
    """La cola de la flecha, corrida para que la flecha mida al menos `minimo` y la cola quede en pantalla.

    Si la cola choca con el borde, la flecha se da vuelta (viene del otro lado).
    Sin dirección (cola sobre la punta), viene desde el centro de la pantalla.
    """
    dx, dy = desde[0] - hasta[0], desde[1] - hasta[1]
    largo = (dx * dx + dy * dy) ** 0.5
    if largo < 1:
        cx, cy = limite.centro
        dx, dy = cx - hasta[0], cy - hasta[1]
        largo = (dx * dx + dy * dy) ** 0.5
        if largo < 1:
            dx, dy, largo = -1.0, -1.0, 2**0.5
    elif largo >= minimo:
        return _adentro(desde[0], desde[1], limite)
    ux, uy = dx / largo, dy / largo
    for signo in (1, -1):
        x, y = hasta[0] + signo * ux * minimo, hasta[1] + signo * uy * minimo
        if _adentro(x, y, limite) == (x, y):
            return (x, y)
    return _adentro(hasta[0] + ux * minimo, hasta[1] + uy * minimo, limite)


def cabeza_de_flecha(
    desde: tuple[float, float], hasta: tuple[float, float], largo: float, ancho: float
) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float]]:
    """La base del palo y las dos esquinas del triángulo de la punta (la punta es `hasta`)."""
    dx, dy = hasta[0] - desde[0], hasta[1] - desde[1]
    total = (dx * dx + dy * dy) ** 0.5 or 1.0
    ux, uy = dx / total, dy / total
    largo = min(largo, total)
    bx, by = hasta[0] - ux * largo, hasta[1] - uy * largo
    nx, ny = -uy * ancho / 2, ux * ancho / 2
    return (bx, by), (bx + nx, by + ny), (bx - nx, by - ny)


def insignia_de_paso(anillo: Rect, radio: float, limite: Rect) -> tuple[float, float]:
    """Centro del círculo con el número: arriba a la izquierda del anillo, sin salirse de `limite`."""
    cx, cy = anillo.centro
    r = anillo.ancho / 2
    x, y = cx - r * 0.7071, cy - r * 0.7071
    x = min(max(x, limite.x + radio), limite.x + limite.ancho - radio)
    y = min(max(y, limite.y + radio), limite.y + limite.alto - radio)
    return x, y


def unir(a: Rect, b: Rect) -> Rect:
    x0, y0 = min(a.x, b.x), min(a.y, b.y)
    x1, y1 = max(a.x + a.ancho, b.x + b.ancho), max(a.y + a.alto, b.y + b.alto)
    return Rect(x0, y0, x1 - x0, y1 - y0)


def se_pisan(a: Rect, b: Rect) -> bool:
    return a.x < b.x + b.ancho and b.x < a.x + a.ancho and a.y < b.y + b.alto and b.y < a.y + a.alto


def _entra(r: Rect, pantalla: Rect) -> bool:
    return (
        r.x >= pantalla.x
        and r.y >= pantalla.y
        and r.x + r.ancho <= pantalla.x + pantalla.ancho
        and r.y + r.alto <= pantalla.y + pantalla.alto
    )


def _meter(r: Rect, pantalla: Rect) -> Rect:
    x = min(max(r.x, pantalla.x), pantalla.x + pantalla.ancho - r.ancho)
    y = min(max(r.y, pantalla.y), pantalla.y + pantalla.alto - r.alto)
    return Rect(x, y, r.ancho, r.alto)


@dataclass(frozen=True)
class PedidoDeEtiqueta:
    """Lo que hay que saber para ubicar una etiqueta.

    `zona`: lo que la etiqueta no debe tapar (la marca). `lejos_de`: punto del que
    conviene alejarla (la punta de una flecha: la etiqueta va del lado de la cola).
    """

    zona: Rect
    ancho: float
    alto: float
    lejos_de: tuple[float, float] | None = None


def _direcciones(p: PedidoDeEtiqueta, separacion: float, corrimiento: float) -> list[Rect]:
    """Arriba, abajo, derecha e izquierda de la marca, alejándose `corrimiento` de más."""
    z, w, h, c = p.zona, p.ancho, p.alto, corrimiento
    cx, cy = z.centro
    lugares = [
        Rect(cx - w / 2, z.y - separacion - h - c, w, h),  # arriba
        Rect(cx - w / 2, z.y + z.alto + separacion + c, w, h),  # abajo
        Rect(z.x + z.ancho + separacion, cy - h / 2 + c, w, h),  # derecha
        Rect(z.x - separacion - w, cy - h / 2 + c, w, h),  # izquierda
    ]
    if c:
        lugares += [
            Rect(z.x + z.ancho + separacion, cy - h / 2 - c, w, h),
            Rect(z.x - separacion - w, cy - h / 2 - c, w, h),
        ]
    if p.lejos_de is not None:
        vx, vy = p.lejos_de[0] - cx, p.lejos_de[1] - cy

        def hacia_la_punta(r: Rect) -> float:
            rx, ry = r.centro
            return (rx - cx) * vx + (ry - cy) * vy

        lugares.sort(key=hacia_la_punta)  # estable: a igualdad, el orden de arriba
    return lugares


def _candidatas(p: PedidoDeEtiqueta, pantalla: Rect, separacion: float) -> list[Rect]:
    """Lugares posibles, de más cerca a más lejos de la marca, todos dentro de la pantalla.

    En cada distancia, primero los que entran tal cual y después los corridos para que entren.
    """
    lugares: list[Rect] = []
    for vuelta in range(4):
        cerca = _direcciones(p, separacion, vuelta * (p.alto + separacion))
        lugares += [c for c in cerca if _entra(c, pantalla)]
        lugares += [_meter(c, pantalla) for c in cerca if not _entra(c, pantalla)]
    return lugares


def ubicar_etiquetas(pedidos: list[PedidoDeEtiqueta], pantalla: Rect, separacion: float = 8) -> list[Rect]:
    """Ubica todas las etiquetas a la vez, sin que se pisen entre ellas ni se salgan de la pantalla.

    Para cada una prueba arriba, abajo, derecha e izquierda de su marca, y si
    está todo ocupado, un poco más lejos. Elige el primer lugar que no pisa otras
    etiquetas ni tapa marcas; si no hay, el primero que no pisa etiquetas; si
    tampoco, el más cercano. En lo razonable: con muchas etiquetas en poco
    lugar, alguna puede quedar pisando.
    """
    zonas = [p.zona for p in pedidos]
    puestas: list[Rect] = []
    for p in pedidos:
        candidatas = _candidatas(p, pantalla, separacion)
        libres = [c for c in candidatas if not any(se_pisan(c, o) for o in puestas)]
        sin_tapar = [c for c in libres if not any(se_pisan(c, z) for z in zonas)]
        elegida = (sin_tapar or libres or candidatas)[0]
        puestas.append(elegida)
    return puestas


def zona_de_toque(marca: MarcaEnPantalla, tolerancia: float = TOLERANCIA_TOQUE) -> Rect:
    """Dónde un clic de la persona cuenta como "hizo el paso" de esta marca.

    Recuadro y círculo: lo marcado. Paso: el anillo. Flecha: lo señalado por la punta.
    Siempre con `tolerancia` de más alrededor.
    """
    return agrandar(marca.rect, tolerancia)


def marca_tocada(marcas: list[MarcaEnPantalla], x: float, y: float, tolerancia: float = TOLERANCIA_TOQUE) -> int | None:
    """El índice de la marca que la persona tocó con un clic en (x, y), o None.

    Si el clic cae en varias, la de centro más cercano (así, con pasos pegados,
    se borra solo el paso tocado).
    """
    mejor: int | None = None
    mejor_distancia = 0.0
    for i, marca in enumerate(marcas):
        z = zona_de_toque(marca, tolerancia)
        if not (z.x <= x <= z.x + z.ancho and z.y <= y <= z.y + z.alto):
            continue
        cx, cy = marca.rect.centro
        distancia = (cx - x) ** 2 + (cy - y) ** 2
        if mejor is None or distancia < mejor_distancia:
            mejor, mejor_distancia = i, distancia
    return mejor


class DetectorDeClics:
    """Recibe el estado del botón del mouse cada tanto y avisa cuando se apretó.

    La primera muestra solo aprende el estado: un botón que ya venía apretado no cuenta.
    """

    def __init__(self) -> None:
        self._antes: bool | None = None

    def reiniciar(self) -> None:
        self._antes = None

    def ver(self, apretado: bool) -> bool:
        """True si el botón pasó de suelto a apretado desde la muestra anterior."""
        antes, self._antes = self._antes, apretado
        return antes is False and apretado
