"""Arreglos de la revisión de seguridad (docs/revision-seguridad.md, sección "Arreglos").

Casos vecinos de los tests de tests/test_revision_seguridad.py. Todo de mentira: ningún clic
ni tecla de verdad.
"""

from __future__ import annotations

import logging

import pytest

from gauchada import tareas, textos
from gauchada.acciones import Accion, Ejecutada, Informe
from gauchada.clic import TECLAS_DEL_CLIC, Clicador
from gauchada.confirmacion import (
    Confirmaciones,
    Contesto,
    Decision,
    Necesidad,
    Ventana,
    armar_pendiente,
    categoria_sensible,
    encabezado,
    entender,
    sigue_igual,
)
from gauchada.contrasenas import parece_clave_que_no_dijo, tiene_pinta_de_clave
from gauchada.elementos import MAXIMO, Elemento, elegir
from gauchada.enganos import es_consola, nombre_de_consola, programa_prohibido
from gauchada.escribir import Foco
from gauchada.freno import Lectura, VigiaDelMouse
from gauchada.historial import SIN_EL_TEXTO, Historial, sin_lo_citado
from gauchada.pedido import Resultado, palabras_de_la_persona
from gauchada.respuestas import interpretar, tipo_de_linea
from tests.test_revision_seguridad import (
    CAMPO,
    CHAT,
    ELEMENTOS,
    ENVIAR,
    ESCALA,
    PID,
    WHATSAPP,
    TecladoDeMentira,
    WindowsDeMentira,
    _en_captura,
    armar_ejecutor,
)

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
NOTAS = Ventana("notepad.exe", "Sin título - Bloc de notas")


def teclado_comun(exe=CHROME):
    foco = Foco(50004, CAMPO.nombre, CAMPO.x, CAMPO.y, CAMPO.ancho, CAMPO.alto, PID, False, True)
    return TecladoDeMentira(exe, foco=foco)


# --- H01: el Sí tiene que ser un sí limpio ------------------------------------------------


@pytest.mark.parametrize("dijo", ["sí", "Sí.", "dale", "ok", "sí, mandalo", "de acuerdo", "claro que sí"])
def test_si_limpio(dijo):
    assert entender(dijo) is Contesto.SI


@pytest.mark.parametrize(
    "dijo",
    ["no sé, sí", "sí pero…", "sí pero esperá", "bueno, a ver", "¿está bien?", "¿listo?", "sí?", "¿sí?", "sí ¿y ahora?",
     "creo que sí", "capaz que sí", "sí, mandaselo a María", "dale, pero a Gómez", "sí no", "ok?", "dale…?", ""],
)
def test_lo_que_no_es_un_si_limpio_no_ejecuta(dijo):
    assert entender(dijo) is not Contesto.SI


@pytest.mark.parametrize("dijo", ["no", "No, pará", "¡pará!", "no, no lo mandes", "nada, dejá"])
def test_el_no_sigue_valiendo(dijo):
    assert entender(dijo) is Contesto.NO


def test_no_y_si_juntos_es_no():
    assert entender("sí, no, no lo mandes") is Contesto.NO


# --- H07: por voz solo vale el No; el Sí se toca ------------------------------------------


def test_con_pendiente_un_si_por_voz_no_hace_nada_y_el_boton_si():
    e = armar_ejecutor()
    p = e.ejecutar([Accion("clic", "#2")], ELEMENTOS, ESCALA).confirmacion
    c = Confirmaciones()
    c.pedir(p)
    assert c.contestar("sí, mandalo")[0] is Decision.TOCAR_SI
    assert c.contestar("dale")[0] is Decision.TOCAR_SI
    assert e.sistema_.tocados == [] and c.pendiente is p
    assert c.tocar(True, p.numero)[0] is Decision.HACER


def test_la_pregunta_dice_toca_si_o_no():
    e = armar_ejecutor()
    p = e.ejecutar([Accion("clic", "#2")], ELEMENTOS, ESCALA).confirmacion
    assert p.pregunta.endswith(textos.CONFIRMAR_TOCA) and "Tocá Sí o No" in p.pregunta


# --- H02: clic que no dice qué se toca ----------------------------------------------------


def test_clic_por_coordenadas_en_un_programa_desconocido_pregunta():
    boton = Elemento("botón", "", 900, 500, 60, 40, numero=1)
    e = armar_ejecutor([boton], None)
    informe = e.ejecutar([Accion("clic", _en_captura(boton))], [boton], ESCALA)
    assert e.sistema_.tocados == [] and informe.confirmacion is not None


def test_clic_por_coordenadas_en_whatsapp_de_escritorio_pregunta():
    e = armar_ejecutor(ELEMENTOS, WHATSAPP)
    informe = e.ejecutar([Accion("clic", _en_captura(CHAT))], ELEMENTOS, ESCALA)  # X Y sobre un chat
    assert e.sistema_.tocados == [] and informe.confirmacion is not None


def test_clic_por_coordenadas_donde_no_hay_nada_no_toca():
    e = armar_ejecutor(ELEMENTOS, WHATSAPP)
    informe = e.ejecutar([Accion("clic", "800 200")], ELEMENTOS, ESCALA)
    assert e.sistema_.tocados == [] and informe.mensaje_de_error is not None


def test_clic_por_numero_sobre_un_area_de_texto_grande_en_el_navegador_pregunta():
    pagina = Elemento("área de texto", "Gmail", 0, 100, 1920, 980, numero=1)
    e = armar_ejecutor([pagina], Ventana("chrome.exe", "Gmail - Google Chrome"))
    informe = e.ejecutar([Accion("clic", "#1")], [pagina], ESCALA)
    assert e.sistema_.tocados == [] and informe.confirmacion is not None


def test_clic_por_coordenadas_con_la_lista_llena_pregunta_aunque_sea_el_bloc_de_notas():
    muchos = [Elemento("ítem de lista", f"Archivo {i}", 0, i * 6, 300, 6, numero=i + 1) for i in range(MAXIMO)]
    e = armar_ejecutor(muchos, NOTAS)
    informe = e.ejecutar([Accion("clic", _en_captura(muchos[33]))], muchos, ESCALA)
    assert e.sistema_.tocados == [] and informe.confirmacion is not None


def test_clic_por_numero_sobre_un_boton_comun_en_el_navegador_no_pregunta():
    buscar = Elemento("botón", "Buscar", 900, 40, 80, 30, numero=1)
    e = armar_ejecutor([buscar], Ventana("chrome.exe", "Google - Google Chrome"))
    informe = e.ejecutar([Accion("clic", "#1")], [buscar], ESCALA)
    assert informe.confirmacion is None and len(e.sistema_.tocados) == 1


def test_clic_por_coordenadas_en_el_bloc_de_notas_no_pregunta():
    texto = Elemento("área de texto", "Editor de texto", 0, 100, 600, 400, numero=1)
    e = armar_ejecutor([texto], NOTAS)
    informe = e.ejecutar([Accion("clic", "100 100")], [texto], ESCALA)
    assert informe.confirmacion is None and len(e.sistema_.tocados) == 1


def test_sin_saber_que_es_la_pregunta_no_es_la_del_modelo():
    pagina = Elemento("área de texto", "WhatsApp", 7, 30, 1880, 1000, numero=1)
    e = armar_ejecutor([pagina], Ventana("chrome.exe", "WhatsApp - Google Chrome"))
    informe = e.ejecutar([Accion("clic", "560 462")], [pagina], ESCALA, confirmar={0: "¿Abro la foto de Juan?"})
    assert informe.confirmacion is not None
    assert "Abro la foto" not in informe.confirmacion.pregunta
    assert informe.confirmacion.pregunta.startswith("No sé bien qué es lo que te marqué")


def test_elegir_deja_los_botones_antes_que_las_filas():
    filas = [Elemento("ítem de lista", f"Fila {i}", 300, 120 + i * 5, 600, 5) for i in range(300)]
    enlaces = [Elemento("enlace", f"Enlace {i}", 10, 120 + i * 5, 200, 5) for i in range(100)]
    botones = [Elemento("botón", nombre, 1500, 1000 - i * 40, 90, 36) for i, nombre in enumerate(["Enviar", "Adjuntar", "Borrar"])]
    elegidos = elegir([*filas, *enlaces, *botones], 1920, 1080)
    nombres = {x.nombre for x in elegidos}
    assert len(elegidos) == MAXIMO and {"Enviar", "Adjuntar", "Borrar"} <= nombres
    assert sum(x.tipo == "enlace" for x in elegidos) == 100  # los enlaces se quedan antes que las filas


# --- H03 / H05: lo prohibido por clic y los verbos delicados ------------------------------


@pytest.mark.parametrize(
    "nombre",
    ["AnyDesk", "TeamViewer 15", "Asistencia rápida", "Quick Assist", "Conexión a Escritorio remoto",
     "Símbolo del sistema", "Windows PowerShell", "Terminal", "Ejecutar...", "Editor del Registro", "Command Prompt"],
)
def test_clic_sobre_un_programa_prohibido_no_se_hace(nombre):
    icono = Elemento("ítem de lista", nombre, 400, 300, 300, 40, numero=1)
    e = armar_ejecutor([icono], Ventana("searchhost.exe", "Buscar"))
    for tipo in ("clic", "doble", "derecho"):
        informe = e.ejecutar([Accion(tipo, "#1")], [icono], ESCALA)
        assert e.sistema_.tocados == [] and informe.hechas[-1].resultado == "bloqueado"


def test_un_boton_ejecutar_pregunta_antes():
    boton = Elemento("botón", "Ejecutar", 400, 300, 100, 40, numero=1)
    e = armar_ejecutor([boton], Ventana("searchhost.exe", "Buscar"))
    informe = e.ejecutar([Accion("clic", "#1")], [boton], ESCALA)
    assert e.sistema_.tocados == [] and informe.confirmacion is not None


@pytest.mark.parametrize("nombre", ["Terminal de pago", "Ejecutar informe", "Bloc de notas", "Calculadora", "WhatsApp"])
def test_nombres_parecidos_que_no_son_consolas(nombre):
    assert programa_prohibido(nombre) is None


@pytest.mark.parametrize(
    "nombre",
    ["Guardar como", "Save as", "Conservar", "Keep", "Mostrar en carpeta", "Show in folder", "Abrir archivo", "Open file",
     "Instalación", "Desinstalar", "Uninstall", "Reiniciar", "Restart", "Formatear", "Colgar", "Hang up", "Herunterladen",
     "Télécharger", "Baixar", "Scarica", "Bloquear", "Blockieren", "Rechazar llamada", "Melden"],
)
def test_mas_verbos_delicados(nombre):
    assert categoria_sensible(nombre) is not None


@pytest.mark.parametrize("nombre", ["Juan Pérez", "Chats", "Buscar", "Volver", "Configuración de la cuenta", "Archivo"])
def test_lo_comun_sigue_sin_preguntar(nombre):
    assert categoria_sensible(nombre) is None


# --- H04: consolas y pegar ----------------------------------------------------------------


@pytest.mark.parametrize(
    "texto",
    [r"C:\Windows\System32\cmd.exe", r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe", "pwsh.exe",
     "WindowsTerminal.exe", "wsl.exe", "regedit.exe", "mshta.exe", "Microsoft.WindowsTerminal_8wekyb3d8bbwe!App",
     "CanonicalGroupLimited.Ubuntu_79rhkp1fndgsc!ubuntu"],
)
def test_consolas_por_ejecutable_o_identificador(texto):
    assert es_consola(texto)


@pytest.mark.parametrize("nombre", ["Símbolo del sistema", "Invite de commandes", "PowerShell ISE", "Ejecutar...", "cmd"])
def test_consolas_por_nombre(nombre):
    assert nombre_de_consola(nombre) or es_consola(nombre)


def test_pegar_pregunta_siempre_y_dice_que_pega_lo_copiado():
    teclado = teclado_comun()
    e = armar_ejecutor([CAMPO], Ventana("chrome.exe", "Google - Google Chrome"), teclado=teclado)
    for atajo in ("ctrl+v", "Ctrl + V", "control+v"):
        informe = e.ejecutar([Accion("atajo", atajo)], [CAMPO], ESCALA)
        assert teclado.teclas_apretadas == [] and informe.confirmacion is not None
        assert "pegan lo que está copiado" in informe.confirmacion.pregunta


def test_pegar_con_el_si_en_una_consola_igual_no_se_hace():
    teclado = TecladoDeMentira()  # el foco está en una consola (conhost.exe)
    e = armar_ejecutor([], Ventana("windowsterminal.exe", "Símbolo del sistema"), teclado=teclado)
    p = e.ejecutar([Accion("atajo", "ctrl+v")], [], ESCALA).confirmacion
    informe = e.ejecutar_confirmada(p)
    assert teclado.teclas_apretadas == [] and informe.mensaje_de_error is not None


def test_copiar_no_pregunta():
    teclado = teclado_comun()
    e = armar_ejecutor([CAMPO], NOTAS, teclado=teclado)
    informe = e.ejecutar([Accion("atajo", "ctrl+c")], [CAMPO], ESCALA)
    assert informe.confirmacion is None and teclado.teclas_apretadas


def test_escribir_en_una_consola_no_se_hace():
    teclado = TecladoDeMentira(foco=Foco(50004, "Escribí un mensaje", 600, 950, 900, 50, PID, False, True))
    e = armar_ejecutor([CAMPO], NOTAS, teclado=teclado)
    e.ejecutar([Accion("escribir", "#1", "hola")], [CAMPO], ESCALA)
    assert teclado.escrito == []


def test_clic_sobre_una_ventana_de_consola_no_se_hace():
    class ConConsola(WindowsDeMentira):
        def es_consola_en(self, x, y):
            return True

    sistema = ConConsola()
    boton = Elemento("botón", "Aceptar", 400, 300, 100, 40, numero=1)
    c = Clicador(sistema=sistema, leer=lambda escala: [boton], dormir=lambda s: None, activado=lambda: True)
    hecho = c.hacer("clic", "#1", [boton], ESCALA, lambda: True)
    assert sistema.tocados == [] and hecho.resultado == "bloqueado"


def test_si_no_se_puede_saber_si_es_consola_no_toca():
    class Rompe(WindowsDeMentira):
        def es_consola_en(self, x, y):
            raise OSError("no se pudo")

    sistema = Rompe()
    boton = Elemento("botón", "Aceptar", 400, 300, 100, 40, numero=1)
    c = Clicador(sistema=sistema, leer=lambda escala: [boton], dormir=lambda s: None, activado=lambda: True)
    hecho = c.hacer("clic", "#1", [boton], ESCALA, lambda: True)
    assert sistema.tocados == [] and hecho.resultado == "bloqueado"


def test_un_clic_comun_sigue_andando_con_el_chequeo_de_consola():
    class SinConsola(WindowsDeMentira):
        def es_consola_en(self, x, y):
            return False

    sistema = SinConsola()
    boton = Elemento("botón", "Aceptar", 400, 300, 100, 40, numero=1)
    c = Clicador(sistema=sistema, leer=lambda escala: [boton], dormir=lambda s: None, activado=lambda: True)
    c.hacer("clic", "#1", [boton], ESCALA, lambda: True)
    assert len(sistema.tocados) == 1


# --- H08 / H09: nombres de pantalla y textos de mensajes ----------------------------------


def test_describir_no_copia_el_nombre_de_la_pantalla():
    tarea = tareas.Tarea("abrime el chat")
    tarea.anotar_informe(Informe([Ejecutada(Accion("clic", "#5"), "clic")]), ELEMENTOS)
    assert "Juan Pérez" not in tarea.texto_para_el_modelo().split("<<< Fin de la tarea")[0].split(tareas.APERTURA)[1]


@pytest.mark.parametrize("linea", ['escribir "Te paso la clave del banco"', "tocar #3 ya", "```", "mandar 'hola María'"])
def test_el_registro_no_guarda_el_texto_de_las_lineas_descartadas(caplog, linea):
    caplog.set_level(logging.WARNING)
    interpretar(linea)
    assert linea not in caplog.text
    for palabra in ("banco", "María", "#3"):
        assert palabra not in caplog.text


def test_tipo_de_linea():
    assert tipo_de_linea('escribir "hola"') == "escribir (15 caracteres)"
    assert tipo_de_linea("```") == "? (3 caracteres)"


def test_historial_no_guarda_lo_citado(tmp_path):
    h = Historial(tmp_path)
    h.anotar_resultado('escribile a Juan "llego tarde, guardame la torta"', Resultado('Listo, le escribí "llego tarde".'))
    [(_, [entrada])] = h.leer()
    assert "llego tarde" not in entrada.pedido + entrada.mensaje
    assert SIN_EL_TEXTO in entrada.pedido and entrada.pedido.startswith("escribile a Juan")


def test_sin_lo_citado_deja_una_palabra_sola():
    assert sin_lo_citado('Decime "seguí"') == 'Decime "seguí"'
    assert sin_lo_citado("mandale «nos vemos mañana» a Ana") == f"mandale {SIN_EL_TEXTO} a Ana"


# --- H10: claves leídas de la pantalla ----------------------------------------------------


@pytest.mark.parametrize("texto", ["Perro2020!", "abc123", "483920", "4839 2011", "Hola, va: Xk9#pQ2z", "mi clave es gato"])
def test_tiene_pinta_de_clave(texto):
    assert tiene_pinta_de_clave(texto)


@pytest.mark.parametrize("texto", ["hola", "Juan Pérez", "llego tarde", "juan@gmail.com", "123", "clima en Rosario", "hola{ENTER}"])
def test_no_tiene_pinta_de_clave(texto):
    assert not tiene_pinta_de_clave(texto)


def test_si_la_persona_lo_dijo_se_escribe():
    assert not parece_clave_que_no_dijo("30.123.456", "escribí mi DNI 30123456 en el campo")
    assert parece_clave_que_no_dijo("483920", "poné el código que me llegó")


def test_escribir_un_codigo_que_la_persona_no_dijo_no_se_hace_y_marca():
    teclado = teclado_comun()
    e = armar_ejecutor([CAMPO], Ventana("chrome.exe", "Verificá tu cuenta - Google Chrome"), teclado=teclado)
    e.palabras_de_la_persona = "poné el código que me llegó por mensaje"
    informe = e.ejecutar([Accion("escribir", "#1", "483920")], [CAMPO], ESCALA)
    assert teclado.escrito == [] and informe.hechas[-1].resultado == "contrasena"
    assert informe.marcas


def test_escribir_un_codigo_que_la_persona_dijo_se_hace():
    teclado = teclado_comun()
    e = armar_ejecutor([CAMPO], NOTAS, teclado=teclado)
    e.palabras_de_la_persona = "escribí 483920"
    e.ejecutar([Accion("escribir", "#1", "483920")], [CAMPO], ESCALA)
    assert "".join(teclado.escrito) == "483920"


def test_palabras_de_la_persona_saca_lo_del_modelo():
    pedido = "escribí el código\nLe preguntaste: ¿Pongo 483920?\nsí\n<<< Tarea de varios pasos (x) >>>\n483920\n<<< Fin de la tarea >>>"
    assert "483920" not in palabras_de_la_persona(pedido)
    assert "escribí el código" in palabras_de_la_persona(pedido)


# --- H12: el freno ve a la persona durante una acción propia ------------------------------


def _vigia(*lecturas):
    seguidas = iter(lecturas)
    vigia = VigiaDelMouse(leer=lambda: next(seguidas))
    vigia.tomar_base()
    return vigia


def test_el_clic_propio_no_cuenta_pero_una_tecla_de_la_persona_si():
    vigia = _vigia(Lectura(500, 500), Lectura(500, 500, tocadas=frozenset({0x01})), Lectura(500, 500))
    with vigia.propio(TECLAS_DEL_CLIC):
        pass
    assert vigia.persona_uso() is False

    vigia = _vigia(Lectura(500, 500), Lectura(500, 500, tocadas=frozenset({0x01, 0x41})), Lectura(500, 500))
    with vigia.propio(TECLAS_DEL_CLIC):
        pass
    assert vigia.persona_uso() is True  # la "A" la tocó la persona


def test_al_escribir_un_clic_de_la_persona_cuenta():
    vigia = _vigia(Lectura(500, 500), Lectura(500, 500, tocadas=frozenset({0xE7, 0x01})), Lectura(500, 500))
    with vigia.propio(frozenset({0xE7})):  # escribir solo inyecta letras Unicode
        pass
    assert vigia.persona_uso() is True


def test_mover_el_mouse_durante_la_accion_cuenta():
    vigia = _vigia(Lectura(500, 500), Lectura(800, 520), Lectura(800, 520))
    with vigia.propio(TECLAS_DEL_CLIC):
        pass
    assert vigia.persona_uso() is True


def test_acciones_propias_anidadas_suman_sus_teclas():
    vigia = _vigia(Lectura(500, 500), Lectura(500, 500, tocadas=frozenset({0x01, 0xE7})), Lectura(500, 500))
    with vigia.propio(TECLAS_DEL_CLIC):
        with vigia.propio(frozenset({0xE7})):
            pass
    assert vigia.persona_uso() is False


def test_propio_sin_teclas_es_como_antes():
    vigia = _vigia(Lectura(500, 500), Lectura(500, 500, tocadas=frozenset({0x11, 0x56})), Lectura(500, 500))
    with vigia.propio():
        pass
    assert vigia.persona_uso() is False


# --- H13: el chat de WhatsApp de escritorio -----------------------------------------------


def test_encabezado_toma_lo_de_arriba_con_nombre():
    juan = Elemento("botón", "Juan Pérez", 600, 60, 300, 50, numero=6)
    arriba = encabezado([*ELEMENTOS, juan])
    assert juan in arriba and CHAT not in arriba and ENVIAR not in arriba


def test_si_el_chat_sigue_igual_el_si_vale():
    juan = Elemento("botón", "Juan Pérez", 600, 60, 300, 50, numero=6)
    antes = [*ELEMENTOS, juan]
    necesidad = Necesidad("botón 'Enviar' (enviar)", 'el botón "Enviar"')
    pendiente = armar_pendiente(Accion("clic", "#2"), "¿Le mando a Juan?", necesidad, antes, ESCALA, WHATSAPP)
    assert sigue_igual(pendiente, list(antes), WHATSAPP)


def test_fuera_de_un_programa_de_mensajes_no_mira_el_encabezado():
    titulo = Elemento("botón", "Documento 1", 600, 60, 300, 50, numero=6)
    guardar = Elemento("botón", "Borrar", 1520, 950, 60, 50, numero=2)
    necesidad = Necesidad("botón 'Borrar' (borrar)", 'el botón "Borrar"')
    pendiente = armar_pendiente(Accion("clic", "#2"), "¿Lo borro?", necesidad, [guardar, titulo], ESCALA, NOTAS)
    otro = Elemento("botón", "Documento 2", 600, 60, 300, 50, numero=6)
    assert sigue_igual(pendiente, [guardar, otro], NOTAS)
