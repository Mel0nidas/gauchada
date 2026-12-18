from pathlib import Path

from gauchada import textos
from gauchada.motor import ErrorDelMotor, MotorDeMentira, TipoDeError
from gauchada.pedido import atender_pedido


class CapturaFalsa:
    def __init__(self, falla=False):
        self.falla = falla
        self.rutas: list[Path] = []

    def __call__(self, destino: Path) -> Path:
        if self.falla:
            raise OSError("sin pantalla")
        destino.write_bytes(b"jpeg falso")
        self.rutas.append(destino)
        return destino


def test_pedido_normal_muestra_el_mensaje_y_borra_la_captura():
    motor = MotorDeMentira('mensaje "Tenés abierto el Bloc de notas."\nlisto')
    captura = CapturaFalsa()
    assert atender_pedido("¿qué tengo abierto?", motor, captura) == "Tenés abierto el Bloc de notas."
    assert len(captura.rutas) == 1
    pedido, ruta = motor.llamadas[0]
    assert pedido == "¿qué tengo abierto?"
    assert ruta == captura.rutas[0]
    assert not ruta.exists()
    assert not ruta.parent.exists()


def test_pedido_vacio_no_llama_al_motor():
    motor = MotorDeMentira()
    captura = CapturaFalsa()
    assert atender_pedido("   ", motor, captura) == textos.PEDIDO_VACIO
    assert motor.llamadas == []
    assert captura.rutas == []


def test_falla_la_captura():
    motor = MotorDeMentira()
    assert atender_pedido("hola", motor, CapturaFalsa(falla=True)) == textos.SIN_CAPTURA
    assert motor.llamadas == []


def test_errores_del_motor_se_traducen():
    casos = {
        TipoDeError.SIN_INTERNET: textos.SIN_INTERNET,
        TipoDeError.DEMORA: textos.DEMORA,
        TipoDeError.FALLA: textos.FALLA,
    }
    for tipo, esperado in casos.items():
        captura = CapturaFalsa()
        motor = MotorDeMentira(error=ErrorDelMotor(tipo))
        assert atender_pedido("hola", motor, captura) == esperado
        assert not captura.rutas[0].parent.exists()


def test_error_inesperado_del_motor():
    class MotorRoto:
        def responder(self, pedido, ruta):
            raise ValueError("algo raro")

    assert atender_pedido("hola", MotorRoto(), CapturaFalsa()) == textos.FALLA


def test_respuesta_sin_ordenes_muestra_el_texto_crudo():
    motor = MotorDeMentira("Tenés abierto Chrome.")
    assert atender_pedido("hola", motor, CapturaFalsa()) == "Tenés abierto Chrome."


def test_textos_de_error_sin_palabras_tecnicas():
    for texto in (textos.SIN_INTERNET, textos.DEMORA, textos.FALLA, textos.SIN_CAPTURA):
        for palabra in ("error", "API", "timeout", "Claude", "proceso", "JSON"):
            assert palabra.lower() not in texto.lower()
