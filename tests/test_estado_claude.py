import json
import subprocess

from gauchada.estado_claude import Estado, comprobar, leer_sesion, probar


class Ejecutor:
    """Contesta según el comando: --version, auth status o -p."""

    def __init__(self, version=(0, b"2.1.332 (Claude Code)\n"), estado=(0, b'{"loggedIn": true}'), prueba=None, excepcion=None):
        self.respuestas = {"--version": version, "auth": estado, "-p": prueba}
        self.excepcion = excepcion
        self.llamadas = []

    def __call__(self, comando, **opciones):
        self.llamadas.append((comando, opciones))
        if self.excepcion:
            raise self.excepcion
        codigo, salida = self.respuestas[comando[1]]
        return subprocess.CompletedProcess(comando, codigo, salida, b"")


def buscar(_):
    return "claude.exe"


def test_no_instalado():
    ejecutor = Ejecutor()
    assert comprobar(buscar=lambda _: None, ejecutar=ejecutor).estado is Estado.NO_INSTALADO
    assert ejecutor.llamadas == []


def test_listo():
    ejecutor = Ejecutor()
    resultado = comprobar(buscar=buscar, ejecutar=ejecutor)
    assert resultado.estado is Estado.LISTO
    assert resultado.version == "2.1.332 (Claude Code)"
    assert ejecutor.llamadas[1][0] == ["claude.exe", "auth", "status", "--json"]
    opciones = ejecutor.llamadas[1][1]
    assert opciones["stdin"] == subprocess.DEVNULL
    assert all(not k.upper().startswith(("CLAUDE", "ANTHROPIC")) for k in opciones["env"])


def test_sin_sesion():
    ejecutor = Ejecutor(estado=(1, b'{"loggedIn": false}'))
    assert comprobar(buscar=buscar, ejecutar=ejecutor).estado is Estado.SIN_SESION


def test_estado_que_no_se_entiende():
    ejecutor = Ejecutor(estado=(1, b"unknown command"))
    assert comprobar(buscar=buscar, ejecutar=ejecutor).estado is Estado.NO_SE_SABE


def test_version_falla_es_no_instalado():
    assert comprobar(buscar=buscar, ejecutar=Ejecutor(version=(1, b""))).estado is Estado.NO_INSTALADO
    assert comprobar(buscar=buscar, ejecutar=Ejecutor(excepcion=FileNotFoundError())).estado is Estado.NO_INSTALADO


def test_leer_sesion_solo_mira_logged_in():
    assert leer_sesion(json.dumps({"loggedIn": True, "otra": "cosa"})) is True
    assert leer_sesion(json.dumps({"loggedIn": "si"})) is None
    assert leer_sesion("basura") is None


def test_probar():
    ok = json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "ok"}).encode()
    ejecutor = Ejecutor(prueba=(0, ok))
    assert probar(buscar=buscar, ejecutar=ejecutor) is True
    comando = ejecutor.llamadas[0][0]
    assert comando[comando.index("--tools") + 1] == ""
    assert comando[comando.index("--model") + 1] == "haiku"
    assert probar(buscar=buscar, ejecutar=Ejecutor(prueba=(1, b""))) is False
    assert probar(buscar=lambda _: None, ejecutar=Ejecutor()) is False
    assert probar(buscar=buscar, ejecutar=Ejecutor(excepcion=subprocess.TimeoutExpired("claude", 60))) is False
