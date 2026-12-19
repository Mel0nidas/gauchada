"""T11: el freno. Palabras, vigía del mouse, estado y el asistente entero con acciones lentas de mentira.

Nada de esto mueve el mouse de verdad ni abre programas: el mouse y el lanzador son de mentira.
"""

from __future__ import annotations

import threading
import time

import pytest
from PIL import Image
from PySide6.QtWidgets import QApplication

from gauchada import textos
from gauchada.acciones import Accion, Ejecutor
from gauchada.activacion import Activacion, Estado
from gauchada.freno import (
    PALABRAS_DE_FRENO,
    Decision,
    Freno,
    Lectura,
    VigiaDelMouse,
    clasificar,
    es_solo_freno,
    menciona_freno,
    normalizar,
)
from gauchada.programas import Programas, armar_catalogo

# --- las palabras ---

FRENOS = ["pará", "Pará.", "PARÁ", "para", "¡Pará, pará!", "pará che", "Basta", "basta ya", "frená",
          "esperá", "Esperá un momento", "pare por favor", "alto", "stop", "¡No, no, no!", "detenete", "quieto"]


@pytest.mark.parametrize("texto", FRENOS)
def test_un_para_solo_frena_y_no_es_pedido(texto):
    assert es_solo_freno(texto)
    assert clasificar(texto, trabajando=False, frenado=False) is Decision.FRENAR
    assert clasificar(texto, trabajando=False, frenado=True) is Decision.FRENAR
    assert clasificar(texto, trabajando=True, frenado=False) is Decision.FRENAR


@pytest.mark.parametrize("texto", ["abrime algo para escribir", "¿para qué sirve esto?", "abrime el correo"])
def test_un_pedido_con_la_palabra_de_paso_es_pedido(texto):
    assert clasificar(texto, trabajando=False, frenado=False) is Decision.PEDIDO


@pytest.mark.parametrize("texto", ["pará que me equivoqué", "esperá, eso no", "ay no", "PARA PARA"])
def test_trabajando_cualquier_freno_frena(texto):
    assert menciona_freno(texto)
    assert clasificar(texto, trabajando=True, frenado=False) is Decision.FRENAR


@pytest.mark.parametrize("texto", ["abrime el correo", "qué lindo día", "seguí", ""])
def test_trabajando_lo_demas_se_ignora_nunca_es_pedido(texto):
    assert clasificar(texto, trabajando=True, frenado=False) is Decision.IGNORAR


@pytest.mark.parametrize("texto", ["seguí", "Seguí.", "SEGUI", "dale, seguí", "seguí nomás", "continuá", "dale"])
def test_segui_retoma_solo_si_estaba_frenado(texto):
    assert clasificar(texto, trabajando=False, frenado=True) is Decision.SEGUIR
    assert clasificar(texto, trabajando=False, frenado=False) is Decision.PEDIDO


def test_segui_con_otro_pedido_es_pedido_nuevo():
    assert clasificar("seguí con el correo de Juan", trabajando=False, frenado=True) is Decision.PEDIDO


def test_las_palabras_estan_sin_acento_y_en_minuscula():
    for palabra in PALABRAS_DE_FRENO:
        assert normalizar(palabra) == [palabra]


# --- la vigía del mouse, con lecturas de mentira ---


ENTER, LETRA_A, CLIC = 0x0D, 0x41, 0x01


class Raton:
    """Mouse y teclado de mentira: se cambian los valores y la vigía los lee.

    Como en Windows, las "tocadas" se borran al leerlas.
    """

    def __init__(self):
        self.x, self.y = 500, 400
        self.apretadas: set[int] = set()
        self.tocadas: set[int] = set()
        self.falla = False
        self.sin_dato = False

    def tocar(self, tecla):
        """Una tecla o un clic rápido: apretado y soltado entre dos miradas."""
        self.tocadas.add(tecla)

    def leer(self):
        if self.falla:
            raise OSError("no se puede")
        if self.sin_dato:
            return None
        lectura = Lectura(self.x, self.y, frozenset(self.apretadas), frozenset(self.tocadas))
        self.tocadas = set()
        return lectura


class Reloj:
    def __init__(self):
        self.ahora = 0.0

    def __call__(self):
        return self.ahora


def armar_vigia():
    raton, reloj = Raton(), Reloj()
    vigia = VigiaDelMouse(leer=raton.leer)
    vigia.tomar_base()
    return vigia, raton, reloj


def test_quieto_no_es_uso():
    vigia, _, _ = armar_vigia()
    assert vigia.persona_uso() is False
    assert vigia.persona_uso() is False


def test_mover_el_mouse_es_uso():
    vigia, raton, _ = armar_vigia()
    raton.x += 40
    assert vigia.persona_uso() is True


def test_un_temblor_chico_no_es_uso_pero_moverse_de_a_poco_si():
    vigia, raton, _ = armar_vigia()
    raton.x += 3
    raton.y -= 2
    assert vigia.persona_uso() is False
    for _ in range(5):  # de a poquito se va lejos: cuenta desde el principio, no desde la última mirada
        raton.x += 3
        vigia.persona_uso()
    assert vigia.persona_uso() is True


@pytest.mark.parametrize("tecla", [LETRA_A, ENTER, CLIC, 0x02])
def test_una_tecla_o_un_clic_rapido_es_uso(tecla):
    vigia, raton, _ = armar_vigia()
    raton.tocar(tecla)
    assert vigia.persona_uso() is True


def test_una_tecla_o_un_boton_apretado_es_uso():
    vigia, raton, _ = armar_vigia()
    raton.apretadas.add(CLIC)
    assert vigia.persona_uso() is True


def test_lo_apretado_antes_de_empezar_no_cuenta_hasta_que_se_suelta():
    raton = Raton()
    raton.tocar(CLIC)  # el clic en "Mandar", antes de empezar
    raton.apretadas.add(ENTER)  # el Enter todavía apretado al empezar
    vigia = VigiaDelMouse(leer=raton.leer)
    vigia.tomar_base()
    assert vigia.persona_uso() is False
    raton.apretadas.discard(ENTER)  # se suelta el Enter
    assert vigia.persona_uso() is False
    raton.apretadas.add(ENTER)  # y se vuelve a apretar: ahora sí
    assert vigia.persona_uso() is True


def test_si_no_se_puede_mirar_no_se_sabe():
    vigia, raton, _ = armar_vigia()
    raton.sin_dato = True
    assert vigia.persona_uso() is None
    raton.sin_dato = False
    raton.falla = True
    assert vigia.persona_uso() is None


def test_sin_base_no_se_sabe():
    raton = Raton()
    raton.sin_dato = True
    vigia = VigiaDelMouse(leer=raton.leer)
    vigia.tomar_base()
    raton.sin_dato = False
    assert vigia.persona_uso() is None


def test_lo_que_hace_el_asistente_no_cuenta():
    vigia, raton, _ = armar_vigia()
    x, y = raton.x, raton.y
    with vigia.propio():
        raton.x, raton.y = 900, 100  # el asistente movió el cursor...
        raton.tocar(CLIC)  # ...hizo clic...
        assert vigia.persona_uso() is False
        raton.x, raton.y = x, y  # ...y lo devolvió adonde estaba (como clic.py y la ruedita)
    assert vigia.persona_uso() is False
    raton.x += 50
    assert vigia.persona_uso() is True  # después, la persona sí cuenta


def test_la_vigia_de_verdad_solo_lee():
    """En Windows lee el cursor sin moverlo; en otro sistema no puede saber (y no se actúa)."""
    import sys

    from gauchada.freno import leer_windows

    lectura = leer_windows()
    if sys.platform == "win32":
        assert lectura is None or isinstance(lectura, Lectura)
    else:
        assert lectura is None


# --- el estado del freno ---


def armar_freno(vigente=None):
    vigia, raton, reloj = armar_vigia()
    freno = Freno(vigia, vigente=vigente)
    return freno, raton, reloj


def empezar(freno, reloj, numero=1, pedido="abrime la calculadora"):
    freno.empezar(numero, pedido)
    freno.atender_hilo(numero)


def test_un_hilo_que_no_dijo_su_pedido_no_puede_seguir():
    freno, _, reloj = armar_freno()
    freno.empezar(1, "algo")
    assert not freno.puede_seguir()


def test_puede_seguir_si_nadie_toco_nada():
    freno, _, reloj = armar_freno()
    empezar(freno, reloj)
    assert freno.puede_seguir()
    assert freno.puede_seguir()


def test_frenado_se_mantiene_hasta_un_pedido_nuevo():
    freno, _, reloj = armar_freno()
    empezar(freno, reloj)
    assert freno.frenar("voz")
    assert not freno.frenar("voz")  # ya estaba
    for _ in range(5):
        reloj.ahora += 100
        assert not freno.puede_seguir()
        assert freno.frenado
    assert freno.pedido_frenado == "abrime la calculadora"
    empezar(freno, reloj, numero=2, pedido="otro")
    assert not freno.frenado
    assert freno.puede_seguir()


def test_el_mouse_frena_y_queda_frenado_aunque_lo_suelte():
    freno, raton, reloj = armar_freno()
    empezar(freno, reloj)
    raton.x += 100  # mientras Claude piensa, mover el mouse no frena
    assert freno.puede_seguir()  # primera acción: acá se toma la base
    raton.x += 100  # el asistente ya está actuando: ahora sí frena
    assert not freno.puede_seguir()
    assert freno.frenado
    raton.x -= 100  # volvió a donde estaba
    assert not freno.puede_seguir()


def test_sin_poder_vigilar_no_sigue():
    freno, raton, reloj = armar_freno()
    empezar(freno, reloj)
    raton.falla = True
    assert not freno.puede_seguir()
    assert freno.frenado


def test_si_la_vigia_explota_no_sigue():
    class VigiaRota(VigiaDelMouse):
        def persona_uso(self):
            raise RuntimeError("rota")

    freno = Freno(VigiaRota(leer=Raton().leer))
    freno.empezar(1, "x")
    freno.atender_hilo(1)
    assert not freno.puede_seguir()


def test_si_el_pedido_ya_no_vale_no_sigue():
    vale = {"si": True}
    freno, _, reloj = armar_freno(vigente=lambda n: vale["si"])
    empezar(freno, reloj)
    assert freno.puede_seguir()
    vale["si"] = False
    assert not freno.puede_seguir()


def test_el_hilo_de_un_pedido_viejo_no_sigue_aunque_haya_uno_nuevo():
    freno, _, reloj = armar_freno()
    empezar(freno, reloj, numero=1)
    freno.frenar("voz")
    resultado = []
    viejo_listo = threading.Event()
    nuevo_empezado = threading.Event()

    def hilo_viejo():
        freno.atender_hilo(1)
        viejo_listo.set()
        nuevo_empezado.wait(2)
        resultado.append(freno.puede_seguir())

    t = threading.Thread(target=hilo_viejo)
    t.start()
    viejo_listo.wait(2)
    freno.empezar(2, "pedido nuevo")  # el freno se levanta para el pedido nuevo...
    nuevo_empezado.set()
    t.join(2)
    assert resultado == [False]  # ...pero no para el hilo del pedido viejo


def test_frenar_sin_pedido_en_curso_no_deja_nada_para_retomar():
    freno, _, reloj = armar_freno()
    empezar(freno, reloj)
    freno.terminar(1)
    freno.frenar("voz")
    assert freno.frenado
    assert freno.pedido_frenado is None


# --- el ejecutor con acciones lentas de mentira ---

APPS = [
    {"nombre": "Calculadora", "id": "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App"},
    {"nombre": "WhatsApp", "id": "5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App"},
    {"nombre": "Excel", "id": "Microsoft.Office.EXCEL.EXE.15"},
]
TRES = [Accion("abrir", "Calculadora"), Accion("abrir", "WhatsApp"), Accion("abrir", "Excel")]
RESPUESTA_TRES = 'mensaje "Te abro todo"\nabrir "Calculadora"\nabrir "WhatsApp"\nabrir "Excel"\nlisto'


class LanzadorLento:
    """Abre de mentira: anota y se queda esperando hasta que lo suelten."""

    def __init__(self):
        self.lanzados: list[str] = []
        self.empezo = threading.Event()
        self.soltar = threading.Event()

    def __call__(self, programa):
        self.lanzados.append(programa.nombre)
        self.empezo.set()
        if not self.soltar.wait(5):
            raise AssertionError("nadie soltó la acción")


def armar_ejecutor(lanzador):
    programas = Programas(
        leer_catalogo=lambda: armar_catalogo([], APPS),
        listar=lambda: [],
        navegador=lambda: ("", ""),
        existe=lambda h: False,
    )
    return Ejecutor(programas, lanzar=lanzador, traer=lambda h: False)


def correr_en_hilo(freno, ejecutor, numero=1):
    salida = {}

    def trabajar():
        freno.atender_hilo(numero)
        salida["informe"] = ejecutor.ejecutar(TRES)

    t = threading.Thread(target=trabajar)
    t.start()
    return t, salida


@pytest.mark.parametrize("forma", ["voz", "mouse", "teclado", "boton"])
def test_frenar_en_medio_de_una_accion_lenta_no_hace_las_que_quedaban(forma):
    activacion = Activacion()
    activacion.tocar_boton()
    numero = activacion.empezar_pedido()
    vigia, raton, reloj = armar_vigia()
    freno = Freno(vigia, vigente=activacion.vigente)
    freno.empezar(numero, "abrime todo")
    reloj.ahora += 5
    lanzador = LanzadorLento()
    ejecutor = armar_ejecutor(lanzador)
    ejecutor.puede_seguir = freno.puede_seguir
    t, salida = correr_en_hilo(freno, ejecutor, numero)
    assert lanzador.empezo.wait(2)
    if forma == "voz":
        freno.frenar("voz")
    elif forma == "mouse":
        raton.x += 80
    elif forma == "teclado":
        raton.tocar(LETRA_A)
    else:
        activacion.apagar()  # lo que hace tocar el botón activo
    lanzador.soltar.set()
    t.join(5)
    assert lanzador.lanzados == ["Calculadora"]
    informe = salida["informe"]
    assert [e.resultado for e in informe.hechas] == ["abierto", "frenado"]
    assert informe.mensaje_de_error == textos.FRENADO
    assert freno.frenado


def test_tras_frenar_no_hace_nada_hasta_segui():
    vigia, raton, reloj = armar_vigia()
    freno = Freno(vigia)
    freno.empezar(1, "abrime todo")
    freno.frenar("voz")
    lanzador = LanzadorLento()
    lanzador.soltar.set()
    ejecutor = armar_ejecutor(lanzador)
    ejecutor.puede_seguir = freno.puede_seguir
    for _ in range(3):  # aunque se vuelva a intentar, nada
        t, salida = correr_en_hilo(freno, ejecutor, 1)
        t.join(5)
        assert lanzador.lanzados == []
    freno.empezar(2, "abrime todo")  # "seguí" o pedido nuevo
    reloj.ahora += 5
    t, salida = correr_en_hilo(freno, ejecutor, 2)
    t.join(5)
    assert lanzador.lanzados == ["Calculadora", "WhatsApp", "Excel"]


# --- el asistente entero, sin pantalla ---


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


class MotorLento:
    """Motor de mentira: anota el pedido, espera a que lo suelten y devuelve tres acciones."""

    def __init__(self):
        self.pedidos: list[str] = []
        self.soltar = threading.Event()
        self.cancelado = threading.Event()
        self.terminados = 0

    def responder(self, pedido, ruta):
        self.pedidos.append(pedido)
        self.soltar.wait(5)
        self.terminados += 1
        return RESPUESTA_TRES

    def cancelar(self):
        self.cancelado.set()


def esperar(app, condicion, tiempo=5.0):
    fin = time.monotonic() + tiempo
    while time.monotonic() < fin:
        app.processEvents()
        if condicion():
            return True
        time.sleep(0.01)
    app.processEvents()
    return condicion()


@pytest.fixture
def asistente(app, monkeypatch):
    from gauchada import ventana

    def captura_de_mentira(destino):
        Image.new("RGB", (64, 48), "white").save(destino)
        return destino

    terminados = []
    atender_real = ventana.atender_pedido

    def atender_y_avisar(*args, **kwargs):
        try:
            return atender_real(*args, **kwargs)
        finally:
            terminados.append(True)

    monkeypatch.setattr(ventana, "sacar_captura", captura_de_mentira)
    monkeypatch.setattr(ventana, "leer_pantalla", lambda escala: [])
    monkeypatch.setattr(ventana, "atender_pedido", atender_y_avisar)
    raton, reloj = Raton(), Reloj()
    reloj.ahora = 100.0
    vigia = VigiaDelMouse(leer=raton.leer)
    motor = MotorLento()
    lanzador = LanzadorLento()
    a = ventana.Asistente(motor, armar_ejecutor(lanzador), vigia=vigia)
    a.excluidas = True
    a._aviso_visto = True
    a._tocar_boton()

    class Cosas:
        pass

    c = Cosas()
    c.a, c.motor, c.lanzador, c.raton, c.reloj, c.terminados = a, motor, lanzador, raton, reloj, terminados
    yield c
    motor.soltar.set()
    lanzador.soltar.set()
    a.vigilancia.stop()
    a.reloj.stop()
    esperar(app, lambda: len(terminados) >= len(motor.pedidos), 3)


def mandar(c, pedido="abrime la calculadora, whatsapp y excel"):
    c.a._mandar_pedido(pedido)


def test_asistente_para_por_voz_mientras_piensa(app, asistente):
    c = asistente
    mandar(c)
    assert c.a.activacion.estado is Estado.TRABAJANDO
    assert esperar(app, lambda: len(c.motor.pedidos) == 1)
    c.a._oir_trabajando("¡Pará!")
    assert c.a.activacion.estado is Estado.ESCUCHANDO
    assert c.a.panel.mensaje.text() == textos.FRENADO
    assert c.motor.cancelado.is_set()
    c.motor.soltar.set()  # aunque el motor conteste igual...
    c.lanzador.soltar.set()
    assert esperar(app, lambda: c.terminados)
    assert c.lanzador.lanzados == []  # ...no se hace ninguna acción
    assert c.a.panel.mensaje.text() == textos.FRENADO
    assert c.a.freno.frenado


@pytest.mark.parametrize("forma", ["voz", "mouse", "boton"])
def test_asistente_frena_en_medio_de_las_acciones(app, asistente, forma):
    c = asistente
    c.motor.soltar.set()
    mandar(c)
    assert c.lanzador.empezo.wait(5)  # está abriendo la primera, lento
    if forma == "voz":
        c.a._oir_trabajando("pará, pará")
    elif forma == "mouse":
        c.raton.x += 200
    else:
        c.a._tocar_boton()
    c.lanzador.soltar.set()
    assert esperar(app, lambda: c.terminados)
    esperar(app, lambda: False, 0.2)
    assert c.lanzador.lanzados == ["Calculadora"]
    assert c.a.freno.frenado
    if forma == "boton":
        assert c.a.activacion.estado is Estado.APAGADO
    else:
        assert c.a.activacion.estado is Estado.ESCUCHANDO
        assert c.a.panel.mensaje.text() == textos.FRENADO


def test_asistente_el_mouse_no_frena_mientras_piensa(app, asistente):
    """Mientras Claude piensa la persona puede mover el mouse: no se frena ni se cancela."""
    c = asistente
    mandar(c)
    assert esperar(app, lambda: len(c.motor.pedidos) == 1)
    c.raton.x += 200
    assert not esperar(app, lambda: c.a.activacion.estado is Estado.ESCUCHANDO, 0.5)
    assert not c.a.freno.frenado
    c.motor.soltar.set()
    c.lanzador.soltar.set()
    assert esperar(app, lambda: c.terminados)


def test_asistente_tras_frenar_espera_y_con_segui_retoma(app, asistente):
    c = asistente
    mandar(c, "necesito hacer una cuenta con la calculadora")
    assert esperar(app, lambda: len(c.motor.pedidos) == 1)
    c.a._oir_trabajando("pará")
    c.motor.soltar.set()
    c.lanzador.soltar.set()
    assert esperar(app, lambda: c.terminados)
    # Pasa el tiempo y no retoma solo.
    c.reloj.ahora += 30
    esperar(app, lambda: False, 0.3)
    assert c.a.freno.frenado
    assert len(c.motor.pedidos) == 1
    assert c.lanzador.lanzados == []
    # Lo que se escribe o dice mientras está frenado y no es "seguí" es un pedido nuevo; "seguí" retoma.
    mandar(c, "Seguí")
    assert c.a.activacion.estado is Estado.TRABAJANDO
    assert not c.a.freno.frenado
    assert esperar(app, lambda: len(c.terminados) == 2)
    assert c.motor.pedidos[1].startswith("necesito hacer una cuenta con la calculadora")
    assert "frené" in c.motor.pedidos[1]
    assert c.lanzador.lanzados == ["Calculadora", "WhatsApp", "Excel"]


def test_asistente_un_para_escuchando_no_se_manda(app, asistente):
    c = asistente
    mandar(c, "Pará")
    assert c.motor.pedidos == []
    assert c.a.activacion.estado is Estado.ESCUCHANDO
    assert c.a.panel.mensaje.text() == textos.FRENADO
    mandar(c, "seguí")  # no había nada cortado: no se manda nada
    assert c.motor.pedidos == []
    assert not c.a.freno.frenado
    assert c.a.panel.mensaje.text() == textos.BIENVENIDA


def test_asistente_lo_que_oye_trabajando_no_es_pedido(app, asistente):
    c = asistente
    mandar(c)
    assert esperar(app, lambda: len(c.motor.pedidos) == 1)
    c.a._oir_trabajando("abrime el correo")
    assert c.a.activacion.estado is Estado.TRABAJANDO
    esperar(app, lambda: False, 0.1)
    assert len(c.motor.pedidos) == 1
    assert not c.a.freno.frenado


def test_asistente_sin_poder_vigilar_el_mouse_no_actua(app, asistente):
    c = asistente
    c.raton.sin_dato = True
    c.motor.soltar.set()
    c.lanzador.soltar.set()
    mandar(c)
    assert esperar(app, lambda: c.terminados)
    esperar(app, lambda: False, 0.1)
    assert c.lanzador.lanzados == []
    assert c.a.panel.mensaje.text() == textos.FRENADO


# --- la voz mientras trabaja ---


def test_voz_mientras_trabaja_solo_oye_para_frenar(app):
    from gauchada.ventana import PanelDelPedido
    from gauchada.voz import EstadoVoz, Evento
    from gauchada.voz_ventana import VozDelPanel

    class Oido:
        estado = EstadoVoz.LISTA
        abierto = False

        def abrir(self):
            self.abierto = True
            return True

        cierres = 0

        def cerrar(self):
            self.cierres += 1
            self.abierto = False

    panel, activacion, oido = PanelDelPedido(), Activacion(), Oido()
    mandados, oidos = [], []

    def mandar(texto):
        if activacion.empezar_pedido() is not None:
            mandados.append(texto)
            voz.sincronizar()

    voz = VozDelPanel(panel, activacion, mandar, oido=oido, oir_trabajando=oidos.append)
    activacion.tocar_boton()
    voz.empezo_activacion()
    assert oido.abierto
    voz._atender(Evento.ENTENDI, "abrime el correo")
    assert mandados == ["abrime el correo"]
    assert activacion.estado is Estado.TRABAJANDO
    assert oido.abierto  # trabajando: sigue atento a un "pará"
    oido.abierto = False  # tras una frase el oído cierra el micrófono
    voz._atender(Evento.ENTENDI, "abrime WhatsApp")
    assert mandados == ["abrime el correo"]  # nunca es un pedido nuevo
    assert oidos == ["abrime WhatsApp"]
    assert oido.abierto  # y vuelve a escuchar
    oido.abierto = False
    voz._atender(Evento.NO_ENTENDI, "")
    assert oido.abierto
    # Llega la respuesta: lo que se venía oyendo trabajando se descarta y se escucha de cero.
    cierres = oido.cierres
    activacion.llego_respuesta(1)
    voz.sincronizar()
    assert oido.cierres == cierres + 1
    assert oido.abierto
    activacion.apagar()
    voz.sincronizar()
    assert not oido.abierto  # fuera de la activación, cerrado
