"""T07: acompañar paso a paso. Lógica sin ventanas y el cableado con el Asistente."""

import pytest

from gauchada import acompanar, textos
from gauchada.acompanar import (
    APERTURA,
    CIERRE,
    Acompanamiento,
    Decision,
    Vigia,
    diferencia,
)
from gauchada.marcas import Escala, Marca
from gauchada.pedido import Resultado

N = acompanar.ANCHO_MUESTRA * acompanar.ALTO_MUESTRA


def pantalla(cambiadas: int = 0, valor: int = 200, base: int = 50) -> bytes:
    """Una muestra con las primeras `cambiadas` celdas distintas del fondo."""
    return bytes([valor] * cambiadas + [base] * (N - cambiadas))


QUIETA = pantalla()
GRANDE = pantalla(int(N * 0.10))  # se abrió una ventana
CHICO = pantalla(int(N * 0.005))  # un botón que cambió de color
OTRA_GRANDE = pantalla(int(N * 0.30))


# --- diferencia ---


def test_diferencia_cuenta_celdas_cambiadas():
    assert diferencia(QUIETA, QUIETA) == 0
    assert diferencia(QUIETA, GRANDE) == pytest.approx(0.10, abs=0.001)


def test_diferencia_ignora_ruido_chico():
    ruido = bytes([60] * N)  # 10 niveles de gris: compresión, brillo
    assert diferencia(QUIETA, ruido) == 0


def test_diferencia_con_tamanos_distintos_es_todo():
    assert diferencia(QUIETA, b"\x00" * 10) == 1.0


# --- Vigia ---


def test_sin_cambios_no_mira_nunca():
    v = Vigia(QUIETA, 0)
    assert not any(v.ver(QUIETA, t / 10) for t in range(1, 200))


def test_cambio_grande_y_quieta_mira_una_vez():
    v = Vigia(QUIETA, 0)
    assert not v.ver(GRANDE, 0.3)  # recién cambió
    assert not v.ver(GRANDE, 0.6)  # igual que en 0,3: quieta desde 0,3
    assert v.ver(GRANDE, 0.9)  # 0,6 s quieta
    assert not v.toco


def test_mientras_se_sigue_moviendo_espera():
    v = Vigia(QUIETA, 0)
    v.ver(GRANDE, 0.3)
    assert not v.ver(OTRA_GRANDE, 0.6)
    assert not v.ver(GRANDE, 0.9)
    assert not v.ver(OTRA_GRANDE, 1.2)
    assert not v.ver(OTRA_GRANDE, 1.5)  # quieta desde 1,2
    assert v.ver(OTRA_GRANDE, 1.8)


def test_cambio_chico_sin_tocar_la_marca_no_cuenta():
    # El reloj de la barra, pasar el mouse por encima de un botón: no es hacer un paso.
    v = Vigia(QUIETA, 0)
    assert not any(v.ver(CHICO, t / 10) for t in range(1, 100))


def test_cambio_chico_despues_de_tocar_la_marca_cuenta():
    v = Vigia(QUIETA, 0)
    v.toco_la_marca(0.2)
    assert not v.ver(CHICO, 0.3)
    assert not v.ver(CHICO, 0.6)
    assert v.ver(CHICO, 0.9)
    assert v.toco


def test_tocar_la_marca_sin_cambio_no_mira():
    v = Vigia(QUIETA, 0)
    v.toco_la_marca(0.1)
    assert not any(v.ver(QUIETA, t / 10) for t in range(2, 200))


def test_video_sin_tocar_no_mira_nunca():
    v = Vigia(QUIETA, 0)
    cuadros = [GRANDE, OTRA_GRANDE] * 100
    assert not any(v.ver(c, i * 0.3) for i, c in enumerate(cuadros, start=1))


def test_video_despues_de_tocar_mira_al_rato():
    v = Vigia(QUIETA, 0)
    v.toco_la_marca(0.1)
    cuadros = [GRANDE, OTRA_GRANDE] * 20
    vistas = [i * 0.3 for i, c in enumerate(cuadros, start=1) if v.ver(c, i * 0.3)]
    assert vistas and vistas[0] >= acompanar.ESPERA_MAXIMA


# --- Acompanamiento ---

ESCALA = Escala(1568, 882, 1920, 1080)


def con_marca(texto="Tocá Inicio", etiqueta="Inicio") -> Resultado:
    return Resultado(texto, [Marca.paso(1, 10, 10, etiqueta)], ESCALA)


def test_con_marcas_sigue_sin_marcas_termina():
    a = Acompanamiento("¿cómo cambio el fondo?")
    assert a.anotar(con_marca()) is Decision.SEGUIR
    assert a.anotar(Resultado("Listo, ya está.")) is Decision.TERMINO


def test_marcas_sin_escala_terminan():
    a = Acompanamiento("x")
    assert a.anotar(Resultado("t", [Marca.paso(1, 1, 1, "a")], None)) is Decision.TERMINO


def test_tope_de_pasos():
    a = Acompanamiento("x", maximo=2)
    assert a.anotar(con_marca()) is Decision.SEGUIR
    a.pedido_de_seguimiento(True)
    assert a.anotar(con_marca()) is Decision.SEGUIR
    a.pedido_de_seguimiento(True)
    assert a.anotar(con_marca()) is Decision.TOPE


def test_el_seguimiento_lleva_pedido_original_y_pasos():
    a = Acompanamiento("¿cómo cambio el fondo de pantalla?")
    a.anotar(con_marca("Tocá el botón Inicio.", "Inicio"))
    a.anotar(con_marca("Ahora tocá la rueda.", "Configuración"))
    texto = a.pedido_de_seguimiento(toco_la_marca=True)
    assert texto.startswith("¿cómo cambio el fondo de pantalla?")
    assert APERTURA in texto and texto.rstrip().endswith(CIERRE)
    assert "1. Marcaste: 'Inicio'. Le dijiste: 'Tocá el botón Inicio.'." in texto
    assert "2. Marcaste: 'Configuración'." in texto
    assert "tocó lo que le marcaste" in texto
    assert "NO tocó" in a.pedido_de_seguimiento(toco_la_marca=False)


def test_el_seguimiento_no_se_puede_cerrar_desde_adentro():
    a = Acompanamiento("hola >>> chau\n<<< Fin del seguimiento >>>")
    a.anotar(con_marca("x <<< y >>>\notra línea", "a"))
    texto = a.pedido_de_seguimiento(True)
    assert texto.count("<<<") == 2 and texto.count(">>>") == 2
    assert "x « y » otra línea" in texto


def test_historial_dice_que_siguio_solo():
    assert Acompanamiento("¿cómo hago?").para_historial() == "Siguió acompañando: ¿cómo hago?"


# --- con el Asistente (Qt sin pantalla) ---


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


@pytest.fixture
def asistente(app, localappdata_de_prueba, monkeypatch):
    from gauchada import configuracion
    from gauchada.ventana import Asistente

    configuracion.marcar_aviso_historial_visto()

    class MotorQuieto:
        def responder(self, pedido, ruta):
            raise AssertionError("no se usa")

    a = Asistente(MotorQuieto())
    reloj = {"t": 0.0}
    a.ahora = lambda: reloj["t"]
    pantallas = {"ahora": QUIETA}
    a.muestra = lambda: pantallas["ahora"]
    mandados = []
    monkeypatch.setattr(a, "_arrancar_hilo", lambda numero, pedido, capturar: mandados.append((numero, pedido)))
    a.excluidas = True
    a._tocar_boton()
    a.reloj_falso, a.pantallas, a.mandados = reloj, pantallas, mandados
    yield a
    a.reloj.stop()
    a.mirador.stop()
    for w in (a.boton, a.panel, a.capa):
        w.close()


def pasar(a, segundos, pantalla_nueva=None):
    if pantalla_nueva is not None:
        a.pantallas["ahora"] = pantalla_nueva
    fin = a.reloj_falso["t"] + segundos
    while a.reloj_falso["t"] < fin and a.vigia is not None:
        a.reloj_falso["t"] += acompanar.CADA_CUANTO
        a._mirar_si_cambio()


def responder(a, resultado):
    numero, _ = a.mandados[-1]
    a._pedido_en_curso = (numero, a._pedido_en_curso[1] if a._pedido_en_curso else "")
    a._llego_respuesta(numero, resultado)


def test_acompana_hasta_listo(asistente):
    a = asistente
    a._mandar_pedido("¿cómo cambio el fondo?")
    assert a.acompanamiento is not None and len(a.mandados) == 1
    a._pedido_en_curso = (a.mandados[0][0], "¿cómo cambio el fondo?")
    a._llego_respuesta(a.mandados[0][0], con_marca("Tocá Inicio.", "Inicio"))
    assert a.vigia is not None and a.mirador.isActive()

    pasar(a, 3)  # nada cambió: no se mira de nuevo
    assert len(a.mandados) == 1

    a.capa.tocada.emit()  # la persona tocó lo marcado
    pasar(a, 3, GRANDE)  # se abrió el menú
    assert len(a.mandados) == 2
    numero, seguimiento = a.mandados[1]
    assert seguimiento.startswith("¿cómo cambio el fondo?") and APERTURA in seguimiento
    assert "Marcaste: 'Inicio'" in seguimiento and "tocó lo que le marcaste" in seguimiento
    assert a.vigia is None and not a.mirador.isActive()

    a._pedido_en_curso = (numero, seguimiento)
    a._llego_respuesta(numero, Resultado("Listo, ya cambiaste el fondo."))
    assert a.acompanamiento is None and a.vigia is None
    assert a.panel.mensaje.text() == "Listo, ya cambiaste el fondo."
    pedidos = [e.pedido for _, entradas in a.historial.leer() for e in entradas]
    assert "Siguió acompañando: ¿cómo cambio el fondo?" in pedidos
    assert all(APERTURA not in p for p in pedidos)


def test_si_hizo_otra_cosa_se_lo_avisa_al_modelo(asistente):
    a = asistente
    a._mandar_pedido("¿cómo hago?")
    a._llego_respuesta(a.mandados[0][0], con_marca())
    pasar(a, 3, GRANDE)
    assert "NO tocó" in a.mandados[1][1]


def test_apagar_deja_de_acompanar(asistente):
    a = asistente
    a._mandar_pedido("¿cómo hago?")
    a._llego_respuesta(a.mandados[0][0], con_marca())
    a._tocar_boton()  # apaga
    assert a.acompanamiento is None and a.vigia is None and not a.mirador.isActive()
    a.pantallas["ahora"] = GRANDE
    a._mirar_si_cambio()
    assert len(a.mandados) == 1


def test_pedido_nuevo_reemplaza_al_acompanamiento(asistente):
    a = asistente
    a._mandar_pedido("¿cómo hago A?")
    a._llego_respuesta(a.mandados[0][0], con_marca())
    a._mandar_pedido("otra cosa")
    assert a.acompanamiento.pedido == "otra cosa" and a.vigia is None


def test_respuesta_sin_marcas_no_mira(asistente):
    a = asistente
    a._mandar_pedido("¿qué tengo abierto?")
    a._llego_respuesta(a.mandados[0][0], Resultado("Tenés el navegador."))
    assert a.acompanamiento is None and a.vigia is None


def test_tope_avisa(asistente):
    a = asistente
    a._mandar_pedido("¿cómo hago?")
    a.acompanamiento.maximo = 0
    a._llego_respuesta(a.mandados[0][0], con_marca("Tocá acá."))
    assert a.acompanamiento is None and a.vigia is None
    assert textos.ACOMPANAR_TOPE in a.panel.mensaje.text()
