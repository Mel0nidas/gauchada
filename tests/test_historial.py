import json
from datetime import date, datetime, timedelta

import pytest

from gauchada import textos
from gauchada.historial import (
    SIN_CONTRASENA,
    Historial,
    carpeta_por_defecto,
    menciona_contrasena,
    resumir,
    tapar_contrasenas,
)
from gauchada.pedido import Resultado


class Reloj:
    def __init__(self, ahora: datetime) -> None:
        self.ahora = ahora

    def __call__(self) -> datetime:
        return self.ahora


# Contraseñas


@pytest.mark.parametrize(
    "texto",
    [
        "mi contraseña es perro123",
        "Mi Contrasena es perro123",
        "la clave es 4455",
        "el código es 998877",
        "el pin es 1234",
        "la contraseña de gmail es hola",
        "la clave del banco: 1234",
        "PIN = 4321",
        "ponele la clave 4455 al cajero",
        "el codigo que me llegó es 556677",
        "mi password es abc",
    ],
)
def test_detecta_contrasenas(texto):
    assert menciona_contrasena(texto)
    assert tapar_contrasenas(texto) == SIN_CONTRASENA


@pytest.mark.parametrize(
    "texto",
    [
        "¿cómo abro el correo?",
        "me olvidé la contraseña, ¿qué hago?",
        "¿cuál es la clave del wifi?",
        "quiero llamar a un cliente",
        "abrí el pinball",
        "el espinazo",
    ],
)
def test_no_tapa_pedidos_comunes(texto):
    assert not menciona_contrasena(texto)
    assert tapar_contrasenas(texto) == texto


# Resumen


def test_resumen_con_marcas():
    assert resumir(Resultado("Tocá acá", ["m1", "m2"])) == ["Dibujó 2 marcas"]
    assert resumir(Resultado("Tocá acá", ["m1"])) == ["Dibujó 1 marca"]


def test_resumen_solo_mensaje():
    assert resumir(Resultado("Hola")) == ["Solo mostró un mensaje"]


@pytest.mark.parametrize(
    "texto, esperado",
    [
        (textos.SIN_INTERNET, "Error: no había internet"),
        (textos.FALLA, "Error: Claude no pudo responder"),
        (textos.DEMORA, "Error: Claude tardó demasiado"),
        (textos.SIN_CAPTURA, "Error: no se pudo sacar la captura de la pantalla"),
        (textos.SIN_SESION.format(familiar="Ana"), "Error: Claude Code sin sesión iniciada"),
        (textos.SIN_CUPO_HOY + " Vuelvo mañana.", "Error: sin cupo de Claude"),
    ],
)
def test_resumen_de_errores(texto, esperado):
    assert resumir(Resultado(texto)) == [esperado]


def test_resumen_suma_acciones_futuras():
    class ConAcciones:
        texto = "Listo."
        marcas = []
        acciones = ["Abrió WhatsApp"]

    assert resumir(ConAcciones()) == ["Abrió WhatsApp"]


# Guardar y leer


def test_carpeta_por_defecto(localappdata_de_prueba):
    assert carpeta_por_defecto() == localappdata_de_prueba / "Gauchada" / "historial"


def test_anota_una_linea_json_por_pedido(tmp_path):
    reloj = Reloj(datetime(2026, 12, 18, 14, 3, 5, 123))
    h = Historial(tmp_path, reloj)
    assert h.anotar("¿cómo abro el correo?", "Tocá el sobre", ["Dibujó 1 marca"])
    archivo = tmp_path / "2026-12-18.txt"
    lineas = archivo.read_text(encoding="utf-8").splitlines()
    assert json.loads(lineas[0]) == {
        "momento": "2026-12-18T14:03:05",
        "pedido": "¿cómo abro el correo?",
        "mensaje": "Tocá el sobre",
        "acciones": ["Dibujó 1 marca"],
    }
    assert "¿cómo" in lineas[0]  # legible, sin escapes


def test_no_guarda_contrasenas(tmp_path):
    h = Historial(tmp_path, Reloj(datetime(2026, 12, 18, 10, 0)))
    h.anotar("entrá al banco, mi contraseña es perro123", "No puedo escribir contraseñas.", [])
    texto = (tmp_path / "2026-12-18.txt").read_text(encoding="utf-8")
    assert "perro123" not in texto
    assert SIN_CONTRASENA in texto


def test_anotar_resultado(tmp_path):
    h = Historial(tmp_path, Reloj(datetime(2026, 12, 18, 10, 0)))
    h.anotar_resultado("¿dónde está el correo?", Resultado("Ahí", ["m"]))
    [(dia, [entrada])] = h.leer()
    assert entrada.pedido == "¿dónde está el correo?"
    assert entrada.mensaje == "Ahí"
    assert entrada.acciones == ["Dibujó 1 marca"]


def test_lee_mas_reciente_arriba(tmp_path):
    reloj = Reloj(datetime(2026, 12, 17, 9, 0))
    h = Historial(tmp_path, reloj)
    h.anotar("ayer", "m")
    reloj.ahora = datetime(2026, 12, 18, 9, 0)
    h.anotar("hoy temprano", "m")
    reloj.ahora = datetime(2026, 12, 18, 11, 0)
    h.anotar("hoy tarde", "m")
    dias = h.leer()
    assert [d for d, _ in dias] == [date(2026, 12, 18), date(2026, 12, 17)]
    assert [e.pedido for e in dias[0][1]] == ["hoy tarde", "hoy temprano"]


def test_lineas_rotas_se_saltean(tmp_path):
    (tmp_path / "2026-12-18.txt").write_text('{roto\n{"momento": "2026-12-18T10:00:00", "pedido": "ok"}\n', encoding="utf-8")
    h = Historial(tmp_path, Reloj(datetime(2026, 12, 18, 12, 0)))
    [(_, [entrada])] = h.leer()
    assert entrada.pedido == "ok"
    assert entrada.acciones == []


def test_sin_historial_lista_vacia(tmp_path):
    assert Historial(tmp_path / "no-existe", Reloj(datetime(2026, 12, 18))).leer() == []


# Borrado a los 30 días


def _dia(carpeta, dia: date):
    (carpeta / f"{dia.isoformat()}.txt").write_text(
        json.dumps({"momento": f"{dia.isoformat()}T10:00:00", "pedido": "x", "mensaje": "", "acciones": []}) + "\n",
        encoding="utf-8",
    )


def test_borra_los_dias_con_mas_de_30_dias(tmp_path):
    tmp_path = tmp_path / "historial"
    tmp_path.mkdir()
    hoy = date(2026, 12, 18)
    for atras in (0, 29, 30, 31, 90):
        _dia(tmp_path, hoy - timedelta(days=atras))
    (tmp_path / "otra-cosa.txt").write_text("no tocar", encoding="utf-8")
    h = Historial(tmp_path, Reloj(datetime(2026, 12, 18, 8, 0)))
    assert h.limpiar_viejos() == 2
    quedan = sorted(p.name for p in tmp_path.iterdir())
    assert quedan == ["2026-11-18.txt", "2026-11-19.txt", "2026-12-18.txt", "otra-cosa.txt"]


def test_limpia_una_vez_por_dia_al_anotar(tmp_path):
    reloj = Reloj(datetime(2026, 12, 18, 8, 0))
    h = Historial(tmp_path, reloj)
    h.anotar("a", "m")
    _dia(tmp_path, date(2026, 11, 18))  # tiene 30 días hoy: se queda
    reloj.ahora = datetime(2026, 12, 18, 20, 0)
    h.anotar("b", "m")
    assert (tmp_path / "2026-11-18.txt").exists()
    reloj.ahora = datetime(2026, 12, 19, 8, 0)  # al día siguiente ya tiene 31
    h.anotar("c", "m")
    assert not (tmp_path / "2026-11-18.txt").exists()


def test_borrar_todo(tmp_path):
    h = Historial(tmp_path / "historial", Reloj(datetime(2026, 12, 18, 8, 0)))
    h.anotar("a", "m")
    assert h.borrar_todo()
    assert h.leer() == []
    assert h.borrar_todo()  # sin nada que borrar también anda


# Nunca falla


def test_si_no_puede_escribir_no_levanta(tmp_path, caplog):
    bloqueo = tmp_path / "es-un-archivo"
    bloqueo.write_text("x", encoding="utf-8")
    h = Historial(bloqueo / "historial", Reloj(datetime(2026, 12, 18, 8, 0)))
    assert h.anotar("a", "m") is False
    assert h.anotar_resultado("a", Resultado("m")) is False
    assert "No se pudo anotar" in caplog.text


def test_reloj_roto_no_levanta(tmp_path):
    def reloj():
        raise RuntimeError("sin hora")

    h = Historial(tmp_path, reloj)
    assert h.anotar("a", "m") is False
    assert h.limpiar_viejos() == 0
