"""Atajos sin modelo: sonido, buscar en internet y la hora. Y la acción de sonido."""
from datetime import datetime

import pytest

from gauchada import atajos, textos
from gauchada.acciones import SONIDO, Accion
from gauchada.respuestas import interpretar

AHORA = lambda: datetime(2026, 12, 19, 16, 5)  # noqa: E731  (sábado)


@pytest.mark.parametrize(
    "pedido, cual",
    [
        ("subí el volumen", "subir"), ("Subime un poco el volumen por favor", "subir"), ("más fuerte", "subir"),
        ("bajá el volumen", "bajar"), ("más bajo", "bajar"), ("silenciá", "silenciar"),
        ("pausá la música", "pausa"), ("poné pausa", "pausa"), ("pará la música", "pausa"), ("dale play", "pausa"),
        ("seguí con la música", "pausa"), ("siguiente tema", "siguiente"), ("pasá de canción", "siguiente"),
        ("la anterior", "anterior"), ("volvé al tema anterior", "anterior"),
    ],
)
def test_pedidos_de_sonido_van_directo(pedido, cual):
    directa = atajos.directo(pedido, None, AHORA)
    assert directa is not None and directa.accion == Accion("sonido", cual)
    assert directa.texto == textos.ATAJO_SONIDO[cual]


@pytest.mark.parametrize(
    "pedido",
    [
        "pará", "seguí", "siguiente", "subí", "bajá un poco", "poné música", "poneme algo de Dire Straits",
        "subí el volumen y abrí Spotify", "pausá la música y mandale un mensaje a Juan", "más", "otra",
        "buscame una receta", "qué hora sale el tren", "mandale la hora a Juan",
    ],
)
def test_lo_que_no_es_claro_va_al_modelo(pedido):
    directa = atajos.directo(pedido, None, AHORA)
    assert directa is None


def test_siguiente_solo_es_ambiguo_y_no_tiene_atajo():
    # "siguiente" suelto puede ser el paso siguiente de una guía: no se toca la música.
    assert atajos.directo("siguiente", None, AHORA) is None
    assert atajos.directo("otra", None, AHORA) is None


def test_buscar_en_internet_usa_las_palabras_de_la_persona():
    directa = atajos.directo("Buscame el horario de la farmacia de turno en internet", None, AHORA)
    assert directa.accion == Accion("buscar", "el horario de la farmacia de turno") and directa.texto == textos.ATAJO_BUSCAR
    assert atajos.directo("buscá la carpeta de fotos", None, AHORA) is None  # sin "en internet" decide el modelo


def test_la_hora_y_el_dia_salen_del_reloj():
    assert atajos.directo("¿Qué hora es?", None, AHORA).texto == "Son las 16:05."
    assert atajos.directo("que dia es hoy", None, AHORA).texto == "Hoy es sábado 19 de diciembre de 2026."
    assert atajos.directo("¿Qué hora es?", None, AHORA).accion is None


def test_el_modelo_puede_pedir_sonido_y_solo_de_la_lista():
    assert interpretar('sonido "pausa"\nmensaje "Listo"\nlisto').acciones == [Accion("sonido", "pausa")]
    assert interpretar('sonido "apagar la compu"\nmensaje "x"').acciones == []
    assert set(SONIDO) == set(textos.ATAJO_SONIDO)


class _Sistema:
    def __init__(self):
        self.mandadas = []

    def teclas(self, teclas):
        self.mandadas.append(teclas)


def _ejecutor(puede=lambda: True):
    import contextlib

    from gauchada.acciones import Ejecutor

    class Escritor:
        sistema = _Sistema()

        def _propio(self, teclas):
            return contextlib.nullcontext()

    return Ejecutor(programas=None, puede_seguir=puede, escritor=Escritor())


def test_la_accion_de_sonido_aprieta_solo_teclas_de_la_lista():
    e = _ejecutor()
    informe = e.ejecutar([Accion("sonido", "siguiente")])
    assert informe.mensaje_de_error is None and e.escritor.sistema.mandadas == [(0xB0,)]
    e = _ejecutor()
    informe = e.ejecutar([Accion("sonido", "enter")])
    assert informe.mensaje_de_error == textos.SONIDO_NO and e.escritor.sistema.mandadas == []


def test_la_accion_de_sonido_respeta_el_freno():
    e = _ejecutor(puede=lambda: False)
    informe = e.ejecutar([Accion("sonido", "subir")])
    assert informe.mensaje_de_error == textos.FRENADO and e.escritor.sistema.mandadas == []


# --- lo que llega dictado ---


def test_abrir_entiende_el_voseo_mal_escrito_y_las_muletillas():
    from gauchada.atajos import abrir_directo

    class Destino:
        class programa:
            nombre = "WhatsApp"

        ventana = None

    buscar = lambda nombre: Destino if nombre == "whatsapp" else None  # noqa: E731
    for dicho in (
        "Quiero que hablas WhatsApp.",
        "Agarré y abrí Whatsapp",
        "Ok, bueno, abrime el WhatsApp por favor",
        "¿Podés abrir WhatsApp?",
        "quiero que me abras whatsapp",
    ):
        accion = abrir_directo(dicho, buscar)
        assert accion is not None and accion.objetivo == "WhatsApp", dicho
    assert abrir_directo("abrí WhatsApp y escribile a Juan", buscar) is None  # eso es más que abrir


def test_abrir_usa_el_nombre_parecido_solo_si_el_exacto_no_esta():
    from gauchada.atajos import abrir_directo

    class Destino:
        class programa:
            nombre = "Google Chrome"

        ventana = None

    assert abrir_directo("abrime chrome", lambda n: None, lambda n: Destino if n == "chrome" else None).objetivo == "Google Chrome"
    assert abrir_directo("abrime chrome", lambda n: None) is None


def test_buscar_parecido_pide_un_solo_candidato():
    from gauchada.programas import Programa, Programas

    def con(*nombres):
        return Programas(leer_catalogo=lambda: [Programa(n, "app", n) for n in nombres], listar=lambda: [], navegador=lambda: ("", ""))

    uno = con("Google Chrome", "WhatsApp", "Spotify")
    assert uno.buscar_parecido("chrome").programa.nombre == "Google Chrome"
    assert uno.buscar_parecido("whatsap").programa.nombre == "WhatsApp"
    assert uno.buscar_parecido("excel") is None
    dos = con("Google Chrome", "Chrome Remote Desktop")
    assert dos.buscar_parecido("chrome") is None
