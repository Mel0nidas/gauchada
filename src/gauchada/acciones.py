"""El ejecutor: el único punto por donde el asistente hace acciones en la computadora.

Cada tipo de acción tiene su función (`abrir`, y más adelante clic, escribir, etc.).
Antes de cada acción se consulta `puede_seguir()` (el freno de T11; por ahora siempre
True) y todo lo que se hace queda en `registro`.

T09: `abrir "nombre"` solo puede lanzar un programa del catálogo o traer adelante una
ventana que ya está abierta. El nombre que manda el modelo se busca en la lista por
coincidencia exacta; nunca se ejecuta como comando ni se le pasan argumentos.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Callable

from gauchada import textos
from gauchada.busqueda import abrir_direccion, direccion_de_busqueda  # T10
from gauchada.enganos import destino_es_control_remoto  # T17
from gauchada.programas import Programa, Programas, lanzar_programa, traer_adelante
from gauchada.clic import TIPOS as TIPOS_DE_CLIC, Clicador  # T12
from gauchada.elementos import Elemento  # T12
from gauchada.marcas import Escala, Marca  # T12
from gauchada.escribir import Escritor  # T13

log = logging.getLogger(__name__)


def _corto(nombre: str, largo: int = 40) -> str:
    nombre = " ".join(nombre.split())
    return nombre if len(nombre) <= largo else nombre[: largo - 1] + "…"


@dataclass(frozen=True)
class Accion:
    """Una acción pedida por el modelo: el tipo ("abrir") y sobre qué."""

    tipo: str
    objetivo: str
    texto: str = ""  # T13: lo que hay que escribir (no va al historial)


@dataclass(frozen=True)
class Ejecutada:
    """Una línea del registro de lo que hizo (o no) el ejecutor."""

    accion: Accion
    resultado: str  # "abierto", "traido", "no_encontrado", "fallo", "frenado", "desconocida"
    detalle: str = ""
    hora: float = field(default_factory=time.time)
    marca: Marca | None = None  # T12: si no tocó, la marca del lugar para que toque la persona

    @property
    def salio_bien(self) -> bool:
        return self.resultado in ("abierto", "traido", "buscado", "clic", "escrito", "desplazado", "atajo")  # T13


@dataclass
class Informe:
    """Lo que vuelve de ejecutar las acciones de un pedido."""

    hechas: list[Ejecutada] = field(default_factory=list)
    mensaje_de_error: str | None = None  # si no es None, reemplaza al mensaje del modelo

    @property
    def cambio_la_pantalla(self) -> bool:
        return any(e.salio_bien for e in self.hechas)

    @property
    def marcas(self) -> list[Marca]:
        """T12: los lugares que el asistente no tocó y le marca a la persona."""
        return [e.marca for e in self.hechas if e.marca is not None]

    @property
    def mirar_de_nuevo(self) -> bool:
        """T12: la pantalla cambió justo antes de un clic; hay que volver a mirar."""
        return any(e.resultado == "cambio" for e in self.hechas)


class Ejecutor:
    def __init__(
        self,
        programas: Programas,
        lanzar: Callable[[Programa], None] = lanzar_programa,
        traer: Callable[[int], bool] = traer_adelante,
        puede_seguir: Callable[[], bool] = lambda: True,
        abrir_busqueda: Callable[[str], None] = abrir_direccion,  # T10
        clicador: Clicador | None = None,  # T12
        escritor: Escritor | None = None,  # T13
    ) -> None:
        self.clicador = clicador or Clicador()  # T12
        # T13: usa el mismo clicador (para tocar el campo, y su freno y su cursor).
        self.escritor = escritor or Escritor(clicador=self.clicador)
        self._pantalla: tuple[list[Elemento], Escala | None] = ([], None)  # T12: la de la captura
        self._abrir_busqueda = abrir_busqueda
        self.programas = programas
        self._lanzar = lanzar
        self._traer = traer
        self.puede_seguir = puede_seguir
        self.registro: list[Ejecutada] = []
        self._funciones: dict[str, Callable[[Accion], tuple[Ejecutada, str | None]]] = {
            "abrir": self.abrir,
            "buscar": self.buscar,  # T10
            **{tipo: self.clic for tipo in TIPOS_DE_CLIC},  # T12: clic, doble, derecho
            "escribir": self.escribir,  # T13
            "bajar": self.desplazar,  # T13
            "subir": self.desplazar,  # T13
            "atajo": self.atajo,  # T13
        }

    def _anotar(self, hecha: Ejecutada) -> Ejecutada:
        self.registro.append(hecha)
        log.info("Acción %s %r: %s %s", hecha.accion.tipo, hecha.accion.objetivo, hecha.resultado, hecha.detalle)
        return hecha

    def ejecutar(
        self, acciones: list[Accion], elementos: list[Elemento] | None = None, escala: Escala | None = None
    ) -> Informe:
        """Hace las acciones en orden. Si una sale mal, no sigue con las demás.

        T12: `elementos` y `escala` son los de la captura que vio el modelo (para el clic).
        """
        self._pantalla = (list(elementos or []), escala)
        informe = Informe()
        for accion in acciones:
            if not self.puede_seguir():
                informe.hechas.append(self._anotar(Ejecutada(accion, "frenado")))
                informe.mensaje_de_error = textos.FRENADO
                return informe
            funcion = self._funciones.get(accion.tipo)
            if funcion is None:
                informe.hechas.append(self._anotar(Ejecutada(accion, "desconocida")))
                informe.mensaje_de_error = textos.FALLA
                return informe
            try:
                hecha, error = funcion(accion)
            except Exception as e:  # nunca se cae el pedido por una acción
                log.exception("Falló la acción %s", accion)
                hecha, error = Ejecutada(accion, "fallo", type(e).__name__), textos.FALLA
            informe.hechas.append(self._anotar(hecha))
            if error is not None:
                informe.mensaje_de_error = error
                return informe
        return informe

    # --- una función por tipo de acción ---

    def abrir(self, accion: Accion) -> tuple[Ejecutada, str | None]:
        destino = self.programas.buscar(accion.objetivo)
        if destino is None:
            return Ejecutada(accion, "no_encontrado"), textos.NO_ENCONTRE_PROGRAMA.format(nombre=_corto(accion.objetivo))
        if destino_es_control_remoto(destino):  # T17: es lo que piden los engaños de "soporte técnico"
            return Ejecutada(accion, "bloqueado", "control remoto"), textos.NO_ABRO_CONTROL_REMOTO
        if destino.ventana is not None:
            if self._traer(destino.ventana.hwnd):
                return Ejecutada(accion, "traido", destino.ventana.titulo), None
            # No se abre otro: dos ventanas iguales confunden más que ayudan.
            return Ejecutada(accion, "fallo", "no se pudo traer la ventana"), textos.NO_PUDE_ABRIR.format(nombre=_corto(accion.objetivo))
        programa = destino.programa
        if programa is None or not self.programas.es_del_catalogo(programa):
            return Ejecutada(accion, "fallo", "fuera del catálogo"), textos.NO_PUDE_ABRIR.format(nombre=_corto(accion.objetivo))
        try:
            self._lanzar(programa)
        except OSError as e:
            return Ejecutada(accion, "fallo", str(e)), textos.NO_PUDE_ABRIR.format(nombre=_corto(accion.objetivo))
        return Ejecutada(accion, "abierto", programa.nombre), None

    def buscar(self, accion: Accion) -> tuple[Ejecutada, str | None]:
        """T10: abre la búsqueda en el navegador predeterminado. El texto solo viaja
        codificado dentro de una dirección de búsqueda fija (ver busqueda.py)."""
        try:
            direccion = direccion_de_busqueda(accion.objetivo)
        except ValueError:
            return Ejecutada(accion, "fallo", "búsqueda vacía"), textos.NO_PUDE_BUSCAR
        try:
            self._abrir_busqueda(direccion)
        except (OSError, ValueError) as e:
            return Ejecutada(accion, "fallo", str(e)), textos.NO_PUDE_BUSCAR
        return Ejecutada(accion, "buscado"), None

    def clic(self, accion: Accion) -> tuple[Ejecutada, str | None]:
        """T12: clic, doble clic o clic derecho sobre `#N` o `X Y`, con el cursor propio.

        Apagado por defecto (ver clic.py): sin GAUCHADA_CLIC=1 no toca nada y marca el lugar.
        El freno se consulta entre tramo y tramo del viaje del cursor y justo antes del clic.
        """
        elementos, escala = self._pantalla
        hecho = self.clicador.hacer(accion.tipo, accion.objetivo, elementos, escala, self.puede_seguir)
        return Ejecutada(accion, hecho.resultado, hecho.detalle, marca=hecho.marca), hecho.texto

    def escribir(self, accion: Accion) -> tuple[Ejecutada, str | None]:
        """T13: toca el campo `#N` y escribe `accion.texto` de a poco (ver escribir.py).

        Apagado por defecto, con el mismo interruptor del clic. Nunca en una contraseña,
        nunca Enter: el texto va como caracteres y sin saltos de línea.
        """
        elementos, escala = self._pantalla
        hecho = self.escritor.escribir(accion.objetivo, accion.texto, elementos, escala, self.puede_seguir)
        return Ejecutada(accion, hecho.resultado, hecho.detalle, marca=hecho.marca), hecho.texto

    def desplazar(self, accion: Accion) -> tuple[Ejecutada, str | None]:
        """T13: `bajar` o `subir` un poco la ventana de adelante."""
        hecho = self.escritor.desplazar(accion.tipo, self.puede_seguir)
        return Ejecutada(accion, hecho.resultado, hecho.detalle, marca=hecho.marca), hecho.texto

    def atajo(self, accion: Accion) -> tuple[Ejecutada, str | None]:
        """T13: un atajo de la lista cerrada (copiar, pegar, deshacer, cerrar pestaña)."""
        hecho = self.escritor.atajo(accion.objetivo, self.puede_seguir)
        return Ejecutada(accion, hecho.resultado, hecho.detalle, marca=hecho.marca), hecho.texto
