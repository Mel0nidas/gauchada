import json
import subprocess
from pathlib import Path

import pytest

from gauchada.motor import (
    ErrorDelMotor,
    MotorClaudeCode,
    TipoDeError,
    entorno_limpio,
    leer_instrucciones,
    leer_salida_json,
)

CAPTURA = Path("C:/tmp/gauchada-captura-x/pantalla.jpg")


def salida_ok(texto: str) -> bytes:
    return json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": texto}).encode()


class EjecutorFalso:
    def __init__(self, stdout=b"", returncode=0, excepcion=None):
        self.stdout = stdout
        self.returncode = returncode
        self.excepcion = excepcion
        self.llamadas = []

    def __call__(self, comando, **opciones):
        self.llamadas.append((comando, opciones))
        if self.excepcion:
            raise self.excepcion
        return subprocess.CompletedProcess(comando, self.returncode, self.stdout, b"")


def motor(ejecutor, internet=True):
    return MotorClaudeCode(
        ejecutable="claude.exe",
        ejecutar=ejecutor,
        comprobar_internet=lambda: internet,
        instrucciones="INSTRUCCIONES",
    )


def test_instrucciones_vienen_del_archivo():
    texto = leer_instrucciones()
    assert 'mensaje "' in texto
    assert "listo" in texto


def test_modelo_por_defecto_es_haiku():
    assert MotorClaudeCode(instrucciones="x").modelo == "haiku"


def test_armar_comando():
    m = motor(EjecutorFalso())
    comando = m.armar_comando("claude.exe", "ins.txt")
    assert comando[:2] == ["claude.exe", "-p"]

    def valor(opcion):
        return comando[comando.index(opcion) + 1]

    assert valor("--model") == "haiku"
    # H11: el modelo no tiene ninguna herramienta: no puede leer ningún archivo.
    assert valor("--tools") == ""
    assert "--allowedTools" not in comando and "--allowed-tools" not in comando and "--add-dir" not in comando
    assert "--dangerously-skip-permissions" not in comando and "--permission-mode" not in comando
    assert "--restricted" in comando
    assert valor("--permission-prompts") == "none"
    assert valor("--system-prompt-file") == "ins.txt"
    assert valor("--input-format") == "stream-json" and valor("--output-format") == "stream-json"
    for bandera in ("--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence"):
        assert bandera in comando


def test_el_mensaje_lleva_la_captura_adentro(tmp_path):
    import base64, json

    from gauchada.motor import armar_mensaje

    captura = tmp_path / "pantalla.jpg"
    captura.write_bytes(b"\xff\xd8imagen")
    mensaje = json.loads(armar_mensaje("¿qué programa tengo abierto?", captura))
    imagen, texto = mensaje["message"]["content"]
    assert imagen["source"]["media_type"] == "image/jpeg"
    assert base64.b64decode(imagen["source"]["data"]) == b"\xff\xd8imagen"
    assert "¿qué programa tengo abierto?" in texto["text"]
    assert str(captura) not in texto["text"]  # no viaja ninguna ruta de archivo


def test_la_salida_en_renglones_se_entiende():
    import json

    renglones = "\n".join(
        json.dumps(x)
        for x in (
            {"type": "system", "subtype": "init"},
            {"type": "assistant", "message": {}},
            {"type": "result", "subtype": "success", "is_error": False, "result": 'mensaje "Hola"\nlisto'},
        )
    )
    ejecutor = EjecutorFalso(stdout=renglones.encode("utf-8"))
    assert motor(ejecutor).responder("hola", CAPTURA) == 'mensaje "Hola"\nlisto'


def test_entorno_limpio_saca_claude_y_anthropic():
    entorno = {
        "PATH": "x",
        "CLAUDECODE": "1",
        "CLAUDE_CODE_ENTRYPOINT": "cli",
        "ANTHROPIC_API_KEY": "secreto",
        "anthropic_base_url": "y",
        "USERPROFILE": "z",
    }
    assert entorno_limpio(entorno) == {"PATH": "x", "USERPROFILE": "z"}


def test_responder_llama_con_las_opciones_correctas(monkeypatch):
    monkeypatch.setenv("CLAUDECODE", "1")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "no-debe-pasar")
    ejecutor = EjecutorFalso(stdout=salida_ok('mensaje "Hola"\nlisto'))
    assert motor(ejecutor).responder("hola", CAPTURA) == 'mensaje "Hola"\nlisto'
    comando, opciones = ejecutor.llamadas[0]
    # El pedido entra por la entrada estándar y las instrucciones por archivo: la línea de
    # comando queda corta (Windows no acepta más de unos 32.000 caracteres).
    assert "hola" in opciones["input"].decode("utf-8") and "stdin" not in opciones
    assert comando[comando.index("-p") + 1].startswith("--")
    assert "--system-prompt" not in comando and "--system-prompt-file" in comando
    assert Path(comando[comando.index("--system-prompt-file") + 1]).read_text(encoding="utf-8") == "INSTRUCCIONES"
    assert opciones["timeout"] == 30
    assert "CLAUDECODE" not in opciones["env"]
    assert "ANTHROPIC_API_KEY" not in opciones["env"]
    # Carpeta de trabajo vacía, que no es la de la captura.
    carpeta = Path(opciones["cwd"])
    assert carpeta != CAPTURA.parent and list(carpeta.iterdir()) == []


def test_carpeta_de_trabajo_esta_vacia_durante_la_llamada():
    vistas = []

    def ejecutor(comando, **opciones):
        vistas.append(list(Path(opciones["cwd"]).iterdir()))
        return subprocess.CompletedProcess(comando, 0, salida_ok("listo"), b"")

    motor(ejecutor).responder("hola", CAPTURA)
    assert vistas == [[]]


def test_demora_con_internet():
    ejecutor = EjecutorFalso(excepcion=subprocess.TimeoutExpired("claude", 30))
    with pytest.raises(ErrorDelMotor) as e:
        motor(ejecutor, internet=True).responder("hola", CAPTURA)
    assert e.value.tipo is TipoDeError.DEMORA


def test_demora_sin_internet():
    ejecutor = EjecutorFalso(excepcion=subprocess.TimeoutExpired("claude", 30))
    with pytest.raises(ErrorDelMotor) as e:
        motor(ejecutor, internet=False).responder("hola", CAPTURA)
    assert e.value.tipo is TipoDeError.SIN_INTERNET


def test_codigo_de_salida_distinto_de_cero_sin_internet():
    with pytest.raises(ErrorDelMotor) as e:
        motor(EjecutorFalso(returncode=1), internet=False).responder("hola", CAPTURA)
    assert e.value.tipo is TipoDeError.SIN_INTERNET


def test_codigo_de_salida_distinto_de_cero_con_internet():
    with pytest.raises(ErrorDelMotor) as e:
        motor(EjecutorFalso(returncode=1), internet=True).responder("hola", CAPTURA)
    assert e.value.tipo is TipoDeError.FALLA


def test_claude_no_arranca():
    with pytest.raises(ErrorDelMotor) as e:
        motor(EjecutorFalso(excepcion=FileNotFoundError("no está"))).responder("hola", CAPTURA)
    assert e.value.tipo is TipoDeError.SIN_SESION


def test_sin_programa_claude(monkeypatch):
    monkeypatch.setattr("gauchada.motor.shutil.which", lambda _: None)
    m = MotorClaudeCode(ejecutar=EjecutorFalso(), instrucciones="x")
    with pytest.raises(ErrorDelMotor) as e:
        m.responder("hola", CAPTURA)
    assert e.value.tipo is TipoDeError.SIN_SESION


def test_salida_con_error():
    salida = json.dumps({"type": "result", "subtype": "error_during_execution", "is_error": True})
    with pytest.raises(ErrorDelMotor):
        leer_salida_json(salida)


def test_salida_que_no_es_json():
    with pytest.raises(ErrorDelMotor):
        leer_salida_json("API Error: Connection error")


def test_salida_sin_texto():
    with pytest.raises(ErrorDelMotor):
        leer_salida_json(json.dumps({"subtype": "success", "is_error": False}))


def test_salida_rara_en_la_llamada_es_falla():
    with pytest.raises(ErrorDelMotor) as e:
        motor(EjecutorFalso(stdout=b"basura")).responder("hola", CAPTURA)
    assert e.value.tipo is TipoDeError.FALLA


@pytest.fixture(autouse=True)
def sin_simulacion(monkeypatch):
    monkeypatch.delenv("GAUCHADA_SIMULAR", raising=False)


# --- cancelar (T02) ---

import sys
import threading
import time


def test_ejecutor_por_defecto_se_puede_cancelar():
    m = MotorClaudeCode(instrucciones="x")
    assert m._ejecutar == m._correr_cancelable


def test_correr_cancelable_devuelve_la_salida():
    m = MotorClaudeCode(instrucciones="x")
    proceso = m._ejecutar([sys.executable, "-c", "print('hola')"], capture_output=True, timeout=30)
    assert proceso.returncode == 0
    assert proceso.stdout.strip() == b"hola"


def test_cancelar_sin_proceso_no_hace_nada_y_lo_siguiente_anda():
    m = MotorClaudeCode(instrucciones="x")
    m.cancelar()
    proceso = m._ejecutar([sys.executable, "-c", "print(1)"], capture_output=True, timeout=30)
    assert proceso.returncode == 0


def test_cancelar_termina_el_proceso_en_curso():
    m = MotorClaudeCode(instrucciones="x")
    resultado = {}

    def correr():
        try:
            m._ejecutar([sys.executable, "-c", "import time; time.sleep(60)"], capture_output=True, timeout=90)
            resultado["fin"] = "terminó normal"
        except ErrorDelMotor as e:
            resultado["fin"] = e

    hilo = threading.Thread(target=correr)
    inicio = time.monotonic()
    hilo.start()
    while m._proceso is None and time.monotonic() - inicio < 10:
        time.sleep(0.05)
    m.cancelar()
    hilo.join(timeout=15)
    assert not hilo.is_alive()
    assert time.monotonic() - inicio < 15
    assert isinstance(resultado["fin"], ErrorDelMotor)
    assert resultado["fin"].tipo is TipoDeError.FALLA
    assert m._proceso is None


def test_correr_cancelable_respeta_el_tiempo_limite():
    m = MotorClaudeCode(instrucciones="x")
    with pytest.raises(subprocess.TimeoutExpired):
        m._ejecutar([sys.executable, "-c", "import time; time.sleep(60)"], capture_output=True, timeout=1)


def test_la_linea_de_comando_queda_corta_aunque_el_pedido_sea_enorme():
    """Con todo lo que hay en una pantalla de verdad, el pedido pasa los 32.000 caracteres de Windows."""
    ejecutor = EjecutorFalso(stdout=salida_ok('mensaje "Hola"\nlisto'))
    m = MotorClaudeCode(ejecutable="claude.exe", ejecutar=ejecutor, instrucciones="I" * 30000)
    m.responder("ñ" * 40000, CAPTURA)
    comando, opciones = ejecutor.llamadas[0]
    assert sum(len(parte) + 1 for parte in comando) < 2000
    assert opciones["input"].decode("utf-8").count("ñ") == 40000
