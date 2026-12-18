# T08 · Si duda, pregunta

- Etapa: 1 · Marcar y explicar
- Depende de: T03
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Digo "abrime eso" sin decir qué. En vez de adivinar, aparece "¿Qué querés que abra?" y espera mi respuesta. Si pido algo que no está en pantalla, me dice dónde buscarlo.

## Qué tiene que cumplir

- Ante un pedido poco claro o con dos lecturas posibles, hace una pregunta corta y espera.
- La respuesta de la persona, por voz o escrita, sigue la misma conversación.
- Si lo pedido no está en pantalla, lo dice y sugiere dónde buscar.
- Habla en español rioplatense, sin palabras técnicas, en frases cortas.

## Fuera de este ticket

- La confirmación antes de enviar o llamar (T15).

## Pistas técnicas

- Aquí se afinan las instrucciones de fondo del asistente. Dejarlas en un archivo aparte, fácil de editar.

## Cómo se prueba

- Diez pedidos ambiguos o imposibles preparados de antemano; anotar qué hizo en cada uno.

## Resultado

Qué se hizo:
- Nueva orden `pregunta "texto"` en el idioma de respuestas (`respuestas.py`). Una sola por respuesta (las demás se descartan). Si viene una pregunta, las acciones de esa misma respuesta se descartan en el código y se anotan en el log: el asistente no hace nada y espera. Las marcas sí quedan (sirven para mostrar las dos opciones).
- El panel muestra la pregunta por escrito (después de un mensaje, si vino uno). La caja dice "Escribí tu respuesta" mientras se espera.
- Módulo nuevo `conversacion.py`: guarda el hilo de la activación (pedido original, preguntas y respuestas). Lo que la persona dice o escribe después de una pregunta vuelve al modelo con un bloque "Conversación de esta activación" que trae todo el hilo. Funciona igual por voz o escrito (los dos pasan por el mismo camino).
- El hilo se cierra cuando el modelo contesta sin pregunta, cuando hay un error, y al apagarse la activación (por el botón o por el minuto).
- Tope de 3 preguntas seguidas: en la tercera respuesta se le avisa al modelo que no pregunte más; si igual pregunta, se muestra "No te entendí bien. ¿Me lo pedís de otra forma?" y se cierra el hilo.
- Instrucciones (`instrucciones.txt`): sección "Si dudás, preguntá", cómo seguir con la respuesta, y qué hacer si lo pedido no está en pantalla (decirlo y sugerir dónde buscar, sin abrir nada por su cuenta). Los ejemplos aclaran que los nombres pueden estar en otro idioma.
- En `pedido.py` el Resultado trae `pregunta`; en `ventana.py`, unas pocas líneas conectan el hilo.

Cómo se prueba:
- `pytest tests/test_conversacion.py` (orden, descarte de acciones, hilo, tope, olvidar, de punta a punta con el motor de mentira).
- En la app: "abrime eso" → pregunta "¿Qué querés que abra?"; contestar "la calculadora" (por voz o escrito) → la abre.

Prueba con Claude de verdad (4 llamadas, captura inventada con una lista "Contacts" en inglés y programas en inglés):
1. "abrime eso" → preguntó qué abrir, sin abrir nada. La pregunta salió algo larga (nombró opciones).
2. Respuesta "la calculadora" (con el hilo) → `abrir "Calculator"` (el nombre en inglés de la lista) y "Listo, te abrí la calculadora."
3. "marcame a Juan" con Juan Pérez y Juan Gómez → marcó los dos y preguntó "Veo dos Juan. ¿Juan Pérez o Juan Gómez?".
4. "abrime el WhatsApp" (no está) → dijo que no lo encontró y sugirió buscarlo en el botón Inicio. No abrió nada.

Pendiente:
- Las diez pruebas del ticket con pedidos ambiguos o imposibles: se hicieron 4 con Claude (tope de llamadas). Faltan 6 en la máquina real.
- La pregunta a veces sale más larga de lo pedido; afinar las instrucciones si molesta.
- Si el motor falla en medio del hilo, el hilo se pierde y la persona tiene que repetir el pedido entero.
- Las preguntas de sí o no antes de enviar o llamar son T15 (confirmación), no esta orden.
- T07 (acompañar paso a paso) puede sumar sus pasos al mismo `Conversacion`.
