"""Varias pantallas: el asistente trabaja en una, con coordenadas que empiezan en su esquina."""
import pytest

from gauchada import iniciador, pantalla
from gauchada.pantalla import Pantalla

PRINCIPAL = Pantalla("\\\\.\\DISPLAY1", 0, 0, 1920, 1080, True)
IZQUIERDA = Pantalla("\\\\.\\DISPLAY2", -2560, -200, 2560, 1440)


@pytest.fixture
def dos(monkeypatch):
    monkeypatch.setattr(pantalla, "listar", lambda: [PRINCIPAL, IZQUIERDA])
    monkeypatch.setattr(pantalla, "escritorio", lambda: (-2560, -200, 4480, 1440))
    yield
    pantalla.poner(None)


def test_sin_elegir_es_la_principal_y_las_cuentas_no_cambian_nada(dos):
    pantalla.poner(None)
    assert pantalla.activa() == PRINCIPAL
    assert pantalla.a_escritorio(100, 50) == (100, 50) and pantalla.a_local(100, 50) == (100, 50)


def test_en_la_otra_pantalla_las_coordenadas_empiezan_en_su_esquina(dos):
    assert pantalla.elegir(IZQUIERDA.nombre) == IZQUIERDA
    assert pantalla.a_escritorio(0, 0) == (-2560, -200)
    assert pantalla.a_local(-2460, -150) == (100, 50)
    assert pantalla.caja() == (-2560, -200, 0, 1240)
    assert IZQUIERDA.contiene(-1, 0) and not IZQUIERDA.contiene(0, 0)
    assert IZQUIERDA.toca(-10, 0, 300, 300) and not PRINCIPAL.toca(-300, 0, -10, 300)


def test_el_mouse_va_al_punto_en_la_escala_del_escritorio_entero(dos):
    pantalla.elegir(IZQUIERDA.nombre)
    dx, dy, extra = pantalla.movida_absoluta(0, 0)
    assert (dx, dy) == (int(0.5 * 65536 / 4480), int(0.5 * 65536 / 1440)) and extra == pantalla.MOUSEEVENTF_VIRTUALDESK
    pantalla.elegir(PRINCIPAL.nombre)
    dx, _, _ = pantalla.movida_absoluta(0, 0)
    assert dx == int(2560.5 * 65536 / 4480)  # la principal queda a la derecha de la otra


def test_una_pantalla_que_ya_no_esta_vuelve_a_la_principal(dos):
    assert pantalla.elegir("\\\\.\\DISPLAY9") == PRINCIPAL


def test_iniciador_pregunta_solo_con_varias_y_guarda_lo_elegido(dos, monkeypatch, tmp_path):
    from gauchada import configuracion

    monkeypatch.setattr(configuracion, "ruta_por_defecto", lambda: tmp_path / "c.json")
    vistas = []

    def preguntar(pantallas, anterior):
        vistas.append((len(pantallas), anterior))
        return IZQUIERDA

    assert iniciador.elegir_pantalla([], preguntar) == IZQUIERDA
    assert vistas == [(2, PRINCIPAL)] and configuracion.cargar().pantalla == IZQUIERDA.nombre
    iniciador.elegir_pantalla([], lambda ps, anterior: vistas.append(anterior))  # cerró sin elegir: la de antes
    assert vistas[-1] == IZQUIERDA and pantalla.activa() == IZQUIERDA
    assert iniciador.elegir_pantalla(["--pantalla", "1"], preguntar) == PRINCIPAL and len(vistas) == 2  # sin preguntar


def test_iniciador_con_una_sola_pantalla_no_pregunta(monkeypatch):
    monkeypatch.setattr(pantalla, "listar", lambda: [PRINCIPAL])
    assert iniciador.elegir_pantalla([], lambda *a: pytest.fail("no tenía que preguntar")) == PRINCIPAL
    pantalla.poner(None)


def test_si_la_pantalla_elegida_se_apaga_pasa_a_la_principal(dos, monkeypatch):
    pantalla.elegir(IZQUIERDA.nombre)
    monkeypatch.setattr(pantalla, "listar", lambda: [PRINCIPAL])
    monkeypatch.setattr(pantalla, "CADA_CUANTO_REVISAR", 0.0)
    assert pantalla.activa() == PRINCIPAL


def test_si_la_pantalla_cambia_de_tamano_se_usan_las_medidas_nuevas(dos, monkeypatch):
    pantalla.elegir(PRINCIPAL.nombre)
    mas_grande = Pantalla(PRINCIPAL.nombre, 0, 0, 3840, 2160, True)
    monkeypatch.setattr(pantalla, "listar", lambda: [mas_grande])
    monkeypatch.setattr(pantalla, "CADA_CUANTO_REVISAR", 0.0)
    assert pantalla.activa() == mas_grande
