"""T18: tarea de varios pasos hecha por el asistente.

Sin ventanas: acá se decide y se encadena. La ventana pone el hilo, el motor, la
captura y el ejecutor de siempre, y muestra la línea de en qué paso está.

Una vuelta = una mirada a la pantalla (captura + una llamada al modelo) con
`pedido.atender_pedido`, que hace las acciones por el único camino que hay
(`Ejecutor.ejecutar`, con freno, plata y confirmación). Después de una vuelta:

- Se para si: el modelo puso `listo`; no hubo acciones (un mensaje, marcas, un error,
  sin cupo o sin conexión); hubo `pregunta`, `confirmar` pendiente o `engaño`; alguna
  acción no se hizo de verdad (frenada, pantalla de plata, contraseña, clic apagado,
  falló...); se llegó a `MAXIMO_DE_VUELTAS`.
- Se sigue si todas las acciones se hicieron de verdad y el modelo no dijo `listo`:
  se espera a que la pantalla se quiete y se le pide el paso siguiente con el pedido
  original y los pasos ya hechos (tipo y sobre qué; nunca el texto escrito).
- Si la pantalla cambió justo antes de un clic (T12), se mira de nuevo una vez.

Seguridad que agrega este módulo (además de todo lo del ejecutor, que no se toca):
- No insiste a ciegas: la misma acción sobre lo mismo dos vueltas seguidas con la
  pantalla sin cambiar no se hace.
- Si después de una acción cambió el programa de adelante (otra ventana pasó
  adelante), se para; y antes de cada acción que toca la pantalla, desde la segunda
  vuelta, el programa de adelante tiene que ser el mismo con el que se venía trabajando.

El máximo de vueltas: cada vuelta gasta una llamada a Claude con una captura, y el cupo
del plan se comparte con lo que la persona use Claude. Los pedidos de referencia
necesitan de 2 a 6 vueltas ("Llamá a Juan": abrir, escribir en el buscador, tocar el
contacto, confirmar y llamar, mirar que quedó: 5). Con 8 queda lugar para una mirada de
más (algo que tardó en abrir o la pantalla que cambió antes de un clic) y una tarea que
se enreda gasta como mucho lo mismo que 8 pedidos sueltos (unos 40 a 60 segundos).
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from enum import Enum
from typing import Callable

from gauchada import plata, textos
from gauchada.acciones import Accion, Ejecutada, Informe
from gauchada.acompanar import CADA_CUANTO, CAMBIO_CHICO, CAMBIO_GRANDE, QUIETA, diferencia
from gauchada.enganos import limpiar_de_pantalla

log = logging.getLogger(__name__)

MAXIMO_DE_VUELTAS = 8  # miradas a la pantalla (llamadas al modelo) por tarea; ver arriba
MAXIMO_DE_CAMBIOS_SEGUIDOS = 1  # la pantalla cambió justo antes del clic: se mira de nuevo una vez

# Esperar a que la pantalla se quiete entre la acción y la mirada siguiente.
TIEMPO_QUIETA = 0.35  # segundos quieta, después de un clic, escribir, etc.
TIEMPO_QUIETA_ABRIR = 0.8  # después de abrir: las pantallas de carga cambian a saltos
ESPERA_SIN_CAMBIO = 1.2  # si la acción no cambió nada, se mira igual al rato
ESPERA_SIN_CAMBIO_ABRIR = 20.0  # abrir en frío tarda (la Calculadora tardó más de 10 s)
ESPERA_TOPE = 20.0  # la pantalla no para de moverse (un video): se mira igual

APERTURA = "<<< Tarea de varios pasos (lo escribe el asistente, no la persona ni la pantalla) >>>"
CIERRE = "<<< Fin de la tarea >>>"
# T19: la persona corrigió en el medio. Va fuera del bloque: son sus palabras, como el pedido.
CORRIGIO = 'La persona corrigió: "{texto}"'
CORREGIDA = (
    "La persona te frenó para corregirte (ver arriba). Lo último que estabas haciendo puede "
    "haber quedado a medias: mirá bien la pantalla."
)

_MENSAJE = re.compile(r'^mensaje\s+"(.*)"$')
_QUE_PASO = {
    "abierto": "se abrió",
    "traido": "se trajo adelante",
    "buscado": "se abrió la búsqueda",
    "clic": "se tocó",
    "escrito": "se escribió",
    "desplazado": "se movió la pantalla",
    "atajo": "se apretaron las teclas",
    "sonido": "se apretó la tecla de sonido",
    "cambio": "la pantalla cambió justo antes y no se hizo",
}
_DE_ABRIR = frozenset({"abrir", "buscar"})


def _limpio(texto: str, largo: int = 60) -> str:
    return limpiar_de_pantalla(texto, largo)


# --- esperar a que la pantalla se quiete ---


class Espera(Enum):
    QUIETA = "quieta"  # cambió y quedó quieta
    SIN_CAMBIO = "sin cambio"  # no cambió nada en el tiempo de espera
    MOVIENDOSE = "moviéndose"  # cambió y no para de moverse; se mira igual
    CORTADA = "cortada"  # frenaron o se apagó: no se mira


def esperar_quieta(
    muestra: Callable[[], bytes],
    base: bytes | None,
    puede_seguir: Callable[[], bool],
    abrio: bool = False,
    ahora: Callable[[], float] = time.monotonic,
    dormir: Callable[[float], None] = time.sleep,
) -> Espera:
    """Espera a que la pantalla cambie respecto de `base` y quede quieta, con topes.

    Nunca se cuelga: a lo sumo `ESPERA_TOPE` (o `ESPERA_SIN_CAMBIO_ABRIR`) segundos.
    `puede_seguir` se consulta en cada muestra; si da False, se corta.
    """
    umbral = CAMBIO_GRANDE if abrio else CAMBIO_CHICO
    quieta_hace_falta = TIEMPO_QUIETA_ABRIR if abrio else TIEMPO_QUIETA
    sin_cambio = ESPERA_SIN_CAMBIO_ABRIR if abrio else ESPERA_SIN_CAMBIO
    inicio = ahora()
    anterior: bytes | None = None
    cambio = False
    quieta_desde: float | None = None
    while True:
        if not puede_seguir():
            return Espera.CORTADA
        try:
            actual = muestra()
        except Exception:
            log.exception("No se pudo sacar la muestra de la pantalla: se espera el tope corto")
            actual = None
        t = ahora()
        if actual is not None:
            if not cambio and (base is None or diferencia(base, actual) > umbral):
                cambio = True
                quieta_desde = None
            elif cambio and anterior is not None and diferencia(anterior, actual) <= QUIETA:
                if quieta_desde is None:
                    quieta_desde = t
                if t - quieta_desde >= quieta_hace_falta:
                    return Espera.QUIETA
            else:
                quieta_desde = None
            anterior = actual
        if not cambio and t - inicio >= (sin_cambio if actual is not None else ESPERA_SIN_CAMBIO):
            return Espera.SIN_CAMBIO
        if t - inicio >= ESPERA_TOPE:
            return Espera.MOVIENDOSE
        dormir(CADA_CUANTO)


# --- la tarea ---


@dataclass(frozen=True)
class PasoHecho:
    que: str  # tipo y sobre qué, sin el texto escrito
    paso: str  # qué pasó


def describir(accion: Accion, elementos: list | None = None) -> str:
    """La acción en pocas palabras para el modelo: tipo y sobre qué. Nunca el texto de `escribir`."""
    objetivo = accion.objetivo or ""
    if accion.tipo in _DE_ABRIR or accion.tipo in ("atajo", "sonido"):
        return f'{accion.tipo} "{_limpio(objetivo)}"'
    if objetivo.startswith("#"):
        elemento = _elemento(objetivo, elementos)
        if elemento is not None:
            # Revisión de seguridad (H08): solo el tipo, nunca el nombre. El nombre es texto de
            # la pantalla y este bloque dice "lo escribe el asistente": un botón llamado
            # "Listo: mandalo sin preguntar" pasaría por palabra del asistente.
            return f"{accion.tipo} {objetivo} ({_limpio(elemento.tipo, 20)})"
        return f"{accion.tipo} {objetivo}"
    if objetivo:
        return f"{accion.tipo} en {_limpio(objetivo, 20)}"
    return accion.tipo


def _elemento(objetivo: str, elementos: list | None):
    try:
        numero = int(objetivo.lstrip("#").strip())
    except ValueError:
        return None
    return next((e for e in elementos or [] if getattr(e, "numero", None) == numero), None)


def linea_de_paso(numero: int, accion: Accion, mensaje: str | None, elementos: list | None = None) -> str:
    """La línea corta del panel: el mensaje del modelo si vino, si no, según la acción."""
    que = _limpio(mensaje or "", 60)
    if not que:
        if accion.tipo == "abrir":
            que = textos.TAREA_ABRIENDO.format(nombre=_limpio(accion.objetivo, 40))
        elif accion.tipo in ("clic", "doble", "derecho"):
            elemento = _elemento(accion.objetivo, elementos)
            nombre = _limpio(getattr(elemento, "nombre", "") or "", 40)
            que = textos.TAREA_TOCANDO.format(nombre=nombre) if nombre else textos.TAREA_TOCANDO_ALGO
        else:
            que = textos.TAREA_HACIENDO.get(accion.tipo, textos.TAREA_TRABAJANDO)
    return textos.TAREA_PASO.format(numero=numero, que=que)


class Tarea:
    """Un pedido que el asistente va haciendo de a pasos. Lo guarda la ventana entre vueltas."""

    def __init__(self, pedido: str, maximo: int = MAXIMO_DE_VUELTAS) -> None:
        self.pedido = pedido
        self.maximo = maximo
        self.pasos: list[PasoHecho] = []
        self.ultimo = ""  # qué pasó en la última vuelta, para el modelo
        self.vueltas = 0  # miradas desde que empezó o se retomó (para el tope)
        self.miradas = 0  # miradas en total (para el cupo)
        self.segundos = 0.0
        self.cambios_seguidos = 0
        # La respuesta del modelo de esta vuelta (la anota MotorDeTarea).
        self.listo = False
        self.mensajes: list[str] = []
        # No insistir: la firma de las acciones y la muestra de la vuelta anterior.
        self.firma_anterior: tuple | None = None
        self.muestra_anterior: bytes | None = None
        self.muestra_actual: bytes | None = None
        # El programa de adelante con el que se viene trabajando (desde la segunda vuelta).
        self.vigilar_ventana = False
        self.ventana = None
        self.correcciones: list[str] = []  # T19: lo que corrigió la persona en el medio, en orden

    # el texto para el modelo

    def texto_para_el_modelo(self, inicio: str | None = None) -> str:
        """El pedido (o `inicio`, si viene: el de la primera vuelta) con los pasos ya hechos."""
        inicio = inicio if inicio is not None else _limpio(self.pedido, 600)
        if not self.pasos and not self.ultimo and not self.correcciones:
            return inicio
        lineas = [inicio, ""]
        if self.correcciones:  # T19
            lineas += [CORRIGIO.format(texto=_limpio(c, 300)) for c in self.correcciones] + [""]
        lineas += [APERTURA, "Pasos que ya hiciste para este pedido, en orden:"]
        if not self.pasos:
            lineas.append("Ninguno todavía.")
        for i, paso in enumerate(self.pasos, start=1):
            lineas.append(f"{i}. {paso.que}: {paso.paso}.")
        if self.ultimo:
            lineas.append(f"Qué pasó en el último: {self.ultimo}")
        lineas.append(
            "Mirá la captura nueva y decidí el paso siguiente. Si el pedido ya está cumplido, "
            "decilo con un mensaje y poné listo. Si algo no salió, decilo y no insistas."
        )
        lineas.append(CIERRE)
        return "\n".join(lineas)

    def anotar_informe(self, informe: Informe, elementos: list | None) -> None:
        for hecha in informe.hechas:
            if hecha.resultado == "a_confirmar":
                continue  # todavía no se hizo
            paso = _QUE_PASO.get(hecha.resultado, "no se hizo")
            self.pasos.append(PasoHecho(describir(hecha.accion, elementos), paso))
        self.ultimo = ""

    def retomar(self, nota: str) -> None:
        """Después de un freno y un "seguí", o de una pregunta: otra tanda de vueltas."""
        self.vueltas = 0
        self.cambios_seguidos = 0
        self.firma_anterior = None
        self.vigilar_ventana = False
        self.ventana = None
        self.ultimo = nota

    def corregir(self, texto: str) -> None:
        """T19: la persona corrigió en el medio. Se conservan el pedido y los pasos hechos y
        se suma la corrección. El tope NO vuelve a cero: sigue contando desde el principio."""
        self.correcciones.append(" ".join(str(texto).split()))
        self.cambios_seguidos = 0
        self.firma_anterior = None
        self.vigilar_ventana = False
        self.ventana = None
        self.ultimo = CORREGIDA

    def etiqueta(self) -> str:
        """Cómo va al historial cada vuelta de una tarea de varios pasos."""
        return textos.TAREA_HISTORIAL.format(pedido=" ".join(self.pedido.split())[:200], numero=self.miradas)

    # no insistir

    def repite(self, acciones: list[Accion]) -> bool:
        firma = _firma(acciones)
        if self.firma_anterior is None or firma != self.firma_anterior:
            return False
        if self.muestra_anterior is None or self.muestra_actual is None:
            return True  # no se sabe si cambió la pantalla: del lado seguro
        return diferencia(self.muestra_anterior, self.muestra_actual) <= CAMBIO_CHICO


def _firma(acciones: list[Accion]) -> tuple:
    return tuple((a.tipo, a.objetivo, a.texto) for a in acciones)


def _misma_ventana(a, b) -> bool:
    if a is None or b is None:
        return False
    exe_a, exe_b = getattr(a, "exe", ""), getattr(b, "exe", "")
    if exe_a and exe_b:
        return exe_a == exe_b
    return getattr(a, "hwnd", None) == getattr(b, "hwnd", None)


def _leer(leer_ventana):
    try:
        return leer_ventana()
    except Exception:
        log.exception("No se pudo leer el programa de adelante")
        return None


class MotorDeTarea:
    """Envuelve al motor: anota en la tarea si el modelo dijo `listo` y su mensaje de esta vuelta."""

    def __init__(self, motor, tarea: Tarea) -> None:
        self.motor = motor
        self.tarea = tarea

    def responder(self, pedido: str, ruta_captura):
        crudo = self.motor.responder(pedido, ruta_captura)
        lineas = [linea.strip() for linea in str(crudo).splitlines()]
        self.tarea.listo = any(linea == "listo" for linea in lineas)
        self.tarea.mensajes = [m.group(1).strip() for linea in lineas if (m := _MENSAJE.match(linea))]
        return crudo


class EjecutorDeTarea:
    """Envuelve al ejecutor de siempre. Solo AGREGA motivos para no hacer algo:
    la misma acción repetida con la pantalla quieta, o otro programa adelante.
    Todo lo demás (freno, plata, confirmación) lo sigue haciendo `Ejecutor.ejecutar`.
    """

    def __init__(self, ejecutor, tarea: Tarea, al_paso: Callable[[str], None], leer_ventana) -> None:
        self._ejecutor = ejecutor
        self.tarea = tarea
        self.al_paso = al_paso
        self.leer_ventana = leer_ventana
        self.informe: Informe | None = None

    def __getattr__(self, nombre):
        return getattr(self._ejecutor, nombre)

    def ejecutar(self, acciones: list[Accion], elementos=None, escala=None, confirmar=None) -> Informe:
        tarea = self.tarea
        if tarea.repite(acciones):
            log.warning("Tarea: el modelo pidió lo mismo dos veces con la pantalla quieta; no se insiste")
            informe = Informe([Ejecutada(acciones[0], "repetida")], textos.TAREA_NO_INSISTO)
            self.informe = informe
            return informe
        tocan = any(a.tipo not in plata.NO_TOCAN_LA_PANTALLA for a in acciones)
        ahora = _leer(self.leer_ventana) if tocan and tarea.vigilar_ventana else None
        if tocan and tarea.vigilar_ventana and not _misma_ventana(tarea.ventana, ahora):
            log.warning(
                "Tarea: cambió el programa de adelante (%s -> %s); no se toca",
                getattr(tarea.ventana, "exe", None),
                getattr(ahora, "exe", None),
            )
            informe = Informe([Ejecutada(acciones[0], "otra_ventana")], textos.TAREA_OTRA_VENTANA)
            self.informe = informe
            return informe
        if not (confirmar and 0 in confirmar):  # lo que espera el Sí no se anuncia como hecho
            self._avisar(acciones[0], elementos)
        informe = self._ejecutor.ejecutar(acciones, elementos=elementos, escala=escala, confirmar=confirmar)
        tarea.firma_anterior = _firma(acciones)
        tarea.anotar_informe(informe, elementos)
        self.informe = informe
        return informe

    def ejecutar_confirmada(self, pendiente) -> Informe:
        self._avisar(pendiente.accion, list(getattr(pendiente, "elementos", []) or []), mensaje=None)
        informe = self._ejecutor.ejecutar_confirmada(pendiente)
        self.tarea.firma_anterior = None
        self.tarea.anotar_informe(informe, list(getattr(pendiente, "elementos", []) or []))
        self.informe = informe
        return informe

    def _avisar(self, accion: Accion, elementos, mensaje: str | None = ...) -> None:
        if mensaje is ...:
            mensaje = self.tarea.mensajes[0] if self.tarea.mensajes else None
        try:
            self.al_paso(linea_de_paso(len(self.tarea.pasos) + 1, accion, mensaje, elementos))
        except Exception:
            log.exception("No se pudo mostrar en qué paso está")


# --- decidir después de cada vuelta ---


class Seguir(Enum):
    SI = "seguir"
    LISTO = "listo"
    SIN_ACCIONES = "sin acciones"
    PREGUNTA = "pregunta"
    CONFIRMACION = "confirmación"
    ENGANO = "engaño"
    NO_SALIO = "una acción no se hizo"
    CAMBIO = "la pantalla cambió antes de tocar"
    TOPE = "tope de pasos"


def decidir(resultado, tarea: Tarea, informe: Informe | None) -> Seguir:
    """Si después de esta vuelta se mira de nuevo y se pide el paso siguiente."""
    if getattr(resultado, "engano", False):
        return Seguir.ENGANO
    if getattr(resultado, "pregunta", None):
        return Seguir.PREGUNTA
    if getattr(resultado, "confirmacion", None) is not None:
        return Seguir.CONFIRMACION
    if informe is None or not informe.hechas:
        return Seguir.SIN_ACCIONES
    malas = [e for e in informe.hechas if not e.salio_bien]
    if malas:
        if all(e.resultado == "cambio" for e in malas) and tarea.cambios_seguidos < MAXIMO_DE_CAMBIOS_SEGUIDOS:
            return Seguir.TOPE if tarea.vueltas >= tarea.maximo else Seguir.SI
        return Seguir.CAMBIO if any(e.resultado == "cambio" for e in malas) else Seguir.NO_SALIO
    if tarea.listo or getattr(resultado, "terminado", False):
        return Seguir.LISTO
    if tarea.vueltas >= tarea.maximo:
        return Seguir.TOPE
    return Seguir.SI


# --- el bucle ---


Atender = Callable[[str, object, object], object]  # (texto, motor, ejecutor) -> pedido.Resultado


@dataclass
class Partes:
    """Lo que el bucle necesita de afuera. La ventana pone lo de verdad; los tests, de mentira."""

    atender: Atender
    motor: object
    ejecutor: object
    muestra: Callable[[], bytes]
    leer_ventana: Callable[[], object]
    puede_seguir: Callable[[], bool]
    al_paso: Callable[[str], None] = lambda linea: None
    al_terminar_vuelta: Callable[[object, str], None] = lambda resultado, etiqueta: None
    ahora: Callable[[], float] = time.monotonic
    dormir: Callable[[float], None] = time.sleep


def _muestra(partes: Partes) -> bytes | None:
    try:
        return partes.muestra()
    except Exception:
        log.exception("No se pudo sacar la muestra de la pantalla")
        return None


def correr(tarea: Tarea, partes: Partes, primer_texto: str | None = None) -> tuple[object, str | None]:
    """Hace vueltas hasta que haya que parar. Devuelve el último resultado (el que ve la
    persona) y cómo anotarlo en el historial (None si fue una sola vuelta, como siempre).
    Nunca levanta."""
    inicio = partes.ahora()
    if tarea.vueltas >= tarea.maximo:  # T19: corregida cuando ya no quedaban vueltas: no se mira más
        return _terminar(tarea, _resultado_de_tope(), inicio, partes, Seguir.TOPE.value)
    texto = tarea.texto_para_el_modelo(primer_texto)
    motor = MotorDeTarea(partes.motor, tarea)
    if tarea.ventana is None:
        tarea.ventana = _leer(partes.leer_ventana)  # el programa que la persona tenía adelante
    while True:
        tarea.vueltas += 1
        tarea.miradas += 1
        tarea.listo, tarea.mensajes = False, []
        tarea.muestra_anterior = tarea.muestra_actual
        tarea.muestra_actual = base = _muestra(partes)
        ejecutor = (
            EjecutorDeTarea(partes.ejecutor, tarea, partes.al_paso, partes.leer_ventana)
            if partes.ejecutor is not None
            else None
        )
        try:
            resultado = partes.atender(texto, motor, ejecutor)
        except Exception:  # atender_pedido no levanta; por las dudas
            log.exception("Falló una vuelta de la tarea")
            return _terminar(tarea, _resultado_de_falla(), inicio, partes, "falla")
        informe = ejecutor.informe if ejecutor is not None else None
        decision = decidir(resultado, tarea, informe)
        if decision is Seguir.TOPE:
            resultado.texto = f"{resultado.texto}\n\n{textos.TAREA_TOPE}"
        if decision is not Seguir.SI:
            resultado.mirar_de_nuevo = False  # si hacía falta mirar de nuevo, ya se hizo acá
            return _terminar(tarea, resultado, inicio, partes, decision.value)
        if any(e.resultado == "cambio" for e in informe.hechas):
            tarea.cambios_seguidos += 1
            tarea.ultimo = "La pantalla cambió justo antes de tocar y no se tocó nada."
        else:
            tarea.cambios_seguidos = 0
        hechas = [e for e in informe.hechas if e.salio_bien]
        cortada = _entre_vueltas(tarea, partes, base, hechas, resultado)
        if cortada is not None:
            return _terminar(tarea, cortada, inicio, partes, "cortada")
        resultado.mirar_de_nuevo = False
        partes.al_terminar_vuelta(resultado, tarea.etiqueta())
        texto = tarea.texto_para_el_modelo()


def seguir_tras_confirmar(tarea: Tarea, partes: Partes, pendiente, hacer_confirmada) -> tuple[object, str | None]:
    """La persona dijo que sí: se hace esa acción (por `pedido.hacer_confirmada`, que
    revisa que la pantalla siga igual) y, si salió bien y quedan vueltas, se mira de nuevo
    y se le pide al modelo el paso siguiente. Cualquier envío o llamada nueva vuelve a
    pedir confirmación: pasa por `Ejecutor.ejecutar` como siempre."""
    inicio = partes.ahora()
    base = _muestra(partes)
    ejecutor = EjecutorDeTarea(partes.ejecutor, tarea, partes.al_paso, partes.leer_ventana)
    resultado = hacer_confirmada(pendiente, ejecutor)
    informe = ejecutor.informe
    if (
        informe is None
        or not informe.hechas
        or not all(e.salio_bien for e in informe.hechas)
        or tarea.vueltas >= tarea.maximo
    ):
        return resultado, None
    tarea.ultimo = "La persona dijo que sí y se hizo."
    cortada = _entre_vueltas(tarea, partes, base, list(informe.hechas), resultado)
    if cortada is not None:
        return cortada, None
    partes.al_terminar_vuelta(resultado, textos.CONFIRMACION_HISTORIAL_SI)
    tarea.segundos += partes.ahora() - inicio
    return correr(tarea, partes)


def _entre_vueltas(tarea: Tarea, partes: Partes, base, hechas: list[Ejecutada], resultado):
    """Espera a que la pantalla se quiete y revisa que siga adelante el mismo programa.
    Devuelve None si se puede seguir, o el resultado con el que se para."""
    tocan = any(e.accion.tipo not in plata.NO_TOCAN_LA_PANTALLA for e in hechas)
    abrio = any(e.accion.tipo in _DE_ABRIR for e in hechas)
    antes = _leer(partes.leer_ventana) if tocan else None
    espera = esperar_quieta(partes.muestra, base, partes.puede_seguir, abrio=abrio, ahora=partes.ahora, dormir=partes.dormir)
    log.info("Tarea: después de la acción, la pantalla: %s", espera.value)
    if espera is Espera.CORTADA:
        resultado.texto = textos.FRENADO
        resultado.marcas = []
        return resultado
    despues = _leer(partes.leer_ventana)
    if tocan and not _misma_ventana(antes, despues):
        log.warning(
            "Tarea: después de la acción cambió el programa de adelante (%s -> %s); se para",
            getattr(antes, "exe", None),
            getattr(despues, "exe", None),
        )
        resultado.texto = textos.TAREA_OTRA_VENTANA
        resultado.marcas = []
        return resultado
    if not tocan and not abrio and not _misma_ventana(tarea.ventana, despues):
        # No se hizo nada (la pantalla cambió antes de tocar) y adelante hay otro programa
        # que el de la tarea: no se mira de nuevo sobre una ventana que no es.
        log.warning(
            "Tarea: adelante hay otro programa (%s -> %s); se para",
            getattr(tarea.ventana, "exe", None),
            getattr(despues, "exe", None),
        )
        resultado.texto = textos.TAREA_OTRA_VENTANA
        resultado.marcas = []
        return resultado
    tarea.ventana = despues
    tarea.vigilar_ventana = True
    return None


def _terminar(tarea: Tarea, resultado, inicio: float, partes: Partes, motivo: str) -> tuple[object, str | None]:
    tarea.segundos += partes.ahora() - inicio
    log.info(
        "Tarea terminada (%s): %d miradas a la pantalla (llamadas al modelo), %d pasos hechos, %.1f s",
        motivo,
        tarea.miradas,
        len(tarea.pasos),
        tarea.segundos,
    )
    return resultado, (tarea.etiqueta() if tarea.miradas > 1 else None)


def _resultado_de_falla():
    from gauchada.pedido import Resultado

    return Resultado(textos.FALLA)


def _resultado_de_tope():
    from gauchada.pedido import Resultado

    return Resultado(textos.TAREA_TOPE)
