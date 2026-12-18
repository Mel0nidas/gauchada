import os

import pytest

# Las pruebas con ventanas corren sin pantalla.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def localappdata_de_prueba(tmp_path, monkeypatch):
    """Ningún test toca el %LOCALAPPDATA% real."""
    carpeta = tmp_path / "localappdata"
    carpeta.mkdir()
    monkeypatch.setenv("LOCALAPPDATA", str(carpeta))
    return carpeta


@pytest.fixture(autouse=True)
def pantalla_comun(monkeypatch):
    """T16: ningún test mira la ventana real de adelante. Por defecto, un Bloc de notas
    común (no es pantalla de plata); los tests de plata.py ponen la suya."""
    from gauchada import plata
    from gauchada.programas import Ventana

    monkeypatch.setattr(plata, "leer_ventana_de_adelante", lambda: Ventana(4242, "Sin título - Bloc de notas", r"c:\windows\notepad.exe"))
    monkeypatch.setattr(plata, "leer_direccion", lambda hwnd, tiempo_limite=1.0: None)
