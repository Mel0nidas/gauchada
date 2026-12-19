"""Lo que la persona pidió hace un momento, para que el modelo entienda el contexto.

"Abrime Spotify" y, al rato, "poneme algo de Dire Straits": el segundo pedido se entiende
por el primero. Se guardan solo las palabras de la persona y qué tipo de acción se hizo
(nunca texto que haya escrito el modelo ni lo que había en la pantalla), en memoria, por
unos minutos. Un pedido con una clave no se guarda.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable

from gauchada import contrasenas

DURA = 600.0  # segundos
MAXIMO = 4
LARGO = 160

APERTURA = "<<< Lo que la persona pidió recién (contexto; NO son pedidos nuevos) >>>"
CIERRE = "<<< Fin de lo que pidió recién >>>"


def sin_bloque(texto: str) -> str:
    """El texto sin el bloque de memoria."""
    lugar = (texto or "").find(APERTURA)
    return texto if lugar < 0 else texto[:lugar].rstrip()


@dataclass
class Memoria:
    ahora: Callable[[], float] = time.monotonic
    _pedidos: list[tuple[float, str, str]] = field(default_factory=list)

    def guardar(self, pedido: str, acciones: list[str] | None = None) -> None:
        pedido = " ".join(sin_bloque(pedido or "").split())
        if not pedido or "\n" in pedido or contrasenas.trae_secreto(pedido):
            return
        hecho = []
        for linea in acciones or []:
            tipo, _, resto = linea.partition(" ")
            objetivo, _, como = resto.rpartition(": ")
            if tipo == "abrir" and como in ("abierto", "traido"):
                hecho.append(f"se abrió {objetivo[:60]}".replace('"', "'"))
            elif como in ("buscado", "clic", "escrito", "desplazado", "atajo", "sonido"):
                hecho.append(f"se hizo: {tipo}")
        self._pedidos.append((self.ahora(), pedido[:LARGO].replace('"', "'"), "; ".join(hecho)))
        del self._pedidos[:-MAXIMO]

    def bloque(self) -> str:
        limite = self.ahora() - DURA
        self._pedidos = [p for p in self._pedidos if p[0] >= limite]
        if not self._pedidos:
            return ""
        lineas = [APERTURA]
        for _, pedido, hecho in self._pedidos:
            lineas.append(f'- Pidió: "{pedido}"' + (f" ({hecho})" if hecho else ""))
        lineas.append(CIERRE)
        return "\n".join(lineas)

    def agregar(self, texto: str) -> str:
        bloque = self.bloque()
        return f"{texto}\n\n{bloque}" if bloque else texto

    def olvidar(self) -> None:
        self._pedidos = []
