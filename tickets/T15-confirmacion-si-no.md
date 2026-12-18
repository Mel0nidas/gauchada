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
