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
