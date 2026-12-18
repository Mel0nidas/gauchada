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
