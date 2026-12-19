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
    assert atender_pedido("¿qué tengo abierto?", motor, captura).texto == "Tenés abierto el Bloc de notas."
    assert len(captura.rutas) == 1
    pedido, ruta = motor.llamadas[0]
    assert pedido.splitlines()[0] == "¿qué tengo abierto?" and "Permiso de ahora: NO" in pedido
    assert ruta == captura.rutas[0]
    assert not ruta.exists()
    assert not ruta.parent.exists()


def test_pedido_vacio_no_llama_al_motor():
    motor = MotorDeMentira()
    captura = CapturaFalsa()
    assert atender_pedido("   ", motor, captura).texto == textos.PEDIDO_VACIO
    assert motor.llamadas == []
    assert captura.rutas == []


def test_falla_la_captura():
    motor = MotorDeMentira()
    assert atender_pedido("hola", motor, CapturaFalsa(falla=True)).texto == textos.SIN_CAPTURA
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
        assert atender_pedido("hola", motor, captura).texto == esperado
        assert not captura.rutas[0].parent.exists()


def test_error_inesperado_del_motor():
    class MotorRoto:
        def responder(self, pedido, ruta):
            raise ValueError("algo raro")

    assert atender_pedido("hola", MotorRoto(), CapturaFalsa()).texto == textos.FALLA


def test_respuesta_sin_ordenes_muestra_el_texto_crudo():
    motor = MotorDeMentira("Tenés abierto Chrome.")
    assert atender_pedido("hola", motor, CapturaFalsa()).texto == "Tenés abierto Chrome."


def test_textos_de_error_sin_palabras_tecnicas():
    for texto in (textos.SIN_INTERNET, textos.DEMORA, textos.FALLA, textos.SIN_CAPTURA):
        for palabra in ("error", "API", "timeout", "Claude", "proceso", "JSON"):
            assert palabra.lower() not in texto.lower()


# --- T04: marcas ---

from PIL import Image  # noqa: E402

from gauchada.marcas import Escala, Forma, comentario_de_escala  # noqa: E402


class CapturaDeVerdad:
    """Guarda un JPEG chico como lo haría `sacar_captura`, con la escala adentro."""

    def __call__(self, destino: Path) -> Path:
        Image.new("RGB", (1568, 882)).save(destino, "JPEG", comment=comentario_de_escala(1920, 1080))
        return destino


def test_pedido_con_marca_devuelve_marca_y_escala():
    motor = MotorDeMentira('marca recuadro 10 840 40 40 "Inicio"\nmensaje "Es este botón."\nlisto')
    r = atender_pedido("marcame Inicio", motor, CapturaDeVerdad())
    assert r.texto == "Es este botón."
    assert len(r.marcas) == 1
    assert r.marcas[0].forma is Forma.RECUADRO
    assert r.marcas[0].etiqueta == "Inicio"
    assert r.escala == Escala(1568, 882, 1920, 1080)


def test_solo_marca_muestra_texto_de_marca():
    motor = MotorDeMentira('marca circulo 100 100 20 "Acá"\nlisto')
    r = atender_pedido("marcame", motor, CapturaDeVerdad())
    assert r.texto == textos.MIRA_LA_MARCA
    assert len(r.marcas) == 1


def test_pregunta_sin_marca():
    motor = MotorDeMentira('mensaje "Tenés abierto Chrome."\nlisto')
    r = atender_pedido("¿qué tengo abierto?", motor, CapturaDeVerdad())
    assert r.marcas == []
    assert r.escala is not None


def test_sin_escala_no_hay_marcas():
    # La captura falsa no es una imagen: no se sabe dónde dibujar.
    motor = MotorDeMentira('marca circulo 100 100 20 "Acá"\nmensaje "Mirá."\nlisto')
    r = atender_pedido("marcame", motor, CapturaFalsa())
    assert r.marcas == []
    assert r.texto == "Mirá."
    solo_marca = MotorDeMentira('marca circulo 100 100 20 "Acá"\nlisto')
    assert atender_pedido("marcame", solo_marca, CapturaFalsa()).texto == textos.FALLA


def test_texto_de_marca_sin_palabras_tecnicas():
    for palabra in ("overlay", "capa", "coordenada", "píxel"):
        assert palabra not in textos.MIRA_LA_MARCA.lower()
