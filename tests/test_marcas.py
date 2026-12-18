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


# --- T05: flecha, paso, etiquetas sin pisarse, clic sobre la marca ---

from gauchada.marcas import (  # noqa: E402
    RADIO_PASO,
    ZONA_PUNTA,
    DetectorDeClics,
    MarcaEnPantalla,
    PedidoDeEtiqueta,
    alargar_flecha,
    cabeza_de_flecha,
    insignia_de_paso,
    limitar_marcas,
    marca_tocada,
    mover,
    recortar_etiqueta,
    se_pisan,
    ubicar_etiquetas,
)


def test_paso_se_convierte_con_zoom():
    escala = Escala(1568, 882, 1920, 1080)
    pantalla = pantalla_logica(1920, 1080, 1.25)
    m = a_pantalla(Marca.paso(2, 784, 441, "Acá"), escala, pantalla)
    assert m.forma is Forma.PASO and m.numero == 2 and m.etiqueta == "Acá"
    assert m.rect.centro == pytest.approx((768, 432))
    assert m.rect.ancho == 2 * RADIO_PASO


def test_flecha_se_convierte_punta_y_cola():
    escala = Escala(1000, 500, 1000, 500)
    pantalla = Rect(0, 0, 2000, 1000)  # zoom: todo por 2
    m = a_pantalla(Marca.flecha(100, 100, 300, 200), escala, pantalla)
    assert m.forma is Forma.FLECHA
    assert m.rect.centro == pytest.approx((600, 400))  # la punta
    assert m.rect.ancho == 2 * ZONA_PUNTA
    assert m.desde == pytest.approx((200, 200))


def test_flecha_o_paso_fuera_de_la_captura_se_descarta():
    escala = Escala(100, 100, 100, 100)
    pantalla = Rect(0, 0, 100, 100)
    assert a_pantalla(Marca.paso(1, 150, 50), escala, pantalla) is None
    assert a_pantalla(Marca.flecha(10, 10, 50, 150), escala, pantalla) is None
    # La cola afuera no importa: se mete adentro.
    m = a_pantalla(Marca.flecha(-50, 50, 50, 50), escala, pantalla)
    assert m is not None and m.desde[0] >= 0


def test_flecha_corta_se_alarga_hacia_la_cola():
    limite = Rect(0, 0, 1000, 800)
    assert alargar_flecha((500, 400), (510, 400), 70, limite) == pytest.approx((440, 400))
    # Contra el borde: viene del otro lado.
    assert alargar_flecha((5, 400), (10, 400), 70, limite) == pytest.approx((80, 400))
    # Larga: no se toca.
    assert alargar_flecha((100, 100), (500, 400), 70, limite) == (100, 100)
    # Sin dirección: viene desde el centro de la pantalla.
    cola = alargar_flecha((100, 100), (100, 100), 70, limite)
    assert cola[0] > 100 and cola[1] > 100


def test_cabeza_de_flecha():
    base, izq, der = cabeza_de_flecha((0, 0), (100, 0), 30, 20)
    assert base == pytest.approx((70, 0))
    assert sorted([izq[1], der[1]]) == pytest.approx([-10, 10])
    assert izq[0] == pytest.approx(70)


def test_insignia_del_paso_no_se_sale():
    anillo = Rect(0, 0, 60, 60)
    x, y = insignia_de_paso(anillo, 26, Rect(0, 0, 1000, 800))
    assert (x, y) == (26, 26)
    x, y = insignia_de_paso(Rect(500, 400, 60, 60), 26, Rect(0, 0, 1000, 800))
    assert x < 530 and y < 430  # arriba a la izquierda del centro


def test_limites_de_marcas_y_etiquetas():
    marcas = [Marca.paso(k, k, k) for k in range(1, 7)]
    quedan, sobran = limitar_marcas(marcas)
    assert len(quedan) == 4 and len(sobran) == 2
    assert recortar_etiqueta("uno dos tres cuatro cinco seis") == "uno dos tres cuatro cinco"
    assert recortar_etiqueta("  Inicio ") == "Inicio"


def test_etiquetas_no_se_pisan_ni_se_salen():
    pantalla = Rect(0, 0, 1000, 800)
    # Tres pasos pegados en fila: las etiquetas no pueden ir todas arriba en el mismo lugar.
    pedidos = [PedidoDeEtiqueta(Rect(400 + 40 * i, 400, 60, 60), 180, 44) for i in range(3)]
    lugares = ubicar_etiquetas(pedidos, pantalla)
    for i, a in enumerate(lugares):
        assert 0 <= a.x and a.x + a.ancho <= 1000 and 0 <= a.y and a.y + a.alto <= 800
        for b in lugares[i + 1:]:
            assert not se_pisan(a, b)
    # La primera, como siempre, arriba.
    assert lugares[0].y + lugares[0].alto <= 400


def test_etiqueta_no_tapa_otra_marca():
    pantalla = Rect(0, 0, 1000, 800)
    pedidos = [
        PedidoDeEtiqueta(Rect(400, 400, 60, 60), 120, 44),
        PedidoDeEtiqueta(Rect(400, 330, 60, 60), 120, 44),  # justo arriba de la primera
    ]
    lugares = ubicar_etiquetas(pedidos, pantalla)
    for lugar in lugares:
        for p in pedidos:
            assert not se_pisan(lugar, p.zona)


def test_etiqueta_de_flecha_va_del_lado_de_la_cola():
    pantalla = Rect(0, 0, 1000, 800)
    # Flecha que apunta a la derecha: la etiqueta va a la izquierda de la cola.
    lugar = ubicar_etiquetas([PedidoDeEtiqueta(Rect(500, 400, 0, 0), 100, 40, lejos_de=(700, 400))], pantalla)[0]
    assert lugar.x + lugar.ancho <= 500
    # Apunta hacia arriba: la etiqueta va abajo.
    lugar = ubicar_etiquetas([PedidoDeEtiqueta(Rect(500, 400, 0, 0), 100, 40, lejos_de=(500, 100))], pantalla)[0]
    assert lugar.y >= 400


def test_etiqueta_en_la_esquina_queda_adentro():
    pantalla = Rect(0, 0, 1000, 800)
    lugar = ubicar_etiquetas([PedidoDeEtiqueta(Rect(0, 760, 40, 40), 300, 44)], pantalla)[0]
    assert lugar.x >= 0 and lugar.y + lugar.alto <= 800


def _en_pantalla(m: Marca) -> MarcaEnPantalla:
    return a_pantalla(m, Escala(1000, 800, 1000, 800), Rect(0, 0, 1000, 800))


def test_clic_dentro_o_cerca_de_la_marca():
    marcas = [_en_pantalla(Marca.recuadro(100, 100, 50, 30)), _en_pantalla(Marca.circulo(500, 500, 20))]
    assert marca_tocada(marcas, 120, 110) == 0
    assert marca_tocada(marcas, 100 - 20, 110) == 0  # cerca, dentro de la tolerancia
    assert marca_tocada(marcas, 510, 490) == 1
    assert marca_tocada(marcas, 800, 100) is None


def test_clic_en_la_punta_de_la_flecha_no_en_la_cola():
    marcas = [_en_pantalla(Marca.flecha(100, 100, 400, 300))]
    assert marca_tocada(marcas, 400, 300) == 0
    assert marca_tocada(marcas, 100, 100) is None


def test_clic_en_pasos_pegados_toca_el_mas_cercano():
    marcas = [_en_pantalla(Marca.paso(1, 300, 300)), _en_pantalla(Marca.paso(2, 340, 300))]
    assert marca_tocada(marcas, 305, 300) == 0
    assert marca_tocada(marcas, 338, 302) == 1


def test_mover_corre_la_cola_tambien():
    m = _en_pantalla(Marca.flecha(100, 100, 400, 300))
    corrida = mover(m, -10, 5)
    assert corrida.desde == (m.desde[0] - 10, m.desde[1] + 5)
    assert corrida.rect.x == m.rect.x - 10


def test_detector_de_clics():
    d = DetectorDeClics()
    assert not d.ver(True)  # venía apretado de antes: no cuenta
    assert not d.ver(False)
    assert d.ver(True)
    assert not d.ver(True)  # sigue apretado
    assert not d.ver(False)
    assert d.ver(True)
    d.reiniciar()
    assert not d.ver(True)
