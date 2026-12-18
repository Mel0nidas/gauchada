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
