from datetime import date, datetime

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from gauchada import configuracion, textos
from gauchada.configuracion import Configuracion, cargar, guardar
from gauchada.estado_claude import Estado, ResultadoEstado
from gauchada.historial import Entrada, Historial
from gauchada.panel_familiar import PanelDelFamiliar
from gauchada.panel_historial import SeccionHistorial, a_html, nombre_del_dia
from gauchada.pedido import Resultado


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_nombre_del_dia():
    hoy = date(2026, 12, 18)
    assert nombre_del_dia(hoy, hoy) == "Hoy, viernes 18 de diciembre de 2026"
    assert nombre_del_dia(date(2026, 12, 17), hoy) == "Ayer, jueves 17 de diciembre de 2026"
    assert nombre_del_dia(date(2026, 12, 1), hoy) == "Martes 1 de diciembre de 2026"


def test_html_escapa_el_texto():
    entrada = Entrada(datetime(2026, 12, 18, 9, 5), "<b>hola</b>", "m", ["Dibujó 1 marca"])
    texto = a_html([(date(2026, 12, 18), [entrada])], hoy=date(2026, 12, 18))
    assert "&lt;b&gt;hola&lt;/b&gt;" in texto
    assert "09:05" in texto and "Dibujó 1 marca" in texto


def test_seccion_muestra_y_borra_con_confirmacion(app, tmp_path, monkeypatch):
    h = Historial(tmp_path / "historial")
    h.anotar("¿cómo abro el correo?", "Tocá el sobre", ["Dibujó 1 marca"])
    seccion = SeccionHistorial(h)
    assert "cómo abro el correo" in seccion.lista.toPlainText()
    assert seccion.boton_borrar.isEnabled()

    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.No)
    seccion.boton_borrar.click()
    assert h.leer()

    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    seccion.boton_borrar.click()
    assert h.leer() == []
    assert "Todavía no hay nada" in seccion.lista.toPlainText()
    assert not seccion.boton_borrar.isEnabled()


def test_panel_del_familiar_tiene_la_pestana(app, tmp_path):
    h = Historial(tmp_path / "historial")
    h.anotar("pedido de prueba", "mensaje", [])
    p = PanelDelFamiliar(
        ruta=tmp_path / "c.json",
        comprobar=lambda: ResultadoEstado(Estado.LISTO),
        probar=lambda: True,
        cerrar_gauchada=lambda: None,
        carpeta_historial=tmp_path / "historial",
    )
    nombres = [p.pestanas.tabText(i) for i in range(p.pestanas.count())]
    assert nombres == ["Ajustes", "Historial"]
    h.anotar("otro pedido", "mensaje", [])
    p.pestanas.setCurrentWidget(p.seccion_historial)  # al entrar se actualiza
    assert "otro pedido" in p.seccion_historial.lista.toPlainText()


def test_guardar_en_el_panel_no_pierde_el_aviso(app, tmp_path):
    ruta = tmp_path / "c.json"
    configuracion.marcar_aviso_historial_visto(ruta)
    p = PanelDelFamiliar(
        ruta=ruta,
        comprobar=lambda: ResultadoEstado(Estado.LISTO),
        probar=lambda: True,
        cerrar_gauchada=lambda: None,
    )
    p.notas.setPlainText("una nota")
    p.guardar()
    assert cargar(ruta) == Configuracion("una nota", "", "", aviso_historial_visto=True)


def test_marca_del_aviso_en_la_configuracion(tmp_path):
    ruta = tmp_path / "c.json"
    guardar(Configuracion("nota", "Ana", "123"), ruta)
    assert not configuracion.aviso_historial_visto(ruta)
    configuracion.marcar_aviso_historial_visto(ruta)
    assert cargar(ruta) == Configuracion("nota", "Ana", "123", aviso_historial_visto=True)


# La ventana de la persona asistida


def test_asistente_avisa_una_vez_y_anota(app, localappdata_de_prueba):
    from gauchada.ventana import Asistente

    class MotorQuieto:
        def responder(self, pedido, ruta):
            raise AssertionError("no se usa")

    a = Asistente(MotorQuieto())
    a._tocar_boton()
    assert a.panel.mensaje.text() == textos.AVISO_HISTORIAL
    assert a.panel.boton_entendido.isVisibleTo(a.panel)
    assert not a.panel.caja.isVisibleTo(a.panel)

    a.panel.boton_entendido.click()
    assert a.panel.mensaje.text() == textos.BIENVENIDA
    assert a.panel.caja.isVisibleTo(a.panel)
    assert configuracion.aviso_historial_visto()

    # Una respuesta que llega con la activación vigente queda en el historial.
    numero = a.activacion.empezar_pedido()
    a._pedido_en_curso = (numero, "¿dónde está el correo?")
    a._llego_respuesta(numero, Resultado("Ahí arriba"))
    [(_, [entrada])] = a.historial.leer()
    assert entrada.pedido == "¿dónde está el correo?"
    assert entrada.acciones == ["Solo mostró un mensaje"]

    # Apagado: el aviso no vuelve y una respuesta descartada no se anota.
    a._tocar_boton()
    a._tocar_boton()
    assert a.panel.mensaje.text() == textos.BIENVENIDA
    numero = a.activacion.empezar_pedido()
    a._pedido_en_curso = (numero, "pedido descartado")
    a._tocar_boton()  # la persona apaga mientras se espera
    a._llego_respuesta(numero, Resultado("tarde"))
    assert len(a.historial.leer()[0][1]) == 1
    a.reloj.stop()
    for w in (a.boton, a.panel, a.capa):
        w.close()
