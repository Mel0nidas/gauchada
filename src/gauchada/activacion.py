"""La activación: apagado, escuchando ("Te escucho") y trabajando ("Pensando").

Sin ventanas: la ventana le avisa lo que pasa (tocar el botón, escribir, mandar,
llegar la respuesta) y le pregunta en qué estado está. El reloj se puede cambiar
para probar el minuto sin esperar.

Reglas:
- Tocar el botón apagado lo activa. Tocarlo activo lo apaga y cancela el pedido en curso.
- Se apaga solo tras `ESPERA` segundos sin uso. Mientras trabaja, el minuto no corre.
- Cada uso (escribir, mandar, llegar la respuesta) vuelve a empezar el minuto.
- Fuera de una activación no se saca captura ni se manda nada: el pedido en curso
  se identifica con un número, y cualquier cosa de un pedido viejo se descarta.
"""

from __future__ import annotations

import threading
import time
from enum import Enum
from pathlib import Path
from typing import Callable

from gauchada.motor import ErrorDelMotor, Motor, TipoDeError

ESPERA = 60.0  # segundos sin uso hasta apagarse

Reloj = Callable[[], float]


class Estado(Enum):
    APAGADO = "apagado"
    ESCUCHANDO = "escuchando"
    TRABAJANDO = "trabajando"


class FueraDeActivacion(Exception):
    """Se intentó mirar la pantalla o mandar algo de un pedido que ya no vale."""


class Activacion:
    def __init__(self, reloj: Reloj = time.monotonic, espera: float = ESPERA) -> None:
        self._reloj = reloj
        self.espera = espera
        self.estado = Estado.APAGADO
        self._ultimo_uso = reloj()
        self._numero = 0  # número del pedido vigente; 0 = ninguno
        self._candado = threading.Lock()  # el hilo del pedido consulta `vigente`

    # --- consultas ---

    @property
    def activa(self) -> bool:
        return self.estado is not Estado.APAGADO

    def vigente(self, numero: int) -> bool:
        """Si el pedido `numero` todavía puede mirar la pantalla y mandar."""
        with self._candado:
            return self.estado is Estado.TRABAJANDO and numero == self._numero

    def segundos_restantes(self) -> float | None:
        """Cuánto falta para apagarse solo; None si no corre el minuto."""
        if self.estado is not Estado.ESCUCHANDO:
            return None
        return max(0.0, self.espera - (self._reloj() - self._ultimo_uso))

    # --- lo que hace la persona ---

    def tocar_boton(self) -> bool:
        """Activa o apaga. Devuelve True si había un pedido en curso y se canceló."""
        if self.activa:
            return self.apagar()
        self.estado = Estado.ESCUCHANDO
        self.usar()
        return False

    def usar(self) -> None:
        """Escribir en la caja o cualquier otro uso: el minuto vuelve a empezar."""
        self._ultimo_uso = self._reloj()

    def empezar_pedido(self) -> int | None:
        """Pasa a trabajando y devuelve el número del pedido.

        Devuelve None si no está escuchando (apagado o ya trabajando): no se manda nada.
        """
        if self.estado is not Estado.ESCUCHANDO:
            return None
        with self._candado:
            self._numero += 1
            self.estado = Estado.TRABAJANDO
            numero = self._numero
        self.usar()
        return numero

    def llego_respuesta(self, numero: int) -> bool:
        """Devuelve True si la respuesta es del pedido vigente y hay que mostrarla."""
        if not self.vigente(numero):
            return False
        self.estado = Estado.ESCUCHANDO
        self.usar()
        return True

    def apagar(self) -> bool:
        """Apaga. Devuelve True si había un pedido en curso (queda cancelado)."""
        with self._candado:
            cancelado = self.estado is Estado.TRABAJANDO
            self.estado = Estado.APAGADO
            self._numero += 1  # lo que llegue de un pedido viejo ya no vale
        return cancelado

    def frenar_pedido(self) -> bool:
        """T11: corta el pedido en curso sin apagar; vuelve a escuchando.

        Lo que llegue del pedido cortado ya no vale. Devuelve True si había uno en curso.
        """
        with self._candado:
            if self.estado is not Estado.TRABAJANDO:
                return False
            self.estado = Estado.ESCUCHANDO
            self._numero += 1
        self.usar()
        return True

    def revisar(self) -> bool:
        """Llamar seguido (cada segundo). Devuelve True si se apagó por el minuto."""
        restante = self.segundos_restantes()
        if restante is not None and restante <= 0:
            self.apagar()
            return True
        return False


# --- guardas para el hilo del pedido ---


def captura_vigilada(activacion: Activacion, numero: int, capturar: Callable[[Path], Path]) -> Callable[[Path], Path]:
    """Envuelve la captura: si el pedido ya no vale, no se mira la pantalla."""

    def capturar_si_vale(destino: Path) -> Path:
        if not activacion.vigente(numero):
            raise FueraDeActivacion("captura fuera de una activación")
        return capturar(destino)

    return capturar_si_vale


class MotorVigilado:
    """Envuelve al Motor: si el pedido ya no vale, no se manda nada."""

    def __init__(self, motor: Motor, activacion: Activacion, numero: int) -> None:
        self.motor = motor
        self.activacion = activacion
        self.numero = numero

    def responder(self, pedido: str, ruta_captura: Path) -> str:
        if not self.activacion.vigente(self.numero):
            raise ErrorDelMotor(TipoDeError.FALLA, "pedido cancelado: fuera de una activación")
        return self.motor.responder(pedido, ruta_captura)
