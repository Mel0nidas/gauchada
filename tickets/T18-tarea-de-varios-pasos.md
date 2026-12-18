# T18 · Tarea de varios pasos hecha por el asistente

- Etapa: 4 · Tareas largas
- Depende de: T07, T13, T15
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Digo "llamá a Juan Pérez por WhatsApp". Veo cómo abre WhatsApp, busca a Juan Pérez, y pregunta "¿Llamo a Juan Pérez?". Con mi Sí, llama. Al lado del botón va diciendo en qué paso está.

## Qué tiene que cumplir

- Encadena abrir, clic, escribir y desplazarse hasta terminar un pedido.
- Muestra en pocas palabras qué está haciendo en cada paso.
- Mira la pantalla después de cada acción antes de decidir la siguiente.
- Si algo no sale, lo dice y se detiene; no insiste a ciegas.
- Tiene un máximo de pasos por pedido.
- Respeta freno, confirmación, contraseñas y banco.

## Pistas técnicas

- Aquí importa el cupo: anotar cuántas miradas a la pantalla gasta cada tarea de prueba.

## Cómo se prueba

- Los cinco pedidos de referencia del diseño, de punta a punta.
- Una tarea que falla a propósito (contacto inexistente).

## Resultado

Hecho el 2026-12-18 por el agente constructor de T18.

### Qué se hizo

- `src/gauchada/tareas.py` (nuevo, sin ventanas, con tests). El bucle de pasos:
  - Una vuelta = una mirada (captura + una llamada al modelo) con `pedido.atender_pedido`, que hace las acciones por `Ejecutor.ejecutar` como siempre (freno, plata, confirmación y, cuando llegue, la regla de contraseñas de T14).
  - Sigue solo si todas las acciones de la vuelta se hicieron de verdad y el modelo no puso `listo`. Para con: `listo`; sin acciones (mensaje solo, marcas, error, sin cupo, sin conexión); `pregunta`; `confirmar` pendiente; `engaño`; cualquier acción que no se hizo (frenada, pantalla de plata, contraseña, clic o escritura apagados, falló); el tope.
  - Tope: `MAXIMO_DE_VUELTAS = 8` miradas por tarea (constante en un solo lugar). Por qué: cada vuelta es una llamada a Claude con una captura y el cupo del plan se comparte; "Llamá a Juan" son 5 (abrir, escribir en el buscador, tocar el contacto, confirmar y llamar, mirar que quedó). 8 deja lugar para una mirada de más y una tarea enredada gasta como 8 pedidos sueltos (40 a 60 s). Al llegar: "Hice varios pasos y todavía no terminé. Fijate cómo quedó y, si querés, pedímelo de nuevo."
  - Entre acción y mirada espera a que la pantalla se quiete (`esperar_quieta`, con las muestras chicas de T07): cambio y 0,6 s quieta (1,2 s y cambio grande después de abrir); si no cambió nada mira igual a los 3 s (20 s después de abrir, por los programas que tardan); si no para de moverse, mira a los 20 s. Nunca se cuelga; si frenan mientras espera, corta.
  - No insiste a ciegas: si el modelo pide la misma acción sobre lo mismo dos vueltas seguidas y la pantalla no cambió entre las dos capturas (o no se puede saber), no la hace y dice "Probé lo mismo dos veces y no pasó nada. Paré para no insistir. Fijate cómo quedó."
  - Otra ventana adelante: el programa de adelante se anota al empezar y después de cada vuelta. Si después de tocar (clic, escribir...) cambió el programa de adelante, para. Desde la segunda vuelta, antes de cualquier acción que toque la pantalla, el programa de adelante tiene que ser el de la tarea; si no, no la hace. Abrir y buscar sí se pueden. Texto: "Apareció otra ventana adelante. Paré para no tocar algo que no es."
  - La pantalla cambió justo antes del clic (T12): se mira de nuevo una vez dentro del bucle (salvo que haya otro programa adelante: ahí para).
  - Pedido de seguimiento: el pedido original y un bloque rotulado "Tarea de varios pasos" con los pasos hechos (tipo y sobre qué, con el nombre del elemento limpiado; nunca el texto de `escribir`) y qué pasó en el último.
  - `MotorDeTarea` y `EjecutorDeTarea` envuelven al motor y al ejecutor de siempre: el primero anota `listo` y el mensaje de la vuelta; el segundo solo agrega motivos para NO hacer algo (repetida, otra ventana) y avisa la línea de paso. No cambia nada de lo que decide `Ejecutor.ejecutar`.
  - Registro: al terminar cada tarea, "Tarea terminada (motivo): N miradas a la pantalla (llamadas al modelo), M pasos hechos, S s".
- Después del Sí: decidí seguir. `seguir_tras_confirmar` hace la acción confirmada con `pedido.hacer_confirmada` (que revisa que la pantalla siga igual) y, si salió bien y quedan vueltas, espera, mira de nuevo y le pide al modelo el paso siguiente. Cualquier envío o llamada nueva vuelve a pedir confirmación. Si la confirmada no se hizo (cambió la pantalla, frenada), para ahí.
- `ventana.py` (agregados): el hilo del pedido corre `tareas.correr` en vez de una sola vuelta; todo el bucle es un solo pedido de la activación (el minuto no corre, el mouse y "pará" frenan la tarea entera, apagar la corta). Línea "Paso N: ..." en el panel, en azul y letra grande, debajo del mensaje; se esconde al terminar. Sale del `mensaje` del modelo (limpiado con `enganos.limpiar_de_pantalla`, 60 letras) o del tipo de acción ("Abriendo WhatsApp…", "Tocando Nuevo…", "Escribiendo…"; nunca el texto que escribe). "Seguí" retoma la misma tarea (con sus pasos y una nota de que la frenaron), por el mismo camino de T11. La respuesta a una pregunta hecha en el medio de una tarea también la retoma. Historial: una línea por vuelta, "pedido (paso N)" con lo que ya anotaba cada acción; la vuelta de la acción confirmada queda como "Contestó que sí a la confirmación". Un pedido de una sola vuelta se anota igual que antes.
- `instrucciones.txt`: sección nueva "Tareas de varios pasos" (una o dos acciones por respuesta, `listo` solo cuando está cumplido, mensaje cortito por acción, `confirmar` antes de enviar, llamar o borrar, preguntar si duda, no repetir, otra ventana: decirlo; con ejemplos de "llamá a Juan Pérez" y del contacto que no aparece). Cambió una línea: "Terminá siempre con la línea: listo" ahora aclara la excepción de la tarea que no terminó.
- `textos.py`: los textos nuevos, al final.
- `tests/test_freno.py`: la respuesta de prueba `RESPUESTA_TRES` ahora termina en `listo` (con el idioma nuevo, sin `listo` el bucle miraba de nuevo).
- `prueba/ventana_de_tarea.py` (ventana Qt con "Nuevo" que abre un panel con un campo y un "Enviar" que solo cuenta) y `prueba/tarea_claude.py [1 2 3]` (tareas reales con Claude, GAUCHADA_CLIC=1 solo en ese proceso, cierra la ventana por PID).

### Cómo se prueba

- `pytest tests/test_tareas.py` (38 tests, motor de guion y Windows de mentira): "llamá a Juan" de punta a punta (abre, toca el contacto, pregunta antes de llamar; con el Sí llama, mira y termina), contacto inexistente, un paso con `listo` no vuelve a mirar, clic apagado no gira en falso, pregunta, engaño, sin conexión, sin cupo, tope, no insistir, lo mismo con la pantalla cambiada sí, el modelo llama sin confirmar, otra acción delicada después del Sí vuelve a preguntar, pantalla cambiada desde la pregunta, plata en el medio, freno del ejecutor y freno mientras espera, otra ventana después de tocar y mientras piensa, abrir con otra ventana adelante, pantalla cambiada antes del clic, retomar tras freno, la línea de paso, la espera (quieta, sin cambio, abrir lento, moviéndose, frenada, sin muestras) y el asistente entero en Qt sin pantalla (línea de paso, historial por paso, sigue tras el Sí, frena y "seguí" retoma con los pasos).
- `pytest` completo: 1072 en verde.
- Real: `python prueba\tarea_claude.py 1` (o 2, 3).

### Probado de verdad (2026-12-18, haiku, ventana Qt propia, GAUCHADA_CLIC=1 solo en la prueba)

3 tareas, 6 llamadas a Claude en total. La computadora estaba en uso (Chrome adelante).
- Tarea "tocá Nuevo y escribí hola en el campo que aparece", segunda corrida: vuelta 1 `clic #5` ("Tocando Nuevo"), se abrió el panel; vuelta 2 `escribir #6 "hola"` + `listo`; la ventana recibió "hola". 2 llamadas (10,2 s de Claude), 16,6 s en total. Panel: "Paso 1: Tocando Nuevo", "Paso 2: Listo, escribí hola en el campo…".
- La misma tarea, primera corrida: tocó Nuevo y en la vuelta 2 no escribió porque adelante ya no estaba la ventana de prueba ("Apareció otra ventana adelante…"). 2 llamadas, 16,3 s.
- Tarea "tocá Nuevo, escribí llego tarde y mandalo": en la vuelta 1 una ventana de Chrome pasó adelante justo antes del clic (no tocó, "cambio"); miró de nuevo y en la vuelta 2 no tocó porque el programa de adelante era Chrome y no el de la tarea. 2 llamadas (13,7 s de Claude), 17,4 s. No tocó nada fuera de la ventana de prueba.
- Las ventanas de prueba se cerraron por PID.

### Pendiente / no verificado

- Pruebas para el dueño: "Abrime Claude y empezá una conversación nueva" y "Llamá a tal cliente" (con WhatsApp; Sí, No y sin contestar; un contacto que no existe). No se abrieron WhatsApp, correo, Claude ni el navegador.
- No se llegó a ver de verdad la confirmación en una tarea real (la tarea 2 se cortó por la ventana del dueño); está probada con el motor de mentira y en T15.
- La tarea del contacto inexistente se probó solo con el motor de mentira (tope de 3 tareas reales).
- No se probó el asistente entero en pantalla con voz real; el panel se miró en Qt sin pantalla.
- El control de "otra ventana" compara el programa (ejecutable), no la ventana: otra ventana del mismo programa (dos Chrome) pasa como la misma. Después de abrir, se acepta el programa que quede adelante.
- Si las ventanas del asistente no se pueden excluir de las capturas (plan B), desde la segunda vuelta la captura sale con el panel a la vista.
- No hay orden "espero" para algo que todavía carga: el modelo puede repetir `abrir` (trae la ventana) y se espera de nuevo.
- La línea de paso usa el mensaje del modelo; si es largo se corta a 60 letras.
- Ver "Riesgos" abajo.

### Riesgos (por dónde el bucle podría saltearse algo)

- Confirmación, plata y freno los sigue decidiendo `Ejecutor.ejecutar` antes de cada acción de cada vuelta; el bucle no los saltea. Lo que no cubren ellos tampoco lo cubre el bucle (los huecos de T15 y T16 siguen igual, pero ahora pueden darse varias veces seguidas en una tarea).
- Después del Sí, el bucle sigue solo: si el modelo pide en la vuelta siguiente algo delicado que `confirmacion.necesita` no reconoce (un botón de enviar con un nombre raro), se haría sin preguntar, igual que en un pedido suelto.
- El freno por mouse corre desde la primera acción hasta el final de la tarea (también mientras Claude piensa los pasos siguientes). Antes de la primera acción, como en T11, solo "pará" y el botón.
