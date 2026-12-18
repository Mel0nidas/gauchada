"""El modo para personas mayores es una opción: por defecto, el aspecto estándar."""

from gauchada import configuracion, estilo
from gauchada.configuracion import Configuracion, cargar, guardar
from gauchada.motor import PARA_MAYORES, PARA_TODOS, leer_instrucciones
from gauchada.panel_familiar import PanelDelFamiliar


def test_por_defecto_es_el_aspecto_estandar():
    assert Configuracion().modo_mayores is False
    assert estilo.actual() is estilo.ESTANDAR


def test_la_opcion_se_guarda_y_cambia_el_estilo(tmp_path):
    ruta = tmp_path / "c.json"
    guardar(Configuracion(modo_mayores=True), ruta)
    assert cargar(ruta).modo_mayores is True
    guardar(Configuracion(modo_mayores=True))
    assert estilo.actual() is estilo.MAYORES


def test_un_valor_raro_en_el_archivo_no_prende_el_modo(tmp_path):
    ruta = tmp_path / "c.json"
    ruta.write_text('{"modo_mayores": "si"}', encoding="utf-8")
    assert cargar(ruta).modo_mayores is False


def test_el_estandar_es_mas_chico_que_el_de_mayores():
    e, m = estilo.ESTANDAR, estilo.MAYORES
    assert e.letra_mensaje < m.letra_mensaje and e.letra_etiqueta < m.letra_etiqueta
    assert e.alto_si_no < m.alto_si_no and e.escala_pildora < m.escala_pildora


def test_las_instrucciones_solo_hablan_de_persona_mayor_en_ese_modo():
    assert PARA_TODOS in leer_instrucciones() and PARA_MAYORES not in leer_instrucciones()
    guardar(Configuracion(modo_mayores=True))
    assert PARA_MAYORES in leer_instrucciones()


def test_las_reglas_de_seguridad_estan_en_los_dos_modos():
    estandar = leer_instrucciones()
    guardar(Configuracion(modo_mayores=True))
    mayores = leer_instrucciones()
    assert estandar.replace(PARA_TODOS, PARA_MAYORES, 1) == mayores


def test_el_panel_de_opciones_guarda_el_modo(tmp_path):
    from PySide6.QtWidgets import QApplication

    from gauchada.estado_claude import Estado, ResultadoEstado

    _app = QApplication.instance() or QApplication([])
    ruta = tmp_path / "c.json"
    panel = PanelDelFamiliar(
        ruta=ruta,
        comprobar=lambda: ResultadoEstado(Estado.LISTO),
        probar=lambda: True,
        carpeta_historial=tmp_path / "historial",
    )
    assert not panel.modo_mayores.isChecked()
    panel.modo_mayores.setChecked(True)
    panel.guardar()
    assert configuracion.cargar(ruta).modo_mayores is True
    panel.cargar()
    assert panel.modo_mayores.isChecked()
