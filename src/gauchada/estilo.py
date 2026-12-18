"""El aspecto de la interfaz: estándar, o el modo para personas mayores.

El modo para personas mayores es una opción (se elige en las opciones): letra y botones
grandes, trazos gruesos. Las reglas de seguridad (confirmar antes de enviar, contraseñas,
banco, freno) no dependen del modo: valen siempre.
"""

from __future__ import annotations

from dataclasses import dataclass

from gauchada import configuracion


@dataclass(frozen=True)
class Estilo:
    mayores: bool
    escala_pildora: float  # la píldora está dibujada para 68 px de alto; esto la achica o agranda
    ancho_panel: int
    radio_panel: int
    margen_panel: tuple[int, int]  # a los costados, arriba y abajo
    letra_mensaje: int  # puntos
    letra_caja: int
    alto_si_no: int
    letra_si_no: int
    letra_etiqueta: int  # las burbujas de las marcas
    relleno_etiqueta: int
    letra_paso: int
    trazo: float
    trazo_borde: float


ESTANDAR = Estilo(
    mayores=False,
    escala_pildora=0.72,
    ancho_panel=420,
    radio_panel=20,
    margen_panel=(18, 16),
    letra_mensaje=13,
    letra_caja=12,
    alto_si_no=44,
    letra_si_no=14,
    letra_etiqueta=13,
    relleno_etiqueta=11,
    letra_paso=17,
    trazo=4,
    trazo_borde=7.5,
)

MAYORES = Estilo(
    mayores=True,
    escala_pildora=1.0,
    ancho_panel=560,
    radio_panel=26,
    margen_panel=(26, 24),
    letra_mensaje=22,
    letra_caja=20,
    alto_si_no=88,
    letra_si_no=30,
    letra_etiqueta=22,
    relleno_etiqueta=16,
    letra_paso=26,
    trazo=7,
    trazo_borde=12,
)


def modo_mayores() -> bool:
    return configuracion.cargar().modo_mayores


def actual() -> Estilo:
    """El estilo elegido en las opciones. Se lee al crear cada ventana."""
    return MAYORES if modo_mayores() else ESTANDAR
