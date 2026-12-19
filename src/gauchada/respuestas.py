"""Interpreta el idioma de respuestas de Claude (ver tickets/LEEME.md).

Se reconocen `mensaje "..."`, `listo` y las marcas `marca recuadro X Y ANCHO ALTO "etiqueta"`
y `marca circulo X Y RADIO "etiqueta"` (píxeles de la captura); desde T05 también
`marca flecha X1 Y1 X2 Y2 "etiqueta"` (punta en X2 Y2) y `marca paso K X Y "etiqueta"`. Toda otra línea se descarta
y se anota en el log local; nunca se ejecuta algo a medias.
"""

from __future__ import annotations

import logging
import re
import unicodedata  # T17
from dataclasses import dataclass, field, replace

from gauchada import enganos, textos
from gauchada.acciones import Accion
from gauchada.marcas import Marca, limitar_marcas, recortar_etiqueta

log = logging.getLogger(__name__)

_MENSAJE = re.compile(r'^mensaje\s+"(.*)"$')
_LISTO = re.compile(r"^listo$")
_NUM = r"(\d+(?:[.,]\d+)?)"
_RECUADRO = re.compile(rf'^marca\s+recuadro\s+{_NUM}\s+{_NUM}\s+{_NUM}\s+{_NUM}(?:\s+"(.*)")?$')
_CIRCULO = re.compile(rf'^marca\s+c[ií]rculo\s+{_NUM}\s+{_NUM}\s+{_NUM}(?:\s+"(.*)")?$')
_MARCA_ELEMENTO = re.compile(r'^marca\s+#\s*(\d+)(?:\s+"(.*)")?$')  # T06: sobre el elemento N
_FLECHA = re.compile(rf'^marca\s+flecha\s+{_NUM}\s+{_NUM}\s+{_NUM}\s+{_NUM}(?:\s+"(.*)")?$')  # T05
_PASO = re.compile(rf'^marca\s+paso\s+(\d{{1,2}})\s+{_NUM}\s+{_NUM}(?:\s+"(.*)")?$')  # T05
_ABRIR = re.compile(r'^abrir\s+"(.*)"$')  # T09
_BUSCAR = re.compile(r'^buscar\s+"(.*)"$')  # T10
_PREGUNTA = re.compile(r'^pregunta\s+"(.*)"$')  # T08
# T17: con o sin texto y aunque venga mal escrita (sin comillas, con dos puntos), cuenta igual.
_ENGANO = re.compile(r"^enga(?:ñ|n)o(?!\w)(.*)$", re.IGNORECASE)
# T12: clic, doble o derecho sobre el elemento N de la lista o sobre X Y de la captura.
_CLIC = re.compile(rf"^(clic|doble|derecho)\s+(?:#\s*(\d+)|{_NUM}\s+{_NUM})$")
# T15: pide la confirmación de la persona (Sí o No) antes de la acción que sigue.
_CONFIRMAR = re.compile(r'^confirmar\s+"(.*)"$')
# T13: escribir en el elemento N, bajar o subir un poco, y un atajo (la lista la decide escribir.py).
_ESCRIBIR = re.compile(r'^escribir\s+#\s*(\d+)\s+"(.*)"$')
_DESPLAZAR = re.compile(r"^(bajar|subir)$")
_ATAJO = re.compile(r'^atajo\s+"(.*)"$')
_SONIDO = re.compile(r'^sonido\s+"?(subir|bajar|silenciar|pausa|siguiente|anterior)"?$')


def _numero(texto: str) -> float:
    return float(texto.replace(",", "."))


@dataclass
class Respuesta:
    mensajes: list[str] = field(default_factory=list)
    listo: bool = False
    marcas: list[Marca] = field(default_factory=list)
    descartadas: list[str] = field(default_factory=list)
    # T06: marcas sobre elementos de la lista, (número, etiqueta); las resuelve el pedido.
    marcas_elemento: list[tuple[int, str]] = field(default_factory=list)
    acciones: list[Accion] = field(default_factory=list)  # T09: en orden, las ejecuta acciones.Ejecutor
    pregunta: str | None = None  # T08: si duda, pregunta; con pregunta no se hace ninguna acción
    engano: str | None = None  # T17: avisa un engaño (el texto puede ser ""); con engaño no se hace nada más
    # T15: la pregunta de `confirmar "..."` y el lugar (en `acciones`) de la acción que espera el Sí.
    confirmacion: str | None = None
    confirmar_antes: int | None = None

    @property
    def tiene_ordenes(self) -> bool:
        return bool(self.mensajes) or bool(self.marcas) or bool(self.marcas_elemento) or self.listo or bool(self.acciones) or bool(self.pregunta) or self.engano is not None


def interpretar(texto: str) -> Respuesta:
    """Separa las líneas reconocidas de las que no."""
    respuesta = Respuesta()
    for cruda in texto.splitlines():
        linea = cruda.strip()
        if not linea:
            continue
        if m := _MENSAJE.match(linea):
            contenido = m.group(1).strip()
            if contenido:
                respuesta.mensajes.append(contenido)
            else:
                respuesta.descartadas.append(linea)
        elif _LISTO.match(linea):
            respuesta.listo = True
        elif m := _RECUADRO.match(linea):
            x, y, ancho, alto = (_numero(g) for g in m.groups()[:4])
            if ancho > 0 and alto > 0:
                respuesta.marcas.append(Marca.recuadro(x, y, ancho, alto, (m.group(5) or "").strip()))
            else:
                respuesta.descartadas.append(linea)
        elif m := _CIRCULO.match(linea):
            x, y, radio = (_numero(g) for g in m.groups()[:3])
            if radio > 0:
                respuesta.marcas.append(Marca.circulo(x, y, radio, (m.group(4) or "").strip()))
            else:
                respuesta.descartadas.append(linea)
        elif m := _MARCA_ELEMENTO.match(linea):
            respuesta.marcas_elemento.append((int(m.group(1)), (m.group(2) or "").strip()))
        elif m := _FLECHA.match(linea):
            x1, y1, x2, y2 = (_numero(g) for g in m.groups()[:4])
            respuesta.marcas.append(Marca.flecha(x1, y1, x2, y2, (m.group(5) or "").strip()))
        elif m := _PASO.match(linea):
            numero = int(m.group(1))
            if numero > 0:
                x, y = _numero(m.group(2)), _numero(m.group(3))
                respuesta.marcas.append(Marca.paso(numero, x, y, (m.group(4) or "").strip()))
            else:
                respuesta.descartadas.append(linea)
        elif m := _ABRIR.match(linea):
            objetivo = m.group(1).strip()
            if objetivo:
                respuesta.acciones.append(Accion("abrir", objetivo))
            else:
                respuesta.descartadas.append(linea)
        elif m := _BUSCAR.match(linea):
            objetivo = m.group(1).strip()
            # T10: una sola búsqueda por respuesta; más pestañas confunden.
            if objetivo and not any(a.tipo == "buscar" for a in respuesta.acciones):
                respuesta.acciones.append(Accion("buscar", objetivo))
            else:
                respuesta.descartadas.append(linea)
        elif m := _CLIC.match(linea):
            objetivo = f"#{m.group(2)}" if m.group(2) else f"{m.group(3)} {m.group(4)}"
            # T12: un solo clic por respuesta: después del clic la pantalla ya es otra.
            if not any(a.tipo in ("clic", "doble", "derecho") for a in respuesta.acciones):
                respuesta.acciones.append(Accion(m.group(1), objetivo))
            else:
                respuesta.descartadas.append(linea)
        elif (m := _CONFIRMAR.match(linea)) and m.group(1).strip() and respuesta.confirmacion is None:  # T15
            respuesta.confirmacion = m.group(1).strip()
            respuesta.confirmar_antes = len(respuesta.acciones)
        elif m := _ESCRIBIR.match(linea):  # T13: uno por respuesta; el texto no puede venir vacío
            if m.group(2).strip() and not any(a.tipo == "escribir" for a in respuesta.acciones):
                respuesta.acciones.append(Accion("escribir", f"#{m.group(1)}", m.group(2)))
            else:
                respuesta.descartadas.append(f"escribir #{m.group(1)} (repetido o vacío)")
        elif m := _DESPLAZAR.match(linea):  # T13: uno por respuesta
            if not any(a.tipo in ("bajar", "subir") for a in respuesta.acciones):
                respuesta.acciones.append(Accion(m.group(1), ""))
            else:
                respuesta.descartadas.append(linea)
        elif m := _SONIDO.match(linea):  # uno por respuesta
            if not any(a.tipo == "sonido" for a in respuesta.acciones):
                respuesta.acciones.append(Accion("sonido", m.group(1)))
            else:
                respuesta.descartadas.append(linea)
        elif m := _ATAJO.match(linea):  # T13: uno por respuesta; si no está en la lista, lo rechaza el ejecutor
            if m.group(1).strip() and not any(a.tipo == "atajo" for a in respuesta.acciones):
                respuesta.acciones.append(Accion("atajo", m.group(1).strip()))
            else:
                respuesta.descartadas.append(linea)
        elif (m := _PREGUNTA.match(linea)) and m.group(1).strip() and respuesta.pregunta is None:
            respuesta.pregunta = m.group(1).strip()
        elif m := _ENGANO.match(unicodedata.normalize("NFC", linea)):  # T17
            motivo = m.group(1).strip().lstrip(":").strip().strip('"').strip()
            respuesta.engano = " ".join(filter(None, [respuesta.engano, motivo]))
        else:
            respuesta.descartadas.append(linea)
    _sin_acciones_si_pregunta(respuesta)
    _solo_aviso_si_engano(respuesta)  # T17
    _acotar_confirmacion(respuesta)  # T15
    for linea in respuesta.descartadas:
        # H09: solo el tipo de línea y el largo; nunca el texto (puede ser un mensaje privado).
        log.warning("Línea descartada de la respuesta: %s", tipo_de_linea(linea))
    _acotar_marcas(respuesta)
    return respuesta


def tipo_de_linea(linea: str) -> str:
    """Para el registro: la primera palabra (si es una palabra corta) y el largo, sin el contenido."""
    primera = (str(linea).strip().split(maxsplit=1) or [""])[0]
    if not re.fullmatch(r"[A-Za-zÁÉÍÓÚáéíóúñÑ]{1,12}", primera):
        primera = "?"
    return f"{primera.lower()} ({len(str(linea))} caracteres)"


def _sin_acciones_si_pregunta(respuesta: Respuesta) -> None:
    """T08: si el modelo duda y pregunta, en esa respuesta no se hace nada; se espera."""
    if respuesta.pregunta is None or not respuesta.acciones:
        return
    for accion in respuesta.acciones:
        respuesta.descartadas.append(f"{accion.tipo} {accion.objetivo!r} (vino con una pregunta)")
    respuesta.acciones = []


def _solo_aviso_si_engano(respuesta: Respuesta) -> None:
    """T17: si el modelo avisa un engaño, de esa respuesta solo queda el aviso.

    Se descartan TODAS las acciones, las marcas, la pregunta y los mensajes (un mensaje
    podría repetir lo que dice el engaño, como un número para llamar). El aviso que ve la
    persona lo arma el asistente (`enganos.texto_del_aviso`).
    """
    if respuesta.engano is None:
        return
    for accion in respuesta.acciones:
        respuesta.descartadas.append(f"{accion.tipo} {accion.objetivo!r} (vino con un aviso de engaño)")
    marcas = len(respuesta.marcas) + len(respuesta.marcas_elemento)
    if marcas:
        respuesta.descartadas.append(f"{marcas} marcas (vinieron con un aviso de engaño)")
    if respuesta.pregunta:
        respuesta.descartadas.append("pregunta (vino con un aviso de engaño)")
    if respuesta.mensajes:
        respuesta.descartadas.append(f"{len(respuesta.mensajes)} mensajes (vinieron con un aviso de engaño)")
    respuesta.acciones = []
    respuesta.marcas = []
    respuesta.marcas_elemento = []
    respuesta.pregunta = None
    respuesta.mensajes = []


def _acotar_confirmacion(respuesta: Respuesta) -> None:
    """T15: `confirmar` vale para la acción que le sigue, y nada se hace después de ella.

    - Sin acción después (o con pregunta o engaño, que ya sacaron las acciones): se descarta.
    - Las acciones que vengan después de la confirmada se descartan: dependen del Sí.
    """
    if respuesta.confirmacion is None:
        return
    indice = respuesta.confirmar_antes
    if indice is None or indice >= len(respuesta.acciones):
        respuesta.descartadas.append("confirmar (sin una acción después)")
        respuesta.confirmacion = None
        respuesta.confirmar_antes = None
        return
    for accion in respuesta.acciones[indice + 1 :]:
        respuesta.descartadas.append(f"{accion.tipo} {accion.objetivo!r} (después de una confirmación)")
    respuesta.acciones = respuesta.acciones[: indice + 1]


def _acotar_marcas(respuesta: Respuesta) -> None:
    """T05: pocas marcas a la vez y etiquetas cortas. Lo que sobra se anota."""
    quedan, sobran = limitar_marcas(respuesta.marcas)
    for marca in sobran:
        log.warning("Marca descartada por haber demasiadas: %r", marca)
    cortas = []
    for marca in quedan:
        etiqueta = recortar_etiqueta(marca.etiqueta)
        if etiqueta != marca.etiqueta:
            log.info("Etiqueta recortada: %r -> %r", marca.etiqueta, etiqueta)
            marca = replace(marca, etiqueta=etiqueta)
        cortas.append(marca)
    respuesta.marcas = cortas


def texto_para_mostrar(texto: str) -> str:
    """Lo que se le muestra a la persona a partir de la respuesta cruda.

    Si no vino ninguna línea válida, se muestra el texto crudo.
    """
    return texto_de(interpretar(texto), texto)


def texto_de(respuesta: Respuesta, texto: str) -> str:
    """Como `texto_para_mostrar`, con la respuesta ya interpretada."""
    if respuesta.engano is not None:  # T17: sin el contacto; `pedido.atender_pedido` lo agrega
        return enganos.texto_del_aviso(respuesta.engano, None)
    if respuesta.pregunta:  # T08: la pregunta va al final, después de los mensajes
        return "\n".join([*respuesta.mensajes, respuesta.pregunta])
    if respuesta.mensajes:
        return "\n".join(respuesta.mensajes)
    if respuesta.marcas:
        return textos.MIRA_LA_MARCA
    if respuesta.acciones or respuesta.listo:
        return textos.LISTO
    crudo = texto.strip()
    return crudo if crudo else textos.FALLA
