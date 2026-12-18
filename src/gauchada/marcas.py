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


@dataclass(frozen=True)
class Marca:
    """Una marca en píxeles de la captura.

    Recuadro: (x, y) es la esquina de arriba a la izquierda, con ancho y alto.
    Círculo: (x, y) es el centro y `ancho` es el radio (alto se ignora).
    """

    forma: Forma
    x: float
    y: float
    ancho: float
    alto: float
    etiqueta: str = ""

    @staticmethod
    def recuadro(x: float, y: float, ancho: float, alto: float, etiqueta: str = "") -> Marca:
        return Marca(Forma.RECUADRO, x, y, ancho, alto, etiqueta)

    @staticmethod
    def circulo(x: float, y: float, radio: float, etiqueta: str = "") -> Marca:
        return Marca(Forma.CIRCULO, x, y, radio, radio, etiqueta)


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
    rect: Rect  # para el círculo, el cuadrado que lo encierra
    etiqueta: str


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
