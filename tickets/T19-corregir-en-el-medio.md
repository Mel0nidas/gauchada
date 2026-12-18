# T19 · Corregirlo mientras trabaja

- Etapa: 4 · Tareas largas
- Depende de: T03, T18
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Mientras está buscando a Juan digo "no, a Juan Gómez". Deja lo que estaba haciendo y sigue con Juan Gómez.

## Qué tiene que cumplir

- Durante una tarea sigue escuchando.
- Una indicación nueva cambia el rumbo sin empezar de cero.
- "Pará" sigue siendo freno total.
- No se confunde con ruido de fondo: si no entendió, pregunta.

## Fuera de este ticket

- Arrancar antes de que la persona termine de hablar.

## Cómo se prueba

- Tres correcciones en medio de tareas distintas.

## Resultado

Hecho el 2026-12-18 por el agente constructor de T19.

### Qué se hizo

- `src/gauchada/correccion.py` (nuevo, sin ventanas, con tests). `decidir(texto, Situacion)` es el único lugar que decide qué es lo que dijo o escribió la persona: freno, "seguí", corrección, duda (ruido), ignorar, respuesta (a una pregunta de T08 o mirada de T07), confirmación (la contesta `confirmacion.py`, sin cambios) o pedido nuevo. Las palabras nuevas (`MARCADORES_DE_CORRECCION`, `FRASES_DE_CORRECCION`, `NO_HAGAS`, `VACIAS`, `MULETILLAS`) están juntas ahí; las de freno, "seguí" y relleno siguen en `freno.py` (las usa también T15) y se importan.
- El criterio, mientras trabaja:
  - Freno total, como hoy: "pará", "no", "¡no, no!", "no toques nada", "no hagas nada".
  - Corrección: la frase empieza (después de "che", "ya", "bueno"…) con un freno, una palabra de corrección ("mejor", "perdón", "digo", "en vez de", "o sea", "me equivoqué"…) o con "Gauchada", trae palabras útiles y tiene 15 palabras o menos. Se frena ya (por `_frenar`, igual que el freno: el ejecutor no hace ninguna acción más del rumbo viejo y se cancela lo que Claude estaba pensando) y se retoma la misma tarea sin esperar un "seguí".
  - Ruido ("si duda que pregunte"): sin palabras útiles ("eh", "mmm", "ok", una tos que el reconocedor no pasa a texto) se ignora. Sin freno ni corrección al principio ("abrime el correo", "a Juan Gómez", la tele) no parece para el asistente y se ignora, como en T11. Si nombra un freno pero no al principio ("él no es mi hermano", "el pronóstico para mañana") o es muy larga: frena (como ya hacía T11) y pregunta por escrito: ¿Me dijiste algo? Me pareció oír: "…". Si era para mí, decí "sí". Si no, decí "seguí". "Sí" aplica lo oído como corrección; "seguí" sigue como antes; otra frase útil es la corrección; "no" deja frenado.
- Escuchando, frenada en el medio de una tarea (por ejemplo, la persona tocó el teclado para escribir y eso frenó): lo que empieza corrigiendo ("no, a Juan Gómez") corrige esa tarea; cualquier otra frase es un pedido nuevo, como siempre.
- Con una confirmación pendiente manda la regla de T15. Lo único nuevo: si la confirmación era de una tarea y la persona dice 3 palabras o más que no son sí ni no ("mejor llamalo a Juan Gómez"), la acción pendiente se cancela y se dice ("No hice lo que te pregunté recién.", anotado en el historial) y lo nuevo corrige la tarea en vez de empezar de cero. "no, a Juan Gómez" sigue siendo el No.
- `tareas.py` (agregados): `Tarea.corregir(texto)` conserva pedido y pasos, suma la corrección y NO pone el tope en cero (`vueltas` sigue contando desde el principio; un "seguí" sí lo reinicia, como en T18). Si ya no quedan vueltas, `correr` no llama al modelo y dice el texto del tope. El pedido al modelo lleva el pedido original, después `La persona corrigió: "…"` con sus palabras (fuera del bloque del asistente, limpias de `<<<`/`>>>`), y en el bloque los pasos hechos y "La persona te frenó para corregirte…".
- `ventana.py` (agregados): `_oir_trabajando` y `_mandar_pedido` usan `correccion.decidir`. `_corregir` frena, anota la corrección en el historial, cancela cualquier confirmación pendiente y arranca la misma tarea por el camino de siempre (`_mandar_pedido` → `tareas.correr` → `atender_pedido` → `Ejecutor.ejecutar`). El hilo nuevo espera hasta 10 s a que termine el hilo viejo (que ya no puede actuar: el freno solo deja al pedido vigente) para que no se pisen las anotaciones de la tarea. `_dudar` frena y pregunta.
- Panel: al corregir, la línea de paso dice "Cambio: ahora Juan Gómez" (lo nuevo sin el "no," del principio; si trae una clave, "(algo con una clave; no lo repito)"). Después vuelve "Paso N: …".
- Historial: una entrada "pedido (corrección)" con 'Corrigió en el medio: "…"' entre los pasos de la misma tarea (el historial tapa una clave, como siempre).
- Una clave dictada en la corrección ("no, mi clave es 4321"): el corte de `atender_pedido` la ve (la corrección viaja en el texto que revisa) y no se mira ni se manda nada: "Las claves y los códigos no me los digas…". Probado.
- `instrucciones.txt`: una línea en "Tareas de varios pasos": hacer caso a la corrección, deshacer lo que haga falta, no repetir lo hecho y preguntar si no queda claro.
- `textos.py`: los textos nuevos, al final.
- `prueba/correccion_claude.py [1 2]`: prueba real con el asistente entero sobre `ventana_de_tarea.py`.

### Cómo se prueba

- `pytest tests/test_correccion.py` (58 tests): la decisión (frenos, correcciones, ruido, duda, escuchando, confirmación y pregunta primero), `lo_nuevo`, la tarea corregida (conserva pasos, sus palabras al modelo, limpia, tope desde el principio, sin vueltas no llama, clave dictada, la corregida sigue pidiendo confirmación) y el asistente en Qt sin pantalla con un motor que se queda pensando: corrección por voz mientras piensa el paso 2 (no empieza de cero, el clic viejo no se hace, línea "Cambio", historial), "pará" sigue frenando todo, ruido no cambia nada, duda con "sí" y con "seguí", corrección escrita después de que el teclado frenó, pedido distinto después de frenar empieza de cero, confirmación pendiente + pedido nuevo corrige la tarea y vuelve a preguntar antes de llamar, "no, a Juan Gómez" con confirmación sigue siendo No, clave en la corrección.
- `pytest` completo: 1201 en verde.
- Real: `python prueba\correccion_claude.py 1 2`.

### Probado de verdad (2026-12-18, Claude Code, ventana Qt propia, GAUCHADA_CLIC=1 solo en la prueba)

2 tareas, 4 llamadas a Claude. La llamada que la corrección corta no se hizo (el motor de la prueba espera la cancelación).
- Tarea 1, "tocá Nuevo y escribí hola en el campo que aparece", corregida por el camino de la voz mientras pensaba el paso 2 con "no, escribí chau en vez de hola": paso 1 tocó Nuevo; freno "corrección"; panel "Cambio: ahora escribí chau en vez de hola"; al modelo le llegó `La persona corrigió: "no, escribí chau en vez de hola"`; contestó `escribir #6 "chau"` + `listo`. La ventana recibió "chau" (nunca "hola"). Historial: paso 1, la corrección, paso 3. 2 llamadas (10,6 s de Claude), 22,6 s en total.
- Tarea 2, lo mismo, frenada como cuando se toca el teclado y corregida escribiendo "no, mejor escribí buen día": "Frené…", después "Cambio: ahora escribí buen día" y la ventana recibió "buen día". 2 llamadas (10,1 s de Claude), 23 s.
- Las ventanas de prueba se cerraron por PID; el LOCALAPPDATA de la prueba se borró.

### Pendiente / no verificado

- Prueba para el dueño: la voz real corrigiendo en el medio (con el micrófono, en una tarea real: "llamá a Juan…" y "no, a Juan Gómez"), y con la tele prendida para ver si el criterio de ruido alcanza. No se abrieron WhatsApp, correo, Claude ni el navegador.
- "Tres correcciones en medio de tareas distintas": dos reales sobre la misma ventana de prueba (tope de 2 tareas reales); el resto con motor de mentira.
- La caja está apagada mientras trabaja (T11): escribir una corrección solo se puede después de que tocar el mouse o el teclado frenó la tarea. Durante la primera mirada (antes de la primera acción) el mouse no frena, así que ahí solo se corrige por voz.
- Si la persona dice "no…", hace una pausa de más de 1,2 s y sigue "…a Juan Gómez", llegan dos frases: la primera frena y la segunda (sin "no" adelante) es un pedido nuevo que empieza de cero.
- "Arrancar antes de que la persona termine de hablar" queda fuera, como dice el ticket.
- Después de un No a una confirmación, lo que diga la persona es un pedido nuevo (no corrige la tarea).
- Una corrección después de apagar y volver a activar corrige la tarea frenada de antes (igual que "seguí" en T11).
- Si el hilo viejo no termina en 10 s (Claude no se deja cancelar), el nuevo sigue igual; el viejo ya no puede actuar, pero podría anotar algo en la tarea al terminar.
- Con el plan B de capturas (ventanas sin excluir) la primera captura de la tarea corregida se saca antes de esperar al hilo viejo.
- `freno.clasificar` quedó para sus tests de T11; la ventana ya no lo usa.
- Una clave dictada en una corrección deja la tarea con esa corrección: un "seguí" posterior vuelve a cortar. Hay que pedir de nuevo.

### Por dónde una corrección podría saltearse algo

- No saltea el freno: corregir llama a `_frenar` (el hilo viejo ya no puede actuar porque el freno solo deja al pedido vigente) y la tarea corregida arranca un pedido nuevo con `freno.empezar`; cada acción pasa por `Ejecutor.ejecutar` (freno, contraseñas, plata, confirmación).
- Confirmación: la pendiente se cancela siempre al corregir y un Sí vale una sola vez para esa acción (T15). Si después de la corrección el modelo pide algo delicado que `confirmacion.necesita` no reconoce, pasa lo mismo que en cualquier pedido (huecos de T15).
- El texto de la corrección va al modelo con las palabras de la persona: si es algo dicho por otra persona o la tele que empieza con "no" ("no sé qué hora es"), se toma como corrección; el modelo lo recibe y la instrucción le pide preguntar si no queda claro. Todo lo que haga sigue pasando por el ejecutor.
