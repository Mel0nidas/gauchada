# Cómo se trabaja un ticket

Esto lo lee cada agente antes de empezar. El qué y el porqué están en `docs/2026-12-18-ayudante-diseno.md`; las palabras, en `GLOSSARY.md`.

## Reglas de trabajo

- La computadora de la persona puede estar en cualquier idioma. No se escriben en el código nombres de programas, menús, botones ni títulos de ventana en un idioma fijo (ni "Start", ni "Inicio", ni "Calculator"): se usan identificadores de Windows que no cambian con el idioma, o se deja que el modelo lo resuelva mirando la pantalla y las listas. Los ejemplos de las instrucciones al modelo tienen que aclarar que los nombres reales pueden venir en otro idioma.
- Un ticket es una rebanada completa: al terminar tiene que haber algo nuevo que se vea andando en pantalla. No se entregan capas sueltas.
- Cada agente trabaja en su propia copia del proyecto (rama o carpeta aparte). El coordinador revisa el `git diff` y es quien integra.
- Hacer solo lo que pide el ticket. Lo que quede afuera se anota al final del ticket, no se arregla de paso.
- Usar en el código y en los textos las palabras del glosario: persona asistida, familiar, activación, pedido, mensaje, marca, acción, confirmación, nota, historial.
- Todo texto que ve la persona asistida va en español rioplatense, en frases cortas, sin palabras técnicas, en letra grande.
- La lógica de decisión (estados, qué acción necesita confirmación, qué está prohibido) va separada de la ventana y con tests.
- Las reglas de seguridad se cumplen en el código del asistente. Las instrucciones al modelo ayudan, pero no alcanzan.
- No agregar dependencias fuera de las listadas sin decirlo en el ticket.
- Al terminar, dejar en el ticket: qué se hizo, cómo se prueba y qué quedó pendiente.

## Con qué se construye

- Windows 10/11, Python 3.13.
- Ventanas: PySide6 (Qt).
- Capturas: Pillow (`ImageGrab`), con DPI awareness. Ejemplo en `prueba/captura.py`.
- Elementos de la ventana: UI Automation de Windows.
- Tests: pytest.

## El motor: Claude Code con la sesión local

El asistente no usa clave de API. Llama a Claude Code sin ventana, que usa la sesión que el familiar dejó iniciada.

Comando que funcionó en la prueba del 2026-12-18 (Claude Code 2.1.332):

```
claude -p "<pedido>" --model haiku --tools "Read" --allowedTools "Read" --add-dir <carpeta de la captura> --strict-mcp-config --disable-slash-commands --no-session-persistence --setting-sources project --system-prompt "<instrucciones>" --output-format json
```

- La captura se guarda en un archivo y en el pedido se le da la ruta; Claude la lee con su herramienta de lectura.
- Redirigir la entrada estándar desde vacío; si no, espera 3 segundos de más.
- Correrlo desde una carpeta vacía y sin las variables de entorno que empiezan con `CLAUDE` o `ANTHROPIC`.
- Tiempos medidos: unos 4 segundos con `haiku`, unos 5 con `sonnet`. Cerca de 1,5 segundos son el arranque del proceso.
- El motor va detrás de una sola pieza para poder cambiarlo por una clave de API más adelante.
- Nunca leer, copiar ni mostrar las credenciales de Claude Code.

## El idioma de respuestas

Claude contesta con una orden por línea y el asistente las ejecuta. Se arranca con esto y cada ticket agrega lo suyo:

```
mensaje "texto para la persona"
pregunta "texto"                    (espera la respuesta de la persona)
marca recuadro X Y ANCHO ALTO "etiqueta"
marca circulo X Y RADIO "etiqueta"
marca flecha X1 Y1 X2 Y2 "etiqueta"
marca paso K X Y "etiqueta"
marca #N "etiqueta"                 (sobre el elemento N de la lista)
abrir "programa"
buscar "texto"
clic #N        doble #N        derecho #N
escribir #N "texto"
bajar          subir
atajo "ctrl+c"
confirmar "pregunta de sí o no"     (lo que sigue espera el Sí)
listo
```

Las coordenadas son píxeles de la captura. Toda línea que el asistente no reconozca se descarta y se anota; nunca se ejecuta algo a medias.
