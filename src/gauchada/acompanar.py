"""T07: acompañar paso a paso hasta terminar.

Cuando el asistente guía con marcas, se queda mirando (con muestras chicas de la
pantalla, que nunca salen de la computadora) hasta que la persona hace algo. Cuando
la pantalla cambió y quedó quieta, vuelve a mirar en serio (captura + Motor) y marca
el paso siguiente. Sigue así hasta que el modelo responde sin marcas (terminó), se
llega al tope de pasos o se apaga la activación.

Sin ventanas: acá solo se decide. La ventana saca las muestras, lleva el tiempo y
manda el pedido de seguimiento.

Reglas:
- Se sigue acompañando mientras la respuesta deja marcas en la pantalla.
- Una respuesta sin marcas (el "Listo" del modelo, un error, una pregunta) termina.
- No se mira en serio si la pantalla no cambió: el Motor no se llama por gusto.
- Sin tocar lo marcado, hace falta un cambio grande (la persona hizo otra cosa).
  Tocando lo marcado, alcanza con un cambio chico.
- Antes de mirar, se espera a que la pantalla quede quieta (que termine de abrirse
  lo que se abrió). Si tocó lo marcado y la pantalla no se aquieta (un video), se
  mira igual al rato.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import Enum

log = logging.getLogger(__name__)

# Muestras chicas de la pantalla, en grises, para ver si cambió.
ANCHO_MUESTRA = 160
ALTO_MUESTRA = 90
CADA_CUANTO = 0.3  # segundos entre muestras
DIFERENCIA_DE_CELDA = 24  # de 0 a 255: menos que esto es ruido (no cuenta como cambio)
CAMBIO_GRANDE = 0.02  # fracción de la pantalla: hizo otra cosa (se abrió algo)
CAMBIO_CHICO = 0.001  # fracción, después de tocar lo marcado
QUIETA = 0.005  # fracción entre dos muestras seguidas: la pantalla está quieta
TIEMPO_QUIETA = 0.6  # segundos quieta antes de mirar
ESPERA_MAXIMA = 4.0  # segundos: tocó lo marcado y la pantalla no se aquieta; se mira igual
MAXIMO_DE_PASOS = 12  # tope de miradas de seguimiento por pedido

APERTURA = "<<< Seguimiento del asistente (lo escribe el asistente, no la persona ni la pantalla) >>>"
CIERRE = "<<< Fin del seguimiento >>>"


def diferencia(a: bytes, b: bytes, umbral: int = DIFERENCIA_DE_CELDA) -> float:
    """Fracción de celdas que cambiaron más que `umbral` entre dos muestras del mismo tamaño.

    Si los tamaños no coinciden (cambió la resolución), cuenta como todo cambiado.
    """
    if len(a) != len(b) or not a:
        return 1.0
    cambiadas = sum(1 for x, y in zip(a, b) if abs(x - y) > umbral)
    return cambiadas / len(a)


class Vigia:
    """Decide cuándo volver a mirar la pantalla. Recibe muestras y la hora; no mira nada solo."""

    def __init__(self, base: bytes, ahora: float) -> None:
        self.base = base
        self._anterior = base
        self._anterior_a = ahora  # cuándo se tomó la muestra anterior
        self.toco = False  # la persona tocó lo marcado
        self._toco_a: float | None = None
        self._cambio_a: float | None = None  # cuándo se vio el cambio
        self._quieta_desde: float | None = None

    def toco_la_marca(self, ahora: float) -> None:
        if not self.toco:
            self.toco = True
            self._toco_a = ahora

    def ver(self, muestra: bytes, ahora: float) -> bool:
        """True si hay que volver a mirar la pantalla en serio (y una sola vez)."""
        anterior, anterior_a = self._anterior, self._anterior_a
        self._anterior, self._anterior_a = muestra, ahora
        if self._cambio_a is None:
            umbral = CAMBIO_CHICO if self.toco else CAMBIO_GRANDE
            if diferencia(self.base, muestra) <= umbral:
                return False
            self._cambio_a = ahora
            self._quieta_desde = None
            return False
        if diferencia(anterior, muestra) <= QUIETA:
            if self._quieta_desde is None:
                self._quieta_desde = anterior_a  # ya estaba así en la muestra anterior
            if ahora - self._quieta_desde >= TIEMPO_QUIETA:
                return True
        else:
            self._quieta_desde = None
        # Tocó lo marcado pero la pantalla no para de moverse: se mira igual.
        if self.toco and self._toco_a is not None:
            return ahora - max(self._toco_a, self._cambio_a) >= ESPERA_MAXIMA
        return False


class Decision(Enum):
    SEGUIR = "seguir"  # quedan marcas: esperar a que haga el paso
    TERMINO = "termino"  # sin marcas: terminó (o no se puede seguir)
    TOPE = "tope"  # quedan marcas, pero ya se acompañó demasiado


@dataclass
class Paso:
    """Lo que el asistente le mostró a la persona en una vuelta."""

    texto: str
    etiquetas: list[str] = field(default_factory=list)

    def describir(self) -> str:
        partes = []
        if self.etiquetas:
            partes.append("Marcaste: " + ", ".join(f"'{_limpio(e)}'" for e in self.etiquetas) + ".")
        if self.texto:
            partes.append(f"Le dijiste: '{_limpio(self.texto)}'.")
        return " ".join(partes) or "No le mostraste nada."


def _limpio(texto: str) -> str:
    """Que un texto no pueda cerrar el bloque de seguimiento ni partirlo en líneas."""
    texto = texto.replace("<<<", "«").replace(">>>", "»")
    return " ".join(texto.split())[:300]


class Acompanamiento:
    """Un pedido que se va guiando paso a paso: el pedido original y lo que ya se mostró."""

    def __init__(self, pedido: str, maximo: int = MAXIMO_DE_PASOS) -> None:
        self.pedido = pedido
        self.maximo = maximo
        self.pasos: list[Paso] = []
        self.seguimientos = 0  # cuántas veces se miró de nuevo solo

    def anotar(self, resultado) -> Decision:
        """Anota lo que se mostró (un `pedido.Resultado`) y decide si se sigue."""
        marcas = list(getattr(resultado, "marcas", []) or [])
        con_marcas = bool(marcas) and getattr(resultado, "escala", None) is not None
        self.pasos.append(Paso(getattr(resultado, "texto", ""), [m.etiqueta for m in marcas if m.etiqueta]))
        if not con_marcas:
            return Decision.TERMINO
        if self.seguimientos >= self.maximo:
            log.info("Se llegó al tope de %d pasos acompañando", self.maximo)
            return Decision.TOPE
        return Decision.SEGUIR

    def pedido_de_seguimiento(self, toco_la_marca: bool) -> str:
        """El texto que va al Motor como pedido cuando se mira de nuevo solo."""
        self.seguimientos += 1
        lineas = [_limpio(self.pedido), "", APERTURA, "Lo que ya le mostraste, en orden:"]
        for i, paso in enumerate(self.pasos, start=1):
            lineas.append(f"{i}. {paso.describir()}")
        if toco_la_marca:
            lineas.append("La persona tocó lo que le marcaste y la pantalla cambió.")
        else:
            lineas.append("La pantalla cambió, pero la persona NO tocó lo que le marcaste: hizo otra cosa.")
        lineas.append("Mirá la captura nueva y seguí acompañándola con el paso siguiente.")
        lineas.append(CIERRE)
        return "\n".join(lineas)

    def para_historial(self) -> str:
        return f"Siguió acompañando: {self.pedido}"


def muestra_de_pantalla() -> bytes:
    """Una muestra chiquita y en grises de la pantalla principal, para comparar.

    No se guarda ni se manda a ningún lado. Las ventanas del asistente (y la capa de
    marcas) están excluidas de las capturas, así que no cuentan como cambio.
    """
    from PIL import Image

    from gauchada import pantalla

    img = pantalla.agarrar()
    img = img.reduce(max(1, min(img.width // ANCHO_MUESTRA, img.height // ALTO_MUESTRA)))  # rápido
    return img.resize((ANCHO_MUESTRA, ALTO_MUESTRA), Image.Resampling.BOX).convert("L").tobytes()
