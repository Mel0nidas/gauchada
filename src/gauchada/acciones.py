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
import threading  # T15
import time
from dataclasses import dataclass, field
from typing import Callable

from gauchada import plata, textos  # T16: plata
from gauchada.busqueda import abrir_direccion, direccion_de_busqueda  # T10
from gauchada.enganos import destino_es_consola, destino_es_control_remoto, programa_prohibido  # T17, H03, H04
from gauchada.programas import Programa, Programas, lanzar_programa, traer_adelante
from gauchada.clic import TIPOS as TIPOS_DE_CLIC, Clicador, marca_del_destino  # T12
from gauchada.elementos import Elemento  # T12
from gauchada.marcas import Escala, Marca  # T12
from gauchada import confirmacion  # T15
from gauchada.escribir import Escritor, normalizar_atajo  # T13
from gauchada import contrasenas  # T14

log = logging.getLogger(__name__)


# Teclas de sonido del teclado: (tecla virtual de Windows, cuántas veces). Cada toque de volumen es un 2 %.
SONIDO: dict[str, tuple[int, int]] = {
    "subir": (0xAF, 5),
    "bajar": (0xAE, 5),
    "silenciar": (0xAD, 1),
    "pausa": (0xB3, 1),
    "siguiente": (0xB0, 1),
    "anterior": (0xB1, 1),
}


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
        return self.resultado in ("abierto", "traido", "buscado", "clic", "escrito", "desplazado", "atajo", "sonido")  # T13


@dataclass
class Informe:
    """Lo que vuelve de ejecutar las acciones de un pedido."""

    hechas: list[Ejecutada] = field(default_factory=list)
    mensaje_de_error: str | None = None  # si no es None, reemplaza al mensaje del modelo
    # T15: una acción que necesita el Sí de la persona: quedó guardada sin hacer.
    confirmacion: confirmacion.Pendiente | None = None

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
        leer_ventana: Callable[[], confirmacion.Ventana | None] | None = None,  # T15: None = la de verdad
        guardia_de_plata: plata.Guardia | None = None,  # T16
        escritor: Escritor | None = None,  # T13
    ) -> None:
        self.leer_ventana = leer_ventana or confirmacion.leer_ventana_de_adelante  # T15: qué programa está adelante
        # H10: las palabras de la persona en el pedido en curso (lo pone `pedido.atender_pedido`).
        # Un texto con pinta de clave que no está acá no se escribe.
        self.palabras_de_la_persona = ""
        self.foco_en_contrasena = contrasenas.foco_en_contrasena  # T14: se puede cambiar para probar
        self._confirmadas: set[int] = set()  # T15: cada Sí se usa una sola vez
        self._candado_confirmadas = threading.Lock()
        self.guardia_de_plata = guardia_de_plata or plata.Guardia()  # T16: siempre hay una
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
            "sonido": self.sonido,
        }

    def _anotar(self, hecha: Ejecutada) -> Ejecutada:
        self.registro.append(hecha)
        log.info("Acción %s %r: %s %s", hecha.accion.tipo, hecha.accion.objetivo, hecha.resultado, hecha.detalle)
        return hecha

    def ejecutar(
        self,
        acciones: list[Accion],
        elementos: list[Elemento] | None = None,
        escala: Escala | None = None,
        confirmar: dict[int, str] | None = None,  # T15
        _confirmada: confirmacion.Pendiente | None = None,  # T15: solo desde `ejecutar_confirmada`
    ) -> Informe:
        """Hace las acciones en orden. Si una sale mal, no sigue con las demás.

        T12: `elementos` y `escala` son los de la captura que vio el modelo (para el clic).
        T15: antes de cada acción se decide si necesita la confirmación de la persona; si
        la necesita (o el modelo la pidió: `confirmar` lleva {lugar: pregunta}), no se hace:
        queda guardada en `informe.confirmacion` y no se sigue con las demás.
        """
        self._pantalla = (list(elementos or []), escala)
        informe = Informe()
        for indice, accion in enumerate(acciones):
            if not self.puede_seguir():
                informe.hechas.append(self._anotar(Ejecutada(accion, "frenado")))
                informe.mensaje_de_error = textos.FRENADO
                return informe
            funcion = self._funciones.get(accion.tipo)
            if funcion is None:
                informe.hechas.append(self._anotar(Ejecutada(accion, "desconocida")))
                informe.mensaje_de_error = textos.FALLA
                return informe
            # T14: regla general, para todo tipo de acción: nunca sobre una contraseña.
            bloqueo = self._sobre_contrasena(accion)
            if bloqueo is not None:
                informe.hechas.append(self._anotar(bloqueo))
                informe.mensaje_de_error = textos.CONTRASENA_LA_ESCRIBIS_VOS
                return informe
            # H03: lo que `abrir` tiene prohibido tampoco se abre con un clic (ícono, Inicio,
            # barra de tareas). Ni con el Sí de la persona: no se pregunta, no se hace.
            prohibido = self._clic_prohibido(accion)
            if prohibido is not None:
                informe.hechas.append(self._anotar(prohibido[0]))
                informe.mensaje_de_error = prohibido[1]
                return informe
            # T16 antes que T15: en una pantalla de plata no se pregunta "¿lo hago?"; no se hace.
            de_plata = self._es_de_plata(accion)
            if de_plata is not None:
                informe.hechas.append(self._anotar(de_plata[0]))
                informe.mensaje_de_error = de_plata[1]
                return informe
            if not (_confirmada is not None and indice == 0 and accion is _confirmada.accion):  # T15
                pendiente = self._confirmacion_necesaria(accion, (confirmar or {}).get(indice))
                if pendiente is not None:
                    informe.hechas.append(self._anotar(Ejecutada(accion, "a_confirmar", pendiente.para_historial)))
                    informe.confirmacion = pendiente
                    return informe
            try:
                hecha, error = self._sin_tocar_la_plata(funcion, accion)  # T16: regla general, antes de cada acción
            except Exception as e:  # nunca se cae el pedido por una acción
                log.exception("Falló la acción %s", accion)
                hecha, error = Ejecutada(accion, "fallo", type(e).__name__), textos.FALLA
            informe.hechas.append(self._anotar(hecha))
            if error is not None:
                informe.mensaje_de_error = error
                return informe
        return informe

    def _sobre_contrasena(self, accion: Accion) -> Ejecutada | None:
        """T14: si el destino de la acción es un campo de contraseña (ver contrasenas.py).
        Ante cualquier falla al mirar, no se hace."""
        elementos, escala = self._pantalla
        try:
            bloqueo = contrasenas.motivo_de_bloqueo(accion, elementos, escala, foco=self.foco_en_contrasena)
        except Exception:
            log.exception("No se pudo saber si la acción toca una contraseña: no se hace")
            return Ejecutada(accion, "contrasena", "no se pudo revisar")
        if bloqueo is None:
            bloqueo = self._clave_de_la_pantalla(accion)
        if bloqueo is None:
            return None
        return Ejecutada(accion, "contrasena", bloqueo.motivo, marca=bloqueo.marca)

    def _clave_de_la_pantalla(self, accion: Accion) -> contrasenas.Bloqueo | None:
        """H10: `escribir` no escribe algo con pinta de clave o código que la persona no dijo
        (el modelo lo pudo leer de la pantalla: un .txt, un mail, un papelito). Se marca el campo."""
        if accion.tipo != "escribir":
            return None
        try:
            if not contrasenas.parece_clave_que_no_dijo(accion.texto or accion.objetivo, self.palabras_de_la_persona):
                return None
        except Exception:
            log.exception("No se pudo revisar si el texto parece una clave: no se escribe")
        elementos, escala = self._pantalla
        marca = None
        try:
            destino = confirmacion.destino_de(accion, elementos, escala)
            if destino is not None and escala is not None:
                marca = marca_del_destino(destino, escala, textos.ETIQUETA_ESCRIBIR)
        except Exception:
            log.exception("No se pudo marcar el campo")
        return contrasenas.Bloqueo("parece una clave que la persona no dijo", marca)

    def _clic_prohibido(self, accion: Accion) -> tuple[Ejecutada, str] | None:
        """H03: un clic (por número o coordenadas) sobre algo que se llama como un programa de
        control remoto o una consola no se hace nunca."""
        if accion.tipo not in TIPOS_DE_CLIC:
            return None
        elementos, escala = self._pantalla
        try:
            destino = confirmacion.destino_de(accion, elementos, escala)
            if destino is None or destino.elemento is None:
                return None
            texto = programa_prohibido(destino.elemento.nombre)
        except Exception:
            log.exception("No se pudo revisar qué programa abriría el clic: no se hace")
            return Ejecutada(accion, "bloqueado", "no se pudo revisar"), textos.CLIC_NO_PUDE
        if texto is None:
            return None
        # Sin marca: no se le señala a la persona dónde tocar para abrirlo.
        return Ejecutada(accion, "bloqueado", "control remoto o consola"), texto

    def _es_de_plata(self, accion: Accion) -> tuple[Ejecutada, str] | None:
        """Si la acción tocaría una pantalla de plata, lo que se anota y se le dice a la persona.

        Ante cualquier falla al mirar, se trata como plata: no se hace.
        """
        if accion.tipo in plata.NO_TOCAN_LA_PANTALLA:
            return None
        elementos, escala = self._pantalla
        try:
            veredicto = self.guardia_de_plata.mirar(elementos)
            if not veredicto.es_plata:
                return None
            marca = plata.marca_para(accion.tipo, accion.objetivo, elementos, escala)
            return Ejecutada(accion, "plata", veredicto.motivo, marca=marca), plata.texto_para_la_persona(marca)
        except Exception:
            log.exception("No se pudo saber si la pantalla es de plata: no se hace la acción")
            return Ejecutada(accion, "fallo", "guardia de plata"), textos.FALLA

    def _sin_tocar_la_plata(
        self, funcion: Callable[[Accion], tuple[Ejecutada, str | None]], accion: Accion
    ) -> tuple[Ejecutada, str | None]:
        """T16: en una pantalla de banco, billetera, pago o compra no se hace ninguna acción
        que toque la pantalla (ver plata.py). Vale para todo tipo de acción salvo los de
        `plata.NO_TOCAN_LA_PANTALLA` (abrir, buscar), también los que se agreguen después.

        Mientras la acción corre, cada vez que consulta `puede_seguir` (el freno) también se
        revisa que la ventana de adelante siga siendo la misma y no sea de plata.
        """
        if accion.tipo in plata.NO_TOCAN_LA_PANTALLA:
            return funcion(accion)
        elementos, escala = self._pantalla
        veredicto = self.guardia_de_plata.mirar(elementos)
        if veredicto.es_plata:
            marca = plata.marca_para(accion.tipo, accion.objetivo, elementos, escala)
            return Ejecutada(accion, "plata", veredicto.motivo, marca=marca), plata.texto_para_la_persona(marca)
        freno = self.puede_seguir
        cambio = []

        def vigilado() -> bool:
            if not freno():
                return False
            if not self.guardia_de_plata.sigue_igual(veredicto):
                cambio.append(True)
                return False
            return True

        self.puede_seguir = vigilado
        try:
            hecha, error = funcion(accion)
        finally:
            self.puede_seguir = freno
        if cambio and not hecha.salio_bien:
            return Ejecutada(accion, "cambio", "cambió la ventana de adelante"), textos.CLIC_CAMBIO
        return hecha, error

    # --- una función por tipo de acción ---

    def abrir(self, accion: Accion) -> tuple[Ejecutada, str | None]:
        destino = self.programas.buscar(accion.objetivo)
        if destino is None:
            return Ejecutada(accion, "no_encontrado"), textos.NO_ENCONTRE_PROGRAMA.format(nombre=_corto(accion.objetivo))
        if destino_es_control_remoto(destino):  # T17: es lo que piden los engaños de "soporte técnico"
            return Ejecutada(accion, "bloqueado", "control remoto"), textos.NO_ABRO_CONTROL_REMOTO
        if destino_es_consola(destino):  # H04: consolas, el cuadro Ejecutar, editores del registro
            return Ejecutada(accion, "bloqueado", "consola"), textos.NO_ABRO_CONSOLA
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

    def sonido(self, accion: Accion) -> tuple[Ejecutada, str | None]:
        """Volumen y teclas de música del teclado (subir, bajar, silenciar, pausa, siguiente, anterior).

        Es una lista cerrada de teclas que no escriben, no envían ni tocan ninguna ventana: por
        eso andan aunque el clic esté apagado. Igual respetan el freno.
        """
        teclas = SONIDO.get(accion.objetivo.strip().lower())
        if teclas is None:
            return Ejecutada(accion, "rechazado", _corto(accion.objetivo, 20)), textos.SONIDO_NO
        vk, veces = teclas
        try:
            for _ in range(veces):
                if not self.puede_seguir():
                    return Ejecutada(accion, "frenado"), textos.FRENADO
                with self.escritor._propio(frozenset({vk})):
                    self.escritor.sistema.teclas((vk,))
        except Exception as e:  # noqa: BLE001
            return Ejecutada(accion, "fallo", type(e).__name__), textos.SONIDO_NO_PUDE
        return Ejecutada(accion, "sonido", accion.objetivo.strip().lower()), None

    # --- T15: confirmación ---

    def _confirmacion_necesaria(self, accion: Accion, del_modelo: str | None) -> confirmacion.Pendiente | None:
        """Si la acción espera el Sí de la persona: la pide el modelo o la exige el código."""
        # T13 + T15: un atajo fuera de la lista cerrada (Enter incluido) no se hace nunca; no se
        # pregunta "¿lo hago?" por algo que después se rechaza: lo rechaza el escritor y lo dice.
        if accion.tipo == "atajo" and normalizar_atajo(accion.objetivo) is None:
            return None
        elementos, escala = self._pantalla
        leida: list[confirmacion.Ventana | None] = []

        def ventana() -> confirmacion.Ventana | None:
            if not leida:
                try:
                    leida.append(self.leer_ventana())
                except Exception:
                    log.exception("No se pudo leer el programa de adelante")
                    leida.append(None)
            return leida[0]

        necesidad = confirmacion.necesita(accion, elementos, escala, ventana)
        if necesidad is None and del_modelo is None:
            return None
        return confirmacion.armar_pendiente(accion, del_modelo, necesidad, elementos, escala, ventana())

    def ejecutar_confirmada(self, pendiente: confirmacion.Pendiente) -> Informe:
        """Hace la acción que la persona confirmó con un Sí. Una sola vez por confirmación.

        Antes comprueba que la pantalla sigue igual que cuando se preguntó (el mismo
        programa adelante y el mismo elemento en el mismo lugar). El clic de T12, además,
        vuelve a leer el elemento justo antes de tocar.
        """
        with self._candado_confirmadas:
            if pendiente.numero in self._confirmadas:
                log.warning("Se intentó usar dos veces la misma confirmación: no se hace")
                return Informe([self._anotar(Ejecutada(pendiente.accion, "ya_usada"))], textos.CONFIRMACION_CAMBIO)
            self._confirmadas.add(pendiente.numero)
        if not self.puede_seguir():
            return Informe([self._anotar(Ejecutada(pendiente.accion, "frenado"))], textos.FRENADO)
        try:
            nuevos = list(self.clicador.leer(pendiente.escala)) if pendiente.escala is not None else []
        except Exception:
            log.exception("No se pudieron releer los elementos antes de la acción confirmada")
            nuevos = []
        try:
            ventana = self.leer_ventana()
        except Exception:
            log.exception("No se pudo leer el programa de adelante")
            ventana = None
        if not confirmacion.sigue_igual(pendiente, nuevos, ventana):
            return Informe([self._anotar(Ejecutada(pendiente.accion, "cambio", "la pantalla cambió desde la pregunta"))], textos.CONFIRMACION_CAMBIO)
        return self.ejecutar([pendiente.accion], list(pendiente.elementos), pendiente.escala, _confirmada=pendiente)
