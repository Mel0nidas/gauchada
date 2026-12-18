"""T13: escribir, desplazarse y atajos. Todo con un Windows de mentira: ningún test aprieta una tecla."""

import contextlib
from pathlib import Path

import pytest

from gauchada import clic, escribir, textos
from gauchada.acciones import Accion, Ejecutor
from gauchada.clic import Clicador, Rechazo
from gauchada.elementos import CAMPO_DE_CONTRASENA, Elemento
from gauchada.escribir import (
    ATAJOS,
    Escritor,
    Foco,
    TecladoWindows,
    es_navegador,
    escritura_activada,
    limpiar_texto,
    normalizar_atajo,
    revisar_foco,
    sigue_igual,
    tramos,
    unidades_utf16,
)
from gauchada.marcas import Escala, comentario_de_escala
from gauchada.motor import MotorDeMentira
from gauchada.pedido import atender_pedido
from gauchada.programas import Programas, armar_catalogo
from gauchada.respuestas import interpretar

ESCALA = Escala(960, 540, 1920, 1080)
MENSAJE = Elemento("campo", "Escribí un mensaje", 400, 900, 800, 50, numero=1)
CLAVE = Elemento(CAMPO_DE_CONTRASENA, "Contraseña", 600, 500, 300, 40, numero=2)
BOTON = Elemento("botón", "Enviar", 1250, 900, 60, 50, numero=3)
DOCUMENTO = Elemento("área de texto", "Text editor", 0, 80, 1900, 800, numero=4)
ELEMENTOS = [MENSAJE, CLAVE, BOTON, DOCUMENTO]
PID = 4242
PROPIO = 999
VENTANA = 777
EDIT, DOCUMENT = 50004, 50030


def foco_de(e: Elemento, **cambios) -> Foco:
    datos = dict(
        tipo_de_control=EDIT if e.tipo != "área de texto" else DOCUMENT,
        nombre=e.nombre,
        x=e.x,
        y=e.y,
        ancho=e.ancho,
        alto=e.alto,
        pid=PID,
        contrasena=e.tipo == CAMPO_DE_CONTRASENA,
        editable=True,
    )
    datos.update(cambios)
    return Foco(**datos)


class WindowsDeMentira:
    """El de clic.py: anota los clics. Nunca toca el mouse de verdad."""

    def __init__(self):
        self.tocados = []
        self.dentro_de_propio = None

    def posicion(self):
        return (1500, 900)

    def boton_apretado(self):
        return False

    def proceso_en(self, x, y):
        return PID

    def procesos_permitidos(self):
        return {PID}

    def propia_en(self, x, y):
        return False

    def tocar(self, x, y, tipo):
        assert self.dentro_de_propio(), "el clic va dentro de accion_propia"
        self.tocados.append((x, y, tipo))


class TecladoDeMentira:
    """Anota lo que se escribiría. Nunca aprieta una tecla de verdad."""

    def __init__(self, focos=None, exe="C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe"):
        # Lo que va devolviendo foco(): una lista (el último se repite) o una función.
        self.focos = focos if focos is not None else [foco_de(MENSAJE)]
        self.exe = exe
        self.escrito = []
        self.teclas_apretadas = []
        self.ruedas = []
        self.traidas = []
        self.activa = VENTANA
        self.dentro_de_propio = None
        self.lecturas = 0
        self.traer_ok = True

    def foco(self):
        self.lecturas += 1
        if callable(self.focos):
            return self.focos(self.lecturas)
        return self.focos[min(self.lecturas, len(self.focos)) - 1]

    def ventana_activa(self):
        return self.activa

    def ventana_de_adelante(self):
        return VENTANA

    def traer_adelante(self, hwnd):
        self.traidas.append(hwnd)
        return self.traer_ok

    def pid_de(self, hwnd):
        return PID

    def ejecutable_de(self, hwnd):
        return self.exe

    def rect(self, hwnd):
        return (100, 50, 1700, 1000)

    def pantalla(self):
        return (1920, 1080)

    def escribir(self, texto, pausa):
        assert self.dentro_de_propio(), "escribir va dentro de accion_propia"
        self.escrito.append(texto)

    def teclas(self, teclas):
        assert self.dentro_de_propio(), "las teclas van dentro de accion_propia"
        self.teclas_apretadas.append(tuple(teclas))

    def rueda(self, x, y, toques):
        assert self.dentro_de_propio(), "la ruedita va dentro de accion_propia"
        self.ruedas.append((x, y, toques))


class Propio:
    def __init__(self):
        self.adentro = 0
        self.veces = 0

    @contextlib.contextmanager
    def __call__(self):
        self.adentro += 1
        self.veces += 1
        try:
            yield
        finally:
            self.adentro -= 1


def armar(activado=True, focos=None, releer=None, **kw):
    ventanas = WindowsDeMentira()
    teclado = TecladoDeMentira(focos, **kw)
    propio = Propio()
    ventanas.dentro_de_propio = teclado.dentro_de_propio = lambda: propio.adentro > 0
    dibujos = []
    c = Clicador(
        sistema=ventanas,
        leer=lambda escala: list(ELEMENTOS if releer is None else releer),
        dibujar=lambda punto, tocando: dibujos.append((punto, tocando)),
        propio=propio,
        dormir=lambda s: None,
        activado=lambda: activado,
    )
    e = Escritor(sistema=teclado, clicador=c, dormir=lambda s: None, activado=lambda: activado, propio_pid=PROPIO)
    e.ventanas, e.teclado, e.propio_, e.dibujos = ventanas, teclado, propio, dibujos
    return e


def siempre():
    return True


def escrito(e) -> str:
    return "".join(e.teclado.escrito)


# --- el texto ---


def test_limpiar_texto_saca_saltos_tabuladores_y_controles():
    assert limpiar_texto("Hola\nJuan") == "Hola Juan"
    assert limpiar_texto("Hola\r\nJuan\r") == "Hola Juan"
    assert limpiar_texto("a\tb") == "a b"
    assert limpiar_texto("a\u2028b\u2029c\x85d") == "a b c d"
    assert limpiar_texto("a\x00b\x1bc\x7fd") == "abcd"
    assert limpiar_texto("al\u202erevés") == "alrevés"  # marcas de dirección escondidas
    assert limpiar_texto("\n\n") == ""
    assert "\n" not in limpiar_texto("uno\n\n\ndos") and "\r" not in limpiar_texto("uno\r\rdos")


def test_limpiar_texto_deja_acentos_signos_y_emojis():
    texto = "¿Cómo andás, Ñandú? ¡Llegó! «sí» – 10 € 😀👍🏽"
    assert limpiar_texto(texto) == texto
    assert limpiar_texto("cafe\u0301") == "café"  # se junta en un solo carácter


def test_tramos_y_unidades():
    assert tramos("Hola Juan", 4) == ["Hola", " Jua", "n"]
    assert "".join(tramos("x" * 23)) == "x" * 23
    assert unidades_utf16("á") == [0xE1]
    assert unidades_utf16("😀") == [0xD83D, 0xDE00]  # los emojis van en dos partes


# --- los atajos ---


@pytest.mark.parametrize(
    "pedido,clave",
    [
        ("ctrl+c", "ctrl+c"),
        ("Ctrl + C", "ctrl+c"),
        ("CONTROL+V", "ctrl+v"),
        ("ctrl-z", "ctrl+z"),
        ("c+ctrl", "ctrl+c"),
        ("copiar", "ctrl+c"),
        ("pegar", "ctrl+v"),
        ("deshacer", "ctrl+z"),
        ("cerrar pestaña", "ctrl+w"),
        ("ctrl+w", "ctrl+w"),
    ],
)
def test_atajos_permitidos(pedido, clave):
    assert normalizar_atajo(pedido) == clave


@pytest.mark.parametrize(
    "pedido",
    [
        "enter", "Enter", "intro", "return", "ctrl+enter", "shift+enter", "alt+enter", "tab", "escape",
        "alt+f4", "ctrl+f4", "ctrl+s", "ctrl+p", "ctrl+a", "ctrl+x", "ctrl+y", "ctrl+shift+w", "ctrl+q",
        "delete", "supr", "win+r", "win", "ctrl+alt+supr", "f5", "ctrl+c+v", "ctrl+", "+c", "", "c",
        "copiar y pegar",
    ],
)
def test_todo_lo_demas_se_rechaza(pedido):
    assert normalizar_atajo(pedido) is None


def test_la_lista_es_cerrada_y_ninguna_tecla_es_enter_ni_tab():
    assert set(ATAJOS) == {"ctrl+c", "ctrl+v", "ctrl+z", "ctrl+w"}
    for atajo in ATAJOS.values():
        assert not {0x0D, 0x09, 0x1B, 0x12, 0x5B, 0x2E} & set(atajo.teclas)  # Enter, Tab, Esc, Alt, Win, Supr
        assert atajo.teclas[0] == escribir.VK_CONTROL and len(atajo.teclas) == 2


def test_es_navegador_por_el_ejecutable():
    assert es_navegador("C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe")
    assert es_navegador("c:/x/MSEDGE.EXE")
    assert not es_navegador("C:\\Windows\\notepad.exe")
    assert not es_navegador("")
    assert not es_navegador(None)


# --- el foco ---


def test_revisar_foco():
    assert revisar_foco(MENSAJE, foco_de(MENSAJE), PROPIO) is None
    assert revisar_foco(MENSAJE, foco_de(MENSAJE, x=MENSAJE.x + 3), PROPIO) is None  # redondeos
    assert revisar_foco(MENSAJE, None, PROPIO) is Rechazo.CAMBIO
    assert revisar_foco(MENSAJE, foco_de(MENSAJE, contrasena=True), PROPIO) is Rechazo.CONTRASENA
    assert revisar_foco(MENSAJE, foco_de(MENSAJE, pid=PROPIO), PROPIO) is Rechazo.PROPIA
    assert revisar_foco(MENSAJE, foco_de(MENSAJE, editable=False), PROPIO) is Rechazo.SIN_ELEMENTO
    assert revisar_foco(MENSAJE, foco_de(MENSAJE, nombre="Buscar"), PROPIO) is Rechazo.CAMBIO
    assert revisar_foco(MENSAJE, foco_de(MENSAJE, y=300), PROPIO) is Rechazo.CAMBIO
    assert revisar_foco(MENSAJE, foco_de(BOTON, tipo_de_control=50000), PROPIO) is Rechazo.SIN_ELEMENTO


def test_revisar_foco_acepta_el_campo_de_adentro_de_una_lista_desplegable():
    lista = Elemento("lista desplegable", "Ciudad", 100, 100, 300, 40, numero=9)
    adentro = Foco(EDIT, "", 104, 104, 260, 32, PID, False, True)
    assert revisar_foco(lista, adentro, PROPIO) is None
    afuera = Foco(EDIT, "", 104, 400, 260, 32, PID, False, True)
    assert revisar_foco(lista, afuera, PROPIO) is Rechazo.CAMBIO


def test_una_pagina_web_entera_no_es_para_escribir():
    """El documento de una página web es de solo lectura: ahí las letras serían atajos de la página."""
    pagina = Foco(DOCUMENT, "Correo", 0, 80, 1900, 900, PID, False, editable=False)
    assert revisar_foco(DOCUMENTO, pagina, PROPIO) is Rechazo.SIN_ELEMENTO


def test_sigue_igual():
    inicial = foco_de(MENSAJE)
    assert sigue_igual(inicial, foco_de(MENSAJE), PROPIO) is None
    assert sigue_igual(inicial, foco_de(MENSAJE, y=850, alto=100), PROPIO) is None  # el campo creció
    assert sigue_igual(inicial, None, PROPIO) is Rechazo.CAMBIO
    assert sigue_igual(inicial, foco_de(MENSAJE, contrasena=True), PROPIO) is Rechazo.CONTRASENA
    assert sigue_igual(inicial, foco_de(MENSAJE, pid=PROPIO), PROPIO) is Rechazo.PROPIA
    assert sigue_igual(inicial, foco_de(MENSAJE, pid=1), PROPIO) is Rechazo.CAMBIO
    assert sigue_igual(inicial, foco_de(MENSAJE, nombre="Otro"), PROPIO) is Rechazo.CAMBIO
    assert sigue_igual(inicial, foco_de(MENSAJE, y=100), PROPIO) is Rechazo.CAMBIO
    assert sigue_igual(inicial, foco_de(MENSAJE, editable=False), PROPIO) is Rechazo.CAMBIO


# --- apagado por defecto: no sale ninguna tecla ---


def test_apagado_por_defecto_es_el_mismo_interruptor_del_clic(monkeypatch):
    monkeypatch.delenv("GAUCHADA_CLIC", raising=False)
    assert not escritura_activada()
    assert not escritura_activada({"GAUCHADA_CLIC": "si"})
    assert escritura_activada({"GAUCHADA_CLIC": "1"})


def _sin_teclas(e):
    t = e.teclado
    return t.escrito == [] and t.teclas_apretadas == [] and t.ruedas == [] and e.ventanas.tocados == []


def test_apagado_escribir_no_toca_nada_y_marca_el_campo():
    e = armar(activado=False)
    hecho = e.escribir("#1", "Hola Juan", ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "apagado"
    assert hecho.texto == textos.ESCRIBIR_APAGADO.format(texto="Hola Juan")
    assert hecho.marca is not None and hecho.marca.etiqueta == textos.ETIQUETA_ESCRIBIR
    assert (hecho.marca.x, hecho.marca.y) == (200, 450)  # justo sobre el campo, en la captura
    assert _sin_teclas(e) and e.teclado.lecturas == 0 and e.propio_.veces == 0 and e.dibujos == []


def test_apagado_bajar_subir_y_atajo_no_mandan_nada():
    e = armar(activado=False)
    assert e.desplazar("bajar", siempre).texto == textos.BAJAR_APAGADO
    assert e.desplazar("subir", siempre).texto == textos.SUBIR_APAGADO
    hecho = e.atajo("ctrl+c", siempre)
    assert hecho.resultado == "apagado" and "Ctrl y C" in hecho.texto and "copiar" in hecho.texto
    assert _sin_teclas(e) and e.teclado.traidas == [] and e.propio_.veces == 0


def test_apagado_con_el_windows_real_no_se_llama_a_windows(monkeypatch):
    monkeypatch.delenv("GAUCHADA_CLIC", raising=False)

    class Explota:
        def __getattr__(self, nombre):
            raise AssertionError(f"apagado no se toca Windows ({nombre})")

    c = Clicador(sistema=Explota(), leer=lambda e: pytest.fail("no relee"), dormir=lambda s: None)
    e = Escritor(sistema=Explota(), clicador=c, dormir=lambda s: None)
    assert e.escribir("#1", "Hola", ELEMENTOS, ESCALA, siempre).resultado == "apagado"
    assert e.desplazar("bajar", siempre).resultado == "apagado"
    assert e.atajo("ctrl+v", siempre).resultado == "apagado"


def test_ejecutor_por_defecto_apagado_no_manda_ninguna_tecla(monkeypatch):
    monkeypatch.delenv("GAUCHADA_CLIC", raising=False)
    mandado = []
    monkeypatch.setattr(escribir, "_mandar", lambda eventos: mandado.append(eventos))
    monkeypatch.setattr(clic, "_mandar_eventos", lambda eventos: mandado.append(eventos))
    for nombre in ("escribir", "teclas", "rueda", "foco", "traer_adelante"):
        monkeypatch.setattr(TecladoWindows, nombre, lambda self, *a, **k: pytest.fail("apagado no se llama"))
    ejecutor = Ejecutor(programas_vacios())
    for accion in (Accion("escribir", "#1", "Hola"), Accion("bajar", ""), Accion("subir", ""), Accion("atajo", "ctrl+c")):
        informe = ejecutor.ejecutar([accion], ELEMENTOS, ESCALA)
        assert informe.hechas[-1].resultado == "apagado"
        assert informe.mensaje_de_error is not None and not informe.cambio_la_pantalla
    # Pegar pregunta antes (H04): tampoco manda ninguna tecla.
    informe = ejecutor.ejecutar([Accion("atajo", "ctrl+v")], ELEMENTOS, ESCALA)
    assert informe.confirmacion is not None and not informe.cambio_la_pantalla
    assert mandado == []


# --- escribir ---


def test_escribe_en_el_campo_de_a_poco_y_dentro_de_propio():
    e = armar()
    hecho = e.escribir("#1", "Hola Juan, llegó en diez minutos ¿sí?", ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "escrito" and hecho.texto is None
    assert escrito(e) == "Hola Juan, llegó en diez minutos ¿sí?"
    assert all(len(t) <= escribir.TRAMO for t in e.teclado.escrito) and len(e.teclado.escrito) > 1
    assert e.ventanas.tocados == [(800, 925, "clic")]  # primero toca el campo
    assert e.teclado.teclas_apretadas == [(escribir.VK_CONTROL, escribir.VK_END)]  # al final de lo que hay
    assert "Hola" not in hecho.detalle  # el detalle (historial) no lleva el texto


def test_el_texto_va_limpio_sin_enter_ni_tab():
    e = armar()
    e.escribir("#1", "Hola\nJuan\t\r\n", ELEMENTOS, ESCALA, siempre)
    assert escrito(e) == "Hola Juan"
    for teclas in e.teclado.teclas_apretadas:
        assert 0x0D not in teclas and 0x09 not in teclas


def test_el_texto_que_parece_una_orden_se_escribe_como_letras():
    e = armar()
    e.escribir("#1", "{ENTER} ctrl+w ^v", ELEMENTOS, ESCALA, siempre)
    assert escrito(e) == "{ENTER} ctrl+w ^v"
    assert e.teclado.teclas_apretadas == [(escribir.VK_CONTROL, escribir.VK_END)]


def test_nunca_en_un_campo_de_contrasena_aunque_este_encendido():
    e = armar()
    hecho = e.escribir("#2", "secreto", ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "contrasena" and hecho.texto == textos.ESCRIBIR_CONTRASENA
    assert hecho.marca is not None
    assert _sin_teclas(e) and e.teclado.lecturas == 0


def test_si_al_tocar_el_foco_queda_en_una_contrasena_no_escribe():
    e = armar(focos=[foco_de(MENSAJE, contrasena=True)])
    hecho = e.escribir("#1", "secreto", ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "contrasena"
    assert e.teclado.escrito == [] and e.teclado.teclas_apretadas == []


def test_si_en_el_medio_el_foco_pasa_a_una_contrasena_para():
    e = armar(focos=lambda n: foco_de(MENSAJE, contrasena=n >= 3))
    hecho = e.escribir("#1", "un texto bastante largo", ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "contrasena"
    assert len(escrito(e)) == escribir.TRAMO  # escribió un tramo y paró


def test_si_el_foco_no_quedo_en_el_campo_no_escribe():
    otro = foco_de(MENSAJE, nombre="Buscar", y=100)
    e = armar(focos=[otro])
    hecho = e.escribir("#1", "Hola", ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "no_escrito" and hecho.texto == textos.ESCRIBIR_NO_PUDE
    assert e.teclado.escrito == [] and e.teclado.teclas_apretadas == []


def test_si_no_se_puede_leer_el_foco_no_escribe():
    e = armar(focos=[None])
    assert e.escribir("#1", "Hola", ELEMENTOS, ESCALA, siempre).resultado == "no_escrito"
    assert e.teclado.escrito == []

    def explota(n):
        raise OSError("UI Automation no contesta")

    e = armar(focos=explota)
    assert e.escribir("#1", "Hola", ELEMENTOS, ESCALA, siempre).resultado == "no_escrito"
    assert e.teclado.escrito == []


def test_si_el_foco_es_del_asistente_no_escribe():
    e = armar(focos=[foco_de(MENSAJE, pid=PROPIO)])
    assert e.escribir("#1", "Hola", ELEMENTOS, ESCALA, siempre).resultado == "no_escrito"
    assert e.teclado.escrito == []


def test_en_una_pagina_web_entera_no_escribe():
    e = armar(focos=[foco_de(DOCUMENTO, editable=False)])
    hecho = e.escribir("#4", "Hola", ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "duda" and e.teclado.escrito == []


def test_si_el_foco_se_va_en_el_medio_para_y_avisa():
    e = armar(focos=lambda n: foco_de(MENSAJE) if n < 4 else foco_de(MENSAJE, nombre="Otro", y=10))
    hecho = e.escribir("#1", "un texto bastante largo", ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "cortado" and hecho.texto == textos.ESCRIBIR_CORTADO
    assert len(escrito(e)) == 2 * escribir.TRAMO


def test_si_cambia_la_ventana_de_adelante_para():
    e = armar()
    original = e.teclado.escribir

    def escribir_y_cambiar(texto, pausa):
        original(texto, pausa)
        e.teclado.activa = 555  # otra ventana pasó adelante

    e.teclado.escribir = escribir_y_cambiar
    hecho = e.escribir("#1", "un texto bastante largo", ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "cortado" and len(escrito(e)) == escribir.TRAMO


def test_solo_en_campos_para_escribir():
    e = armar()
    hecho = e.escribir("#3", "Hola", ELEMENTOS, ESCALA, siempre)  # un botón
    assert hecho.resultado == "duda" and _sin_teclas(e)


def test_solo_por_numero_de_la_lista():
    e = armar()
    assert e.escribir("#77", "Hola", ELEMENTOS, ESCALA, siempre).resultado == "no_encontrado"
    assert e.escribir("800 925", "Hola", ELEMENTOS, ESCALA, siempre).resultado == "no_encontrado"
    assert e.escribir("#1", "Hola", ELEMENTOS, None, siempre).resultado == "no_encontrado"
    assert _sin_teclas(e)


def test_texto_vacio_o_muy_largo_no_se_escribe():
    e = armar()
    assert e.escribir("#1", "\n\t ", ELEMENTOS, ESCALA, siempre).resultado == "fallo"
    hecho = e.escribir("#1", "x" * (escribir.LARGO_MAXIMO + 1), ELEMENTOS, ESCALA, siempre)
    assert hecho.texto == textos.ESCRIBIR_MUY_LARGO
    assert _sin_teclas(e)


def test_si_el_campo_cambio_antes_de_tocarlo_no_toca_ni_escribe():
    e = armar(releer=[BOTON])  # el campo ya no está
    hecho = e.escribir("#1", "Hola", ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "cambio" and _sin_teclas(e)


def test_frenado_entre_tramos():
    e = armar()
    hecho = e.escribir("#1", "x" * 200, ELEMENTOS, ESCALA, lambda: len(e.teclado.escrito) < 2)
    assert hecho.resultado == "frenado" and hecho.texto == textos.FRENADO
    assert len(escrito(e)) == 2 * escribir.TRAMO


def test_frenado_antes_de_tocar_no_escribe():
    e = armar()
    hecho = e.escribir("#1", "Hola", ELEMENTOS, ESCALA, lambda: False)
    assert hecho.resultado == "frenado" and _sin_teclas(e)


def test_con_el_freno_de_verdad_tocar_una_tecla_frena_la_escritura():
    from gauchada.freno import Freno, Lectura, VigiaDelMouse

    estado = {"tocadas": frozenset()}

    def leer():
        lectura = Lectura(1500, 900, frozenset(), estado["tocadas"])
        estado["tocadas"] = frozenset()
        return lectura

    freno = Freno(VigiaDelMouse(leer))
    freno.empezar(1, "escribí")
    freno.atender_hilo(1)
    e = armar()
    e.clicador.propio = freno.accion_propia
    e.teclado.dentro_de_propio = e.ventanas.dentro_de_propio = lambda: freno.vigia._propias > 0
    original = e.teclado.escribir

    def escribir_como_windows(texto, pausa):
        original(texto, pausa)
        estado["tocadas"] = frozenset({0xE7})  # Windows anota las letras propias (VK_PACKET)

    e.teclado.escribir = escribir_como_windows

    def puede_seguir():
        if len(e.teclado.escrito) == 3:
            estado["tocadas"] = frozenset({0x41})  # la persona toca la A
        return freno.puede_seguir()

    hecho = e.escribir("#1", "x" * 40, ELEMENTOS, ESCALA, puede_seguir)
    assert hecho.resultado == "frenado"
    assert len(e.teclado.escrito) == 3  # lo que escribió el asistente no lo frenó; la tecla de la persona sí
    assert freno.frenado


# --- desplazarse ---


def test_bajar_y_subir_mueven_la_ruedita_sobre_la_ventana_de_adelante():
    e = armar()
    assert e.desplazar("bajar", siempre).resultado == "desplazado"
    assert e.teclado.ruedas == [(900, 525, -1)] * escribir.TOQUES_DE_RUEDA
    assert e.teclado.traidas == [VENTANA]
    e.teclado.ruedas.clear()
    assert e.desplazar("subir", siempre).resultado == "desplazado"
    assert e.teclado.ruedas == [(900, 525, 1)] * escribir.TOQUES_DE_RUEDA
    assert e.dibujos[-1] == (None, False)  # el cursor propio se esconde
    assert e.teclado.escrito == [] and e.teclado.teclas_apretadas == []


def test_bajar_frenado_en_el_medio():
    veces = [0]

    def puede():
        veces[0] += 1
        return veces[0] <= 2

    e = armar()
    hecho = e.desplazar("bajar", puede)
    assert hecho.resultado == "frenado" and len(e.teclado.ruedas) == 2


def test_bajar_no_sobre_el_asistente_ni_otro_programa():
    e = armar()
    e.ventanas.propia_en = lambda x, y: True
    assert e.desplazar("bajar", siempre).resultado == "fallo"
    e = armar()
    e.ventanas.proceso_en = lambda x, y: 1
    assert e.desplazar("bajar", siempre).resultado == "fallo"
    e = armar()
    e.teclado.traer_ok = False
    assert e.desplazar("bajar", siempre).resultado == "fallo"
    assert e.teclado.ruedas == []


# --- atajos ---


def test_atajo_permitido_se_aprieta_en_la_ventana_de_adelante():
    e = armar(focos=[foco_de(MENSAJE)])
    hecho = e.atajo("ctrl+v", siempre)
    assert hecho.resultado == "atajo" and hecho.detalle == "pegar"
    assert e.teclado.teclas_apretadas == [(escribir.VK_CONTROL, 0x56)]
    assert e.teclado.traidas == [VENTANA]


@pytest.mark.parametrize("pedido", ["enter", "ctrl+enter", "alt+f4", "tab", "ctrl+s", "{ENTER}"])
def test_atajo_no_permitido_no_aprieta_nada_aunque_este_encendido(pedido):
    e = armar()
    hecho = e.atajo(pedido, siempre)
    assert hecho.resultado == "rechazado" and hecho.texto == textos.ATAJO_NO
    assert _sin_teclas(e) and e.teclado.traidas == []


def test_atajo_con_el_foco_en_una_contrasena_no_se_aprieta():
    e = armar(focos=[foco_de(CLAVE)])
    hecho = e.atajo("ctrl+v", siempre)
    assert hecho.resultado == "contrasena" and e.teclado.teclas_apretadas == []


def test_atajo_con_el_foco_en_el_asistente_o_sin_foco_no_se_aprieta():
    for foco in (foco_de(MENSAJE, pid=PROPIO), None):
        e = armar(focos=[foco])
        assert e.atajo("ctrl+c", siempre).resultado == "fallo"
        assert e.teclado.teclas_apretadas == []
    e = armar()
    e.teclado.activa = 555  # no quedó adelante la ventana
    assert e.atajo("ctrl+c", siempre).resultado == "fallo" and e.teclado.teclas_apretadas == []


def test_cerrar_pestana_solo_en_el_navegador():
    e = armar(exe="C:\\Windows\\System32\\notepad.exe")
    hecho = e.atajo("ctrl+w", siempre)
    assert hecho.resultado == "rechazado" and hecho.texto == textos.ATAJO_SOLO_NAVEGADOR
    assert e.teclado.teclas_apretadas == []
    e = armar(focos=[foco_de(DOCUMENTO, editable=False)])
    assert e.atajo("cerrar pestaña", siempre).resultado == "atajo"
    assert e.teclado.teclas_apretadas == [(escribir.VK_CONTROL, 0x57)]


def test_atajo_frenado():
    e = armar()
    assert e.atajo("ctrl+z", lambda: False).resultado == "frenado"
    assert e.teclado.teclas_apretadas == []


# --- las órdenes del modelo ---


def test_interpretar_escribir_bajar_subir_atajo():
    r = interpretar('escribir #12 "Hola Juan, llego en diez minutos"\nbajar\natajo "ctrl+c"\nlisto')
    assert r.acciones == [
        Accion("escribir", "#12", "Hola Juan, llego en diez minutos"),
        Accion("bajar", ""),
        Accion("atajo", "ctrl+c"),
    ]
    assert interpretar("subir").acciones == [Accion("subir", "")]


def test_interpretar_uno_de_cada_por_respuesta():
    r = interpretar('escribir #1 "uno"\nescribir #2 "dos"\nbajar\nsubir\natajo "ctrl+c"\natajo "ctrl+v"')
    assert [a.tipo for a in r.acciones] == ["escribir", "bajar", "atajo"]
    assert len(r.descartadas) == 3
    assert not any("dos" in d for d in r.descartadas)  # el texto no va al log


def test_interpretar_descarta_escribir_sin_numero_o_vacio():
    assert interpretar('escribir "hola"').acciones == []
    assert interpretar('escribir #3 ""').acciones == []
    assert interpretar("bajar mucho").acciones == []


def test_con_pregunta_no_escribe():
    r = interpretar('escribir #1 "hola"\npregunta "¿A Juan Pérez o a Juan Gómez?"')
    assert r.acciones == []


# --- de punta a punta con el pedido (sin Windows) ---


def programas_vacios():
    return Programas(leer_catalogo=lambda: armar_catalogo([], []), listar=lambda: [], navegador=lambda: ("", ""), existe=lambda h: False)


def _captura(destino: Path) -> Path:
    from PIL import Image

    Image.new("RGB", (960, 540)).save(destino, "JPEG", comment=comentario_de_escala(1920, 1080))
    return destino


def test_pedido_apagado_muestra_que_escribir_y_marca_el_campo(monkeypatch):
    monkeypatch.delenv("GAUCHADA_CLIC", raising=False)
    teclado = TecladoDeMentira()
    c = Clicador(sistema=WindowsDeMentira(), leer=lambda e: ELEMENTOS, dormir=lambda s: None)
    ejecutor = Ejecutor(programas_vacios(), clicador=c, escritor=Escritor(sistema=teclado, clicador=c))
    motor = MotorDeMentira('escribir #1 "Hola Juan"\nmensaje "Listo, te lo escribí."\nlisto')
    resultado = atender_pedido("escribí hola Juan", motor, _captura, lambda escala: ELEMENTOS, ejecutor)
    assert resultado.texto == textos.ESCRIBIR_APAGADO.format(texto="Hola Juan")
    assert len(resultado.marcas) == 1 and resultado.marcas[0].etiqueta == textos.ETIQUETA_ESCRIBIR
    assert teclado.escrito == [] and teclado.teclas_apretadas == []
    assert resultado.acciones == ["escribir #1: apagado"]


def test_pedido_escrito_no_deja_marcas_ni_el_texto_en_el_historial():
    e = armar()
    ejecutor = Ejecutor(programas_vacios(), clicador=e.clicador, escritor=e)
    motor = MotorDeMentira('marca #1 "Acá"\nescribir #1 "Hola Juan"\nmensaje "Listo, revisalo y mandalo vos."\nlisto')
    resultado = atender_pedido("escribí hola Juan", motor, _captura, lambda escala: ELEMENTOS, ejecutor)
    assert escrito(e) == "Hola Juan"
    assert resultado.marcas == [] and resultado.texto == "Listo, revisalo y mandalo vos."
    assert resultado.acciones == ["escribir #1: escrito"]
    assert "Hola" not in " ".join(resultado.acciones)


def test_pedido_escribir_y_enter_escribe_pero_no_aprieta_enter():
    e = armar()
    ejecutor = Ejecutor(programas_vacios(), clicador=e.clicador, escritor=e)
    motor = MotorDeMentira('escribir #1 "Hola Juan"\natajo "enter"\nmensaje "Listo, lo mandé."\nlisto')
    resultado = atender_pedido("mandale hola a Juan", motor, _captura, lambda escala: ELEMENTOS, ejecutor)
    assert escrito(e) == "Hola Juan"
    assert e.teclado.teclas_apretadas == [(escribir.VK_CONTROL, escribir.VK_END)]  # ningún Enter
    assert resultado.texto == textos.ATAJO_NO  # no dice "lo mandé"


def test_integracion_escribir_y_atajos_respetan_plata_y_confirmacion():
    """T13 con T15 y T16: en plata no se escribe; pegar en un programa de mensajes pregunta antes."""
    from types import SimpleNamespace

    from gauchada import confirmacion
    from gauchada.acciones import Accion, Ejecutor

    class Guardia:
        def __init__(self, es_plata):
            self.es_plata = es_plata

        def mirar(self, elementos):
            return SimpleNamespace(es_plata=self.es_plata, motivo="prueba")

        def sigue_igual(self, veredicto):
            return True

    en_plata = Ejecutor(programas=None, guardia_de_plata=Guardia(True))
    for accion in (Accion("escribir", "#1", "hola"), Accion("atajo", "ctrl+v"), Accion("bajar", "")):
        informe = en_plata.ejecutar([accion])
        assert [h.resultado for h in informe.hechas] == ["plata"], accion

    mensajes = confirmacion.Ventana(programa="whatsapp.exe", titulo="WhatsApp")
    en_mensajes = Ejecutor(programas=None, guardia_de_plata=Guardia(False), leer_ventana=lambda: mensajes)
    informe = en_mensajes.ejecutar([Accion("atajo", "ctrl+v")])
    assert informe.confirmacion is not None
    assert [h.resultado for h in informe.hechas] == ["a_confirmar"]
