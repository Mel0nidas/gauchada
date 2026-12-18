from pathlib import Path

import pytest

from gauchada.activacion import (
    ESPERA,
    Activacion,
    Estado,
    FueraDeActivacion,
    MotorVigilado,
    captura_vigilada,
)
from gauchada.motor import ErrorDelMotor, MotorDeMentira
from gauchada.pedido import atender_pedido


class Reloj:
    def __init__(self) -> None:
        self.ahora = 1000.0

    def __call__(self) -> float:
        return self.ahora

    def pasar(self, segundos: float) -> None:
        self.ahora += segundos


@pytest.fixture
def reloj():
    return Reloj()


@pytest.fixture
def act(reloj):
    return Activacion(reloj=reloj)


def test_espera_es_un_minuto():
    assert ESPERA == 60


def test_arranca_apagada(act):
    assert act.estado is Estado.APAGADO
    assert not act.activa
    assert act.segundos_restantes() is None


def test_tocar_activa_y_tocar_de_nuevo_apaga(act):
    assert act.tocar_boton() is False
    assert act.estado is Estado.ESCUCHANDO
    assert act.tocar_boton() is False  # no había pedido que cancelar
    assert act.estado is Estado.APAGADO


def test_se_apaga_sola_al_minuto(act, reloj):
    act.tocar_boton()
    reloj.pasar(59)
    assert act.revisar() is False
    assert act.estado is Estado.ESCUCHANDO
    reloj.pasar(1)
    assert act.revisar() is True
    assert act.estado is Estado.APAGADO
    assert act.revisar() is False  # ya apagada: no avisa dos veces


def test_escribir_reinicia_el_minuto(act, reloj):
    act.tocar_boton()
    reloj.pasar(50)
    act.usar()
    reloj.pasar(50)
    assert act.revisar() is False
    assert act.segundos_restantes() == pytest.approx(10)
    reloj.pasar(10)
    assert act.revisar() is True


def test_el_minuto_no_corre_mientras_trabaja(act, reloj):
    act.tocar_boton()
    numero = act.empezar_pedido()
    assert act.estado is Estado.TRABAJANDO
    reloj.pasar(300)
    assert act.revisar() is False
    assert act.estado is Estado.TRABAJANDO
    assert act.segundos_restantes() is None
    # Al llegar la respuesta vuelve a escuchar con el minuto entero.
    assert act.llego_respuesta(numero) is True
    assert act.estado is Estado.ESCUCHANDO
    assert act.segundos_restantes() == pytest.approx(60)
    reloj.pasar(59)
    assert act.revisar() is False
    reloj.pasar(1)
    assert act.revisar() is True


def test_mandar_reinicia_el_minuto(act, reloj):
    act.tocar_boton()
    reloj.pasar(55)
    numero = act.empezar_pedido()
    act.llego_respuesta(numero)
    reloj.pasar(30)
    assert act.revisar() is False


def test_no_se_manda_nada_apagada(act):
    assert act.empezar_pedido() is None
    assert act.estado is Estado.APAGADO


def test_no_se_mandan_dos_pedidos_a_la_vez(act):
    act.tocar_boton()
    assert act.empezar_pedido() is not None
    assert act.empezar_pedido() is None


def test_tocar_mientras_trabaja_apaga_y_cancela(act):
    act.tocar_boton()
    numero = act.empezar_pedido()
    assert act.vigente(numero)
    assert act.tocar_boton() is True  # había pedido: se cancela
    assert act.estado is Estado.APAGADO
    assert not act.vigente(numero)
    # La respuesta que llega tarde se descarta y no la vuelve a prender.
    assert act.llego_respuesta(numero) is False
    assert act.estado is Estado.APAGADO


def test_respuesta_vieja_no_vale_en_una_activacion_nueva(act):
    act.tocar_boton()
    viejo = act.empezar_pedido()
    act.tocar_boton()  # apaga
    act.tocar_boton()  # activa de nuevo
    nuevo = act.empezar_pedido()
    assert nuevo != viejo
    assert act.llego_respuesta(viejo) is False
    assert act.estado is Estado.TRABAJANDO
    assert act.llego_respuesta(nuevo) is True


def test_vigente_solo_mientras_trabaja(act):
    act.tocar_boton()
    numero = act.empezar_pedido()
    act.llego_respuesta(numero)
    assert not act.vigente(numero)  # ya contestó: no vuelve a mirar


# --- guardas ---


class CapturaFalsa:
    def __init__(self):
        self.rutas = []

    def __call__(self, destino: Path) -> Path:
        destino.write_bytes(b"jpeg falso")
        self.rutas.append(destino)
        return destino


def test_captura_vigilada_no_mira_si_se_apago(act, tmp_path):
    act.tocar_boton()
    numero = act.empezar_pedido()
    captura = CapturaFalsa()
    vigilada = captura_vigilada(act, numero, captura)
    act.apagar()
    with pytest.raises(FueraDeActivacion):
        vigilada(tmp_path / "pantalla.jpg")
    assert captura.rutas == []


def test_captura_vigilada_mira_si_vale(act, tmp_path):
    act.tocar_boton()
    numero = act.empezar_pedido()
    captura = CapturaFalsa()
    assert captura_vigilada(act, numero, captura)(tmp_path / "p.jpg") == tmp_path / "p.jpg"
    assert len(captura.rutas) == 1


def test_motor_vigilado_no_manda_si_se_apago(act):
    act.tocar_boton()
    numero = act.empezar_pedido()
    motor = MotorDeMentira()
    vigilado = MotorVigilado(motor, act, numero)
    act.apagar()
    with pytest.raises(ErrorDelMotor):
        vigilado.responder("hola", Path("x.jpg"))
    assert motor.llamadas == []


def test_pedido_cancelado_entre_captura_y_motor_no_manda_nada(act):
    act.tocar_boton()
    numero = act.empezar_pedido()
    motor = MotorDeMentira()

    def capturar_y_apagar(destino: Path) -> Path:
        destino.write_bytes(b"jpeg")
        act.apagar()  # la persona toca el botón justo después de la captura
        return destino

    atender_pedido("hola", MotorVigilado(motor, act, numero), captura_vigilada(act, numero, capturar_y_apagar))
    assert motor.llamadas == []
