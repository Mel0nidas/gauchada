"""T12: clic con cursor propio. Todo con un Windows de mentira: ningún test mueve el mouse ni toca nada."""

import contextlib
import math
from pathlib import Path

import pytest

from gauchada import clic, textos
from gauchada.acciones import Accion, Ejecutor
from gauchada.clic import (
    Clicador,
    Destino,
    Rechazo,
    clic_activado,
    pedido_para_reintentar,
    revisar_al_tocar,
    trayecto,
    ubicar,
)
from gauchada.elementos import CAMPO_DE_CONTRASENA, Elemento
from gauchada.marcas import Escala, Forma, comentario_de_escala
from gauchada.motor import MotorDeMentira
from gauchada.pedido import atender_pedido
from gauchada.programas import Programas, armar_catalogo
from gauchada.respuestas import interpretar

# Pantalla de 1920x1080 físicos; la captura, achicada a la mitad.
ESCALA = Escala(960, 540, 1920, 1080)
ARCHIVO = Elemento("menú", "Archivo", 100, 40, 60, 30, numero=1)
GUARDAR = Elemento("botón", "Guardar", 400, 300, 120, 40, numero=2)
CLAVE = Elemento(CAMPO_DE_CONTRASENA, "Contraseña", 600, 500, 300, 40, numero=3)
VENTANA = Elemento("área de texto", "Texto", 0, 80, 1900, 900, numero=4)
ELEMENTOS = [ARCHIVO, GUARDAR, CLAVE, VENTANA]
PID = 4242


class WindowsDeMentira:
    """Anota todo lo que se le pide. Nunca toca el mouse de verdad."""

    def __init__(self, posicion=(1500, 900), propia=False, proceso=PID, boton=False):
        self._posicion = posicion
        self.propia = propia
        self.proceso = proceso
        self.boton = boton
        self.tocados: list[tuple[int, int, str]] = []
        self.llamadas: list[str] = []
        self.dentro_de_propio = None  # lo pone la prueba

    def posicion(self):
        self.llamadas.append("posicion")
        return self._posicion

    def boton_apretado(self):
        return self.boton

    def proceso_en(self, x, y):
        return self.proceso

    def procesos_permitidos(self):
        return {PID}

    def propia_en(self, x, y):
        return self.propia

    def tocar(self, x, y, tipo):
        assert self.dentro_de_propio is None or self.dentro_de_propio(), "el clic tiene que ir dentro de accion_propia"
        self.tocados.append((x, y, tipo))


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


def armar(activado=True, releer=None, **kw):
    sistema = WindowsDeMentira(**kw)
    propio = Propio()
    sistema.dentro_de_propio = lambda: propio.adentro > 0
    dibujos = []
    frenos = []
    leidas = []

    def leer(escala):
        leidas.append(escala)
        return list(ELEMENTOS if releer is None else releer)

    c = Clicador(
        sistema=sistema,
        leer=leer,
        dibujar=lambda punto, tocando: dibujos.append((punto, tocando)),
        propio=propio,
        frenar=frenos.append,
        dormir=lambda s: None,
        activado=lambda: activado,
    )
    c.sistema_, c.propio_, c.dibujos, c.frenos, c.leidas = sistema, propio, dibujos, frenos, leidas
    return c


def siempre():
    return True


# --- apagado por defecto ---


def test_apagado_por_defecto(monkeypatch):
    monkeypatch.delenv("GAUCHADA_CLIC", raising=False)
    assert not clic_activado()
    for valor in ("0", "", "si", "true", "1 1", "yes"):
        assert not clic_activado({"GAUCHADA_CLIC": valor})
    assert clic_activado({"GAUCHADA_CLIC": "1"})
    assert clic_activado({"GAUCHADA_CLIC": " 1 "})


@pytest.mark.parametrize("tipo", ["clic", "doble", "derecho"])
@pytest.mark.parametrize("objetivo", ["#2", "460 160"])
def test_apagado_no_mueve_ni_toca_y_marca(tipo, objetivo):
    c = armar(activado=False)
    hecho = c.hacer(tipo, objetivo, ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "apagado"
    assert hecho.texto == textos.CLIC_APAGADO
    assert c.sistema_.tocados == [] and c.sistema_.llamadas == []  # ni siquiera mira el mouse
    assert c.dibujos == [] and c.propio_.veces == 0 and c.leidas == []
    assert hecho.marca is not None and hecho.marca.etiqueta == textos.ETIQUETA_CLIC[tipo]


def test_apagado_marca_justo_sobre_el_elemento():
    hecho = armar(activado=False).hacer("clic", "#2", ELEMENTOS, ESCALA, siempre)
    m = hecho.marca
    assert m.forma is Forma.RECUADRO
    assert (m.x, m.y, m.ancho, m.alto) == (200, 150, 60, 20)  # el botón Guardar, en la captura


def test_apagado_con_coordenadas_marca_un_circulo_en_el_punto():
    m = armar(activado=False).hacer("clic", "460 160", ELEMENTOS, ESCALA, siempre).marca
    assert m.forma is Forma.CIRCULO and (m.x, m.y) == (460, 160)


def test_apagado_de_verdad_con_el_sistema_real_no_toca(monkeypatch):
    """Con el Windows real y sin la variable: no se llama a nada de Windows."""
    monkeypatch.delenv("GAUCHADA_CLIC", raising=False)

    class Explota:
        def __getattr__(self, nombre):
            raise AssertionError(f"apagado no se toca Windows ({nombre})")

    c = Clicador(sistema=Explota(), leer=lambda e: pytest.fail("no relee"), dormir=lambda s: None)
    hecho = c.hacer("clic", "#1", ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "apagado"


def test_ejecutor_por_defecto_apagado_no_toca(monkeypatch):
    monkeypatch.delenv("GAUCHADA_CLIC", raising=False)
    tocados = []
    monkeypatch.setattr(clic.SistemaWindows, "tocar", lambda self, x, y, tipo: tocados.append((x, y)))
    monkeypatch.setattr(clic.SistemaWindows, "posicion", lambda self: pytest.fail("apagado no mira el mouse"))
    informe = Ejecutor(programas_vacios()).ejecutar([Accion("clic", "#1")], ELEMENTOS, ESCALA)
    assert tocados == []
    assert informe.mensaje_de_error == textos.CLIC_APAGADO
    assert len(informe.marcas) == 1 and not informe.cambio_la_pantalla


# --- dónde tocar ---


def test_ubicar_numero_va_al_centro_del_elemento():
    d = ubicar("#2", ELEMENTOS, ESCALA)
    assert (d.x, d.y) == (460, 320) and d.elemento == GUARDAR and d.por_numero
    assert d.captura == (230, 160)


def test_ubicar_coordenadas_pasa_a_fisicos_y_busca_el_elemento_mas_chico():
    d = ubicar("230 160", ELEMENTOS, ESCALA)
    assert (d.x, d.y) == (460, 320) and d.elemento == GUARDAR and not d.por_numero
    assert (ubicar("230,5 160", ELEMENTOS, ESCALA).x, ubicar("230,5 160", ELEMENTOS, ESCALA).y) == (461, 320)  # coma decimal


def test_ubicar_lo_que_no_existe():
    assert ubicar("#99", ELEMENTOS, ESCALA) is None
    assert ubicar("#1", ELEMENTOS, None) is None
    assert ubicar("Archivo", ELEMENTOS, ESCALA) is None
    assert ubicar("10 1070", ELEMENTOS, ESCALA).elemento is None  # fuera de todo elemento


def test_trayecto_a_velocidad_pareja_y_termina_en_el_lugar():
    puntos = trayecto((0, 0), (1000, 0))
    assert puntos[-1] == (1000, 0)
    paso = clic.VELOCIDAD * clic.PASO
    distancias = [math.dist(a, b) for a, b in zip([(0, 0), *puntos], puntos)]
    assert all(abs(d - distancias[0]) <= 1 for d in distancias)
    assert max(distancias) <= paso + 1
    # Tarda lo mismo por píxel, vaya cerca o lejos: una sola velocidad.
    cerca, lejos = len(trayecto((0, 0), (200, 0))), len(trayecto((0, 0), (1600, 0)))
    assert cerca == pytest.approx(200 / paso, abs=1) and lejos == pytest.approx(1600 / paso, abs=1)
    assert trayecto((5, 5), (5, 5)) == [(5, 5)]


# --- revisar justo antes de tocar ---


def destino(e=GUARDAR):
    return Destino(e.x + e.ancho // 2, e.y + e.alto // 2, e, (0, 0), True)


def revisar(nuevos=ELEMENTOS, d=None, propia=False, proceso=PID):
    return revisar_al_tocar(d or destino(), list(nuevos), 1920, 1080, propia, proceso, {PID})


def test_sin_cambios_se_puede_tocar():
    assert revisar() is None


def test_un_corrimiento_chico_de_redondeo_se_acepta():
    corrido = Elemento("botón", "Guardar", 402, 299, 119, 41)
    assert revisar([corrido]) is None


@pytest.mark.parametrize(
    "nuevo",
    [
        Elemento("botón", "Guardar", 500, 300, 120, 40),  # se movió la ventana
        Elemento("botón", "Guardar", 400, 360, 120, 40),
        Elemento("botón", "Guardar como", 400, 300, 120, 40),  # cambió el nombre
        Elemento("menú", "Guardar", 400, 300, 120, 40),  # cambió el tipo
        Elemento("botón", "Guardar", 400, 300, 200, 40),  # cambió el tamaño
    ],
)
def test_si_el_elemento_cambio_no_se_toca(nuevo):
    assert revisar([nuevo]) is Rechazo.CAMBIO


def test_si_no_se_pudo_releer_no_se_toca():
    assert revisar([]) is Rechazo.CAMBIO


def test_nunca_sobre_un_campo_de_contrasena():
    assert revisar(d=destino(CLAVE)) is Rechazo.CONTRASENA
    # Aunque antes no lo fuera: si ahora hay un campo de contraseña en el punto, no.
    tapa = Elemento(CAMPO_DE_CONTRASENA, "", 380, 290, 200, 60)
    assert revisar([GUARDAR, tapa]) is Rechazo.CONTRASENA


def test_fuera_de_la_pantalla_no():
    afuera = Elemento("botón", "Lejos", 1900, 1070, 100, 40)
    assert revisar([afuera], d=destino(afuera)) is Rechazo.FUERA
    assert revisar(d=Destino(-5, 10, GUARDAR, (0, 0), True)) is Rechazo.FUERA


def test_nunca_sobre_una_ventana_del_asistente():
    assert revisar(propia=True) is Rechazo.PROPIA


def test_si_otro_programa_tapa_el_lugar_no():
    assert revisar(proceso=999) is Rechazo.TAPADO
    assert revisar(proceso=None) is Rechazo.TAPADO


def test_coordenadas_sin_elemento_debajo_no_se_tocan():
    d = Destino(10, 1070, None, (5, 535), False)
    assert revisar(d=d) is Rechazo.SIN_ELEMENTO


# --- el clic entero, con Windows de mentira ---


@pytest.mark.parametrize("tipo", ["clic", "doble", "derecho"])
def test_toca_dentro_de_accion_propia(tipo):
    c = armar()
    hecho = c.hacer(tipo, "#2", ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "clic" and hecho.texto is None and hecho.marca is None
    assert c.sistema_.tocados == [(460, 320, tipo)]
    assert c.propio_.veces == 1
    assert c.leidas == [ESCALA]  # se releyó antes de tocar


def test_el_cursor_propio_viaja_desde_el_mouse_y_se_esconde_al_final():
    c = armar(posicion=(1460, 320))
    c.hacer("clic", "#2", ELEMENTOS, ESCALA, siempre)
    viaje = [p for p, tocando in c.dibujos if p is not None and not tocando]
    assert len(viaje) >= 1000 / (clic.VELOCIDAD_RAPIDA * clic.PASO)  # por defecto, el aspecto estándar: rápido
    assert viaje[-1] == (460, 320)
    assert all(y == 320 for _, y in viaje) and viaje == sorted(viaje, reverse=True)
    assert ((460, 320), True) in c.dibujos  # se ve el toque
    assert c.dibujos[-1] == (None, False)


def test_consulta_el_freno_entre_tramos_y_frena_a_mitad_de_camino():
    c = armar(posicion=(1460, 320))
    consultas = []

    def puede_seguir():
        consultas.append(1)
        return len(consultas) < 5

    hecho = c.hacer("clic", "#2", ELEMENTOS, ESCALA, puede_seguir)
    assert hecho.resultado == "frenado" and hecho.texto == textos.FRENADO
    assert c.sistema_.tocados == [] and c.propio_.veces == 0
    assert len([p for p, _ in c.dibujos if p is not None]) == 4
    assert c.dibujos[-1] == (None, False)


def test_freno_justo_antes_del_clic():
    c = armar(posicion=(460, 320))
    respuestas = iter([True, True, False])  # el viaje es de un tramo; frena después de releer
    hecho = c.hacer("clic", "#2", ELEMENTOS, ESCALA, lambda: next(respuestas, False))
    assert hecho.resultado == "frenado" and c.sistema_.tocados == []


def test_ventana_movida_antes_del_clic_no_toca_en_el_lugar_viejo():
    movido = Elemento("botón", "Guardar", 700, 300, 120, 40)
    c = armar(releer=[ARCHIVO, movido])
    hecho = c.hacer("clic", "#2", ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "cambio" and hecho.texto == textos.CLIC_CAMBIO
    assert hecho.marca is None  # sería de la pantalla vieja
    assert c.sistema_.tocados == []
    assert c.dibujos[-1] == (None, False)


def test_contrasena_no_se_mueve_ni_toca_y_se_marca():
    c = armar()
    hecho = c.hacer("clic", "#3", ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "contrasena" and hecho.texto == textos.CLIC_CONTRASENA
    assert hecho.marca is not None
    assert c.sistema_.tocados == [] and c.dibujos == []


def test_coordenadas_sobre_un_elemento_se_tocan_en_el_punto():
    c = armar()
    hecho = c.hacer("clic", "240 165", ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "clic"
    assert c.sistema_.tocados == [(480, 330, "clic")]


def test_coordenadas_sin_elemento_no_se_tocan_y_se_marcan():
    c = armar()
    hecho = c.hacer("clic", "5 535", ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "duda" and hecho.texto == textos.CLIC_DUDA and hecho.marca is not None
    assert c.sistema_.tocados == []


def test_numero_que_no_existe():
    c = armar()
    hecho = c.hacer("clic", "#77", ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "no_encontrado" and c.sistema_.tocados == []


def test_con_un_boton_del_mouse_apretado_no_toca_y_frena():
    c = armar(boton=True)
    hecho = c.hacer("clic", "#2", ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "frenado" and c.sistema_.tocados == [] and c.frenos


def test_sobre_el_asistente_no_toca():
    c = armar(propia=True)
    hecho = c.hacer("clic", "#2", ELEMENTOS, ESCALA, siempre)
    assert hecho.resultado == "fallo" and hecho.texto == textos.CLIC_NO_PUDE
    assert c.sistema_.tocados == []


def test_si_windows_falla_al_tocar_se_esconde_el_cursor():
    c = armar()

    def falla(x, y, tipo):
        raise OSError("no")

    c.sistema_.tocar = falla
    with pytest.raises(OSError):
        c.hacer("clic", "#2", ELEMENTOS, ESCALA, siempre)
    assert c.dibujos[-1] == (None, False)


# --- con el freno de verdad (T11) ---


def test_con_el_freno_de_verdad_el_clic_propio_no_lo_frena():
    from gauchada.freno import Freno, Lectura, VigiaDelMouse

    estado = {"x": 1500, "y": 900, "apretadas": frozenset(), "tocadas": frozenset()}

    def leer():
        lectura = Lectura(estado["x"], estado["y"], estado["apretadas"], estado["tocadas"])
        estado["tocadas"] = frozenset()
        return lectura

    freno = Freno(VigiaDelMouse(leer))
    freno.empezar(1, "abrí el menú")
    freno.atender_hilo(1)
    c = armar()

    def tocar(x, y, tipo):
        # Lo que haría Windows: el mouse va al punto, toca y vuelve.
        estado.update(x=x, y=y, tocadas=frozenset({1}))
        estado.update(x=1500, y=900)
        c.sistema_.tocados.append((x, y, tipo))

    c.sistema_.tocar = tocar
    c.propio = freno.accion_propia
    ejecutor = Ejecutor(programas_vacios(), puede_seguir=freno.puede_seguir, clicador=c)
    informe = ejecutor.ejecutar([Accion("clic", "#2")], ELEMENTOS, ESCALA)
    assert c.sistema_.tocados == [(460, 320, "clic")]
    assert informe.mensaje_de_error is None and informe.cambio_la_pantalla
    assert freno.puede_seguir()  # su propio clic no cuenta como que la persona tocó el mouse


def test_con_el_freno_de_verdad_agarrar_el_mouse_en_el_viaje_frena():
    from gauchada.freno import Freno, Lectura, VigiaDelMouse

    estado = {"x": 1500, "y": 900}
    freno = Freno(VigiaDelMouse(lambda: Lectura(estado["x"], estado["y"])))
    freno.empezar(1, "abrí el menú")
    freno.atender_hilo(1)
    c = armar()
    pasos = []

    def dibujar(punto, tocando):
        pasos.append(punto)
        if len(pasos) == 3:
            estado["x"] -= 40  # la persona agarra el mouse a mitad de camino

    c.dibujar = dibujar
    ejecutor = Ejecutor(programas_vacios(), puede_seguir=freno.puede_seguir, clicador=c)
    informe = ejecutor.ejecutar([Accion("clic", "#2")], ELEMENTOS, ESCALA)
    assert c.sistema_.tocados == []
    assert informe.mensaje_de_error == textos.FRENADO and freno.frenado


# --- el idioma de respuestas ---


def test_interpreta_clic_doble_y_derecho():
    assert interpretar("clic #5\nlisto").acciones == [Accion("clic", "#5")]
    assert interpretar("doble # 12").acciones == [Accion("doble", "#12")]
    assert interpretar("derecho #3").acciones == [Accion("derecho", "#3")]
    assert interpretar("clic 320 140").acciones == [Accion("clic", "320 140")]
    assert interpretar("derecho 10,5 20").acciones == [Accion("derecho", "10,5 20")]


@pytest.mark.parametrize("linea", ["clic", "clic #", "clic 3", "clic #x", 'clic "Archivo"', "clic #3 #4", "tocar #3"])
def test_clic_mal_escrito_se_descarta(linea):
    r = interpretar(linea)
    assert r.acciones == [] and r.descartadas == [linea]


def test_un_solo_clic_por_respuesta():
    r = interpretar("clic #1\ndoble #2\nlisto")
    assert r.acciones == [Accion("clic", "#1")]
    assert r.descartadas == ["doble #2"]


def test_clic_con_pregunta_no_se_hace():
    r = interpretar('clic #1\npregunta "¿Cuál?"\nlisto')
    assert r.acciones == [] and r.pregunta == "¿Cuál?"


# --- el pedido entero ---


def programas_vacios():
    return Programas(leer_catalogo=lambda: armar_catalogo([], []), listar=lambda: [], navegador=lambda: ("", ""), existe=lambda h: False)


def _captura(destino: Path) -> Path:
    from PIL import Image

    Image.new("RGB", (960, 540)).save(destino, "JPEG", comment=comentario_de_escala(1920, 1080))
    return destino


def test_pedido_apagado_muestra_el_aviso_y_la_marca(monkeypatch):
    monkeypatch.delenv("GAUCHADA_CLIC", raising=False)
    c = Clicador(sistema=WindowsDeMentira(), leer=lambda e: ELEMENTOS, dormir=lambda s: None)
    ejecutor = Ejecutor(programas_vacios(), clicador=c)
    motor = MotorDeMentira('clic #2\nmensaje "Listo, toqué Guardar."\nlisto')
    resultado = atender_pedido("tocá guardar", motor, _captura, lambda escala: ELEMENTOS, ejecutor)
    assert resultado.texto == textos.CLIC_APAGADO
    assert len(resultado.marcas) == 1 and resultado.marcas[0].etiqueta == textos.ETIQUETA_CLIC["clic"]
    assert c.sistema.tocados == []
    assert not resultado.mirar_de_nuevo


def test_pedido_con_clic_hecho_no_deja_marcas():
    c = armar()
    ejecutor = Ejecutor(programas_vacios(), clicador=c)
    motor = MotorDeMentira('marca #2 "Guardar"\nclic #2\nmensaje "Listo."\nlisto')
    resultado = atender_pedido("tocá guardar", motor, _captura, lambda escala: ELEMENTOS, ejecutor)
    assert c.sistema_.tocados == [(460, 320, "clic")]
    assert resultado.marcas == [] and resultado.texto == "Listo."
    assert resultado.acciones == ["clic #2: clic"]


def test_pedido_si_cambio_la_pantalla_pide_mirar_de_nuevo():
    c = armar(releer=[ARCHIVO])
    ejecutor = Ejecutor(programas_vacios(), clicador=c)
    resultado = atender_pedido("tocá guardar", MotorDeMentira("clic #2\nlisto"), _captura, lambda escala: ELEMENTOS, ejecutor)
    assert resultado.mirar_de_nuevo and resultado.texto == textos.CLIC_CAMBIO
    assert c.sistema_.tocados == []


def test_pedido_para_reintentar_lleva_el_original():
    texto = pedido_para_reintentar("abrí el menú Archivo")
    assert texto.startswith("abrí el menú Archivo") and "cambió" in texto


# --- con el Asistente (Qt sin pantalla): se mira de nuevo una sola vez ---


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

    c = armar()
    a = Asistente(MotorQuieto(), Ejecutor(programas_vacios(), clicador=c))
    mandados = []
    monkeypatch.setattr(a, "_arrancar_hilo", lambda numero, pedido, capturar: (mandados.append((numero, pedido)), setattr(a, "_pedido_en_curso", (numero, pedido))))
    diferidos = []
    monkeypatch.setattr("gauchada.ventana.QTimer.singleShot", lambda ms, f: diferidos.append(f))
    a.excluidas = True
    a._tocar_boton()
    a.mandados, a.diferidos, a.clicador_ = mandados, diferidos, c
    yield a
    a.reloj.stop()
    a.mirador.stop()
    for w in (a.boton, a.panel, a.capa):
        w.close()


def test_el_asistente_cablea_el_clic_con_el_freno_y_la_capa(asistente):
    c = asistente.clicador_
    assert c.propio == asistente.freno.accion_propia
    assert c.frenar == asistente.freno.frenar


def test_si_la_pantalla_cambio_mira_de_nuevo_una_sola_vez(asistente):
    from gauchada.pedido import Resultado

    a = asistente
    a._mandar_pedido("abrí el menú Archivo")
    numero, _ = a.mandados[-1]
    a._llego_respuesta(numero, Resultado(textos.CLIC_CAMBIO, mirar_de_nuevo=True))
    assert len(a.diferidos) == 1
    a.diferidos.pop()()
    assert len(a.mandados) == 2 and a.mandados[1][1].startswith("abrí el menú Archivo")
    numero, _ = a.mandados[-1]
    a._llego_respuesta(numero, Resultado(textos.CLIC_CAMBIO, mirar_de_nuevo=True))
    assert a.diferidos == []  # no se arma un bucle
    assert a.panel.mensaje.text() == textos.CLIC_CAMBIO
    # Un pedido nuevo de la persona vuelve a tener su reintento.
    a._mandar_pedido("tocá guardar")
    numero, _ = a.mandados[-1]
    a._llego_respuesta(numero, Resultado(textos.CLIC_CAMBIO, mirar_de_nuevo=True))
    assert len(a.diferidos) == 1


def test_clic_hecho_no_queda_acompanando(asistente):
    from gauchada.pedido import Resultado

    a = asistente
    a._mandar_pedido("abrí el menú Archivo")
    numero, _ = a.mandados[-1]
    a._llego_respuesta(numero, Resultado("Listo, te abrí el menú.", acciones=["clic #1: clic"]))
    assert a.acompanamiento is None and a.vigia is None and a.diferidos == []


def test_la_capa_dibuja_y_esconde_el_cursor(asistente):
    capa = asistente.capa
    capa.mostrar_cursor((200, 100))
    assert capa.cursor is not None and capa.isVisible()
    capa.grab()  # se pinta sin errores
    capa.mostrar_cursor((200, 100), True)
    assert capa.tocando
    capa.grab()
    capa.mostrar_cursor(None)
    assert capa.cursor is None and not capa.isVisible()
