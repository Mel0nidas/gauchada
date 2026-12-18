import json
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

from gauchada import textos
from gauchada.diagnostico import (
    SIN_CUPO,
    SIN_SESION,
    Diagnostico,
    cuando_vuelve,
    diagnosticar,
    extraer_hora_de_vuelta,
    simulacion,
    texto_sin_cupo,
    texto_sin_sesion,
)
from gauchada.motor import ErrorDelMotor, MotorClaudeCode, TipoDeError
from gauchada.pedido import atender_pedido, mensaje_de_error

AHORA = datetime(2026, 12, 18, 14, 20)  # viernes
CAPTURA = Path("C:/tmp/gauchada-captura-x/pantalla.jpg")

# Salida observada de verdad (Claude Code 2.1.332) sin sesión iniciada, código de salida 1.
SALIDA_SIN_SESION = json.dumps({
    "type": "result", "subtype": "success", "is_error": True, "terminal_reason": "api_error",
    "api_error_status": None, "result": "Not logged in · Please run /login",
})


def salida_error(texto: str, **extra) -> str:
    return json.dumps({"type": "result", "subtype": "success", "is_error": True, "result": texto, **extra})


@pytest.fixture(autouse=True)
def sin_simulacion(monkeypatch):
    monkeypatch.delenv("GAUCHADA_SIMULAR", raising=False)


# --- diagnosticar ---------------------------------------------------------------

def test_sin_sesion_observado():
    assert diagnosticar(SALIDA_SIN_SESION, "", 1) == Diagnostico(SIN_SESION)


@pytest.mark.parametrize("texto", [
    "Invalid API key · Please run /login",
    "OAuth token has expired. Please obtain a new token or refresh your existing token.",
    "API Error: 401 {\"type\":\"error\",\"error\":{\"type\":\"authentication_error\"}}",
    "No iniciaste sesión. Ejecutá /login",
])
def test_sin_sesion_por_texto(texto):
    assert diagnosticar(salida_error(texto), "", 1).tipo == SIN_SESION


def test_sin_sesion_por_estado_401():
    assert diagnosticar(salida_error("algo", api_error_status=401), "", 1).tipo == SIN_SESION


def test_sin_sesion_en_stderr_sin_json():
    assert diagnosticar("", "Error: not logged in", 1).tipo == SIN_SESION


@pytest.mark.parametrize("texto", [
    "You've hit your session limit · resets 6pm",
    "You've hit your weekly limit · resets Dec 20, 9am (America/Buenos_Aires)",
    "Claude AI usage limit reached|1766087400",
    "API Error: 429 {\"type\":\"error\",\"error\":{\"type\":\"rate_limit_error\"}}",
    "Alcanzaste el límite de uso. Se restablece a las 18.",
])
def test_sin_cupo_por_texto(texto):
    assert diagnosticar(salida_error(texto), "", 1, ahora=AHORA).tipo == SIN_CUPO


def test_sin_cupo_por_estado_429():
    assert diagnosticar(salida_error("algo", api_error_status=429), "", 1).tipo == SIN_CUPO


def test_sin_cupo_trae_la_hora():
    d = diagnosticar(salida_error("You've hit your session limit · resets 6pm"), "", 1, ahora=AHORA)
    assert d.vuelve_a == datetime(2026, 12, 18, 18, 0)


def test_sin_cupo_con_epoch_en_el_json():
    d = diagnosticar(salida_error("usage limit reached", rate_limit={"resets_at": 1766087400}), "", 1)
    assert d.vuelve_a == datetime.fromtimestamp(1766087400)


def test_respuesta_buena_que_habla_de_limites_no_es_error():
    ok = json.dumps({"type": "result", "subtype": "success", "is_error": False,
                     "result": 'mensaje "Dice: usage limit reached, resets 6pm"\nlisto'})
    assert diagnosticar(ok, "", 0) is None


@pytest.mark.parametrize("texto", [
    "Server is temporarily limiting requests (not your usage limit)",
    "API Error: 529 Overloaded",
    "API Error: Connection error",
    "",
])
def test_otros_errores_no_se_diagnostican(texto):
    assert diagnosticar(salida_error(texto), "", 1) is None


def test_salida_basura_sin_motivo():
    assert diagnosticar("basura", "", 1) is None


# --- hora de vuelta -------------------------------------------------------------

@pytest.mark.parametrize("texto, esperado", [
    ("resets 6pm", datetime(2026, 12, 18, 18, 0)),
    ("resets at 6:30pm", datetime(2026, 12, 18, 18, 30)),
    ("resets 9am", datetime(2026, 12, 19, 9, 0)),  # ya pasó hoy: es mañana
    ("resets 12am", datetime(2026, 12, 19, 0, 0)),
    ("resets 18:00", datetime(2026, 12, 18, 18, 0)),
    ("resets Dec 20, 9am (America/Buenos_Aires)", datetime(2026, 12, 20, 9, 0)),
    ("resets Jan 2, 10:15am", datetime(2027, 1, 2, 10, 15)),
    ("Se restablece a las 18.", datetime(2026, 12, 18, 18, 0)),
])
def test_extraer_hora(texto, esperado):
    assert extraer_hora_de_vuelta(texto, AHORA) == esperado


def test_extraer_hora_epoch():
    assert extraer_hora_de_vuelta("limit reached|1766087400", AHORA) == datetime.fromtimestamp(1766087400)


@pytest.mark.parametrize("texto", ["usage limit reached", "resets soon", "resets 25:00"])
def test_extraer_hora_sin_hora(texto):
    assert extraer_hora_de_vuelta(texto, AHORA) is None


@pytest.mark.parametrize("vuelve, esperado", [
    (datetime(2026, 12, 18, 18, 0), "a las 18"),
    (datetime(2026, 12, 18, 18, 30), "a las 18:30"),
    (datetime(2026, 12, 19, 1, 0), "mañana a la 1"),
    (datetime(2026, 12, 19, 0, 0), "mañana a la medianoche"),
    (datetime(2026, 12, 21, 9, 5), "el lunes a las 9:05"),
    (datetime(2026, 12, 30, 9, 0), "más tarde"),
    (datetime(2026, 12, 18, 10, 0), "más tarde"),  # ya pasó
    (None, "más tarde"),
])
def test_cuando_vuelve(vuelve, esperado):
    assert cuando_vuelve(vuelve, AHORA) == esperado


# --- textos ---------------------------------------------------------------------

def test_texto_sin_cupo_como_el_ticket():
    texto = texto_sin_cupo(datetime(2026, 12, 18, 18, 0), "Juan", AHORA)
    assert texto == "Por hoy no puedo ayudarte más. Vuelvo a las 18. Si es urgente, llamá a Juan."


def test_texto_sin_cupo_sin_hora_ni_familiar():
    assert texto_sin_cupo(None, None, AHORA) == (
        "Por hoy no puedo ayudarte más. Vuelvo más tarde. Si es urgente, llamá a tu familiar."
    )


def test_texto_sin_cupo_otro_dia():
    texto = texto_sin_cupo(datetime(2026, 12, 21, 9, 0), None, AHORA)
    assert texto.startswith("Por ahora no puedo ayudarte más. Vuelvo el lunes a las 9.")


def test_texto_sin_sesion():
    assert "tu familiar" in texto_sin_sesion()
    assert "Ana" in texto_sin_sesion("Ana")
    assert "tu familiar" in texto_sin_sesion("   ")


PALABRAS_TECNICAS = ("claude", "login", "sesión", "api", "error", "cupo", "límite")


@pytest.mark.parametrize("texto", [
    texto_sin_sesion(), texto_sin_cupo(None), texto_sin_cupo(datetime(2026, 12, 18, 18, 0), ahora=AHORA),
])
def test_textos_sin_palabras_tecnicas(texto):
    for palabra in PALABRAS_TECNICAS:
        assert palabra not in texto.lower()


# --- simulación -----------------------------------------------------------------

def test_simulacion_valores():
    assert simulacion(None) is None
    assert simulacion("") is None
    assert simulacion("cualquiera") is None
    assert simulacion("SIN_SESION") == Diagnostico(SIN_SESION)
    d = simulacion("sin_cupo", AHORA)
    assert d.tipo == SIN_CUPO and d.vuelve_a == datetime(2026, 12, 18, 17, 0)


def motor_que_no_debe_llamar():
    def ejecutor(*_a, **_k):
        raise AssertionError("no tenía que llamar a claude")

    return MotorClaudeCode(ejecutable="claude.exe", ejecutar=ejecutor, comprobar_internet=lambda: True,
                           instrucciones="x")


@pytest.mark.parametrize("valor, tipo", [
    ("sin_internet", TipoDeError.SIN_INTERNET),
    ("sin_sesion", TipoDeError.SIN_SESION),
    ("sin_cupo", TipoDeError.SIN_CUPO),
    ("falla", TipoDeError.FALLA),
    ("demora", TipoDeError.DEMORA),
])
def test_motor_simula_sin_llamar(monkeypatch, valor, tipo):
    monkeypatch.setenv("GAUCHADA_SIMULAR", valor)
    with pytest.raises(ErrorDelMotor) as e:
        motor_que_no_debe_llamar().responder("hola", CAPTURA)
    assert e.value.tipo is tipo


@pytest.mark.parametrize("valor, esperado", [
    ("sin_internet", textos.SIN_INTERNET),
    ("demora", textos.DEMORA),
    ("falla", textos.FALLA),
    ("sin_sesion", texto_sin_sesion()),
])
def test_cada_simulacion_tiene_su_mensaje(monkeypatch, tmp_path, valor, esperado):
    monkeypatch.setenv("GAUCHADA_SIMULAR", valor)
    assert atender_pedido("hola", motor_que_no_debe_llamar(), lambda d: d).texto == esperado


def test_simulacion_sin_cupo_dice_la_hora(monkeypatch):
    monkeypatch.setenv("GAUCHADA_SIMULAR", "sin_cupo")
    texto = atender_pedido("hola", motor_que_no_debe_llamar(), lambda d: d).texto
    assert texto.startswith("Por hoy no puedo ayudarte más. Vuelvo ")
    assert "a la" in texto and texto.endswith("Si es urgente, llamá a tu familiar.")


# --- el motor con la salida de claude ---------------------------------------------

def motor_con_salida(stdout: str, codigo: int, stderr: str = ""):
    def ejecutor(comando, **_):
        return subprocess.CompletedProcess(comando, codigo, stdout.encode(), stderr.encode())

    return MotorClaudeCode(ejecutable="claude.exe", ejecutar=ejecutor, comprobar_internet=lambda: True,
                           instrucciones="x")


def test_motor_sin_sesion_observado():
    with pytest.raises(ErrorDelMotor) as e:
        motor_con_salida(SALIDA_SIN_SESION, 1).responder("hola", CAPTURA)
    assert e.value.tipo is TipoDeError.SIN_SESION


def test_motor_sin_cupo_con_hora():
    with pytest.raises(ErrorDelMotor) as e:
        motor_con_salida(salida_error("Claude AI usage limit reached|1766087400"), 1).responder("hola", CAPTURA)
    assert e.value.tipo is TipoDeError.SIN_CUPO
    assert e.value.vuelve_a == datetime.fromtimestamp(1766087400)


def test_mensaje_de_error_con_familiar():
    error = ErrorDelMotor(TipoDeError.SIN_CUPO, vuelve_a=None)
    assert mensaje_de_error(error, "Juan").endswith("llamá a Juan.")
    assert "Juan" in mensaje_de_error(ErrorDelMotor(TipoDeError.SIN_SESION), "Juan")
