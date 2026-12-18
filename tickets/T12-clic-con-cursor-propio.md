# T12 · Hacer clic, con un cursor propio lento y visible

- Etapa: 3 · Clic y escritura
- Depende de: T06, T11
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Digo "abrí el menú Archivo" y veo un cursor del asistente, grande y de otro color, que va despacio hasta el menú y hace clic.

## Qué tiene que cumplir

- Clic, doble clic y clic derecho sobre un elemento de la lista (#N) o, si no hay, sobre coordenadas.
- El movimiento es lento y se puede seguir con la vista; una sola velocidad.
- Antes de hacer clic vuelve a leer el elemento; si cambió o se movió, no hace clic y mira de nuevo.
- Cada clic pasa por el ejecutor único que consulta el freno.
- "Abrime Claude y empezá una conversación nueva" funciona de punta a punta.

## Fuera de este ticket

- Escribir (T13).
- Enviar, llamar o borrar sin confirmación (T15).

## Pistas técnicas

- Preferir invocar el elemento por UI Automation; si no se puede, clic real con el mouse.

## Cómo se prueba

- Diez clics en programas distintos; anotar aciertos y errores.
- Mover la ventana justo antes del clic: no debe hacer clic en el lugar viejo.

## Resultado

Hecho el 2026-12-18 por el agente constructor de T12.

Qué se hizo:

- `src/gauchada/clic.py` (nuevo). La lógica (dónde tocar, el viaje del cursor, qué se revisa antes de tocar) sin Windows y con tests; aparte, `SistemaWindows` con lo que toca Windows.
  - Órdenes nuevas: `clic #N`, `doble #N`, `derecho #N` y lo mismo con `X Y` (píxeles de la captura). Un solo clic por respuesta (los demás se descartan y se anotan); con una `pregunta` no se hace ninguno (regla de T08).
  - Cursor propio: una flecha grande, fucsia con borde blanco y negro, dibujada en la capa. Sale de donde está el mouse de la persona y va al lugar a una sola velocidad (700 píxeles físicos por segundo, tramos de 25 ms), se queda quieta un tercio de segundo, toca (se ve un anillo) y se esconde. El mouse de la persona no viaja: salta al punto solo en el instante del clic y vuelve a donde estaba.
  - El clic es real (SendInput, respetando el mouse para zurdos). Cada toque va con su movida al punto en la misma tanda, así cae en el lugar aunque Windows lo procese un poco después; el doble clic lleva 60 ms entre toques (pegados, Qt los tomaba como dos clics sueltos). No se usó "Invocar" de UI Automation: ver decisiones.
- Seguridad, en el código:
  - Apagado por defecto. Solo hace clics con `GAUCHADA_CLIC=1`. Apagado no mira ni mueve el mouse ni lee nada: el clic se vuelve una marca sobre el mismo lugar ("Tocá acá", "Dos toques acá", "Botón derecho acá") y la persona lee "Eso todavía no lo puedo hacer yo. Te lo marco para que lo toques vos.". Como queda una marca, T07 sigue acompañando como con cualquier marca.
  - Nunca sobre un campo de contraseña: ni si el elemento elegido lo es, ni si al releer hay uno debajo del punto. Se marca y se avisa.
  - Justo antes del clic se vuelven a leer los elementos: tiene que estar uno con el mismo tipo, el mismo nombre y el mismo rectángulo (4 píxeles de tolerancia). Si no, o si no se pudo releer, no hay clic.
  - Clic por coordenadas solo si el punto cae sobre un elemento de la lista de la captura (el más chico que lo contiene), que se verifica igual. Si no hay ninguno, no toca: marca y dice "No estoy seguro de dónde tocar".
  - El punto tiene que caer en la pantalla principal, no sobre una ventana visible del asistente (la capa, que deja pasar los clics, no cuenta), y la ventana que está ahí tiene que ser del programa de adelante o de la barra de tareas (si otra cosa la tapa, no toca).
  - Freno (T11): se consulta `puede_seguir()` antes de la acción, entre tramo y tramo del viaje y justo antes del clic. Durante el viaje no se mueve el mouse de verdad, así que agarrarlo lo ve el freno sin trampas. El clic (ir, tocar, volver) va entero dentro de `freno.accion_propia()` y espera a que Windows lo haya procesado antes de salir, para que el freno no tome el propio clic como de la persona. Si la persona tiene un botón del mouse apretado, no toca y frena.
  - Confirmación (T15): no hay nada que la saltee. Las instrucciones le piden al modelo no usar clic para enviar, llamar, borrar, pagar, comprar o aceptar; eso lo tiene que asegurar T15 en el código antes de encender el clic por defecto.
- `acciones.py`: el ejecutor tiene `clic` para los tres tipos. `ejecutar` recibe los elementos y la escala de la captura (opcionales). `Ejecutada` puede traer una marca; `Informe.marcas` y `Informe.mirar_de_nuevo`. Un clic hecho cuenta como que cambió la pantalla.
- `pedido.py`: le pasa al ejecutor los elementos y la escala; si no tocó, suma la marca del lugar; `Resultado.mirar_de_nuevo`.
- `ventana.py`: cablea el clic con el freno y la capa (una señal lleva el cursor del hilo del pedido a la ventana). Si la pantalla cambió justo antes del clic, muestra "La pantalla cambió justo antes de tocar. No toqué nada. Miro de nuevo." y vuelve a mandar el pedido con una captura nueva, una sola vez por pedido de la persona.
- `capa.py`: `mostrar_cursor(punto, tocando)`; repinta solo la zona del cursor.
- `respuestas.py`, `textos.py` e `instrucciones.txt`: lo nuevo, agregado al final de cada parte.
- `tests/test_respuestas.py`: un test usaba `clic #3` como ejemplo de línea desconocida; ahora es `tocar #3`.

Cómo conviven el clic y el acompañamiento (T07):
- Mientras trabaja, el mirador de T07 está parado, así que el clic propio no dispara una mirada.
- Un clic hecho borra las marcas: la respuesta queda sin marcas y el acompañamiento termina. No se mira solo después de un clic.
- Si no tocó porque cambió la pantalla, se mira de nuevo una vez (contador por pedido de la persona); si vuelve a pasar, se queda con el aviso. No hay bucle.
- Con el clic apagado queda una marca y T07 acompaña como siempre, con su tope de pasos.

Cómo se prueba:
- `pytest` (619 tests; 62 nuevos en `tests/test_clic.py`, todos con un Windows de mentira: ninguno mueve el mouse). Incluye: apagado no mira ni mueve el mouse ni toca (también con el ejecutor y el Windows reales sin la variable), contraseña, elemento movido, renombrado o con otro tipo, no se pudo releer, fuera de pantalla, ventana del asistente, otro programa encima, freno a mitad del viaje y justo antes del clic, con el freno de verdad (su propio clic no lo frena; mover el mouse en el viaje sí), un solo reintento en el Asistente y el cursor en la capa.
- `prueba\clic_punta_a_punta.py [--bloc] [--seco] [--solo 1,2]`: clics reales sobre una ventana Qt propia que abre en otro proceso (`prueba\ventana_de_prueba.py`, anota cada clic que recibe) y, con `--bloc`, en el menú de un Bloc de notas propio. Con `--seco` hace todo menos el clic. Cierra lo que abrió por PID.
- `prueba\clic_claude.py ["pedido" ...]`: pedidos reales a Claude con un Bloc de notas propio adelante y el clic apagado.
- En la app: `set GAUCHADA_CLIC=1` y después arrancarla; "abrí el menú Archivo" con el Bloc de notas adelante.

Probado de verdad (2026-12-18, pantalla principal 1920x1080 al 125 %, Windows en inglés):
- 5 acciones de clic reales (7 toques del botón en total), todas sobre ventanas abiertas por la prueba:
  - Clic derecho en un botón de la ventana de prueba: llegó como clic derecho.
  - Clic por coordenadas en "Boton uno": llegó el clic.
  - Clic en `#5` menú "File" del Bloc de notas: se abrió el menú (pasó de 4 a 17 elementos de menú); se cerró con Escape y el Bloc de notas se cerró por su PID.
  - Doble clic en un ítem de lista: la primera vez llegó como dos clics sueltos; con 60 ms entre toques llegó como doble clic.
- Sin tocar nada, como se esperaba: ventana movida a mitad del viaje (no tocó; "cambió"), mouse movido 40 píxeles a mitad del viaje (frenó), una ventana del asistente puesta encima del botón (no tocó).
- Dos veces el freno cortó el clic simple porque el mouse se movió solo de verdad mientras corría la prueba (de 8 a 40 píxeles, con el cursor en el otro monitor). Por eso el clic simple por `#N` quedó probado en el Bloc de notas, no en la ventana de prueba.
- Con `--seco` (sin clics), varias corridas completas dieron lo esperado en las siete pruebas.
- 2 pedidos a Claude (haiku), clic apagado, Bloc de notas adelante: "abrí el menú Archivo" → `clic #5` + mensaje (8,4 s); el asistente no tocó, avisó y marcó el menú "File" justo encima. "marcame dónde está el menú Archivo" → `marca #5`, sin clic (4,2 s).

Pendiente o no verificado:
- No miré el cursor propio en la pantalla: la capa no sale en las capturas. Falta que alguien lo vea moverse y diga si la velocidad y el tamaño están bien.
- No se hizo la prueba de diez clics en programas distintos (tope de clics reales en la computadora del dueño). Queda para el dueño.
- "Abrime Claude y empezá una conversación nueva" no se probó: queda para el dueño. Además, como un solo pedido no anda todavía: el modelo no puede elegir el botón de una ventana que no está abierta. Encadenar abrir y después clic mirando de nuevo es T18. Con T12, con Claude ya adelante, "empezá una conversación nueva" debería andar en un pedido.
- Clic apagado por defecto hasta que exista la confirmación de T15 (y lo de contraseñas de T14 y banco de T16).
- Programas que corren como administrador: Windows no deja que les lleguen los clics y no avisa. El asistente lo daría por hecho.
- Solo la pantalla principal (igual que las capturas).
- Un toque de tecla que cae justo en los milisegundos del clic propio puede no verse como freno (el clic dura menos de una décima).
- El historial anota el reintento con el texto que se le mandó al modelo.
