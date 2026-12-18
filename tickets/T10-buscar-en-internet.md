# T10 · Buscar en internet

- Etapa: 2 · Abrir y buscar
- Depende de: T09
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Digo "buscame el horario de la farmacia de turno" y se abre el navegador con esa búsqueda hecha.

## Qué tiene que cumplir

- Abre el navegador predeterminado con la búsqueda ya escrita.
- Escribe la búsqueda con las palabras de la persona, corregidas si hace falta.
- No abre ningún resultado por su cuenta.

## Fuera de este ticket

- Leer o resumir resultados.
- Llenar formularios.

## Pistas técnicas

- Abrir una dirección de búsqueda es más simple y seguro que tipear en el navegador.

## Cómo se prueba

- Cinco búsquedas dichas en voz alta.

## Resultado

Hecho el 2026-12-18 por el agente constructor de T10.

Qué se hizo:
- `buscar "texto"` en el idioma de respuestas (`respuestas.py`). Una sola búsqueda por respuesta; las demás líneas `buscar` se descartan y se anotan.
- `busqueda.py` (nuevo): limpia el texto (saca caracteres de control e invisibles, saltos de línea y tabs pasan a espacio, espacios simples, hasta 200 letras) y lo codifica entero como el único parámetro `q` de una dirección fija, `https://www.google.com/search?q=`. Antes de abrir se vuelve a revisar que la dirección empiece con esa dirección fija y que lo de después tenga solo caracteres codificados. Se abre con Windows como cualquier enlace (`os.startfile`), así que sale en el navegador predeterminado; no se arma ningún comando ni se le pasan argumentos a un programa.
- `acciones.py`: la función `buscar` del ejecutor (pasa por `puede_seguir()` y queda en el registro como "buscado"). El abridor se puede cambiar por uno de mentira para los tests.
- Privacidad: a la dirección no se le agrega nada más que el texto (ni idioma, ni identificadores).
- Instrucciones al modelo: cuándo usar `buscar` y cuándo `abrir` ("entrá a internet" abre el navegador), poner solo lo que la persona pidió buscar, corregido y sin agregar datos de la pantalla ni personales, nunca direcciones ni rutas, y un ejemplo.
- Texto nuevo para la persona: `NO_PUDE_BUSCAR`.

Cómo se prueba:
- `pytest tests/test_busqueda.py`: con un abridor de mentira. Textos con comillas, &, |, ;, `$()`, `%`, `#`, `?`, `=`, `http://...`, `javascript:`, `file:///`, rutas de Windows y de red, `--incognito`, `&btnI=1` (el "voy a tener suerte" de Google, que abriría el primer resultado), saltos de línea y tabs: en todos la dirección es la fija, tiene un solo parámetro y el buscador recibe exactamente ese texto.
- `prueba\buscar_punta_a_punta.py`: abre de verdad "pronóstico del tiempo" en el navegador predeterminado (deja la pestaña abierta). Con el argumento `claude` hace tres pedidos reales sin abrir nada.
- En la app: "buscame el horario de la farmacia de turno".

Probado de verdad (2026-12-18):
- Una búsqueda real: se abrió en Chrome "pronóstico del tiempo - Buscar con Google".
- Tres pedidos a Claude (haiku): "buscame el horario de la farmasia de turno" → `buscar "horario de la farmacia de turno"` (corrigió la ortografía y sacó el "buscame"); "fijate en internet una receta de empanadas salteñas" → `buscar "receta de empanadas salteñas"`; "entrá a internet" → `abrir`, no buscó. Unos 5 segundos cada uno.

Pendiente o fuera:
- No se probaron las cinco búsquedas dichas en voz alta.
- El buscador es fijo (Google). No se usa el buscador que la persona tenga elegido en su navegador.
- Que el modelo no agregue a la búsqueda cosas que la persona no pidió queda en las instrucciones; el código no puede saberlo (las correcciones de ortografía son válidas). El código sí garantiza que no se agrega nada más a la dirección.
- Visto de paso (es de T09): en esta computadora el navegador predeterminado real es Chrome (ahí se abrió la búsqueda), pero `leer_navegador_predeterminado` lee Edge de la clave `UserChoice`, y por eso "entrá a internet" abrió Edge. Posible causa: las versiones nuevas de Windows 11 guardan la elección en otra clave (`UserChoiceLatest`). No se tocó.
