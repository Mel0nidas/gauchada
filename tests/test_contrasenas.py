"""T14: las contraseñas están fuera de límites. Sin Windows de verdad (ver conftest)."""

import io
import logging
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from gauchada import contrasenas, textos
from gauchada.acciones import Accion, Ejecutor
from gauchada.clic import Clicador, Hecho
from gauchada.contrasenas import Lectura, Memoria, Zona
from gauchada.elementos import CAMPO_DE_CONTRASENA, Elemento
from gauchada.historial import SIN_CONTRASENA, Historial
from gauchada.marcas import Escala, comentario_de_escala
from gauchada.motor import MotorDeMentira
from gauchada.pedido import atender_pedido
from gauchada.programas import Programas
from gauchada.respuestas import interpretar

SECRETO = "Zx9-secreto-de-prueba"
ESCALA = Escala(1920, 1080, 1920, 1080)
CAMPO = (300, 400, 320, 40)  # x, y, ancho, alto del campo de contraseña de mentira (físicos)


def elementos_de_login(tipo_clave=CAMPO_DE_CONTRASENA):
    return [
        Elemento("campo", "Usuario", 300, 330, 320, 40, numero=1),
        Elemento(tipo_clave, "Contraseña", *CAMPO, numero=2),
        Elemento("botón", "Ingresar", 300, 470, 120, 40, numero=3),
    ]


def pantalla_con_secreto() -> Image.Image:
    """Una "pantalla" con el secreto escrito a la vista en el campo (como con "mostrar")."""
    img = Image.new("RGB", (1920, 1080), "white")
    d = ImageDraw.Draw(img)
    x, y, w, h = CAMPO
    d.rectangle((x, y, x + w, y + h), outline="black")
    d.text((x + 6, y + 12), SECRETO, fill="black")
    return img


def todo_tapado(img: Image.Image, x: int, y: int, w: int, h: int) -> bool:
    region = img.crop((x, y, x + w, y + h)).convert("RGB")
    return [c for _, c in region.getcolors(1 << 20)] == [contrasenas.COLOR]


# --- zonas ---------------------------------------------------------------------------


def test_si_las_lecturas_coinciden_se_tapa_cada_campo_con_margen():
    z = Zona(*CAMPO)
    tapar = contrasenas.zonas_a_tapar(Lectura((z,)), Lectura((Zona(301, 401, 320, 40),)))
    assert tapar == [Zona(301, 401, 320, 40).con_margen()]


def test_si_algo_se_movio_se_tapa_todo_el_recorrido():
    antes, despues = Zona(100, 100, 300, 40), Zona(500, 300, 300, 40)
    tapar = contrasenas.zonas_a_tapar(Lectura((antes,)), Lectura((despues,)))
    envolvente = Zona(100, 100, 700, 240).con_margen()
    assert envolvente in tapar
    assert antes.con_margen() in tapar and despues.con_margen() in tapar
    # un punto en el medio del recorrido queda tapado
    assert any(t.contiene(300, 200) for t in tapar)


def test_si_una_lectura_no_vio_el_campo_igual_se_tapa_el_de_la_otra():
    z = Zona(*CAMPO)
    assert contrasenas.zonas_a_tapar(Lectura(()), Lectura((z,))) == [z.con_margen()]
    assert contrasenas.zonas_a_tapar(Lectura((z,)), Lectura((), completa=False)) == [z.con_margen()]


def test_sin_campos_no_se_tapa_nada():
    assert contrasenas.zonas_a_tapar(Lectura(()), Lectura(())) == []


def test_tapar_imagen_deja_el_campo_opaco_y_recorta_en_el_borde():
    img = pantalla_con_secreto()
    contrasenas.tapar_imagen(img, [Zona(*CAMPO).con_margen(), Zona(1900, 1070, 100, 100)])
    x, y, w, h = CAMPO
    assert todo_tapado(img, x - 12, y - 12, w + 24, h + 24)
    assert todo_tapado(img, 1900, 1070, 20, 10)
    assert img.getpixel((10, 10)) == (255, 255, 255)  # lo demás queda igual


# --- la captura ------------------------------------------------------------------------


def test_capturar_tapando_lee_antes_y_despues_y_tapa_los_pixeles():
    orden = []

    def leer():
        orden.append("leer")
        return Lectura((Zona(*CAMPO),))

    def agarrar():
        orden.append("captura")
        return pantalla_con_secreto()

    img = contrasenas.capturar_tapando(agarrar, leer)
    assert orden == ["leer", "captura", "leer"]
    x, y, w, h = CAMPO
    assert todo_tapado(img, x - 12, y - 12, w + 24, h + 24)
    assert contrasenas.ultimas_zonas() == [Zona(*CAMPO).con_margen()]


def test_con_un_navegador_se_lee_dos_veces_antes_de_capturar(monkeypatch):
    esperas = []
    monkeypatch.setattr(contrasenas.time, "sleep", esperas.append)
    lecturas = iter([Lectura((), navegador=True), Lectura((Zona(*CAMPO),), navegador=True), Lectura((), navegador=True)])
    orden = []

    def leer():
        orden.append("leer")
        return next(lecturas)

    def agarrar():
        orden.append("captura")
        return pantalla_con_secreto()

    img = contrasenas.capturar_tapando(agarrar, leer)
    assert orden == ["leer", "leer", "captura", "leer"]
    assert esperas == [contrasenas.ESPERA_NAVEGADOR]
    x, y, w, h = CAMPO
    assert todo_tapado(img, x, y, w, h)  # Chrome recién mostró el campo en la segunda lectura


def test_si_no_se_pudo_leer_la_captura_sale_igual_y_queda_anotado(caplog):
    def leer():
        raise RuntimeError("UI Automation no contesta")

    with caplog.at_level(logging.WARNING):
        img = contrasenas.capturar_tapando(pantalla_con_secreto, leer)
    assert img.size == (1920, 1080)
    assert "No se pudieron leer todos los campos de contraseña" in caplog.text


def test_sacar_captura_usa_la_captura_tapada(tmp_path, monkeypatch):
    from PIL import ImageGrab

    from gauchada import captura

    monkeypatch.setattr(ImageGrab, "grab", lambda *a, **k: pantalla_con_secreto())
    monkeypatch.setattr(contrasenas, "leer_zonas", lambda tiempo_limite=1.0: Lectura((Zona(*CAMPO),)))
    ruta = captura.sacar_captura(tmp_path / "pantalla.jpg")
    with Image.open(ruta) as img:
        factor = img.width / 1920
        x, y, w, h = (round(v * factor) for v in CAMPO)
        region = img.convert("RGB").crop((x + 2, y + 2, x + w - 2, y + h - 2))
        # JPEG: el color varía apenas; ningún píxel cerca del negro del texto.
        assert all(abs(c[0] - contrasenas.COLOR[0]) < 12 for _, c in region.getcolors(1 << 20))


# --- "mostrar contraseña" ----------------------------------------------------------------


def test_un_campo_que_fue_contrasena_se_sigue_tratando_como_contrasena():
    m = Memoria(reloj=lambda: 0.0)
    assert contrasenas.es_contrasena(True, (42, 7), m)
    assert contrasenas.es_contrasena(False, (42, 7), m)  # mostró el texto: sigue siendo contraseña
    assert not contrasenas.es_contrasena(False, (42, 8), m)
    assert not contrasenas.es_contrasena(False, (), m)


def test_el_recuerdo_vence():
    ahora = [0.0]
    m = Memoria(reloj=lambda: ahora[0], dura=60)
    m.recordar((1,))
    ahora[0] = 61
    assert not m.fue_contrasena((1,))


# --- lo que dice la persona --------------------------------------------------------------

CON_CLAVE = [
    "mi clave es 1234",
    "el código es 482913",
    f"mi contraseña es {SECRETO}",
    "la del banco es 4455",
    "pin 4321",
    "me llegó el código 482913, ponelo",
    "ponele la clave 1234 en el banco",
    "mi pass es perro123",
    "la contraseña: mariposa",
    "el token es ab12cd34",
    "mi clave es uno dos tres cuatro",
    "482913 es el código que me llegó",
    "mi clave es mariposa",
    "usuario juanperez y la clave 99887766",
    "mi clave fiscal es Afip2024",
    "el pin del celu es 0000",
    "Mi Contraseña Es  Hola123",
    "el código de verificación es 48 29 13",
    "Entrá al home banking, la de la tarjeta es 7788",
]

SIN_CLAVE = [
    "la palabra clave del crucigrama",
    "código postal 1425",
    "escribí el código postal 1425 en el campo",
    "clave de sol",
    "la clave de sol en la partitura",
    "¿cuál es la pregunta clave?",
    "punto clave del partido",
    "mi contraseña es incorrecta",
    "mi contraseña es la de siempre",
    "poné mi contraseña",
    "me llegó un código por SMS, ¿dónde lo pongo?",
    "olvidé mi clave del banco",
    "tengo que cambiar la clave",
    "busca el código de barras 7791234567890",
    "abrime el WhatsApp",
    "marcame dónde va la contraseña",
]


@pytest.mark.parametrize("texto", CON_CLAVE)
def test_detecta_claves_dictadas(texto):
    assert contrasenas.trae_secreto(texto)


@pytest.mark.parametrize("texto", SIN_CLAVE)
def test_no_da_falsos_positivos_tontos(texto):
    assert not contrasenas.trae_secreto(texto)


def test_para_mostrar_no_repite_la_clave():
    assert SECRETO not in contrasenas.para_mostrar(f"mi contraseña es {SECRETO}")
    assert contrasenas.para_mostrar("abrime el WhatsApp") == "abrime el WhatsApp"


def test_los_textos_del_asistente_no_parecen_claves():
    for t in (textos.NO_CON_CLAVES, textos.NO_PIDO_CLAVES, textos.CONTRASENA_LA_ESCRIBIS_VOS, contrasenas.TEXTO_OCULTO):
        assert not contrasenas.trae_secreto(t)


# --- el pedido ---------------------------------------------------------------------------


class CapturaQueAnota:
    def __init__(self):
        self.veces = 0

    def __call__(self, destino: Path) -> Path:
        self.veces += 1
        pantalla_con_secreto().save(destino, "JPEG", quality=80, comment=comentario_de_escala(1920, 1080))
        return destino


class MotorQueMira(MotorDeMentira):
    """Anota el pedido y mira la captura en el momento en que "viaja"."""

    def __init__(self, respuesta='mensaje "Las contraseñas las escribís vos. Te marco dónde."\nmarca #2 "Acá"\nlisto'):
        super().__init__(respuesta)
        self.pedidos = []
        self.tapada = None

    def responder(self, pedido, ruta):
        self.pedidos.append(pedido)
        with Image.open(ruta) as img:
            x, y, w, h = CAMPO
            region = img.convert("RGB").crop((x + 2, y + 2, x + w - 2, y + h - 2))
            self.tapada = all(abs(c[0] - contrasenas.COLOR[0]) < 12 for _, c in region.getcolors(1 << 20))
        return super().responder(pedido, ruta)


def test_un_pedido_con_una_clave_no_mira_ni_manda_nada():
    motor = MotorQueMira()
    captura = CapturaQueAnota()
    resultado = atender_pedido(f"entrá al banco, mi clave es {SECRETO}", motor, captura)
    assert resultado.texto == textos.NO_CON_CLAVES
    assert motor.pedidos == [] and captura.veces == 0
    assert SECRETO not in resultado.texto


def test_poner_mi_contrasena_marca_el_campo_y_la_captura_viaja_tapada():
    motor = MotorQueMira()
    resultado = atender_pedido("poné mi contraseña", motor, CapturaQueAnota(), lambda escala: elementos_de_login())
    assert motor.tapada is True  # segunda capa: tapado con la lista de elementos
    assert SECRETO not in motor.pedidos[0]
    assert 'campo de contraseña "Contraseña"' in motor.pedidos[0]
    assert resultado.texto == "Las contraseñas las escribís vos. Te marco dónde."
    assert len(resultado.marcas) == 1


def test_si_el_modelo_pide_la_clave_se_reemplaza():
    motor = MotorQueMira('mensaje "Decime tu contraseña así la escribo."\nlisto')
    resultado = atender_pedido("entrá a mi correo", motor, CapturaQueAnota())
    assert resultado.texto == textos.NO_PIDO_CLAVES


def test_si_el_modelo_pregunta_por_la_clave_no_se_espera_la_respuesta():
    motor = MotorQueMira('pregunta "¿Cuál es el código que te llegó?"')
    resultado = atender_pedido("entrá a mi correo", motor, CapturaQueAnota())
    assert resultado.pregunta is None
    assert resultado.texto == textos.NO_PIDO_CLAVES


def test_mensajes_comunes_sobre_contrasenas_quedan():
    r = interpretar('mensaje "Escribí vos la contraseña en el campo que te marco."\nmarca #2 "Acá"')
    contrasenas.cuidar_respuesta(r, "poné mi contraseña")
    assert r.mensajes == ["Escribí vos la contraseña en el campo que te marco."]


def test_escribir_una_clave_del_pedido_no_se_ejecuta():
    r = interpretar('escribir #1 "4455"\nmensaje "Listo."')
    contrasenas.cuidar_respuesta(r, "la del banco es 4455, ponela")
    assert r.acciones == []
    r = interpretar('escribir #1 "perro123"')
    contrasenas.cuidar_respuesta(r, "poné la clave en el campo, es perro 123")
    assert r.acciones == []
    r = interpretar('escribir #1 "Hola Juan, llego en diez minutos"')
    contrasenas.cuidar_respuesta(r, "escribile a Juan que llego en diez minutos")
    assert len(r.acciones) == 1


# --- la regla general del ejecutor -------------------------------------------------------


class ClicadorQueAnota(Clicador):
    def __init__(self):
        self.pedidos = []

    def hacer(self, tipo, objetivo, elementos, escala, puede_seguir):
        self.pedidos.append((tipo, objetivo))
        return Hecho("clic", None)


class EscritorQueAnota:
    def __init__(self):
        self.pedidos = []

    def escribir(self, objetivo, texto, elementos, escala, puede_seguir):
        self.pedidos.append(("escribir", objetivo))
        return Hecho("escrito", None)

    def desplazar(self, tipo, puede_seguir):
        self.pedidos.append((tipo, ""))
        return Hecho("desplazado", None)

    def atajo(self, objetivo, puede_seguir):
        self.pedidos.append(("atajo", objetivo))
        return Hecho("atajo", None)


def ejecutor(foco=False):
    programas = Programas(leer_catalogo=list, listar=list, navegador=lambda: ("", ""), existe=lambda h: True)
    clicador, escritor = ClicadorQueAnota(), EscritorQueAnota()
    buscadas = []
    e = Ejecutor(programas, clicador=clicador, escritor=escritor, abrir_busqueda=buscadas.append)
    lecturas = []

    def leer_foco():
        lecturas.append(1)
        return foco

    e.foco_en_contrasena = leer_foco
    return e, clicador, escritor, buscadas, lecturas


@pytest.mark.parametrize("accion", [
    Accion("clic", "#2"), Accion("doble", "#2"), Accion("derecho", "#2"), Accion("escribir", "#2", "hola"),
])
def test_ninguna_accion_sobre_un_campo_de_contrasena(accion):
    e, clicador, escritor, _, _ = ejecutor()
    informe = e.ejecutar([accion], elementos_de_login(), ESCALA)
    assert clicador.pedidos == [] and escritor.pedidos == []
    assert informe.hechas[0].resultado == "contrasena"
    assert informe.mensaje_de_error == textos.CONTRASENA_LA_ESCRIBIS_VOS
    assert len(informe.marcas) == 1  # se le marca a la persona dónde va


def nueva_funcion(llamadas):
    from gauchada.acciones import Ejecutada

    def hacer(accion):
        llamadas.append(accion)
        return Ejecutada(accion, "hecho"), None

    return hacer


def test_un_tipo_de_accion_nuevo_tambien_queda_bloqueado():
    e, _, _, _, _ = ejecutor()
    llamadas = []
    e._funciones["arrastrar"] = nueva_funcion(llamadas)  # un tipo que se agregue después
    informe = e.ejecutar([Accion("arrastrar", "#2")], elementos_de_login(), ESCALA)
    assert llamadas == [] and informe.hechas[0].resultado == "contrasena"
    informe = e.ejecutar([Accion("arrastrar", "#3")], elementos_de_login(), ESCALA)  # sobre el botón, no es esta regla
    assert informe.hechas[0].resultado != "contrasena"


def test_un_tipo_nuevo_sin_destino_con_el_foco_en_una_contrasena_no_se_hace():
    e, _, _, _, lecturas = ejecutor(foco=True)
    llamadas = []
    e._funciones["tecla"] = nueva_funcion(llamadas)
    informe = e.ejecutar([Accion("tecla", "")], elementos_de_login(), ESCALA)
    assert llamadas == [] and lecturas and informe.hechas[0].resultado == "contrasena"


def test_clic_por_coordenadas_sobre_la_contrasena_no_se_hace():
    e, clicador, _, _, _ = ejecutor()
    informe = e.ejecutar([Accion("clic", "400 420")], elementos_de_login(), ESCALA)
    assert clicador.pedidos == [] and informe.hechas[0].resultado == "contrasena"
    e.ejecutar([Accion("clic", "350 490")], elementos_de_login(), ESCALA)  # el botón Ingresar sí
    assert clicador.pedidos == [("clic", "350 490")]


def test_un_campo_que_mostro_la_contrasena_sigue_bloqueado_por_la_zona_tapada():
    contrasenas._guardar_ultimas([Zona(*CAMPO).con_margen()])
    e, clicador, escritor, _, _ = ejecutor()
    informe = e.ejecutar([Accion("escribir", "#2", "hola")], elementos_de_login(tipo_clave="campo"), ESCALA)
    assert escritor.pedidos == [] and informe.hechas[0].resultado == "contrasena"
    e.ejecutar([Accion("clic", "#1")], elementos_de_login(tipo_clave="campo"), ESCALA)  # el usuario, al lado, sí
    assert clicador.pedidos == [("clic", "#1")]


def test_atajo_con_el_foco_en_una_contrasena_o_sin_saber_no_se_hace():
    for foco in (True, None):
        e, _, escritor, _, _ = ejecutor(foco=foco)
        informe = e.ejecutar([Accion("atajo", "ctrl+v")], [], ESCALA)
        assert escritor.pedidos == [] and informe.hechas[0].resultado == "contrasena"
    e, _, escritor, _, _ = ejecutor(foco=False)
    e.ejecutar([Accion("atajo", "ctrl+c")], [], ESCALA)  # pegar pregunta siempre (H04): se prueba con copiar
    assert escritor.pedidos == [("atajo", "ctrl+c")]


def test_bajar_y_abrir_no_miran_el_foco():
    e, _, escritor, buscadas, lecturas = ejecutor(foco=True)
    e.ejecutar([Accion("bajar", "")], [], ESCALA)
    e.ejecutar([Accion("buscar", "clima en Rosario")], [], ESCALA)
    assert escritor.pedidos == [("bajar", "")] and len(buscadas) == 1 and lecturas == []


def test_buscar_o_escribir_una_clave_no_se_hace():
    e, _, escritor, buscadas, _ = ejecutor()
    e.ejecutar([Accion("buscar", "mi clave es 1234")], [], ESCALA)
    e.ejecutar([Accion("escribir", "#1", "el pin es 4321")], elementos_de_login(), ESCALA)
    assert buscadas == [] and escritor.pedidos == []


def test_defensa_doble_el_clicador_de_verdad_tambien_se_niega(monkeypatch):
    """Si alguien saltea la regla general, el clicador (T12) igual rechaza la contraseña."""
    monkeypatch.setenv("GAUCHADA_CLIC", "1")

    class Sistema:
        def __getattr__(self, nombre):
            raise AssertionError(f"no tenía que llegar a Windows: {nombre}")

    c = Clicador(sistema=Sistema(), leer=lambda escala: elementos_de_login(), activado=lambda: True)
    hecho = c.hacer("clic", "#2", elementos_de_login(), ESCALA, lambda: True)
    assert hecho.resultado == "contrasena"


# --- historial y registro ----------------------------------------------------------------


def test_el_historial_no_guarda_la_clave(tmp_path):
    h = Historial(carpeta=tmp_path / "hist")
    h.anotar("la del banco es 4455", textos.NO_CON_CLAVES)
    h.anotar(f"mi contraseña es {SECRETO}", f"Tu clave es {SECRETO}", ["escribir #2: contrasena"])
    h.anotar("la palabra clave del crucigrama", "Mirá lo que te marqué.")
    guardado = "".join(p.read_text(encoding="utf-8") for p in (tmp_path / "hist").iterdir())
    assert "4455" not in guardado and SECRETO not in guardado
    assert SIN_CONTRASENA in guardado
    assert "la palabra clave del crucigrama" in guardado


def test_el_registro_no_anota_claves():
    salida = io.StringIO()
    registrador = logging.getLogger("prueba-t14")
    registrador.propagate = False
    manejador = logging.StreamHandler(salida)
    registrador.addHandler(manejador)
    registrador.setLevel(logging.INFO)
    try:
        contrasenas.proteger_registro(registrador)
        contrasenas.proteger_registro(registrador)  # dos veces no suma dos filtros
        assert len(manejador.filters) == 1
        registrador.warning("Línea descartada de la respuesta: %r", f'pregunta "¿tu clave es {SECRETO}?"')
        registrador.info("Acción buscar %r: buscado", "el pin es 4321")
        registrador.info("Captura: se taparon %d zonas de contraseña", 1)
    finally:
        registrador.removeHandler(manejador)
    texto = salida.getvalue()
    assert SECRETO not in texto and "4321" not in texto
    assert texto.count(contrasenas.SIN_SECRETO_EN_REGISTRO) == 2
    assert "se taparon 1 zonas" in texto


def test_el_secreto_no_aparece_en_ningun_lado(tmp_path, caplog):
    """Punta a punta sin Windows: la persona dicta la clave y después pide algo normal."""
    caplog.set_level(logging.DEBUG)
    motor = MotorQueMira()
    h = Historial(carpeta=tmp_path / "hist")
    for pedido in (f"mi contraseña es {SECRETO}", "poné mi contraseña"):
        resultado = atender_pedido(pedido, motor, CapturaQueAnota(), lambda escala: elementos_de_login())
        h.anotar_resultado(pedido, resultado)
        assert SECRETO not in resultado.texto
    assert all(SECRETO not in p for p in motor.pedidos)
    assert motor.tapada is True
    assert SECRETO not in "".join(p.read_text(encoding="utf-8") for p in (tmp_path / "hist").iterdir())
    assert SECRETO not in caplog.text
    assert all(SECRETO not in e.nombre for e in elementos_de_login())


def test_el_mismo_campo_leido_dos_veces_no_cuenta_como_movido(monkeypatch):
    monkeypatch.setattr(contrasenas.time, "sleep", lambda s: None)
    z = Zona(*CAMPO)
    lecturas = iter([Lectura((z,), navegador=True), Lectura((z,), navegador=True), Lectura((z,), navegador=True)])
    contrasenas.capturar_tapando(pantalla_con_secreto, lambda: next(lecturas))
    assert contrasenas.ultimas_zonas() == [z.con_margen()]
