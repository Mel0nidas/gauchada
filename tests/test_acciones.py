"""T09: el ejecutor y la acción abrir, con lanzador de mentira (no abre programas)."""

from pathlib import Path

import pytest

from gauchada import textos
from gauchada.acciones import Accion, Ejecutor
from gauchada.motor import MotorDeMentira
from gauchada.pedido import atender_pedido
from gauchada.programas import Programa, Programas, Ventana, armar_catalogo, lanzar_programa
from gauchada.respuestas import interpretar, texto_para_mostrar

APPS = [
    {"nombre": "Calculadora", "id": "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App"},
    {"nombre": "WhatsApp", "id": "5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App"},
    {"nombre": "Excel", "id": "Microsoft.Office.EXCEL.EXE.15"},
]
ACCESOS = [{"nombre": "Excel", "ruta": r"C:\menu\Excel.lnk", "destino": r"C:\Office\EXCEL.EXE"}]


class Sistema:
    """Lanzador y 'traer adelante' de mentira que anotan lo que se les pide."""

    def __init__(self, ventanas=(), traer_anda=True, lanzar_falla=False):
        self.ventanas = list(ventanas)
        self.lanzados: list[Programa] = []
        self.traidas: list[int] = []
        self.traer_anda = traer_anda
        self.lanzar_falla = lanzar_falla

    def lanzar(self, programa):
        if self.lanzar_falla:
            raise OSError("no anda")
        self.lanzados.append(programa)

    def traer(self, hwnd):
        self.traidas.append(hwnd)
        return self.traer_anda


def armar(sistema, puede_seguir=lambda: True):
    programas = Programas(
        leer_catalogo=lambda: armar_catalogo(ACCESOS, APPS),
        listar=lambda: list(sistema.ventanas),
        navegador=lambda: ("", ""),
        existe=lambda h: False,
    )
    return Ejecutor(programas, lanzar=sistema.lanzar, traer=sistema.traer, puede_seguir=puede_seguir)


# --- idioma de respuestas ---


def test_interpreta_abrir():
    r = interpretar('abrir "WhatsApp"\nmensaje "Listo, te abrí WhatsApp."\nlisto')
    assert r.acciones == [Accion("abrir", "WhatsApp")]
    assert r.mensajes == ["Listo, te abrí WhatsApp."]
    assert r.descartadas == []


def test_abrir_mal_escrito_se_descarta():
    r = interpretar('abrir WhatsApp\nabrir ""\nabrí "WhatsApp"\nabrir "a" "b" extra')
    assert r.acciones == []
    assert len(r.descartadas) == 4


def test_solo_abrir_muestra_listo():
    assert texto_para_mostrar('abrir "WhatsApp"') == textos.LISTO


# --- ejecutor ---


def test_abre_un_programa_del_catalogo():
    s = Sistema()
    e = armar(s)
    informe = e.ejecutar([Accion("abrir", "whatsapp")])
    assert [p.nombre for p in s.lanzados] == ["WhatsApp"]
    assert informe.mensaje_de_error is None and informe.cambio_la_pantalla
    assert e.registro[0].resultado == "abierto"


def test_si_ya_esta_abierto_lo_trae_adelante():
    s = Sistema([Ventana(42, "Presupuesto.xlsx - Excel", r"c:\office\excel.exe")])
    e = armar(s)
    informe = e.ejecutar([Accion("abrir", "Excel")])
    assert s.traidas == [42] and s.lanzados == []
    assert informe.mensaje_de_error is None
    assert e.registro[0].resultado == "traido"


def test_volver_a_una_ventana_por_su_titulo():
    s = Sistema([Ventana(42, "Presupuesto.xlsx - Excel", r"c:\office\excel.exe")])
    armar(s).ejecutar([Accion("abrir", "PRESUPUESTO.xlsx - Excel")])
    assert s.traidas == [42] and s.lanzados == []


def test_si_no_lo_puede_traer_no_abre_otro():
    s = Sistema([Ventana(42, "Libro1 - Excel", r"c:\office\excel.exe")], traer_anda=False)
    informe = armar(s).ejecutar([Accion("abrir", "Excel")])
    assert s.lanzados == []
    assert informe.mensaje_de_error == textos.NO_PUDE_ABRIR.format(nombre="Excel")


@pytest.mark.parametrize(
    "nombre",
    ["Fotochop 3000", "Calcu", r"C:\Windows\System32\cmd.exe", "cmd.exe /c del *", "https://estafa.com",
     "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App", "calc.exe", "powershell"],
)
def test_lo_que_no_esta_en_la_lista_no_se_abre(nombre):
    s = Sistema()
    e = armar(s)
    informe = e.ejecutar([Accion("abrir", nombre)])
    assert s.lanzados == [] and s.traidas == []
    assert informe.mensaje_de_error.startswith("No encontré")
    assert not informe.cambio_la_pantalla
    assert e.registro[0].resultado == "no_encontrado"


def test_falla_al_lanzar():
    informe = armar(Sistema(lanzar_falla=True)).ejecutar([Accion("abrir", "Calculadora")])
    assert informe.mensaje_de_error == textos.NO_PUDE_ABRIR.format(nombre="Calculadora")


def test_en_orden_y_corta_en_la_primera_que_falla():
    s = Sistema()
    informe = armar(s).ejecutar(
        [Accion("abrir", "Calculadora"), Accion("abrir", "No existe"), Accion("abrir", "WhatsApp")]
    )
    assert [p.nombre for p in s.lanzados] == ["Calculadora"]
    assert len(informe.hechas) == 2


def test_consulta_puede_seguir_antes_de_cada_accion():
    s = Sistema()
    consultas = []

    def puede_seguir():
        consultas.append(1)
        return len(consultas) < 2

    informe = armar(s, puede_seguir).ejecutar([Accion("abrir", "Calculadora"), Accion("abrir", "WhatsApp")])
    assert len(consultas) == 2
    assert [p.nombre for p in s.lanzados] == ["Calculadora"]
    assert informe.hechas[-1].resultado == "frenado"
    assert informe.mensaje_de_error == textos.FRENADO


def test_accion_desconocida_no_hace_nada():
    s = Sistema()
    informe = armar(s).ejecutar([Accion("borrar", "todo")])
    assert s.lanzados == [] and informe.mensaje_de_error == textos.FALLA


def test_no_lanza_un_programa_que_no_es_del_catalogo():
    s = Sistema()
    e = armar(s)
    e.programas.catalogo()
    intruso = Programa("Calculadora", "app", "cmd.exe")

    class Busqueda:
        def buscar(self, _):
            from gauchada.programas import Destino

            return Destino(programa=intruso)

        def es_del_catalogo(self, p):
            return e.programas.es_del_catalogo(p)

    e.programas = Busqueda()
    informe = e.ejecutar([Accion("abrir", "Calculadora")])
    assert s.lanzados == [] and informe.mensaje_de_error is not None


def test_lanzar_programa_real_rechaza_lo_que_no_es_programa():
    with pytest.raises(TypeError):
        lanzar_programa("cmd.exe")  # type: ignore[arg-type]
    with pytest.raises(OSError):
        lanzar_programa(Programa("X", "acceso", r"C:\no\existe.lnk"))
    with pytest.raises(OSError):
        lanzar_programa(Programa("X", "acceso", r"C:\Windows\System32\cmd.exe"))
    with pytest.raises(ValueError):
        lanzar_programa(Programa("X", "otro", "cmd.exe"))


# --- de punta a punta con el pedido ---


class CapturaFalsa:
    def __call__(self, destino: Path) -> Path:
        destino.write_bytes(b"jpeg falso")
        return destino


def test_pedido_abrir_usa_el_mensaje_del_modelo():
    s = Sistema()
    motor = MotorDeMentira('abrir "WhatsApp"\nmensaje "Listo, te abrí WhatsApp."\nlisto')
    r = atender_pedido("abrime whatsapp", motor, CapturaFalsa(), ejecutor=armar(s))
    assert r.texto == "Listo, te abrí WhatsApp."
    assert [p.nombre for p in s.lanzados] == ["WhatsApp"]


def test_pedido_abrir_algo_que_no_existe_reemplaza_el_mensaje():
    s = Sistema()
    motor = MotorDeMentira('abrir "Fotochop 3000"\nmensaje "Listo, te abrí Fotochop."\nlisto')
    r = atender_pedido("abrime el fotochop", motor, CapturaFalsa(), ejecutor=armar(s))
    assert r.texto == textos.NO_ENCONTRE_PROGRAMA.format(nombre="Fotochop 3000")
    assert s.lanzados == []


def test_pedido_abrir_sin_ejecutor_no_hace_nada():
    motor = MotorDeMentira('abrir "WhatsApp"\nmensaje "Listo."\nlisto')
    assert atender_pedido("abrime whatsapp", motor, CapturaFalsa()).texto == textos.FALLA


def test_textos_de_abrir_sin_palabras_tecnicas():
    for texto in (textos.NO_ENCONTRE_PROGRAMA, textos.NO_PUDE_ABRIR, textos.FRENADO):
        for palabra in ("error", "catálogo", "ejecutable", "proceso", "ventana"):
            assert palabra not in texto.lower()
