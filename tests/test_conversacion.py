"""T08: si duda, pregunta. El hilo de la conversación, la orden `pregunta` y el pedido."""

from pathlib import Path

from gauchada import textos
from gauchada.conversacion import MAX_PREGUNTAS, Conversacion
from gauchada.motor import MotorDeMentira
from gauchada.pedido import atender_pedido
from gauchada.respuestas import interpretar, texto_para_mostrar

# --- la orden pregunta ---


def test_pregunta_se_interpreta():
    r = interpretar('pregunta "¿Qué querés que abra?"\nlisto')
    assert r.pregunta == "¿Qué querés que abra?"
    assert r.descartadas == []
    assert r.tiene_ordenes


def test_pregunta_vacia_se_descarta():
    r = interpretar('pregunta ""\nlisto')
    assert r.pregunta is None
    assert r.descartadas == ['pregunta ""']


def test_solo_vale_la_primera_pregunta():
    r = interpretar('pregunta "¿Uno?"\npregunta "¿Dos?"')
    assert r.pregunta == "¿Uno?"
    assert r.descartadas == ['pregunta "¿Dos?"']


def test_con_pregunta_no_se_hace_ninguna_accion():
    r = interpretar('abrir "Calculadora"\npregunta "¿Calculadora o Excel?"\nlisto')
    assert r.acciones == []
    assert len(r.descartadas) == 1 and "Calculadora" in r.descartadas[0]


def test_con_pregunta_las_marcas_quedan():
    r = interpretar('marca circulo 10 10 5 "Juan"\npregunta "¿Este Juan?"')
    assert len(r.marcas) == 1
    assert r.pregunta == "¿Este Juan?"


def test_texto_de_la_pregunta_va_despues_del_mensaje():
    assert texto_para_mostrar('pregunta "¿Cuál?"\nmensaje "Veo dos Juan."') == "Veo dos Juan.\n¿Cuál?"
    assert texto_para_mostrar('pregunta "¿Cuál?"\nlisto') == "¿Cuál?"


# --- el pedido ---


def _captura(destino: Path) -> Path:
    destino.write_bytes(b"jpeg falso")
    return destino


class EjecutorQueAnota:
    def __init__(self):
        self.pedidas = []

    def ejecutar(self, acciones):
        self.pedidas.append(acciones)
        raise AssertionError("con pregunta no se ejecuta nada")


def test_pedido_con_pregunta_no_ejecuta_y_devuelve_la_pregunta():
    motor = MotorDeMentira('abrir "Excel"\npregunta "¿Qué querés que abra?"\nlisto')
    ejecutor = EjecutorQueAnota()
    resultado = atender_pedido("abrime eso", motor, _captura, ejecutor=ejecutor)
    assert resultado.texto == "¿Qué querés que abra?"
    assert resultado.pregunta == "¿Qué querés que abra?"
    assert resultado.acciones == []
    assert ejecutor.pedidas == []


def test_pedido_sin_pregunta_no_trae_pregunta():
    resultado = atender_pedido("hola", MotorDeMentira(), _captura)
    assert resultado.pregunta is None


# --- el hilo ---


def test_pedido_nuevo_va_tal_cual():
    c = Conversacion()
    assert c.armar("  abrime   eso ") == "abrime eso"
    assert not c.esperando_respuesta


def test_la_respuesta_vuelve_con_el_pedido_original_y_la_pregunta():
    c = Conversacion()
    c.armar("abrime eso")
    assert c.llego("¿Qué querés que abra?")
    assert c.esperando_respuesta
    texto = c.armar("la calculadora")
    assert "Pedido original de la persona: abrime eso" in texto
    assert "Le preguntaste: ¿Qué querés que abra?" in texto
    assert "Te contestó: la calculadora" in texto
    assert texto.index("abrime eso") < texto.index("¿Qué querés") < texto.index("la calculadora")
    assert not c.esperando_respuesta


def test_respuesta_sin_pregunta_cierra_el_hilo():
    c = Conversacion()
    c.armar("abrime eso")
    c.llego("¿Qué querés que abra?")
    c.armar("la calculadora")
    assert c.llego(None)
    assert c.armar("¿qué hora es?") == "¿qué hora es?"


def test_dos_preguntas_seguidas_llevan_todo_el_hilo():
    c = Conversacion()
    c.armar("llamá a Juan")
    c.llego("¿Juan Pérez o Juan Gómez?")
    c.armar("el primero")
    c.llego("¿Por WhatsApp o por Skype?")
    texto = c.armar("por WhatsApp")
    assert "llamá a Juan" in texto
    assert "Te contestó: el primero" in texto
    assert "Te contestó: por WhatsApp" in texto


def test_tope_de_preguntas():
    c = Conversacion()
    c.armar("eso")
    for i in range(MAX_PREGUNTAS):
        assert c.llego(f"¿Pregunta {i}?")
        texto = c.armar(f"respuesta {i}")
    assert "no vuelvas a preguntar" in texto
    assert not c.llego("¿Otra más?")
    assert not c.esperando_respuesta
    assert c.armar("pedido nuevo") == "pedido nuevo"


def test_olvidar_al_apagar():
    c = Conversacion()
    c.armar("abrime eso")
    c.llego("¿Qué?")
    c.olvidar()
    assert not c.esperando_respuesta
    assert c.armar("la calculadora") == "la calculadora"


def test_el_hilo_llega_al_motor_entero():
    """De punta a punta con el motor de mentira: pregunta, respuesta, y la acción al final."""
    c = Conversacion()
    motor = MotorDeMentira('pregunta "¿Qué querés que abra?"\nlisto')
    r1 = atender_pedido(c.armar("abrime eso"), motor, _captura)
    assert c.llego(r1.pregunta)
    motor.respuesta = 'mensaje "Listo."\nlisto'
    r2 = atender_pedido(c.armar("la calculadora"), motor, _captura)
    assert c.llego(r2.pregunta)
    segundo = motor.llamadas[1][0]
    assert "abrime eso" in segundo and "¿Qué querés que abra?" in segundo and "la calculadora" in segundo
    assert not c.esperando_respuesta


def test_textos_nuevos_existen():
    assert textos.AYUDA_CAJA_RESPUESTA
    assert textos.NO_TE_ENTENDI_EL_PEDIDO.endswith("?")


def test_instrucciones_explican_la_pregunta():
    instrucciones = (Path(__file__).parent.parent / "src" / "gauchada" / "instrucciones.txt").read_text(encoding="utf-8")
    assert 'pregunta "texto"' in instrucciones
    assert "Conversación de esta activación" in instrucciones
    assert "\ufeff" not in instrucciones[1:]
