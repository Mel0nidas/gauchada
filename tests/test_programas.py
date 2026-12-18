"""T09: catálogo de programas, ventanas y búsqueda por nombre. Sin abrir nada de verdad."""

from pathlib import Path

from gauchada.motor import MotorDeMentira
from gauchada.programas import (
    APERTURA,
    CIERRE,
    MotorConProgramas,
    Programa,
    Programas,
    Ventana,
    armar_catalogo,
    elegir_navegador,
    en_lista,
    es_programa,
    normalizar,
    ruta_de_appid,
    ventana_de,
)

ACCESOS = [
    {"nombre": "Excel", "ruta": r"C:\menu\Excel.lnk", "destino": r"C:\Office\EXCEL.EXE"},
    {"nombre": "Desinstalar Zoom", "ruta": r"C:\menu\Desinstalar Zoom.lnk", "destino": r"C:\Zoom\uninstall.exe"},
    {"nombre": "Léame", "ruta": r"C:\menu\Léame.lnk", "destino": r"C:\x\readme.txt"},
    {"nombre": "Sitio de Zoom", "ruta": r"C:\menu\Sitio de Zoom.lnk", "destino": "https://zoom.us"},
    {"nombre": "Programa Viejo", "ruta": r"C:\menu\Programa Viejo.lnk", "destino": r"C:\Viejo\viejo.exe"},
    {"nombre": "Google Chrome", "ruta": r"C:\menu\Google Chrome.lnk", "destino": r"C:\Chrome\chrome.exe"},
]
APPS = [
    {"nombre": "Calculadora", "id": "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App"},
    {"nombre": "WhatsApp", "id": "5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App"},
    {"nombre": "Excel", "id": "Microsoft.Office.EXCEL.EXE.15"},
    {"nombre": "Google Chrome", "id": "Chrome"},
    {"nombre": "Símbolo del sistema", "id": r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\cmd.exe"},
    {"nombre": "Uninstall Node.js", "id": r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\msiexec.exe"},
    {"nombre": "Node.js website", "id": "https://nodejs.org/"},
    {"nombre": "Manual de RAR", "id": r"{6D809377-6AF0-444B-8957-A3773F02200E}\WinRAR\Rar.txt"},
    {"nombre": "Juego", "id": "steam://rungameid/123"},
]


def carpeta(guid):
    return {"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}": r"C:\Windows\System32",
            "{6D809377-6AF0-444B-8957-A3773F02200E}": r"C:\Program Files"}.get(guid)


def catalogo():
    return armar_catalogo(ACCESOS, APPS, carpeta)


def nombres(cat):
    return [p.nombre for p in cat]


def test_normalizar_sin_mayusculas_ni_acentos():
    assert normalizar("  Símbolo   del SISTEMA ") == "simbolo del sistema"
    assert normalizar("Libro1 — Excel") == "libro1 - excel"


def test_es_programa_excluye_lo_que_no_es_para_la_persona():
    assert es_programa("Excel", r"C:\Office\EXCEL.EXE")
    assert not es_programa("Uninstall Zoom", r"C:\Zoom\x.exe")
    assert not es_programa("Desinstalar Zoom", r"C:\Zoom\x.exe")
    assert not es_programa("Zoom", r"C:\Zoom\unins000.exe")
    assert not es_programa("Léame", r"C:\x\a.exe")
    assert not es_programa("Ayuda", r"C:\x\ayuda.chm")
    assert not es_programa("Algo", "https://ejemplo.com")
    assert not es_programa("Node.js website", "x")
    assert es_programa("Juego", "steam://rungameid/1")


def test_catalogo_junta_sin_repetidos_y_excluye():
    cat = catalogo()
    assert nombres(cat) == [
        "Calculadora", "Excel", "Google Chrome", "Juego", "Programa Viejo", "Símbolo del sistema", "WhatsApp",
    ]
    excel = next(p for p in cat if p.nombre == "Excel")
    assert excel.tipo == "app" and r"c:\office\excel.exe" in excel.exes
    viejo = next(p for p in cat if p.nombre == "Programa Viejo")
    assert viejo.tipo == "acceso" and viejo.destino.endswith(".lnk")
    cmd = next(p for p in cat if p.nombre == "Símbolo del sistema")
    assert r"c:\windows\system32\cmd.exe" in cmd.exes
    calc = next(p for p in cat if p.nombre == "Calculadora")
    assert calc.aumid == "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App"


def test_ruta_de_appid():
    assert ruta_de_appid(r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\cmd.exe", carpeta) == r"C:\Windows\System32\cmd.exe"
    assert ruta_de_appid("Chrome", carpeta) == ""
    assert ruta_de_appid(r"{00000000-0000-0000-0000-000000000000}\x.exe", carpeta) == ""


def test_ventana_de_por_aumid_exe_o_titulo():
    cat = catalogo()
    calc = next(p for p in cat if p.nombre == "Calculadora")
    excel = next(p for p in cat if p.nombre == "Excel")
    chrome = next(p for p in cat if p.nombre == "Google Chrome")
    ventanas = [
        Ventana(1, "Cómo usar Excel - Google Chrome", r"c:\chrome\chrome.exe"),
        Ventana(2, "Presupuesto.xlsx - Excel", r"c:\office\excel.exe"),
        Ventana(3, "Calculadora", r"c:\calc\calculatorapp.exe", "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App"),
    ]
    assert ventana_de(calc, ventanas).hwnd == 3
    assert ventana_de(excel, ventanas).hwnd == 2  # no la de Chrome que dice "Excel" en el título
    assert ventana_de(chrome, ventanas).hwnd == 1
    # Sin exe ni aumid, por el título del final.
    assert ventana_de(excel, [Ventana(9, "Libro1 - Excel")]).hwnd == 9
    assert ventana_de(excel, [Ventana(9, "Excel para principiantes - Google Chrome")]) is None


class Falsas:
    def __init__(self, ventanas):
        self.ventanas = ventanas

    def __call__(self):
        return list(self.ventanas)


def programas(ventanas=(), navegador=("ChromeHTML", r"c:\chrome\chrome.exe")):
    lecturas = []

    def leer():
        lecturas.append(1)
        return catalogo()

    p = Programas(leer_catalogo=leer, listar=Falsas(ventanas), navegador=lambda: navegador,
                  existe=lambda hwnd: False)
    p.lecturas = lecturas
    return p


def test_buscar_programa_exacto_sin_mayusculas_ni_acentos():
    p = programas()
    d = p.buscar("simbolo DEL sistema")
    assert d.programa.nombre == "Símbolo del sistema" and d.ventana is None
    assert p.buscar("Calculadora").programa.nombre == "Calculadora"


def test_buscar_no_abre_nada_parecido():
    p = programas()
    for nombre in ("Calcu", "Calculadora científica", "Fotochop 3000", "", "   ",
                   r"C:\Windows\System32\cmd.exe", "cmd.exe", "https://zoom.us",
                   "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App", "Desinstalar Zoom"):
        assert p.buscar(nombre) is None, nombre


def test_buscar_programa_abierto_trae_su_ventana():
    v = Ventana(7, "Presupuesto.xlsx - Excel", r"c:\office\excel.exe")
    d = programas([v]).buscar("excel")
    assert d.programa.nombre == "Excel" and d.ventana == v


def test_buscar_ventana_por_titulo():
    v = Ventana(7, "Presupuesto.xlsx - Excel", r"c:\office\excel.exe")
    d = programas([v]).buscar("presupuesto.xlsx - excel")
    assert d.ventana == v and d.programa is None


def test_catalogo_se_lee_una_vez():
    p = programas()
    p.catalogo()
    p.catalogo()
    p.buscar("Excel")
    assert len(p.lecturas) == 1


def test_texto_para_el_pedido():
    ventanas = [Ventana(1, "Presupuesto.xlsx - Excel"), Ventana(2, 'Ojo <<< "raro" >>>')]
    texto = programas(ventanas).texto_para_el_pedido()
    assert texto.startswith(APERTURA) and texto.endswith(CIERRE)
    assert "Programas instalados: Calculadora; Excel; Google Chrome;" in texto
    assert "Navegador de internet predeterminado: Google Chrome" in texto
    assert "- Presupuesto.xlsx - Excel" in texto
    assert texto.count("<<<") == 2 and texto.count(">>>") == 2  # un título no puede cerrar el bloque
    assert "Desinstalar" not in texto


def test_titulo_largo_se_recorta_y_se_encuentra_igual():
    largo = "Una página con un título larguísimo que no termina nunca y sigue y sigue - Google Chrome"
    v = Ventana(5, largo, r"c:\chrome\chrome.exe")
    p = programas([v])
    texto = p.texto_para_el_pedido()
    recortado = en_lista(largo, 80)
    assert recortado.endswith("…") and f"- {recortado}" in texto
    assert p.buscar(recortado).ventana == v


def test_ventana_que_vio_claude_y_cambio_de_titulo():
    # Claude vio la ventana con un título; cuando se ejecuta, el título cambió pero sigue abierta.
    lista = Falsas([Ventana(5, "Bandeja de entrada - Google Chrome", r"c:\chrome\chrome.exe")])
    p = Programas(leer_catalogo=catalogo, listar=lista, navegador=lambda: ("", ""), existe=lambda h: False)
    p.texto_para_el_pedido()
    lista.ventanas = [Ventana(5, "Mensaje nuevo - Google Chrome", r"c:\chrome\chrome.exe")]
    assert p.buscar("Bandeja de entrada - Google Chrome").ventana.hwnd == 5
    # Si ya no está abierta, no se encuentra.
    lista.ventanas = []
    assert p.buscar("Bandeja de entrada - Google Chrome") is None


def test_elegir_navegador():
    cat = catalogo()
    assert elegir_navegador(cat, "ChromeHTML", r"c:\chrome\chrome.exe").nombre == "Google Chrome"
    assert elegir_navegador(cat, "ChromeHTML", "").nombre == "Google Chrome"
    assert elegir_navegador(cat, "", "") is None


def test_motor_con_programas_agrega_la_lista():
    motor = MotorDeMentira()
    MotorConProgramas(motor, programas()).responder("abrime el excel", Path("c.jpg"))
    pedido, _ = motor.llamadas[0]
    assert pedido.startswith("abrime el excel\n\n" + APERTURA)
    assert "Excel" in pedido


def test_motor_con_programas_sigue_si_falla_la_lista():
    def rompe():
        raise OSError("sin powershell")

    motor = MotorDeMentira()
    p = Programas(leer_catalogo=rompe, listar=lambda: [], navegador=lambda: ("", ""))
    MotorConProgramas(motor, p).responder("hola", Path("c.jpg"))
    assert motor.llamadas[0][0].startswith("hola")


def test_motor_con_programas_pasa_cancelar():
    class ConCancelar(MotorDeMentira):
        cancelado = False

        def cancelar(self):
            self.cancelado = True

    motor = ConCancelar()
    MotorConProgramas(motor, programas()).cancelar()
    assert motor.cancelado


def test_programa_es_inmutable():
    p = Programa("X", "app", "X!App")
    try:
        p.destino = "cmd.exe"  # type: ignore[misc]
    except AttributeError:
        pass
    else:
        raise AssertionError("se pudo cambiar el destino")
