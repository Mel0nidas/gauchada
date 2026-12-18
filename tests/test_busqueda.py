"""T10: buscar en internet. Con un abridor de mentira: no se abre ningún navegador."""

from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from gauchada import busqueda, textos
from gauchada.acciones import Accion, Ejecutor
from gauchada.busqueda import (
    DIRECCION_DE_BUSQUEDA,
    LARGO_MAXIMO,
    abrir_direccion,
    direccion_de_busqueda,
    es_direccion_de_busqueda,
    limpiar_busqueda,
)
from gauchada.motor import MotorDeMentira
from gauchada.pedido import atender_pedido
from gauchada.programas import Programas
from gauchada.respuestas import interpretar, texto_para_mostrar


class Navegador:
    """Anota las direcciones que se le piden abrir, sin abrir nada."""

    def __init__(self, falla=False):
        self.abiertas: list[str] = []
        self.falla = falla

    def __call__(self, direccion: str) -> None:
        if self.falla:
            raise OSError("no anda")
        self.abiertas.append(direccion)


def armar(navegador, puede_seguir=lambda: True):
    programas = Programas(leer_catalogo=lambda: [], listar=lambda: [], navegador=lambda: ("", ""), existe=lambda h: False)
    lanzados = []
    return Ejecutor(
        programas,
        lanzar=lanzados.append,
        traer=lambda h: False,
        puede_seguir=puede_seguir,
        abrir_busqueda=navegador,
    )


def lo_que_se_busca(direccion: str) -> str:
    """Desarma la dirección como lo haría el buscador y devuelve el texto buscado."""
    partes = urlsplit(direccion)
    assert (partes.scheme, partes.netloc, partes.path) == ("https", "www.google.com", "/search")
    assert partes.fragment == ""
    parametros = parse_qs(partes.query, keep_blank_values=True)
    assert list(parametros) == ["q"], "no se agrega ningún otro parámetro"
    assert len(parametros["q"]) == 1
    return parametros["q"][0]


# --- la dirección ---


def test_direccion_simple():
    d = direccion_de_busqueda("horario de la farmacia de turno")
    assert d == DIRECCION_DE_BUSQUEDA + "horario+de+la+farmacia+de+turno"
    assert lo_que_se_busca(d) == "horario de la farmacia de turno"


def test_acentos_y_enie():
    d = direccion_de_busqueda("pronóstico del tiempo en Ñuñoa")
    assert d.isascii()
    assert lo_que_se_busca(d) == "pronóstico del tiempo en Ñuñoa"


PELIGROSOS = [
    'farmacia" & calc.exe',
    "farmacia & del /q C:\\*",
    "a | powershell -c evil",
    "a ; rm -rf /",
    "`calc` $(calc) %COMSPEC%",
    "http://estafa.com",
    "https://estafa.com/login?user=x&pass=y",
    "javascript:alert(1)",
    "file:///C:/Windows/System32/cmd.exe",
    r"C:\Windows\System32\cmd.exe",
    r"\\servidor\carpeta\virus.exe",
    "../../etc/passwd",
    "a&btnI=1",
    "a&q=otra cosa",
    "a#fragmento",
    "a?b=c",
    "a+b=c",
    "100% seguro",
    "comillas 'simples' y \"dobles\"",
    "<script>alert(1)</script>",
    "--incognito --new-window http://estafa.com",
    "línea uno\nlínea dos\r\nlínea tres",
    "tab\there",
    "   espacios   de   más   ",
]


@pytest.mark.parametrize("texto", PELIGROSOS)
def test_lo_peligroso_solo_se_busca_como_texto(texto):
    d = direccion_de_busqueda(texto)
    assert d.startswith(DIRECCION_DE_BUSQUEDA)
    assert es_direccion_de_busqueda(d)
    resto = d[len(DIRECCION_DE_BUSQUEDA):]
    # Nada que pueda cortar la dirección, agregar parámetros o partir argumentos.
    for caracter in ' "\'&|;<>`$#?=/\\:\n\r\t':
        assert caracter not in resto
    # El buscador recibe exactamente el texto (limpio), en un solo parámetro.
    assert lo_que_se_busca(d) == limpiar_busqueda(texto)


def test_saltos_de_linea_y_tabs_quedan_como_espacios():
    assert limpiar_busqueda("línea uno\nlínea dos\r\n\tfin") == "línea uno línea dos fin"


def test_invisibles_y_control_afuera():
    assert limpiar_busqueda("far\u200bmacia\x00 de\u202e turno\x1b") == "farmacia de turno"
    assert limpiar_busqueda("a\u00a0b") == "a b"


@pytest.mark.parametrize("texto", ["", "   ", "\n\t", "\x00\x01", "\u200b"])
def test_nada_para_buscar(texto):
    assert limpiar_busqueda(texto) == ""
    with pytest.raises(ValueError):
        direccion_de_busqueda(texto)


def test_largo_acotado():
    d = direccion_de_busqueda("a " * 500)
    assert len(lo_que_se_busca(d)) <= LARGO_MAXIMO


@pytest.mark.parametrize(
    "direccion",
    [
        "http://www.google.com/search?q=a",
        "https://www.google.com/search?q=a&btnI=1",
        "https://www.google.com/search?q=a b",
        "https://www.google.com/search?q=",
        "https://www.google.com.estafa.com/search?q=a",
        "https://estafa.com",
        r"C:\Windows\System32\cmd.exe",
        "calc.exe",
        "",
        None,
    ],
)
def test_solo_se_abren_direcciones_de_busqueda(direccion):
    assert not es_direccion_de_busqueda(direccion)
    with pytest.raises(ValueError):
        abrir_direccion(direccion)


def test_abrir_direccion_usa_windows_sin_argumentos(monkeypatch):
    abiertas = []
    monkeypatch.setattr(busqueda.sys, "platform", "win32")
    monkeypatch.setattr(busqueda.os, "startfile", lambda *a, **k: abiertas.append((a, k)), raising=False)
    d = direccion_de_busqueda('farmacia" & calc')
    abrir_direccion(d)
    assert abiertas == [((d,), {})]


# --- idioma de respuestas ---


def test_interpreta_buscar():
    r = interpretar('buscar "horario de la farmacia de turno"\nmensaje "Listo."\nlisto')
    assert r.acciones == [Accion("buscar", "horario de la farmacia de turno")]
    assert r.descartadas == []


def test_buscar_mal_escrito_se_descarta():
    r = interpretar('buscar farmacia\nbuscar ""\nbuscá "farmacia"')
    assert r.acciones == []
    assert len(r.descartadas) == 3


def test_una_sola_busqueda_por_respuesta():
    r = interpretar('buscar "uno"\nbuscar "dos"\nlisto')
    assert r.acciones == [Accion("buscar", "uno")]
    assert r.descartadas == ['buscar "dos"']


def test_solo_buscar_muestra_listo():
    assert texto_para_mostrar('buscar "farmacia de turno"') == textos.LISTO


# --- ejecutor ---


def test_busca_en_el_navegador():
    n = Navegador()
    e = armar(n)
    informe = e.ejecutar([Accion("buscar", "farmacia de turno")])
    assert n.abiertas == [DIRECCION_DE_BUSQUEDA + "farmacia+de+turno"]
    assert informe.mensaje_de_error is None and informe.cambio_la_pantalla
    assert e.registro[0].resultado == "buscado"


@pytest.mark.parametrize("texto", PELIGROSOS)
def test_el_ejecutor_solo_abre_busquedas(texto):
    n = Navegador()
    armar(n).ejecutar([Accion("buscar", texto)])
    assert len(n.abiertas) == 1
    assert es_direccion_de_busqueda(n.abiertas[0])
    assert lo_que_se_busca(n.abiertas[0]) == limpiar_busqueda(texto)


def test_busqueda_vacia_no_abre_nada():
    n = Navegador()
    informe = armar(n).ejecutar([Accion("buscar", " \n ")])
    assert n.abiertas == []
    assert informe.mensaje_de_error == textos.NO_PUDE_BUSCAR
    assert not informe.cambio_la_pantalla


def test_si_falla_el_navegador_lo_dice():
    informe = armar(Navegador(falla=True)).ejecutar([Accion("buscar", "farmacia")])
    assert informe.mensaje_de_error == textos.NO_PUDE_BUSCAR
    assert informe.hechas[0].resultado == "fallo"


def test_buscar_consulta_puede_seguir():
    n = Navegador()
    informe = armar(n, puede_seguir=lambda: False).ejecutar([Accion("buscar", "farmacia")])
    assert n.abiertas == []
    assert informe.mensaje_de_error == textos.FRENADO


def test_texto_de_busqueda_sin_palabras_tecnicas():
    for palabra in ("error", "url", "navegador", "google", "dirección"):
        assert palabra not in textos.NO_PUDE_BUSCAR.lower()


# --- de punta a punta con el pedido ---


class CapturaFalsa:
    def __call__(self, destino: Path) -> Path:
        destino.write_bytes(b"jpeg falso")
        return destino


def test_pedido_buscar():
    n = Navegador()
    motor = MotorDeMentira(
        'buscar "horario de la farmacia de turno"\nmensaje "Listo, te abrí la búsqueda."\nlisto'
    )
    r = atender_pedido("buscame el horario de la farmasia de turno", motor, CapturaFalsa(), ejecutor=armar(n))
    assert r.texto == "Listo, te abrí la búsqueda."
    assert [lo_que_se_busca(d) for d in n.abiertas] == ["horario de la farmacia de turno"]
    assert r.acciones == ["buscar horario de la farmacia de turno: buscado"]


def test_pedido_buscar_descarta_las_marcas():
    n = Navegador()
    motor = MotorDeMentira('buscar "farmacia"\nmarca circulo 10 10 5 "acá"\nlisto')
    r = atender_pedido("buscame farmacia", motor, CapturaFalsa(), ejecutor=armar(n))
    assert r.marcas == []
