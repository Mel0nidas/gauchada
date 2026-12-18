"""La capa dibuja donde corresponde. Corre sin pantalla (Qt offscreen)."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from gauchada.capa import COLOR_MARCA, Capa  # noqa: E402
from gauchada.marcas import Escala, Marca  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_capa_deja_pasar_los_clics(app):
    capa = Capa()
    assert capa.testAttribute(Qt.WA_TransparentForMouseEvents)
    assert capa.windowFlags() & Qt.WindowTransparentForInput
    assert capa.windowFlags() & Qt.WindowStaysOnTopHint


def test_capa_dibuja_la_marca_en_su_lugar(app):
    capa = Capa()
    capa.preparar()
    g = app.primaryScreen().geometry()
    # Captura del mismo tamaño que la pantalla lógica: coordenadas 1 a 1.
    escala = Escala(g.width(), g.height(), g.width(), g.height())
    capa.mostrar_marcas([Marca.recuadro(200, 200, 100, 60, "Inicio")], escala)
    assert capa.isVisible()
    assert len(capa.marcas) == 1
    imagen = capa.grab().toImage()
    amarillo = imagen.pixelColor(200 - 8, 230)  # borde izquierdo, con el aire de 8
    assert amarillo.name() == COLOR_MARCA
    adentro = imagen.pixelColor(250, 230)
    assert adentro.alpha() == 0  # lo marcado queda a la vista
    capa.borrar()
    assert not capa.isVisible()
    assert capa.marcas == []


def test_sin_marcas_o_sin_escala_no_se_muestra(app):
    capa = Capa()
    capa.mostrar_marcas([], Escala(10, 10, 10, 10))
    assert not capa.isVisible()
    capa.mostrar_marcas([Marca.circulo(5, 5, 2)], None)
    assert not capa.isVisible()


# --- T05 ---


def _escala_1_a_1(app) -> Escala:
    g = app.primaryScreen().geometry()
    return Escala(g.width(), g.height(), g.width(), g.height())


def test_capa_dibuja_flecha_y_pasos(app):
    capa = Capa()
    capa.mostrar_marcas(
        [
            Marca.flecha(100, 400, 300, 300, "Tocá acá"),
            Marca.paso(1, 500, 300, "Inicio"),
            Marca.paso(2, 560, 300, "Configuración"),
        ],
        _escala_1_a_1(app),
    )
    assert [m.forma.value for m in capa.marcas] == ["flecha", "paso", "paso"]
    imagen = capa.grab().toImage()
    # El palo de la flecha pasa por el medio entre la cola y la punta.
    assert imagen.pixelColor(200, 350).name() == COLOR_MARCA
    # El punto del paso queda a la vista (el anillo no lo tapa).
    assert imagen.pixelColor(500, 300).alpha() == 0
    capa.borrar()


def test_clic_sobre_un_paso_borra_solo_ese(app):
    capa = Capa()
    capa.mostrar_marcas([Marca.paso(1, 200, 200), Marca.paso(2, 600, 200)], _escala_1_a_1(app))
    assert not capa.tocar(900, 600)  # lejos: no borra nada
    assert capa.tocar(205, 198)
    assert [m.numero for m in capa.marcas] == [2]
    assert capa.isVisible()
    assert capa.tocar(600, 200)
    assert capa.marcas == []
    assert not capa.isVisible()


def test_sondeo_borra_la_marca_al_apretar_el_boton_encima(app, monkeypatch):
    from PySide6.QtCore import QPoint

    import gauchada.capa as modulo

    capa = Capa()
    capa.mostrar_marcas([Marca.paso(1, 200, 200), Marca.paso(2, 600, 200)], _escala_1_a_1(app))
    estado = {"apretado": False}
    monkeypatch.setattr(modulo, "_boton_principal_apretado", lambda: estado["apretado"])

    class CursorFalso:
        @staticmethod
        def pos():
            return QPoint(capa.x() + 600, capa.y() + 205)

    monkeypatch.setattr(modulo, "QCursor", CursorFalso)
    capa._detector.reiniciar()
    capa._sondear()  # aprende que está suelto
    assert len(capa.marcas) == 2
    estado["apretado"] = True
    capa._sondear()  # se apretó encima del paso 2
    assert [m.numero for m in capa.marcas] == [1]
    capa._sondear()  # sigue apretado: no borra otra
    assert [m.numero for m in capa.marcas] == [1]
    capa.borrar()
