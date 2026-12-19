"""Atajos sin modelo, memoria de lo pedido recién y la opción de hacer clic."""

from types import SimpleNamespace

from gauchada import atajos, clic, configuracion, memoria
from gauchada.configuracion import Configuracion, guardar
from gauchada.memoria import Memoria
from gauchada.pedido import palabras_de_la_persona


def buscar(nombre):
    catalogo = {"spotify": "Spotify", "calculator": "Calculator", "whatsapp": "WhatsApp"}
    real = catalogo.get(nombre)
    return SimpleNamespace(programa=SimpleNamespace(nombre=real), ventana=None) if real else None


def test_abrime_con_el_nombre_exacto_es_un_atajo():
    for pedido in ("Abrime Spotify", "abrí el WhatsApp.", "Gauchada, abrime spotify por favor".replace(",", "")):
        accion = atajos.abrir_directo(pedido, buscar)
        assert accion is not None and accion.tipo == "abrir", pedido
    assert atajos.abrir_directo("abrime Spotify", buscar).objetivo == "Spotify"


def test_lo_que_no_es_solo_abrir_no_es_atajo():
    for pedido in (
        "abrime la calculadora",  # en esta máquina se llama Calculator: lo resuelve el modelo
        "abrime Spotify y poneme música",
        "poneme algo de Dire Straits",
        "¿dónde está Spotify?",
        "abrime Spotify\nLe preguntaste: ¿cuál?",
        "",
    ):
        assert atajos.abrir_directo(pedido, buscar) is None, pedido
    assert atajos.abrir_directo("abrime Spotify", None) is None


def test_la_memoria_guarda_lo_pedido_y_lo_olvida_con_el_tiempo():
    reloj = [0.0]
    m = Memoria(ahora=lambda: reloj[0])
    assert m.agregar("hola") == "hola"
    m.guardar("abrime Spotify", ["abrir Spotify: abierto"])
    texto = m.agregar("poneme algo de Dire Straits")
    assert texto.startswith("poneme algo de Dire Straits")
    assert 'Pidió: "abrime Spotify" (se abrió Spotify)' in texto
    assert memoria.sin_bloque(texto) == "poneme algo de Dire Straits"
    reloj[0] = memoria.DURA + 1
    assert m.agregar("hola") == "hola"


def test_la_memoria_no_guarda_claves_ni_mas_de_la_cuenta():
    m = Memoria(ahora=lambda: 0.0)
    m.guardar("mi clave es 1234")
    assert m.bloque() == ""
    for n in range(10):
        m.guardar(f"pedido {n}", ["escribir #3: escrito"])
    bloque = m.bloque()
    assert bloque.count("Pidió:") == memoria.MAXIMO and "pedido 9" in bloque and "#3" not in bloque


def test_el_bloque_de_memoria_no_cuenta_como_palabras_de_este_pedido():
    m = Memoria(ahora=lambda: 0.0)
    m.guardar("escribí el código 998877")
    palabras = palabras_de_la_persona(m.agregar("tocá el botón verde"))
    assert "998877" not in palabras and "botón verde" in palabras


def test_el_clic_sigue_apagado_por_defecto_y_se_prende_en_las_opciones(monkeypatch):
    monkeypatch.delenv(clic.VARIABLE, raising=False)
    assert configuracion.cargar().puede_actuar is False
    assert clic.clic_activado() is False
    guardar(Configuracion(puede_actuar=True))
    assert clic.clic_activado() is True
    assert clic.clic_activado({}) is False  # con un entorno a mano, solo vale la variable
