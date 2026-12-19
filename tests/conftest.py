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


@pytest.fixture(autouse=True)
def sin_contrasenas_de_verdad(monkeypatch):
    """T14: ningún test lee el foco ni los campos reales; cada test empieza sin zonas recordadas."""
    from gauchada import acciones, contrasenas

    contrasenas.olvidar()
    monkeypatch.setattr(contrasenas, "foco_en_contrasena", lambda: False)
    monkeypatch.setattr(contrasenas, "leer_zonas", lambda tiempo_limite=1.0: contrasenas.Lectura(()))
    yield
    contrasenas.olvidar()


@pytest.fixture(autouse=True)
def ventana_de_adelante_comun(monkeypatch):
    """Ningún test depende del programa que la persona tenga adelante de verdad (con un
    navegador adelante, los clics por coordenadas piden confirmación). Por defecto, un Bloc de notas."""
    from gauchada import confirmacion

    monkeypatch.setattr(
        confirmacion, "leer_ventana_de_adelante", lambda: confirmacion.Ventana("notepad.exe", "Sin título - Bloc de notas")
    )
