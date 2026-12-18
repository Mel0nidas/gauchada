from pathlib import Path

from gauchada import inicio


def test_carpeta_inicio_del_usuario():
    carpeta = inicio.carpeta_inicio("C:/Users/papa/AppData/Roaming")
    assert carpeta == Path("C:/Users/papa/AppData/Roaming/Microsoft/Windows/Start Menu/Programs/Startup")


def test_ruta_del_acceso():
    assert inicio.ruta_acceso("C:/X").name == "Gauchada.lnk"
    assert inicio.ruta_acceso("C:/X").parent == inicio.carpeta_inicio("C:/X")


def test_usa_appdata_del_entorno(monkeypatch):
    monkeypatch.setenv("APPDATA", "D:/datos")
    assert inicio.carpeta_inicio() == Path("D:/datos/Microsoft/Windows/Start Menu/Programs/Startup")


def test_python_sin_consola_si_existe(tmp_path):
    (tmp_path / "python.exe").write_text("")
    (tmp_path / "pythonw.exe").write_text("")
    assert inicio.python_sin_consola(tmp_path / "python.exe") == tmp_path / "pythonw.exe"


def test_python_sin_consola_si_no_existe_usa_el_mismo(tmp_path):
    (tmp_path / "python.exe").write_text("")
    assert inicio.python_sin_consola(tmp_path / "python.exe") == tmp_path / "python.exe"


def test_armar_acceso(tmp_path):
    acceso = inicio.armar_acceso(appdata=tmp_path, ejecutable=tmp_path / "python.exe", carpeta_de_trabajo=tmp_path)
    assert acceso.destino == inicio.ruta_acceso(tmp_path)
    assert acceso.argumentos == "-m gauchada"
    assert acceso.carpeta_de_trabajo == tmp_path


def test_script_powershell_escapa_comillas():
    acceso = inicio.AccesoDirecto(
        destino=Path("C:/Users/O'Brien/Startup/Gauchada.lnk"),
        programa=Path("C:/py/pythonw.exe"),
        argumentos="-m gauchada",
        carpeta_de_trabajo=Path("C:/Users/O'Brien"),
    )
    script = inicio.script_powershell(acceso)
    assert "O''Brien" in script
    assert "O'Brien" not in script.replace("O''Brien", "")
    assert "WScript.Shell" in script
    assert "$s.Arguments = '-m gauchada'" in script
    assert script.endswith("$s.Save()")


def test_instalar_crea_la_carpeta_y_llama_a_powershell(tmp_path):
    llamadas = []
    acceso = inicio.armar_acceso(appdata=tmp_path, ejecutable=tmp_path / "python.exe", carpeta_de_trabajo=tmp_path)
    ruta = inicio.instalar(acceso, ejecutar=lambda comando, **op: llamadas.append((comando, op)))
    assert ruta == acceso.destino
    assert acceso.destino.parent.is_dir()
    comando, opciones = llamadas[0]
    assert comando[0] == "powershell"
    assert comando[-1] == inicio.script_powershell(acceso)
    assert opciones["check"] is True


def test_quitar(tmp_path):
    lnk = tmp_path / "Gauchada.lnk"
    assert inicio.quitar(lnk) is False
    lnk.write_bytes(b"x")
    assert inicio.quitar(lnk) is True
    assert not lnk.exists()


def test_opciones_de_la_linea_de_comandos(monkeypatch, tmp_path):
    from gauchada import __main__ as principal

    llamadas = []
    monkeypatch.setattr(inicio, "instalar", lambda: llamadas.append("instalar") or tmp_path / "Gauchada.lnk")
    monkeypatch.setattr(inicio, "quitar", lambda: llamadas.append("quitar") or False)
    assert principal._opciones_de_inicio([]) is None
    assert principal._opciones_de_inicio(["--instalar-inicio"]) == 0
    assert principal._opciones_de_inicio(["--quitar-inicio"]) == 0
    assert llamadas == ["instalar", "quitar"]
