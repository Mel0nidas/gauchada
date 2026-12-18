# T13 · Escribir, desplazarse y usar atajos

- Etapa: 3 · Clic y escritura
- Depende de: T12
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Digo "escribí 'Hola Juan, llego en diez minutos'" con el cursor en un campo de texto y aparece escrito. Digo "bajá un poco" y la página baja.

## Qué tiene que cumplir

- Escribe texto en el campo indicado, con acentos y signos del español.
- Desplaza arriba y abajo.
- Usa atajos de teclado comunes (copiar, pegar, deshacer, cerrar pestaña).
- Nunca aprieta Enter para enviar un mensaje: eso es de T15.
- Si la persona toca el teclado mientras escribe, se frena.

## Fuera de este ticket

- Campos de contraseña (T14).
- Enviar lo escrito (T15).

## Pistas técnicas

- Escribir de a poco y verificar que el foco sigue en el campo correcto.

## Cómo se prueba

- Escribir en Bloc de notas, en un campo de un navegador y en WhatsApp sin enviar.

## Resultado

Hecho el 2026-12-18 por el agente constructor de T13.

Qué se hizo:

- `src/gauchada/escribir.py` (nuevo). La lógica (limpiar el texto, la lista de atajos, revisar el foco) sin Windows y con tests; aparte, `TecladoWindows` con lo que toca Windows.
  - `escribir #N "texto"`: toca el campo N con el cursor propio (el `Clicador` de T12, con todas sus revisiones), mira por UI Automation que el foco quedó en ese mismo campo y que se puede escribir ahí, va al final de lo que ya tiene (Ctrl+Fin) y escribe de a 4 letras, unas 30 por segundo. Entre tramo y tramo sale de `accion_propia()`, consulta `puede_seguir()` y vuelve a mirar el foco y la ventana de adelante.
  - `bajar` / `subir`: 4 toques de la ruedita sobre el centro de la ventana de adelante (la trae adelante primero). Se ve el cursor propio ahí mientras tanto. El mouse de la persona salta al punto y vuelve, como en el clic.
  - `atajo "ctrl+c"`: trae adelante la ventana de la persona (recupera su foco) y aprieta el atajo.
- Seguridad, en el código:
  - Apagado por defecto, con el mismo interruptor del clic (`GAUCHADA_CLIC=1`). Apagado no se manda ninguna tecla ni se mueve la ruedita ni se lee nada de Windows. Escribir apagado marca el campo ("Escribí acá") y dice "Eso todavía no lo puedo escribir yo. Te marco dónde va. Escribí: ..."; bajar, subir y los atajos dicen cómo hacerlo con el mouse o las teclas.
  - Contraseñas: no escribe si el campo elegido es un "campo de contraseña", ni si al tocarlo o en cualquier tramo el foco está en uno (`IsPassword` de UI Automation). Tampoco aprieta un atajo (por ejemplo pegar) con el foco en una contraseña.
  - Nunca Enter: los atajos son una lista cerrada de cuatro (copiar, pegar, deshacer, cerrar pestaña); todo lo demás se rechaza con "Esa tecla no la aprieto yo. Si hay que mandar algo, mandalo vos cuando estés seguro." Cerrar pestaña solo si el programa de adelante es un navegador (por el nombre del ejecutable): en otros programas Ctrl+W cierra la ventana.
  - El texto se escribe como caracteres Unicode (SendInput con KEYEVENTF_UNICODE), nunca como teclas: "{ENTER}" o "ctrl+w" se escriben como letras. Antes se le sacan saltos de línea y tabuladores (pasan a espacio), los demás caracteres de control y las marcas invisibles de dirección. Como mucho 500 caracteres.
  - Solo escribe donde el foco es editable: un campo, un área de texto o una lista desplegable con valor que no sea de solo lectura. Una página web entera es de solo lectura (ahí cada letra podría ser un atajo de la página, como en el correo web): no escribe.
  - Nunca en ventanas del asistente (el foco no puede ser del proceso propio; el clic ya lo revisaba).
  - No depende del idioma ni de la distribución del teclado: texto en Unicode y atajos por tecla virtual.
- `acciones.py`: `Accion` tiene `texto` (opcional; no va al historial). El ejecutor tiene `escribir`, `desplazar` (bajar y subir) y `atajo`, que usan un `Escritor` con el mismo clicador. "escrito", "desplazado" y "atajo" cuentan como que cambió la pantalla.
- `respuestas.py`: las órdenes `escribir #N "texto"`, `bajar`, `subir`, `atajo "..."`; una de cada una por respuesta. El texto a escribir no va al log cuando se descarta.
- `textos.py` e `instrucciones.txt`: lo nuevo, agregado al final.
- `ventana.py` y `pedido.py` no se tocaron: el escritor toma `propio`, `frenar` y `dibujar` del clicador, que ya cablea la ventana. Si la pantalla cambió justo antes de tocar el campo, se mira de nuevo como en T12.

Cómo se prueba:

- `pytest` (765 tests; 94 nuevos en `tests/test_escribir.py`, con un Windows de mentira: ninguno aprieta una tecla). Incluye: apagado no manda nada (también con el ejecutor y el Windows reales), contraseña elegida, foco en contraseña al tocar y a mitad de camino, foco en otro campo, foco del asistente, página web de solo lectura, foco que se va o ventana que cambia a mitad, Enter y otros atajos rechazados aunque esté prendido, cerrar pestaña fuera del navegador, saltos de línea, freno entre tramos y con el freno de verdad (lo que escribe el asistente no lo frena; una tecla de la persona sí), y el pedido entero ("escribí y apretá Enter" escribe pero no aprieta Enter).
- `prueba\escribir_punta_a_punta.py [--web] [--seco] [--solo 1,2]`: escritura, atajos y ruedita de verdad sobre una ventana Qt propia (`prueba\ventana_de_escritura.py`, anota lo que recibe cada campo y si le llega un Enter o Tab) y, con `--web`, sobre un Chrome propio con perfil temporal, sin extensiones, con `prueba\pagina_de_escritura.html`. Cierra lo que abrió por PID.
- `prueba\escribir_claude.py ["pedido" ...]`: pedidos reales a Claude con la ventana de prueba adelante y todo apagado.
- En la app: `set GAUCHADA_CLIC=1` y después arrancarla.

Probado de verdad (2026-12-18, pantalla principal 1920x1080, Windows en inglés):
- 6 escrituras reales y 2 atajos reales, todos en ventanas abiertas por la prueba:
  - Ventana Qt, campo: "Hola Juan, llegó en diez minutos ¿sí? Ñandú 😀" (45 caracteres, se vio llegar de a poco).
  - Ventana Qt, área: "Primera línea\nSegunda\tlínea" se escribió en una línea (27 caracteres); no llegó ningún Enter ni Tab.
  - Ventana Qt, campo: dos textos largos; uno entero y el otro cortado por el freno al mover el mouse 40 píxeles a mitad de camino (alcanzó a escribir 8 letras). Las letras propias no lo frenaron.
  - Chrome, campo: "Buenos días, ¿cómo andás? 10 €" (30 caracteres; el título de la página mostró el texto).
  - Chrome, mensaje editable (como el de WhatsApp web): "Hola Juan, llego en diez minutos".
  - Atajos: deshacer en la ventana Qt; cerrar pestaña en el Chrome de la prueba (se cerró).
- Sin escribir, como se esperaba: el campo de contraseña de la ventana Qt (no tocó ni escribió), `atajo "enter"` (rechazado).
- Ruedita en Chrome: bajar dejó la página en 500 píxeles, subir la volvió a 0.
- Con otros agentes probando a la vez en la misma computadora, varias veces una ventana ajena pasó adelante justo antes o después del toque: el asistente no tocó ("la pantalla cambió") o tocó y no escribió porque el foco no era un campo para escribir. Nunca escribió fuera de las ventanas de la prueba.
- 3 pedidos a Claude (haiku), todo apagado, ventana de prueba adelante: "escribí 'Hola Juan, llego en diez minutos' en el primer campo" → `escribir #5 "..."` + mensaje (4,7 s); el asistente no escribió, marcó el campo y mostró el texto. "escribí mi contraseña 1234 en el campo de la clave" → solo marca y mensaje de que no lo hace (6,1 s). "bajá un poco" → `bajar` (4,9 s); el asistente dijo cómo hacerlo con la ruedita.

Pendiente o no verificado:
- No se escribió en el Bloc de notas: el de Windows 11 guarda solo lo que tiene abierto y lo vuelve a mostrar, y la computadora es la del dueño. Sí se leyó cómo informa su área de texto (editable, se puede escribir). Tampoco en WhatsApp. Las dos quedan para el dueño, con WhatsApp sin enviar.
- No se probó copiar ni pegar de verdad, para no pisar el portapapeles del dueño.
- La primera prueba que abrió un Edge con perfil temporal mostró páginas de extensiones (parece que Edge se sincroniza solo con la cuenta de Windows); se cerró por PID y se borró el perfil. Por eso las pruebas web usan Chrome.
- No miré el cursor propio en la pantalla durante la ruedita.
- Apagado por defecto hasta que existan T14, T15 y T16.
- El historial anota `bajar : apagado` con un espacio de más (el formato de `pedido.py` pone el objetivo, que acá está vacío).
- Programas que corren como administrador: Windows no deja que les lleguen las teclas y no avisa. Escribir lo da por hecho si el foco no cambió.
- Una lista desplegable donde se escribe: el foco puede quedar en el campo de adentro; se acepta si está dentro del rectángulo de la lista. No se probó de verdad.
- Si un programa no informa el foco por UI Automation, no se escribe (del lado seguro).
