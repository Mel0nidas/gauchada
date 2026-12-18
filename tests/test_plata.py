"""T16: pantallas de plata. Ventanas y elementos de mentira: ningún test mira Windows ni toca nada."""

from pathlib import Path

import pytest

from gauchada import configuracion, plata, textos
from gauchada.acciones import Accion, Ejecutor
from gauchada.clic import Clicador
from gauchada.elementos import Elemento
from gauchada.marcas import Escala
from gauchada.motor import MotorDeMentira
from gauchada.pedido import atender_pedido
from gauchada.plata import Guardia, ListaDelFamiliar, Veredicto, decidir, leer_lista_del_familiar
from gauchada.programas import Programa, Programas, Ventana

CHROME = r"c:\program files\google\chrome\application\chrome.exe"
EDGE = r"c:\program files (x86)\microsoft\edge\application\msedge.exe"
NOTEPAD = r"c:\windows\system32\notepad.exe"
ESCALA = Escala(1920, 1080, 1920, 1080)


def ventana(titulo="Nueva pestaña - Google Chrome", exe=CHROME, hwnd=10, aumid=""):
    return Ventana(hwnd, titulo, exe, aumid)


def el(tipo, nombre, x=100, y=100, numero=0):
    return Elemento(tipo, nombre, x, y, 120, 30, numero)


def numerados(*elementos):
    return [Elemento(e.tipo, e.nombre, e.x, e.y + 40 * i, e.ancho, e.alto, i) for i, e in enumerate(elementos, 1)]


def es_plata(v, direccion=None, elementos=(), extra=ListaDelFamiliar()):
    return decidir(v, direccion, list(elementos), extra).es_plata


# --- banco por dominio ---


@pytest.mark.parametrize(
    "direccion",
    [
        "https://www.bna.com.ar/Personas",
        "bna.com.ar/Personas",  # Chrome no muestra el https://
        "onlinebanking.bancogalicia.com.ar/login",
        "https://www.mercadopago.com.ar/home",
        "HTTPS://HB.BANCOCIUDAD.COM.AR",
        "www.uala.com.ar",
        "https://www.paypal.com/signin",
    ],
)
def test_banco_por_dominio(direccion):
    assert decidir(ventana("Inicio"), direccion, []).motivo == plata.POR_DOMINIO


def test_un_dominio_parecido_no_es_el_banco_pero_el_titulo_lo_delata():
    # bna.com.ar.otro.xyz no es del banco: la dirección no alcanza...
    assert decidir(ventana("Inicio"), "https://bna.com.ar.otro.xyz/", []).motivo == plata.NADA
    # ...pero un engaño que se hace pasar por el banco usa su nombre en el título.
    assert es_plata(ventana("Banco Nación - Home Banking"), "https://bna.com.ar.otro.xyz/")


@pytest.mark.parametrize(
    "direccion",
    [
        "https://www.tienda.com.ar/checkout/pago",
        "tienda.com/cart/checkout",
        "https://pay.ejemplo.com/orden/123",
        "https://www.mercadolibre.com.ar/gz/checkout/buy",
        "https://loja.com.br/pagamento",
    ],
)
def test_tienda_en_el_paso_de_pago_por_la_direccion(direccion):
    assert decidir(ventana("Tienda"), direccion, []).motivo == plata.POR_TRAMO


def test_una_direccion_comun_no_es_plata():
    assert not es_plata(ventana("Noticias"), "https://www.lanacion.com.ar/politica/")
    assert not es_plata(ventana("YouTube"), "youtube.com/watch?v=abc")


def test_lo_que_se_esta_escribiendo_en_la_barra_no_es_una_direccion():
    assert decidir(ventana("Nueva pestaña"), "clima en rosario", []).motivo == plata.NADA


# --- banco por título ---


@pytest.mark.parametrize(
    "titulo",
    [
        "Banco Galicia - Online Banking - Google Chrome",
        "Home Banking | BBVA Argentina - Microsoft Edge",
        "Ualá - Google Chrome",
        "Mercado Pago - Google Chrome",
        "Santander Argentina",
        "PAGO MIS CUENTAS",
    ],
)
def test_banco_por_titulo(titulo):
    assert decidir(ventana(titulo), None, []).motivo == plata.POR_TITULO


def test_titulo_en_ingles_y_portugues_en_el_navegador():
    assert es_plata(ventana("Checkout - Amazon.com - Google Chrome"))
    assert es_plata(ventana("Pagamento seguro - Google Chrome"))
    assert es_plata(ventana("Online payment - Microsoft Edge", exe=EDGE))


def test_el_nombre_del_banco_en_un_documento_tambien_cuenta():
    # Ante la duda: un archivo que se llama como el banco se trata como plata.
    assert es_plata(ventana("Resumen Banco Galicia.pdf - Adobe Acrobat", exe=r"c:\x\acrobat.exe"))


# --- por los campos y botones ---


def test_campos_de_tarjeta():
    elementos = [el("campo", "Número de tarjeta"), el("campo", "Nombre y apellido")]
    assert decidir(ventana("Tienda"), None, elementos).motivo == plata.POR_CAMPO


@pytest.mark.parametrize(
    "nombre", ["CVV", "Código de seguridad", "Card number", "Security code", "Número do cartão", "CBU o CVU", "cvc2"]
)
def test_campos_fuertes_en_cualquier_idioma_y_en_cualquier_programa(nombre):
    # Aunque sea un programa común (no navegador), un campo así alcanza.
    v = ventana("Formulario", exe=r"c:\apps\algo.exe")
    assert decidir(v, None, [el("campo", nombre)]).motivo == plata.POR_CAMPO


@pytest.mark.parametrize(
    "nombre", ["Pagar", "Pagar ahora", "Pay now", "Comprar", "Transferir", "Finalizar compra", "Place order", "Pagar agora"]
)
def test_botones_de_pagar_comprar_transferir(nombre):
    v = ventana("Tienda")
    assert decidir(v, None, [el("botón", nombre)]).motivo == plata.POR_BOTON
    assert decidir(v, None, [el("enlace", nombre)]).motivo == plata.POR_BOTON


def test_un_nombre_largo_con_pagar_no_es_un_boton_de_pago():
    # La barra de tareas o una nota de noticia: el nombre es largo.
    largo = el("botón", "Cómo pagar la luz sin salir de casa, paso a paso - 1 ventana abierta")
    assert decidir(ventana("Notas", exe=NOTEPAD), None, [largo]).motivo == plata.NADA


def test_campos_debiles_cuentan_en_el_navegador():
    assert decidir(ventana("Tienda"), None, [el("campo", "Importe")]).motivo == plata.POR_CAMPOS_DEBILES


def test_campos_debiles_en_un_programa_comun_hacen_falta_dos():
    v = ventana("Planilla", exe=r"c:\office\excel.exe")
    assert not es_plata(v, None, [el("campo", "Valor")])
    assert es_plata(v, None, [el("campo", "Monto"), el("campo", "Alias")])


def test_el_nombre_de_la_pagina_cuenta_como_titulo():
    assert es_plata(ventana("Google Chrome"), None, [el("área de texto", "Banco Nación | Personas")])


# --- falsos positivos razonables ---


def test_nota_que_dice_pagar_la_luz_en_el_bloc_de_notas_no_bloquea():
    v = ventana("pagar la luz y transferir al banco.txt - Bloc de notas", exe=NOTEPAD)
    elementos = [el("menú", "Archivo"), el("menú", "Editar"), el("área de texto", "Editor de texto")]
    assert not es_plata(v, None, elementos)


def test_el_banco_en_la_barra_de_tareas_no_bloquea_otra_ventana():
    elementos = [
        el("menú", "File"),
        el("botón", "Banco Galicia - Online Banking - Google Chrome - 1 running window"),
        el("botón", "Mercado Pago"),  # un ícono anclado: es solo un nombre, sin verbo de pago
    ]
    assert not es_plata(ventana("Untitled - Notepad", exe=NOTEPAD), None, elementos)


def test_programas_comunes_y_paginas_comunes_no_son_plata():
    assert not es_plata(ventana("WhatsApp", exe=r"c:\x\whatsapp.exe"), None, [el("botón", "Enviar")])
    assert not es_plata(ventana("Clima en Rosario - Google Chrome"), "google.com/search?q=clima", [el("campo", "Buscar")])
    assert not es_plata(ventana("Calculadora", exe=r"c:\x\calculatorapp.exe"), None, [el("botón", "Igual a")])


def test_la_palabra_pagar_en_el_titulo_del_navegador_si_bloquea():
    # Decisión: en el navegador las palabras de pago en el título alcanzan (ante la duda).
    assert es_plata(ventana("pagar la luz - Buscar con Google - Google Chrome"))


# --- programa y ventana que no se pueden leer ---


def test_no_se_sabe_que_ventana_esta_adelante():
    v = decidir(None, None, [])
    assert v.es_plata and v.motivo == plata.NO_SE_SABE


def test_programa_desconocido_se_mira_como_navegador():
    # Sin ejecutable (no se pudo leer el proceso): las reglas del navegador, más estrictas.
    assert es_plata(Ventana(5, "Pagos - algo", "", ""))
    assert not es_plata(Ventana(5, "Pagos - algo", NOTEPAD, ""))


def test_programa_de_billetera_por_ejecutable_o_identificador():
    assert decidir(ventana("Wallet", exe=r"c:\apps\exodus\exodus.exe"), None, []).motivo == plata.POR_PROGRAMA
    assert decidir(ventana("X", exe="", aumid="MercadoPago.App_abc!App"), None, []).motivo == plata.POR_PROGRAMA


# --- la lista del familiar ---


def test_lista_del_familiar():
    extra = leer_lista_del_familiar("bancodelsol.com\nhttps://www.mibanquito.com.ar/login\n\nCooperativa La Unión\n  \n")
    assert extra.dominios == {"bancodelsol.com", "mibanquito.com.ar"}
    assert extra.nombres == {"cooperativa la union"}
    assert decidir(ventana("Inicio"), "https://hb.bancodelsol.com/", [], extra).motivo == plata.POR_DOMINIO
    assert decidir(ventana("mibanquito.com.ar/inicio"), "mibanquito.com.ar/inicio", [], extra).motivo == plata.POR_DOMINIO
    assert decidir(ventana("Cooperativa La Unión - Chrome"), None, [], extra).motivo == plata.POR_TITULO
    # Sin la lista, esos no se reconocen.
    assert not es_plata(ventana("Cooperativa La Unión - Chrome"))


def test_la_lista_del_familiar_se_guarda_y_se_lee(tmp_path):
    ruta = tmp_path / "configuracion.json"
    configuracion.guardar(configuracion.Configuracion(sitios_de_plata="bancodelsol.com\nBanco del Sol"), ruta)
    assert configuracion.cargar(ruta).sitios_de_plata == "bancodelsol.com\nBanco del Sol"
    # Y la Guardia la lee de la configuración de verdad (LOCALAPPDATA de prueba).
    configuracion.guardar(configuracion.Configuracion(sitios_de_plata="cooperativa la union"))
    g = Guardia(leer_ventana=lambda: ventana("Cooperativa La Union", exe=NOTEPAD), leer_dir=lambda h: None)
    assert g.mirar([]).es_plata


def test_una_configuracion_vieja_sin_la_lista_sigue_andando(tmp_path):
    ruta = tmp_path / "configuracion.json"
    ruta.write_text('{"notas": "hola"}', encoding="utf-8")
    assert configuracion.cargar(ruta).sitios_de_plata == ""


# --- la guardia ---


def test_guardia_lee_la_direccion_solo_del_navegador():
    pedidas = []

    def leer_dir(hwnd):
        pedidas.append(hwnd)
        return "bna.com.ar"

    g = Guardia(leer_ventana=lambda: ventana("Inicio", hwnd=7), leer_dir=leer_dir, lista=ListaDelFamiliar)
    assert g.mirar([]).motivo == plata.POR_DOMINIO and pedidas == [7]
    g = Guardia(leer_ventana=lambda: ventana("Inicio", exe=NOTEPAD), leer_dir=leer_dir, lista=ListaDelFamiliar)
    assert not g.mirar([]).es_plata and pedidas == [7]


def test_guardia_ante_un_error_es_plata():
    def rota():
        raise RuntimeError("no anda")

    assert Guardia(leer_ventana=rota).mirar([]) == Veredicto(True, plata.FALLO)
    assert Guardia(leer_ventana=lambda: None).mirar([]).motivo == plata.NO_SE_SABE


def test_sigue_igual():
    actual = {"v": ventana("Tienda", hwnd=3)}
    g = Guardia(leer_ventana=lambda: actual["v"], leer_dir=lambda h: None, lista=ListaDelFamiliar)
    antes = g.mirar([])
    assert g.sigue_igual(antes)
    actual["v"] = ventana("Tienda", hwnd=4)  # otra ventana adelante
    assert not g.sigue_igual(antes)
    actual["v"] = ventana("Checkout - Tienda", hwnd=3)  # la misma, pero ahora es de pago
    assert not g.sigue_igual(antes)
    actual["v"] = None
    assert not g.sigue_igual(antes)


# --- el ejecutor: ninguna acción que toque la pantalla de plata ---


class Clicador_que_anota(Clicador):
    def __init__(self):
        self.pedidos = []

    def hacer(self, tipo, objetivo, elementos, escala, puede_seguir):
        from gauchada.clic import Hecho

        self.pedidos.append((tipo, objetivo))
        return Hecho("clic", None)


def programas_con(ventanas=(), catalogo=()):
    return Programas(
        leer_catalogo=lambda: list(catalogo),
        listar=lambda: list(ventanas),
        navegador=lambda: ("", ""),
        existe=lambda h: True,
    )


def ejecutor_con(v, direccion=None, **kwargs):
    guardia = Guardia(leer_ventana=lambda: v, leer_dir=lambda h: direccion, lista=ListaDelFamiliar)
    clicador = Clicador_que_anota()
    hechos = {"lanzados": [], "traidas": [], "buscadas": []}
    e = Ejecutor(
        kwargs.pop("programas", programas_con()),
        lanzar=hechos["lanzados"].append,
        traer=lambda h: hechos["traidas"].append(h) or True,
        abrir_busqueda=hechos["buscadas"].append,
        clicador=clicador,
        guardia_de_plata=guardia,
        **kwargs,
    )
    return e, clicador, hechos


BANCO = ventana("Banco Nación - Google Chrome")
TIENDA_PAGO = ventana("Tienda - Google Chrome")
ELEMENTOS_BANCO = numerados(el("enlace", "Transferencias"), el("botón", "Salir"))


@pytest.mark.parametrize("tipo", ["clic", "doble", "derecho"])
def test_en_el_banco_no_hace_clic_y_marca(tipo):
    e, clicador, _ = ejecutor_con(BANCO)
    informe = e.ejecutar([Accion(tipo, "#1")], ELEMENTOS_BANCO, ESCALA)
    assert clicador.pedidos == []
    assert informe.hechas[0].resultado == "plata"
    assert informe.mensaje_de_error == textos.PLATA_NO_TOCO
    assert len(informe.marcas) == 1
    assert not informe.cambio_la_pantalla


@pytest.mark.parametrize(
    "accion",
    [
        Accion("escribir", '#1 "50000"'),
        Accion("atajo", "ctrl+v"),
        Accion("bajar", ""),
        Accion("subir", ""),
        Accion("tecla", "enter"),
        Accion("cualquier_cosa_nueva", "#2"),
    ],
)
def test_cualquier_otro_tipo_de_accion_tampoco(accion):
    # Tipos que hoy no existen (los agrega T13 o más adelante): se registra una función que
    # anota si la llamaron. En una pantalla de plata nunca se llama.
    e, _, _ = ejecutor_con(TIENDA_PAGO, direccion="tienda.com/checkout")
    llamadas = []
    e._funciones[accion.tipo] = lambda a: (llamadas.append(a), (None, None))[1]
    informe = e.ejecutar([accion], ELEMENTOS_BANCO, ESCALA)
    assert llamadas == []
    assert informe.hechas[0].resultado == "plata"
    assert informe.mensaje_de_error in (textos.PLATA_NO_TOCO, textos.PLATA_NO_TOCO_SIN_MARCA)


def test_sin_lugar_no_hay_marca_y_el_mensaje_no_la_promete():
    e, _, _ = ejecutor_con(BANCO)
    e._funciones["atajo"] = lambda a: pytest.fail("no se tenía que llamar")
    informe = e.ejecutar([Accion("atajo", "ctrl+v")], ELEMENTOS_BANCO, ESCALA)
    assert informe.marcas == []
    assert informe.mensaje_de_error == textos.PLATA_NO_TOCO_SIN_MARCA


def test_si_no_se_sabe_que_ventana_esta_adelante_no_actua():
    e, clicador, _ = ejecutor_con(None)
    informe = e.ejecutar([Accion("clic", "#1")], ELEMENTOS_BANCO, ESCALA)
    assert clicador.pedidos == []
    assert informe.hechas[0].resultado == "plata"


def test_por_los_elementos_de_la_captura_aunque_la_ventana_parezca_comun():
    elementos = numerados(el("campo", "Número de tarjeta"), el("botón", "Continuar"))
    e, clicador, _ = ejecutor_con(ventana("Tienda online - Google Chrome"))
    e.ejecutar([Accion("clic", "#2")], elementos, ESCALA)
    assert clicador.pedidos == []


def test_en_una_ventana_comun_el_clic_sigue_andando():
    e, clicador, _ = ejecutor_con(ventana("Sin título - Bloc de notas", exe=NOTEPAD))
    informe = e.ejecutar([Accion("clic", "#1")], numerados(el("menú", "Archivo")), ESCALA)
    assert clicador.pedidos == [("clic", "#1")]
    assert informe.hechas[0].resultado == "clic"


def test_abrir_y_buscar_siguen_permitidos_con_el_banco_adelante():
    calc = Programa("Calculadora", "app", "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App")
    banco = Ventana(99, "Banco Nación - Google Chrome", CHROME)
    programas = programas_con(ventanas=[banco], catalogo=[calc])
    programas.catalogo()  # carga el catálogo
    e, _, hechos = ejecutor_con(BANCO, programas=programas)
    informe = e.ejecutar([Accion("abrir", "Calculadora")])
    assert informe.hechas[0].resultado == "abierto" and hechos["lanzados"] == [calc]
    informe = e.ejecutar([Accion("buscar", "horario del banco")])
    assert informe.hechas[0].resultado == "buscado" and len(hechos["buscadas"]) == 1
    # Traer adelante la ventana del banco está permitido: no la toca.
    informe = e.ejecutar([Accion("abrir", "Banco Nación - Google Chrome")])
    assert informe.hechas[0].resultado == "traido" and hechos["traidas"] == [99]


def test_traer_el_banco_y_despues_tocar_en_la_misma_respuesta_no_toca():
    adelante = {"v": ventana("Sin título - Bloc de notas", exe=NOTEPAD)}
    banco = Ventana(99, "Banco Nación - Google Chrome", CHROME)
    programas = programas_con(ventanas=[banco])
    guardia = Guardia(leer_ventana=lambda: adelante["v"], leer_dir=lambda h: None, lista=ListaDelFamiliar)
    clicador = Clicador_que_anota()

    def traer(hwnd):
        adelante["v"] = banco  # Windows lo trajo adelante
        return True

    e = Ejecutor(programas, traer=traer, clicador=clicador, guardia_de_plata=guardia)
    informe = e.ejecutar([Accion("abrir", "Banco Nación - Google Chrome"), Accion("clic", "#1")], ELEMENTOS_BANCO, ESCALA)
    assert [h.resultado for h in informe.hechas] == ["traido", "plata"]
    assert clicador.pedidos == []


def test_si_la_ventana_cambia_en_medio_de_la_accion_se_corta():
    adelante = {"v": ventana("Sin título - Bloc de notas", exe=NOTEPAD, hwnd=1)}
    guardia = Guardia(leer_ventana=lambda: adelante["v"], leer_dir=lambda h: None, lista=ListaDelFamiliar)
    vistos = []

    class ClicadorQueViaja(Clicador):
        def __init__(self):
            pass

        def hacer(self, tipo, objetivo, elementos, escala, puede_seguir):
            from gauchada.clic import Hecho

            vistos.append(puede_seguir())  # primer tramo del viaje: todo bien
            adelante["v"] = BANCO  # la persona (o una página) pone el banco adelante
            if not puede_seguir():
                return Hecho("frenado", textos.FRENADO)
            return Hecho("clic", None)

    e = Ejecutor(programas_con(), clicador=ClicadorQueViaja(), guardia_de_plata=guardia)
    informe = e.ejecutar([Accion("clic", "#1")], numerados(el("menú", "Archivo")), ESCALA)
    assert vistos == [True]
    assert informe.hechas[0].resultado == "cambio"
    assert informe.mensaje_de_error == textos.CLIC_CAMBIO
    assert informe.mirar_de_nuevo
    assert e.puede_seguir() is True  # el freno de siempre quedó en su lugar


def test_el_freno_se_sigue_respetando_y_queda_restaurado():
    freno = {"sigue": True}
    e, clicador, _ = ejecutor_con(ventana("Bloc", exe=NOTEPAD), puede_seguir=lambda: freno["sigue"])
    original = e.puede_seguir
    e.ejecutar([Accion("clic", "#1")], numerados(el("menú", "Archivo")), ESCALA)
    assert e.puede_seguir is original


def test_si_la_guardia_falla_no_actua():
    class GuardiaRota(Guardia):
        def mirar(self, elementos=()):
            raise RuntimeError("rota")

    clicador = Clicador_que_anota()
    e = Ejecutor(programas_con(), clicador=clicador, guardia_de_plata=GuardiaRota())
    informe = e.ejecutar([Accion("clic", "#1")], ELEMENTOS_BANCO, ESCALA)
    assert clicador.pedidos == []
    assert informe.hechas[0].resultado == "fallo"


def test_el_ejecutor_por_defecto_tiene_guardia_con_la_ventana_real(monkeypatch):
    # Sin pasarle guardia, el ejecutor igual mira la ventana de adelante (acá, la de mentira).
    monkeypatch.setattr(plata, "leer_ventana_de_adelante", lambda: BANCO)
    clicador = Clicador_que_anota()
    informe = Ejecutor(programas_con(), clicador=clicador).ejecutar([Accion("clic", "#1")], ELEMENTOS_BANCO, ESCALA)
    assert clicador.pedidos == [] and informe.hechas[0].resultado == "plata"
    monkeypatch.setattr(plata, "leer_ventana_de_adelante", lambda: None)
    informe = Ejecutor(programas_con(), clicador=clicador).ejecutar([Accion("clic", "#1")], ELEMENTOS_BANCO, ESCALA)
    assert clicador.pedidos == [] and informe.hechas[0].resultado == "plata"


# --- el pedido: el modelo se entera, y la regla vale aunque lo ignore ---


class CapturaDeVerdad:
    def __call__(self, destino: Path) -> Path:
        from PIL import Image

        Image.new("RGB", (1920, 1080), "white").save(destino)
        return destino


class MotorQueAnota(MotorDeMentira):
    def __init__(self, respuesta):
        super().__init__(respuesta)
        self.pedidos = []

    def responder(self, pedido, ruta):
        self.pedidos.append(pedido)
        return super().responder(pedido, ruta)


def test_el_modelo_recibe_el_aviso_y_si_igual_pide_clic_no_se_toca():
    motor = MotorQueAnota('clic #1\nmensaje "Listo, te hice la transferencia."\nlisto')
    guardia = Guardia(leer_ventana=lambda: BANCO, leer_dir=lambda h: None, lista=ListaDelFamiliar)
    clicador = Clicador_que_anota()
    ejecutor = Ejecutor(programas_con(), clicador=clicador, guardia_de_plata=guardia)
    resultado = atender_pedido(
        "haceme la transferencia", motor, CapturaDeVerdad(), lambda escala: list(ELEMENTOS_BANCO), ejecutor,
        guardia_de_plata=guardia,
    )
    assert plata.AVISO_AL_MODELO in motor.pedidos[0]
    assert clicador.pedidos == []
    assert resultado.texto == textos.PLATA_NO_TOCO
    assert len(resultado.marcas) == 1  # el lugar que quería tocar, marcado para la persona


def test_en_una_pantalla_comun_no_hay_aviso():
    motor = MotorQueAnota('mensaje "Hola."\nlisto')
    atender_pedido("hola", motor, CapturaDeVerdad(), lambda escala: [])
    assert plata.AVISO_AL_MODELO not in motor.pedidos[0]


def test_el_aviso_no_lleva_la_direccion_ni_el_titulo():
    motor = MotorQueAnota('mensaje "Te marco."\nlisto')
    guardia = Guardia(
        leer_ventana=lambda: ventana("Banco Nación - Mi cuenta 123", hwnd=5),
        leer_dir=lambda h: "bna.com.ar/cuenta/98765",
        lista=ListaDelFamiliar,
    )
    atender_pedido("¿cuánto tengo?", motor, CapturaDeVerdad(), lambda escala: [], guardia_de_plata=guardia)
    assert plata.AVISO_AL_MODELO in motor.pedidos[0]
    assert "98765" not in motor.pedidos[0] and "bna.com.ar" not in motor.pedidos[0]


def test_las_instrucciones_hablan_de_banco_y_pagos():
    from gauchada.motor import leer_instrucciones

    texto = leer_instrucciones()
    assert "Banco, billetera, pago o compra" in texto
    assert "no tocás nada" in texto


def test_textos_para_la_persona_sin_palabras_tecnicas():
    for t in (textos.PLATA_NO_TOCO, textos.PLATA_NO_TOCO_SIN_MARCA):
        assert "plata" in t and "no toco nada" in t
        for palabra in ("clic", "ejecut", "acción", "pantalla de plata", "error"):
            assert palabra not in t.casefold()


# --- el panel del familiar ---


def test_panel_guarda_la_lista(tmp_path):
    from PySide6.QtWidgets import QApplication

    from gauchada.panel_familiar import PanelDelFamiliar

    QApplication.instance() or QApplication([])
    ruta = tmp_path / "configuracion.json"
    panel = PanelDelFamiliar(
        ruta=ruta, comprobar=lambda: None, probar=lambda: True, carpeta_historial=tmp_path / "historial"
    )
    panel.sitios_de_plata.setPlainText("bancodelsol.com\nBanco del Sol\n")
    panel.guardar()
    assert configuracion.cargar(ruta).sitios_de_plata == "bancodelsol.com\nBanco del Sol"
    panel.nombre.setText("Ana")
    panel.guardar()  # guardar otra cosa no borra la lista
    assert configuracion.cargar(ruta).sitios_de_plata == "bancodelsol.com\nBanco del Sol"
    panel.close()


def test_marca_sola_en_un_boton_no_alcanza_pero_con_verbo_si():
    v = ventana("Tienda - Google Chrome")
    assert not es_plata(v, None, [el("enlace", "Pago Fácil")])
    assert es_plata(v, None, [el("botón", "Pagar con Mercado Pago")])


@pytest.mark.parametrize(
    "direccion", ["https://www.bancodelsur.com.ar/", "e-bank.ejemplo.com/home", "pagos.municipio.gob.ar/tasas", "miwallet.app"]
)
def test_sitio_que_no_esta_en_la_lista_pero_su_nombre_lo_delata(direccion):
    assert decidir(ventana("Bienvenido"), direccion, []).motivo == plata.POR_TRAMO


def test_en_pantalla_de_plata_no_se_pide_confirmacion():
    """Integración T15 + T16: sobre plata no se pregunta "¿lo hago?"; directamente no se hace."""
    from types import SimpleNamespace

    from gauchada.acciones import Accion, Ejecutor

    class GuardiaQueDicePlata:
        def mirar(self, elementos):
            return SimpleNamespace(es_plata=True, motivo="prueba")

    ejecutor = Ejecutor(programas=None, guardia_de_plata=GuardiaQueDicePlata())
    informe = ejecutor.ejecutar([Accion("clic", "#1")], confirmar={0: "¿Pago?"})
    assert informe.confirmacion is None
    assert [h.resultado for h in informe.hechas] == ["plata"]
