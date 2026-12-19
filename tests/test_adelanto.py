"""Mirar la pantalla por adelantado: se usa solo si la pantalla no cambió."""
from pathlib import Path

from PIL import Image

from gauchada import adelanto
from gauchada.adelanto import Adelanto, misma_pantalla
from gauchada.motor import texto_del_asistente


def foto(color=0, mancha=None):
    img = Image.new("L", adelanto.LADO, color)
    if mancha:
        img.paste(255, mancha)
    return img


class Mundo:
    def __init__(self):
        self.huella = (7, foto())
        self.capturas = 0
        self.lecturas = 0
        self.ahora = 100.0

    def capturar(self, destino: Path) -> Path:
        self.capturas += 1
        destino.write_bytes(f"captura {self.capturas}".encode())
        return destino

    def leer(self, escala):
        self.lecturas += 1
        return [f"elemento de la lectura {self.lecturas}"]

    def armar(self):
        return Adelanto(self.capturar, self.leer, medir=lambda ruta: "escala", huella=lambda: self.huella, reloj=lambda: self.ahora)


def test_misma_pantalla_tolera_un_cambio_chico_y_no_uno_grande():
    assert misma_pantalla((1, foto()), (1, foto(mancha=(0, 0, 3, 3))))  # el reloj que cambia un número
    assert not misma_pantalla((1, foto()), (1, foto(mancha=(0, 0, 30, 30))))  # se abrió un menú
    assert not misma_pantalla((1, foto()), (2, foto()))  # otra ventana adelante
    assert not misma_pantalla(None, (1, foto()))


def test_con_la_pantalla_igual_se_usa_la_mirada_adelantada(tmp_path):
    m = Mundo()
    a = m.armar()
    assert a.adelantar()
    capturar, leer = a.envolver(m.capturar, m.leer)
    ruta = capturar(tmp_path / "p.jpg")
    assert ruta.read_bytes() == b"captura 1" and m.capturas == 1
    assert leer("escala") == ["elemento de la lectura 1"] and m.lecturas == 1


def test_si_la_pantalla_cambio_se_mira_de_nuevo(tmp_path):
    m = Mundo()
    a = m.armar()
    a.adelantar()
    m.huella = (7, foto(mancha=(0, 0, 40, 40)))
    capturar, leer = a.envolver(m.capturar, m.leer)
    assert capturar(tmp_path / "p.jpg").read_bytes() == b"captura 2"
    assert leer("escala") == ["elemento de la lectura 2"]


def test_la_mirada_sirve_para_un_solo_pedido_y_vence(tmp_path):
    m = Mundo()
    a = m.armar()
    a.adelantar()
    capturar, leer = a.envolver(m.capturar, m.leer)
    capturar(tmp_path / "a.jpg"); leer("escala")
    assert capturar(tmp_path / "b.jpg").read_bytes() == b"captura 2"  # la segunda vuelta mira de nuevo
    assert leer("escala") == ["elemento de la lectura 2"]
    a.adelantar()
    m.ahora += adelanto.VIGENCIA + 1
    assert capturar(tmp_path / "c.jpg").read_bytes() == b"captura 4"


def test_soltar_borra_la_captura_guardada(tmp_path):
    m = Mundo()
    a = m.armar()
    a.adelantar()
    carpeta = a._mirada.carpeta
    a.soltar()
    assert not carpeta.exists()
    capturar, _ = a.envolver(m.capturar, m.leer)
    assert capturar(tmp_path / "p.jpg").read_bytes() == b"captura 2"


def test_si_la_pantalla_se_movia_mientras_miraba_no_se_guarda():
    m = Mundo()
    huellas = iter([(7, foto()), (7, foto(mancha=(0, 0, 40, 40)))])
    a = Adelanto(m.capturar, m.leer, medir=lambda r: "e", huella=lambda: next(huellas))
    assert not a.adelantar() and a._mirada is None


def test_texto_del_asistente_toma_la_respuesta_y_no_los_avisos_de_claude():
    bien = '{"type":"assistant","message":{"model":"claude-haiku","content":[{"type":"text","text":"mensaje \\"Hola\\""}]}}'
    assert texto_del_asistente(bien) == 'mensaje "Hola"'
    aviso = '{"type":"assistant","message":{"model":"<synthetic>","content":[{"type":"text","text":"Usage limit reached"}]}}'
    assert texto_del_asistente(aviso) is None
    assert texto_del_asistente('{"type":"assistant","error":"rate_limit","message":{"content":[{"type":"text","text":"x"}]}}') is None
    assert texto_del_asistente('{"type":"system","subtype":"init"}') is None
    assert texto_del_asistente('{"type":"assistant","message":{"content":[{"type":"thinking","thinking":"..."}]}}') is None
    assert texto_del_asistente("no es json") is None


def test_mantener_vuelve_a_mirar_cuando_la_pantalla_cambia():
    m = Mundo()
    a = m.armar()
    vueltas = []

    def dormir(_):
        vueltas.append(m.capturas)
        if len(vueltas) == 2:
            m.huella = (7, foto(mancha=(0, 0, 40, 40)))  # se abrió algo

    a.mantener(lambda: len(vueltas) < 4, dormir=dormir)
    assert vueltas == [1, 1, 2, 2]  # mira al empezar, no repite si está igual, y mira de nuevo al cambiar
