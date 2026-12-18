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
        r = interpretar('```\ntocar #3\nmensaje "Hola"\n```')
    assert r.mensajes == ["Hola"]
    assert r.descartadas == ["```", "tocar #3", "```"]
    # H09: se anota el tipo de línea y el largo, nunca el contenido (puede ser un mensaje privado).
    assert "tocar (8 caracteres)" in caplog.text and "#3" not in caplog.text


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


# --- T04: marcas ---

from gauchada.marcas import Forma, Marca  # noqa: E402


def test_marca_recuadro():
    r = interpretar('marca recuadro 10 20 30 40 "Inicio"\nlisto')
    assert r.marcas == [Marca.recuadro(10, 20, 30, 40, "Inicio")]
    assert r.descartadas == []
    assert r.tiene_ordenes


def test_marca_circulo_con_y_sin_tilde():
    r = interpretar('marca circulo 100 200 25 "Reloj"\nmarca círculo 5 6 7 "Otro"')
    assert r.marcas == [Marca.circulo(100, 200, 25, "Reloj"), Marca.circulo(5, 6, 7, "Otro")]
    assert all(m.forma is Forma.CIRCULO for m in r.marcas)


def test_marca_sin_etiqueta_y_con_decimales():
    r = interpretar("marca recuadro 10.5 20,5 30 40")
    assert r.marcas == [Marca.recuadro(10.5, 20.5, 30, 40, "")]


def test_marca_y_mensaje_juntos():
    texto = 'marca circulo 1 2 3 "Acá"\nmensaje "Tocá acá."\nlisto'
    assert texto_para_mostrar(texto) == "Tocá acá."


def test_solo_marca_muestra_aviso():
    assert texto_para_mostrar('marca circulo 1 2 3 "Acá"') == textos.MIRA_LA_MARCA


def test_marcas_mal_escritas_se_descartan():
    malas = [
        "marca recuadro 10 20 30",  # falta un número
        "marca recuadro 10 20 0 40",  # sin ancho
        "marca recuadro -10 20 30 40",  # negativo
        "marca circulo 10 20 0",  # sin radio
        "marca recuadro diez 20 30 40",
    ]
    r = interpretar("\n".join(malas))
    assert r.marcas == []
    assert r.descartadas == malas


# --- T05: flecha, paso, límites ---


def test_marca_flecha_y_paso():
    r = interpretar('marca flecha 10 20 300 400 "Tocá acá"\nmarca paso 1 50 60 "Inicio"\nmarca paso 2 70,5 80\nlisto')
    assert r.marcas == [
        Marca.flecha(10, 20, 300, 400, "Tocá acá"),
        Marca.paso(1, 50, 60, "Inicio"),
        Marca.paso(2, 70.5, 80, ""),
    ]
    assert r.descartadas == []
    assert r.marcas[1].numero == 1


def test_flecha_y_paso_mal_escritos_se_descartan():
    malas = [
        "marca flecha 1 2 3",  # falta la punta
        "marca paso 0 10 10",  # no hay paso cero
        "marca paso 1 10",  # falta Y
        "marca paso uno 10 10",
        "marca paso 123 10 10",  # demasiados pasos
        'marca flecha 1 2 3 4 "sin cerrar',
    ]
    r = interpretar("\n".join(malas))
    assert r.marcas == []
    assert r.descartadas == malas


def test_como_mucho_cuatro_marcas(caplog):
    lineas = [f'marca paso {k} {k * 10} 10 "Paso {k}"' for k in range(1, 7)]
    r = interpretar("\n".join(lineas))
    assert [m.numero for m in r.marcas] == [1, 2, 3, 4]
    assert "demasiadas" in caplog.text


def test_etiqueta_larga_se_recorta_a_cinco_palabras():
    r = interpretar('marca recuadro 1 2 3 4 "tocá acá con el botón izquierdo del mouse"')
    assert r.marcas[0].etiqueta == "tocá acá con el botón"


def test_solo_pasos_muestra_aviso():
    assert texto_para_mostrar('marca paso 1 10 10 "Acá"\nlisto') == textos.MIRA_LA_MARCA
