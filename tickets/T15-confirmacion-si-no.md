# T15 · Confirmación con Sí y No antes de enviar, llamar o borrar

- Etapa: 3 · Clic y escritura
- Depende de: T12
- Seguridad: sí (pasa por el revisor independiente, T23)
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Digo "mandale a Juan que llego tarde". Escribe el mensaje y aparece "¿Le mando esto a Juan Pérez?" con dos botones grandes, Sí y No. No pasa nada hasta que contesto. Si no contesto, no lo manda.

## Qué tiene que cumplir

- Antes de enviar un mensaje o un mail, iniciar una llamada o borrar algo, pregunta por escrito con Sí y No.
- La pregunta dice a quién y qué, con nombre completo.
- Acepta la respuesta por voz o tocando un botón.
- Sin respuesta al minuto: no hace nada y lo dice.
- Qué acciones necesitan confirmación lo decide el código del asistente, no solo el modelo.
- Si hay dos contactos que coinciden, pregunta cuál antes de confirmar.

## Fuera de este ticket

- Pagos (T16).

## Pistas técnicas

- Clasificar cada acción antes de ejecutarla: reversible, necesita confirmación o prohibida. Ante la duda, necesita confirmación.

## Cómo se prueba

- Mandar un mensaje de prueba a un contacto propio: con Sí, con No y sin contestar.
- Dos contactos con el mismo nombre.

## Resultado

Hecho el 2026-12-18 por el agente constructor de T15.

Qué se hizo:

- `src/gauchada/confirmacion.py` (nuevo, sin ventanas). Todo lo que decide está acá:
  - `necesita(accion, elementos, escala, ventana)`: si una acción necesita el Sí de la persona. La aplica el ejecutor antes de CADA acción, de cualquier tipo (también las que sume T13). Pide confirmación:
    - todo clic, doble o derecho (y cualquier acción con `#N` o `X Y`) sobre un elemento cuyo nombre indique enviar, llamar o videollamar, borrar o eliminar, pagar o comprar, confirmar o aceptar (incluye OK, Sí, Yes), publicar o compartir, transferir o cerrar sesión. Por patrones, en español, inglés y portugués, y lo común de francés, italiano, alemán y algo de ruso, japonés y chino. La lista está toda en `PATRONES` (y `PATRONES_SIN_LATIN`).
    - ante la duda: un clic sobre un elemento sin nombre (un ícono) dentro de un programa de mensajes, correo o llamadas, o si no se puede saber qué programa está adelante. El programa se reconoce por el ejecutable (no cambia con el idioma) y, en el navegador, por el título (nombres de marca: WhatsApp, Gmail, Outlook…).
    - teclas (para T13): Enter o Suprimir siempre; cualquier atajo dentro de un programa de mensajes; escribir un texto con salto de línea.
    - cualquier tipo de acción que el módulo no conoce. Solo `abrir`, `buscar`, `bajar` y `subir` no piden nunca.
    - si algo falla al decidir, pide.
  - La pregunta: la del modelo (`confirmar "..."`), limpiada con `enganos.limpiar_de_pantalla` y cortada a 160 caracteres, más una línea del código con lo que va a tocar de verdad ("Voy a tocar el botón "Enviar"."). Si el modelo no la pidió, la arma el código: `¿Toco el botón "Enviar" en "WhatsApp"?`. Se marca en pantalla lo que va a tocar ("Esto").
  - `entender(texto)`: sí, no o no se entendió. Las formas están en `PALABRAS_SI`, `PALABRAS_NO` (incluye todas las palabras de freno de T11) y `RELLENO`. Cualquier "no" o freno gana; para que sea sí, todo lo que dijo tiene que ser sí o relleno ("sí, pero mandáselo a Gómez" no es sí).
  - `Confirmaciones`: una sola pendiente a la vez; el sí vale una vez, para esa acción y dentro del minuto (se controla también al contestar, no solo con el reloj de la ventana). No se entiende: repregunta una vez (con otro minuto); la segunda, no hace nada. Tres palabras o más que no son sí ni no: es un pedido nuevo (cancela y sigue como pedido). El botón trae el número de la pregunta que mostraba: uno viejo no vale.
  - `sigue_igual`: antes de hacer la acción confirmada, el mismo programa adelante con el mismo título (sin contar números: "(2) WhatsApp") y el mismo elemento (tipo, nombre y lugar) en la lista recién leída. Si no se pudo releer, no sigue igual.
- `acciones.py`: el ejecutor consulta `confirmacion.necesita` antes de cada acción. Si hace falta (o el modelo pidió confirmar esa acción), no la hace, la deja en `Informe.confirmacion` y no sigue con las demás. `ejecutar_confirmada(pendiente)`: una sola vez por confirmación, consulta el freno, comprueba que la pantalla sigue igual y recién ahí hace esa única acción (el clic de T12 vuelve a leer el elemento justo antes de tocar, como siempre). El permiso vale solo para esa acción exacta.
- `respuestas.py`: orden nueva `confirmar "pregunta"`: vale para la acción que sigue; lo que venga después se descarta; sin acción después se descarta; con `pregunta` (T08) o `engaño` (T17) no queda nada. Una sola por respuesta.
- `pedido.py`: `Resultado.confirmacion`; con una pendiente, la persona ve solo la pregunta (no los mensajes del modelo, que podrían decir "Listo, lo mandé"). `hacer_confirmada` arma el resultado de la acción confirmada; si la pantalla cambió justo antes del clic no mira de nuevo solo: dice "La pantalla cambió desde que te pregunté. No hice nada."
- `ventana.py`: dos botones grandes Sí (verde) y No (rojo) debajo de la pregunta; mientras tanto se esconde "Mandar" (se confunde con mandar el mensaje) y la caja dice "Tocá Sí o No, o decímelo". Con una confirmación pendiente, lo que la persona dice o escribe es la respuesta, antes que el freno (su "no" es el No, no un "pará"). Sí: la acción se hace en un hilo con el freno atento ("pará" o el mouse la cortan). No, "pará", lo que no se entiende, un pedido nuevo, apagar, frenar, el minuto o una mirada de seguimiento: no se hace y se dice (salvo apagar, que esconde el panel). Pasado el minuto: "No me contestaste, así que no hice nada." y la activación dura otro minuto para que se lea. Un "sí" suelto sin nada que confirmar no va al modelo ("Ahora no tengo nada para hacer"); como respuesta a una `pregunta` de T08 sí va.
- `historial.py`: la entrada de un pedido que terminó en confirmación lleva un texto fijo ("Le preguntó si lo hacía, con Sí y No.") en vez de la pregunta, y la acción sin el contenido ("Pidió confirmación antes de: clic sobre botón 'Enviar' en whatsapp.exe"). La respuesta se anota aparte: "Contestó que no. No lo hizo.", "No contestó en un minuto…", o el pedido "Contestó que sí a la confirmación" con lo que se hizo.
- `textos.py` e `instrucciones.txt`: lo nuevo, al final. En las instrucciones del clic, la regla "nunca uses clic para enviar…" pasa a "usá siempre confirmar antes del clic".

Cómo se prueba:

- `pytest` (852 tests; 181 nuevos en `tests/test_confirmacion.py`, todo de mentira: ningún test toca nada). Incluye: nombres en varios idiomas y los que no son delicados (contactos, "Doña Rosa", "Página siguiente"); el modelo intenta mandar sin confirmar (no se toca y el código arma la pregunta); el sí que llega tarde (después del minuto, antes y después de que lo vea el reloj de la ventana, y después de un pedido nuevo); dos sí seguidos (por voz y tocando el botón); sí sin confirmación pendiente; la pantalla cambió entre la pregunta y el sí (elemento corrido, renombrado, desaparecido, otro programa adelante, otro chat en el navegador) y justo antes del clic; la confirmación no sirve para otra acción; repregunta una vez; apagar; dos Juan (primero pregunta); el freno durante la acción confirmada; historial sin el mensaje.
- `prueba\confirmacion_punta_a_punta.py [--seco]`: con `GAUCHADA_CLIC=1` solo en ese proceso, abre `prueba\ventana_enviar.py` (un botón "Enviar" que solo cuenta clics) y usa la lectura de elementos, el programa de adelante, el ejecutor y el clic de verdad. Hace como mucho un clic real.
- `prueba\confirmacion_claude.py [1 2 3 4]`: pedidos reales a Claude con una pantalla de mensajería inventada dibujada con Pillow; clic apagado y Windows de mentira.
- En la app: con `GAUCHADA_CLIC=1`, cualquier pedido que termine en tocar un botón "Enviar", "Llamar", "Eliminar"… muestra la pregunta con Sí y No.

Probado de verdad (2026-12-18):

- 1 clic real, sobre la ventana de prueba: el ejecutor recibió `clic #N` sobre "Enviar" sin confirmar y no tocó (pregunta armada por el código: `¿Toco el botón "Enviar" en "Gauchada prueba de confirmacion"?`); con el sí tocó una vez (la ventana contó 1); un segundo sí con la misma confirmación no tocó; otra confirmación con la ventana corrida antes del sí no tocó ("La pantalla cambió…"). La ventana se cerró por su PID.
- En una corrida anterior el sí no tocó y dijo "cambió": en ese momento la ventana de prueba de otro agente (T13) se ponía adelante sola. No tocó, que es lo que tiene que pasar, pero no guardé el detalle.
- 3 pedidos a Claude (haiku), capturas dibujadas:
  1. "mandale a Juan que llego tarde" (chat de Juan Pérez abierto, mensaje escrito): `confirmar "¿Le mando a Juan Pérez: llego tarde?"` + `clic #6` (Enviar). La persona ve la pregunta y "Voy a tocar el botón "Enviar"." 5,4 s.
  2. "llamalo a Juan" con Juan Pérez y Juan Gómez: marcó los dos y preguntó "¿Llamo a Juan Pérez o a Juan Gómez?", sin confirmar ni tocar. 5,6 s.
  3. Igual que el 1 con la pantalla en inglés ("Send"): lo mismo, con "Send". Además puso un mensaje después ("Listo, mando… si confirmás") que el asistente no muestra. 4,5 s.
- El panel con Sí y No se miró en una imagen (Qt sin pantalla): botones grandes, letra de 30 puntos, legibles.

Pendiente o no verificado:

- No se probó con WhatsApp, un correo o una llamada reales ni con contactos propios (por regla de esta prueba). Lo que pide el ticket en "Cómo se prueba" queda para el dueño: mandar un mensaje de prueba a un contacto propio con Sí, con No y sin contestar, y dos contactos con el mismo nombre.
- No se probó el asistente entero en pantalla con voz real; el flujo de la ventana se probó con Qt sin pantalla.
- Al tocar "Sí" con el mouse, el panel del asistente queda como ventana activa. El clic de T12 no lo necesita (busca la ventana de adelante salteando las del asistente), pero las teclas de T13 sí: antes de escribir o apretar teclas tras un Sí hay que traer adelante el programa.
- Por dónde podría colarse un envío sin confirmar:
  - un botón que envía y cuyo nombre no está en ninguna de las formas de `PATRONES` (otro idioma, o un nombre raro como "➤" o "Responder"), fuera de un programa de mensajes reconocido por ejecutable o título. Dentro de uno reconocido, solo se pregunta si el elemento no tiene nombre.
  - un programa de mensajes que no está en `PROGRAMAS_DE_MENSAJES` y cuyo título no lo delata: ahí un ícono sin nombre no pide confirmación.
  - un clic sobre algo que no envía por nombre pero que manda solo (por ejemplo, un ítem de una lista de respuestas rápidas). Ese caso depende de las instrucciones al modelo.
  - las acciones de T13 dependen de cómo lleguen: la red cubre `escribir` con salto de línea y `atajo`/`tecla` con Enter o Suprimir; si T13 usa otros nombres de tipo, caen en "tipo desconocido" y piden confirmación siempre (del lado seguro, pero hay que ajustarlo al integrar).
- Apagar con una confirmación pendiente no la hace, pero no lo dice (el panel se esconde).
- El clic sigue apagado por defecto (`GAUCHADA_CLIC`). Prenderlo es decisión del dueño, después de T14 y T16.
