import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

from gauchada.configuracion import LARGO_MAXIMO_NOTAS, Configuracion, cargar, guardar
from gauchada.estado_claude import Estado, ResultadoEstado
from gauchada.panel_familiar import GestoDelFamiliar, PanelDelFamiliar


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def apretar(widget, tipo, boton=Qt.RightButton):
    evento = QMouseEvent(tipo, QPointF(5, 5), QPointF(5, 5), boton, boton, Qt.NoModifier)
    QCoreApplication.sendEvent(widget, evento)


def esperar(condicion, ms=2000):
    for _ in range(ms // 10):
        if condicion():
            return
        QTest.qWait(10)
    raise AssertionError("no se cumplió a tiempo")


# Gesto


def test_gesto_mantenido_abre(app):
    widget = QWidget()
    gesto = GestoDelFamiliar(widget, duracion_ms=50)
    cumplidos = []
    gesto.cumplido.connect(lambda: cumplidos.append(1))
    apretar(widget, QEvent.MouseButtonPress)
    QTest.qWait(150)
    assert cumplidos == [1]


def test_gesto_soltado_antes_no_abre(app):
    widget = QWidget()
    gesto = GestoDelFamiliar(widget, duracion_ms=100)
    cumplidos = []
    gesto.cumplido.connect(lambda: cumplidos.append(1))
    apretar(widget, QEvent.MouseButtonPress)
    QTest.qWait(20)
    apretar(widget, QEvent.MouseButtonRelease)
    QTest.qWait(200)
    assert cumplidos == []


def test_clic_izquierdo_no_arranca_el_gesto(app):
    widget = QWidget()
    gesto = GestoDelFamiliar(widget, duracion_ms=50)
    apretar(widget, QEvent.MouseButtonPress, Qt.LeftButton)
    assert not gesto.en_curso


def test_gesto_dura_tres_segundos_por_defecto(app):
    widget = QWidget()
    gesto = GestoDelFamiliar(widget)
    assert gesto._temporizador.interval() == 3000


# Panel


def panel(tmp_path, estado=Estado.LISTO, probar=lambda: True, cerrar=None):
    return PanelDelFamiliar(
        ruta=tmp_path / "c.json",
        comprobar=lambda: ResultadoEstado(estado, "2.1.332 (Claude Code)"),
        probar=probar,
        cerrar_gauchada=cerrar or (lambda: None),
    )


def test_panel_carga_y_guarda(app, tmp_path):
    guardar(Configuracion("nota vieja", "Ana", "123"), tmp_path / "c.json")
    p = panel(tmp_path)
    assert p.notas.toPlainText() == "nota vieja"
    assert p.nombre.text() == "Ana"
    p.notas.setPlainText("Los clientes se llaman por WhatsApp.")
    p.telefono.setText("11 5555-1234")
    p.guardar()
    assert cargar(tmp_path / "c.json") == Configuracion("Los clientes se llaman por WhatsApp.", "Ana", "11 5555-1234")
    assert p.aviso_guardado.text() == "Guardado."


def test_panel_recorta_notas_largas(app, tmp_path):
    p = panel(tmp_path)
    p.notas.setPlainText("x" * (LARGO_MAXIMO_NOTAS + 10))
    assert "#b00020" in p.contador.styleSheet()
    p.guardar()
    assert len(cargar(tmp_path / "c.json").notas) == LARGO_MAXIMO_NOTAS
    assert "se cortaron" in p.aviso_guardado.text()


@pytest.mark.parametrize("estado", list(Estado))
def test_panel_muestra_el_estado(app, tmp_path, estado):
    p = panel(tmp_path, estado=estado)
    p.comprobar_estado()
    esperar(lambda: p.boton_comprobar.isEnabled())
    assert p.texto_estado.text().startswith(
        {
            Estado.LISTO: "Claude Code está instalado y con la sesión iniciada",
            Estado.NO_INSTALADO: "Claude Code no está instalado",
            Estado.SIN_SESION: "Claude Code está instalado pero no tiene la sesión",
            Estado.NO_SE_SABE: "No pude comprobar",
        }[estado]
    )
    assert p.boton_probar.isVisibleTo(p) == (estado is Estado.NO_SE_SABE)


def test_panel_probar(app, tmp_path):
    p = panel(tmp_path, probar=lambda: False)
    p.probar_claude()
    esperar(lambda: p.boton_comprobar.isEnabled())
    assert "no contestó" in p.texto_estado.text()


def test_cerrar_gauchada_pregunta_antes(app, tmp_path, monkeypatch):
    cerrados = []
    p = panel(tmp_path, cerrar=lambda: cerrados.append(1))
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.No)
    p.boton_cerrar_gauchada.click()
    assert cerrados == []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    p.boton_cerrar_gauchada.click()
    assert cerrados == [1]
