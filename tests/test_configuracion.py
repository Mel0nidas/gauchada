import json

from gauchada import configuracion
from gauchada.configuracion import LARGO_MAXIMO_NOTAS, Configuracion, cargar, guardar


def test_ruta_por_defecto_en_localappdata(localappdata_de_prueba):
    assert configuracion.ruta_por_defecto() == localappdata_de_prueba / "Gauchada" / "configuracion.json"


def test_sin_archivo_valores_vacios(tmp_path):
    assert cargar(tmp_path / "no-existe.json") == Configuracion()


def test_archivo_roto_valores_vacios(tmp_path):
    ruta = tmp_path / "c.json"
    ruta.write_text("{esto no es json", encoding="utf-8")
    assert cargar(ruta) == Configuracion()


def test_archivo_con_forma_rara(tmp_path):
    ruta = tmp_path / "c.json"
    ruta.write_text("[1, 2]", encoding="utf-8")
    assert cargar(ruta) == Configuracion()
    ruta.write_text(json.dumps({"notas": 5, "nombre_familiar": "Ana"}), encoding="utf-8")
    assert cargar(ruta) == Configuracion(notas="", nombre_familiar="Ana")


def test_guardar_y_cargar(tmp_path):
    ruta = tmp_path / "sub" / "c.json"
    datos = Configuracion("Los clientes se llaman por WhatsApp.", "Ana", "11 5555-1234")
    guardar(datos, ruta)
    assert cargar(ruta) == datos
    # Archivo legible: JSON con tildes tal cual.
    texto = ruta.read_text(encoding="utf-8")
    assert '"notas": "Los clientes se llaman por WhatsApp."' in texto
    guardar(Configuracion("Ve poco, usá letra grande y señalá con flechas."), ruta)
    assert "señalá" in ruta.read_text(encoding="utf-8")
    assert not (tmp_path / "sub" / "c.json.nuevo").exists()


def test_guardar_en_la_ruta_por_defecto(localappdata_de_prueba):
    guardar(Configuracion(notas="hola"))
    assert (localappdata_de_prueba / "Gauchada" / "configuracion.json").exists()
    assert cargar().notas == "hola"


def test_notas_largas_se_recortan(tmp_path):
    ruta = tmp_path / "c.json"
    guardada = guardar(Configuracion(notas="x" * (LARGO_MAXIMO_NOTAS + 500)), ruta)
    assert len(guardada.notas) == LARGO_MAXIMO_NOTAS
    ruta.write_text(json.dumps({"notas": "y" * 5000}), encoding="utf-8")
    assert len(cargar(ruta).notas) == LARGO_MAXIMO_NOTAS


def test_nombre_y_telefono_se_limpian(tmp_path):
    guardada = guardar(Configuracion("", "  Ana \n María ", " 11   5555 "), tmp_path / "c.json")
    assert guardada.nombre_familiar == "Ana María"
    assert guardada.telefono_familiar == "11 5555"
