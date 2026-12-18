# T07 · Acompañar: seguir solo hasta terminar

- Etapa: 1 · Marcar y explicar
- Depende de: T02, T05, T06
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Pregunto "¿cómo cambio el fondo de pantalla?". Marca el primer paso; lo hago; sin que yo pida nada, mira de nuevo y marca el segundo; y así hasta que dice "Listo".

## Qué tiene que cumplir

- Después de cada paso de la persona, el asistente detecta que la pantalla cambió, mira de nuevo y marca el paso siguiente.
- Sigue hasta que la tarea termina o se apaga la activación.
- Si la persona hizo otra cosa que la indicada, se lo dice con calma y vuelve a marcar.
- No saca capturas si la pantalla no cambió.
- Avisa cuando terminó.

## Fuera de este ticket

- Que el asistente haga los pasos (etapas 2 y 3).

## Pistas técnicas

- Comparar capturas chicas para detectar cambios en vez de preguntarle al modelo todo el tiempo.
- Mantener Claude Code abierto durante la activación ahorra 1,5 segundos por paso.

## Cómo se prueba

- Tres tareas de 3 o 4 pasos en la configuración de Windows, de punta a punta, sin volver a pedir ayuda.

## Resultado

### Qué se hizo

- `src/gauchada/acompanar.py` (nuevo, sin ventanas, con tests):
  - `Vigia`: decide cuándo volver a mirar comparando muestras chicas de la pantalla (160x90, en grises, cada 0,3 s; nunca salen de la computadora). Sin tocar lo marcado hace falta un cambio grande (2 % de la pantalla: se abrió algo, la persona hizo otra cosa); después de tocar lo marcado alcanza con uno chico (0,1 %). Antes de mirar espera a que la pantalla quede quieta 0,6 s. Si tocó lo marcado y la pantalla no para de moverse (un video), mira igual a los 4 s. Si la pantalla no cambió, no se saca captura ni se llama al modelo.
  - `Acompanamiento`: guarda el pedido original y lo que ya se le mostró (etiquetas de las marcas y mensaje de cada vuelta). Arma el pedido de seguimiento: el pedido original y un bloque rotulado "Seguimiento del asistente" con los pasos dados y si la persona tocó o no lo marcado. Los textos van limpios para que no puedan cerrar el bloque.
  - Regla para seguir: mientras la respuesta deja marcas, se sigue; una respuesta sin marcas (el "Listo" del modelo, un error, una pregunta) termina. Tope de 12 miradas de seguimiento por pedido; al llegar, avisa "Hasta acá te acompañé...".
- `capa.py`: la capa avisa (señal `tocada`) cuando la persona toca una marca.
- `ventana.py`: después de mostrar una respuesta con marcas, el asistente se queda mirando; cuando la pantalla cambió, manda solo el pedido de seguimiento por el mismo camino de siempre (captura, elementos, notas, programas, activación vigilada). Un pedido nuevo de la persona reemplaza al acompañamiento; apagar (botón o minuto) lo corta. En el historial, cada seguimiento queda como "Siguió acompañando: <pedido>".
- `instrucciones.txt`: sección nueva "Acompañar paso a paso" (seguir la cuenta de los pasos, avisar con calma si hizo otra cosa y volver a marcar, terminar sin marcas). Se cambiaron los ejemplos de "preguntame de nuevo" por "te sigo mostrando".
- `textos.py`: `ACOMPANAR_TOPE`.

El minuto: mientras el asistente trabaja no corre (como antes). Mientras espera a que la persona haga el paso sí corre, y cada respuesta lo vuelve a empezar: si tarda más de un minuto en un paso, se apaga (lo dice el diseño: "las marcas duran hasta que la persona haga el paso o pase el minuto").

### Cómo se prueba

- `pytest tests/test_acompanar.py` (23 tests: comparación de muestras, cuándo mira y cuándo no, video, tope, bloque de seguimiento, y el Asistente sin pantalla de punta a punta con un reloj y muestras falsas).
- En la pantalla real, con un motor de guion: se marcó un paso, no hubo seguimiento en 8 s de pantalla quieta, se abrió una ventana grande y a los 1,4 s se miró solo de nuevo; la segunda respuesta sin marcas terminó con "Listo, ya está." y el historial anotó "Siguió acompañando: ...".
- Con Claude de verdad (4 llamadas, capturas armadas de la Configuración en inglés): marcó "paso 3 Personalization" después de abrir Configuración; "paso 4 Background" después de Personalization; cuando la persona tocó Apps en vez de Personalization dijo "No pasa nada. Tocaste Apps, pero ahora tocá Personalization..." y lo volvió a marcar; con el fondo ya cambiado terminó sin marcas: "Listo, ya cambiaste el fondo de pantalla...".
- Falta la prueba del ticket: tres tareas de 3 o 4 pasos en la Configuración de Windows, de punta a punta, haciendo los clics a mano.

### Pendiente / fuera de este ticket

- La prueba de punta a punta del ticket con una persona haciendo los clics en la Configuración real.
- Mantener Claude Code abierto durante la activación (ahorraría 1,5 s por paso): no se hizo.
- Si la pantalla se aquieta en una pantalla de carga (programa que tarda en abrir), el modelo puede ver la carga y no encontrar el paso siguiente; respondería sin marcas y el acompañamiento termina. Se podría agregar una orden "espero".
- Si la persona toca lo marcado y la pantalla no cambia nada, la marca se borra y el asistente espera sin mirar (no saca capturas si no cambió); queda así hasta el minuto.
- Las muestras chicas se sacan en el hilo de la ventana (unos 30 ms cada 0,3 s en esta máquina). En una máquina lenta conviene pasarlas a otro hilo.
- Un aviso de Windows grande que aparezca mientras espera puede disparar una mirada de más (el modelo vuelve a marcar el mismo paso).
