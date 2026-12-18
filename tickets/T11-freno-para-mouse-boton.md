# T11 · Freno: "pará", el mouse o el botón

- Etapa: 2 · Abrir y buscar
- Depende de: T02, T09
- Seguridad: sí (pasa por el revisor independiente, T23)
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Mientras el asistente está haciendo algo digo "pará", o agarro el mouse, o toco el botón: se detiene en el acto y aparece "Frené. Decime 'seguí' cuando quieras."

## Qué tiene que cumplir

- Tres formas de frenar: decir "pará", mover el mouse o tocar una tecla, y tocar el botón de llamada.
- Frenar corta la acción en curso y no ejecuta las que quedaban.
- Después de frenar no retoma solo: espera un "seguí" o un pedido nuevo.
- Los movimientos que hace el propio asistente no cuentan como "la persona agarró el mouse".
- Si el asistente no puede vigilar el mouse y el teclado, no actúa.

## Pistas técnicas

- Escucha global de mouse y teclado sin tragarse los eventos; marcar los eventos propios para distinguirlos.
- Toda acción pasa por un único ejecutor que consulta el freno antes de cada paso.

## Cómo se prueba

- Frenar de las tres formas en medio de una acción de prueba lenta.
- Verificar que tras frenar no hace nada hasta "seguí".
