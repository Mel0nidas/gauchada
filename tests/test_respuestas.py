import logging

from gauchada import textos
from gauchada.respuestas import interpretar, texto_para_mostrar


def test_mensaje_y_listo():
    r = interpretar('mensaje "Tenés abierto Chrome."\nlisto')
    assert r.mensajes == ["Tenés abierto Chrome."]
    assert r.listo
    assert r.descartadas == []


def test_varios_mensajes_se_juntan():
    texto = 'mensaje "Uno."\nmensaje "Dos."\nlisto'
    assert texto_para_mostrar(texto) == "Uno.\nDos."


def test_lineas_desconocidas_se_descartan_y_se_anotan(caplog):
    with caplog.at_level(logging.WARNING):
        r = interpretar('```\nclic #3\nmensaje "Hola"\n```')
    assert r.mensajes == ["Hola"]
    assert r.descartadas == ["```", "clic #3", "```"]
    assert "clic #3" in caplog.text


def test_espacios_y_lineas_vacias():
    r = interpretar('\n   mensaje   "Hola"   \n\n  listo  \n')
    assert r.mensajes == ["Hola"]
    assert r.listo


def test_comillas_internas_se_conservan():
    assert texto_para_mostrar('mensaje "Tocá "Inicio" abajo"') == 'Tocá "Inicio" abajo'


def test_mensaje_vacio_se_descarta():
    r = interpretar('mensaje ""')
    assert r.mensajes == []
    assert r.descartadas == ['mensaje ""']


def test_mensaje_sin_comillas_no_vale():
    r = interpretar("mensaje Hola")
    assert r.mensajes == []
    assert r.descartadas == ["mensaje Hola"]


def test_sin_lineas_validas_muestra_texto_crudo():
    assert texto_para_mostrar("  Tenés abierto el Bloc de notas.  ") == "Tenés abierto el Bloc de notas."


def test_solo_listo():
    assert texto_para_mostrar("listo") == textos.LISTO


def test_respuesta_vacia():
    assert texto_para_mostrar("   ") == textos.FALLA
