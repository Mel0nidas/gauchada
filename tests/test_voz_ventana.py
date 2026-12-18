"""T03: la voz en el panel, con un oído de mentira (sin micrófono ni modelo)."""

import pytest
from PySide6.QtWidgets import QApplication

from gauchada import textos
from gauchada.activacion import Activacion, Estado
from gauchada.ventana import PanelDelPedido
from gauchada.voz import EstadoVoz, Evento
from gauchada.voz_ventana import VozDelPanel


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


class OidoDeMentira:
    def __init__(self, estado=EstadoVoz.LISTA, hay_microfono=True):
        self.estado = estado
        self.hay_microfono = hay_microfono
        self.abierto = False
        self.aperturas = 0
        self.al_abrir = None

    def abrir(self):
        if self.estado is not EstadoVoz.LISTA:
            return False
        if not self.hay_microfono:
            self.al_abrir(Evento.SIN_MICROFONO, "")
            return False
        self.aperturas += 1
        self.abierto = True
        return True

    def cerrar(self):
        self.abierto = False


class Reloj:
    def __init__(self):
        self.ahora = 0.0

    def __call__(self):
        return self.ahora


def armar(app, **opciones):
    panel = PanelDelPedido()
    reloj = Reloj()
    activacion = Activacion(reloj=reloj)
    oido = OidoDeMentira(**opciones)
    mandados = []

    def mandar(texto):
        if activacion.empezar_pedido() is not None:
            mandados.append(texto)
            voz.sincronizar()

    voz = VozDelPanel(panel, activacion, mandar, oido=oido)
    oido.al_abrir = voz._atender
    return panel, activacion, oido, voz, mandados, reloj


def activar(panel, activacion, voz):
    activacion.tocar_boton()
    panel.mostrar_mensaje(textos.BIENVENIDA)
    voz.empezo_activacion()


def test_microfono_abierto_solo_escuchando(app):
    panel, activacion, oido, voz, mandados, _ = armar(app)
    voz.sincronizar()
    assert not oido.abierto  # apagado
    activar(panel, activacion, voz)
    assert oido.abierto
    assert panel.mensaje.text() == textos.BIENVENIDA_CON_VOZ
    voz._atender(Evento.ENTENDI, "¿qué programa tengo abierto?")
    assert mandados == ["¿qué programa tengo abierto?"]
    assert activacion.estado is Estado.TRABAJANDO
    assert not oido.abierto  # trabajando: cerrado
    assert voz.aviso.text() == "Entendí: ¿qué programa tengo abierto?"
    assert not voz.aviso.isHidden()
    activacion.llego_respuesta(1)
    voz.sincronizar()
    assert oido.abierto  # escuchando otra vez
    assert voz.aviso.text().startswith("Entendí")  # sigue a la vista junto a la respuesta
    activacion.apagar()
    voz.sincronizar()
    assert not oido.abierto


def test_hablar_cuenta_como_uso(app):
    panel, activacion, oido, voz, _, reloj = armar(app)
    activar(panel, activacion, voz)
    reloj.ahora = 50
    voz._atender(Evento.HABLANDO, "")
    reloj.ahora = 100
    assert not activacion.revisar()  # el minuto empezó de nuevo a los 50
    reloj.ahora = 111
    assert activacion.revisar()


def test_lo_que_llega_tarde_se_descarta(app):
    panel, activacion, oido, voz, mandados, _ = armar(app)
    activar(panel, activacion, voz)
    activacion.apagar()
    voz.sincronizar()
    voz._atender(Evento.ENTENDI, "abrime WhatsApp")
    assert mandados == []


def test_no_entendi_lo_dice_y_sigue_escuchando(app):
    panel, activacion, oido, voz, mandados, _ = armar(app)
    activar(panel, activacion, voz)
    oido.abierto = False  # tras una frase el oído cierra el micrófono
    voz._atender(Evento.NO_ENTENDI, "")
    assert panel.mensaje.text() == textos.NO_TE_ENTENDI
    assert oido.abierto
    assert oido.aperturas == 2
    assert mandados == []


def test_sin_microfono_lo_dice_y_deja_escribir(app):
    panel, activacion, oido, voz, _, _ = armar(app, hay_microfono=False)
    activar(panel, activacion, voz)
    assert voz.aviso.text() == textos.SIN_MICROFONO
    assert panel.caja.isEnabled()
    assert panel.mensaje.text() == textos.BIENVENIDA


@pytest.mark.parametrize(
    "estado, aviso",
    [
        (EstadoVoz.SIN_MODELO, textos.VOZ_SIN_MODELO),
        (EstadoVoz.FALLA, textos.VOZ_FALLA),
        (EstadoVoz.CARGANDO, textos.VOZ_CARGANDO),
    ],
)
def test_sin_voz_lo_dice_y_deja_escribir(app, estado, aviso):
    panel, activacion, oido, voz, _, _ = armar(app, estado=estado)
    activar(panel, activacion, voz)
    assert voz.aviso.text() == aviso
    assert not oido.abierto
    assert panel.caja.isEnabled()


def test_cuando_termina_de_cargar_se_abre_y_se_borra_el_aviso(app):
    panel, activacion, oido, voz, _, _ = armar(app, estado=EstadoVoz.CARGANDO)
    activar(panel, activacion, voz)
    assert voz.aviso.text() == textos.VOZ_CARGANDO
    oido.estado = EstadoVoz.LISTA
    voz.sincronizar()
    assert oido.abierto
    assert voz.aviso.isHidden()


def test_pedido_escrito_borra_el_entendi(app):
    panel, activacion, oido, voz, _, _ = armar(app)
    activar(panel, activacion, voz)
    voz._mostrar_aviso("Entendí: algo")
    voz.pedido_escrito()
    assert voz.aviso.isHidden()


def test_entendi_no_repite_una_clave_dictada(app):
    """T14: el pedido va igual (lo corta `atender_pedido`), pero el panel no muestra la clave."""
    panel, activacion, oido, voz, mandados, _ = armar(app)
    activar(panel, activacion, voz)
    voz._atender(Evento.ENTENDI, "mi clave es 482913")
    assert "482913" not in voz.aviso.text()
    assert voz.aviso.text().startswith("Entendí")
