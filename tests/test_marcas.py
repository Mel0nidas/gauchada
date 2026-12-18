import pytest
from PIL import Image

from gauchada.captura import LADO_MAXIMO
from gauchada.marcas import (
    Escala,
    Forma,
    Marca,
    Rect,
    a_pantalla,
    comentario_de_escala,
    agrandar,
    correr_adentro,
    escala_de_imagen,
    leer_comentario_de_escala,
    recortar,
    medir_captura,
    ubicar_etiqueta,
)


def pantalla_logica(ancho_real: int, alto_real: int, zoom: float) -> Rect:
    """Lo que Qt informa como geometría de la pantalla principal con ese zoom de Windows."""
    return Rect(0, 0, ancho_real / zoom, alto_real / zoom)


def test_escala_de_imagen_achica_al_lado_maximo():
    e = escala_de_imagen(1920, 1080, LADO_MAXIMO)
    assert (e.ancho_imagen, e.alto_imagen) == (1568, 882)
    assert e.factor == pytest.approx(1568 / 1920)


def test_escala_de_imagen_no_agranda():
    e = escala_de_imagen(1366, 768, LADO_MAXIMO)
    assert (e.ancho_imagen, e.alto_imagen) == (1366, 768)
    assert e.factor == 1.0


def test_escala_de_imagen_pantalla_vertical():
    e = escala_de_imagen(1080, 1920, LADO_MAXIMO)
    assert (e.ancho_imagen, e.alto_imagen) == (882, 1568)


@pytest.mark.parametrize("zoom", [1.0, 1.25, 1.5])
def test_conversion_con_zoom_de_windows(zoom):
    # Pantalla de 1920x1080 físicos: la captura queda en 1568x882.
    escala = escala_de_imagen(1920, 1080, LADO_MAXIMO)
    pantalla = pantalla_logica(1920, 1080, zoom)
    # Un botón que en la pantalla real ocupa los píxeles físicos 960..1056 x 540..588.
    f = escala.factor
    marca = Marca.recuadro(960 * f, 540 * f, 96 * f, 48 * f, "Botón")
    r = a_pantalla(marca, escala, pantalla)
    assert r is not None
    assert r.forma is Forma.RECUADRO
    assert r.etiqueta == "Botón"
    # En lógicos tiene que ser el físico dividido por el zoom.
    assert r.rect.x == pytest.approx(960 / zoom)
    assert r.rect.y == pytest.approx(540 / zoom)
    assert r.rect.ancho == pytest.approx(96 / zoom)
    assert r.rect.alto == pytest.approx(48 / zoom)


@pytest.mark.parametrize("zoom", [1.0, 1.25, 1.5])
def test_boton_inicio_cae_en_la_barra_de_tareas(zoom):
    # 2560x1440 físicos; barra de tareas de 48 lógicos abajo.
    escala = escala_de_imagen(2560, 1440, LADO_MAXIMO)
    pantalla = pantalla_logica(2560, 1440, zoom)
    barra_y = pantalla.alto - 48
    # Inicio en la captura: abajo, centrado.
    alto_barra_en_captura = 48 * zoom * escala.factor
    marca = Marca.circulo(escala.ancho_imagen / 2, escala.alto_imagen - alto_barra_en_captura / 2, 10, "Inicio")
    r = a_pantalla(marca, escala, pantalla)
    cx, cy = r.rect.centro
    assert cx == pytest.approx(pantalla.ancho / 2)
    assert barra_y <= cy <= pantalla.alto


def test_circulo_se_convierte_en_su_cuadrado():
    escala = Escala(1000, 500, 2000, 1000)
    r = a_pantalla(Marca.circulo(100, 100, 20), escala, Rect(0, 0, 1600, 800))
    assert r.forma is Forma.CIRCULO
    assert (r.rect.x, r.rect.y, r.rect.ancho, r.rect.alto) == pytest.approx((128, 128, 64, 64))


def test_pantalla_que_no_empieza_en_cero():
    escala = Escala(100, 100, 100, 100)
    r = a_pantalla(Marca.recuadro(10, 10, 10, 10), escala, Rect(-50, 20, 100, 100))
    assert (r.rect.x, r.rect.y) == (-40, 30)


def test_marca_que_se_sale_se_recorta():
    escala = Escala(100, 100, 100, 100)
    r = a_pantalla(Marca.recuadro(90, -5, 30, 20), escala, Rect(0, 0, 100, 100))
    assert (r.rect.x, r.rect.y, r.rect.ancho, r.rect.alto) == (90, 0, 10, 15)


def test_marca_fuera_de_la_captura_se_descarta():
    escala = Escala(100, 100, 100, 100)
    assert a_pantalla(Marca.recuadro(200, 10, 30, 20), escala, Rect(0, 0, 100, 100)) is None
    assert a_pantalla(Marca.recuadro(10, 10, 0, 20), escala, Rect(0, 0, 100, 100)) is None


def test_comentario_de_escala_ida_y_vuelta():
    assert leer_comentario_de_escala(comentario_de_escala(2560, 1440)) == (2560, 1440)
    assert leer_comentario_de_escala("otra cosa") is None
    assert leer_comentario_de_escala("gauchada pantalla=axb") is None


def test_medir_captura_lee_la_escala_guardada(tmp_path):
    ruta = tmp_path / "pantalla.jpg"
    Image.new("RGB", (1568, 882)).save(ruta, "JPEG", comment=comentario_de_escala(1920, 1080))
    assert medir_captura(ruta) == Escala(1568, 882, 1920, 1080)


def test_medir_captura_sin_comentario_usa_el_tamano_de_la_imagen(tmp_path):
    ruta = tmp_path / "pantalla.jpg"
    Image.new("RGB", (800, 600)).save(ruta, "JPEG")
    assert medir_captura(ruta) == Escala(800, 600, 800, 600)


def test_etiqueta_va_arriba_si_entra():
    pantalla = Rect(0, 0, 1000, 800)
    lugar = ubicar_etiqueta(Rect(400, 300, 100, 50), 120, 40, pantalla, separacion=8)
    assert (lugar.x, lugar.y) == (390, 252)


def test_etiqueta_va_abajo_si_arriba_no_entra():
    pantalla = Rect(0, 0, 1000, 800)
    lugar = ubicar_etiqueta(Rect(400, 10, 100, 50), 120, 40, pantalla, separacion=8)
    assert lugar.y == 68


def test_etiqueta_no_se_sale_de_la_pantalla():
    pantalla = Rect(0, 0, 1000, 800)
    # Inicio abajo a la izquierda: la etiqueta va arriba y pegada al borde izquierdo.
    lugar = ubicar_etiqueta(Rect(0, 760, 40, 40), 200, 40, pantalla, separacion=8)
    assert lugar.x == 0
    assert lugar.y == 712
    # Marca que ocupa toda la altura: la etiqueta queda adentro y visible.
    lugar = ubicar_etiqueta(Rect(900, 0, 100, 800), 200, 40, pantalla, separacion=8)
    assert lugar.x == 800
    assert 0 <= lugar.y <= 760


def test_agrandar_y_recortar_en_el_borde():
    pantalla = Rect(0, 0, 1000, 800)
    zona = agrandar(Rect(0, 760, 40, 40), 8)
    assert zona == Rect(-8, 752, 56, 56)
    adentro = agrandar(pantalla, -7)
    assert recortar(zona, adentro) == Rect(7, 752, 41, 41)


def test_circulo_en_el_borde_se_corre_sin_volverse_ovalo():
    adentro = Rect(7, 7, 986, 786)
    r = correr_adentro(Rect(300, 760, 60, 60), adentro)
    assert r == Rect(300, 733, 60, 60)
    # Más grande que la pantalla: queda redondo y adentro.
    r = correr_adentro(Rect(-10, -10, 900, 900), adentro)
    assert r.ancho == r.alto == 786
