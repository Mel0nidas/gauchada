"""Movimiento de la interfaz: curvas y el interruptor general.

Las animaciones son adorno: ninguna regla del asistente depende de ellas. En las
pruebas (pantalla "offscreen") quedan apagadas y todo se dibuja en su estado final.
`GAUCHADA_ANIMACIONES=0` las apaga en una máquina lenta; `=1` las fuerza.
"""

from __future__ import annotations

import math
import os

from PySide6.QtGui import QGuiApplication

CUADRO_MS = 33  # unos 30 cuadros por segundo: alcanza y no carga la máquina


def activas() -> bool:
    pedido = os.environ.get("GAUCHADA_ANIMACIONES")
    if pedido is not None:
        return pedido.strip() not in ("0", "no", "")
    return QGuiApplication.platformName() != "offscreen"


def tramo(t: float, desde: float, dura: float) -> float:
    """Cuánto avanzó (0 a 1) algo que empieza en `desde` y dura `dura`."""
    if dura <= 0:
        return 1.0 if t >= desde else 0.0
    return max(0.0, min(1.0, (t - desde) / dura))


def suave(x: float) -> float:
    """Arranca rápido y frena al llegar."""
    return 1 - (1 - x) ** 3


def ida_y_vuelta(x: float) -> float:
    """Arranca despacio, acelera y frena: para algo que viaja."""
    return x * x * (3 - 2 * x)


def rebote(x: float) -> float:
    """Llega, se pasa un poquito y vuelve: para algo que aparece de golpe."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    c = 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def onda(t: float, periodo: float, fase: float = 0.0) -> float:
    """Un vaivén entre 0 y 1."""
    return 0.5 + 0.5 * math.sin(2 * math.pi * (t / periodo + fase))
