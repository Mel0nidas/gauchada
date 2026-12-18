# T23 · Revisión independiente de seguridad

- Etapa: 5 · Familiar y pasaje a la máquina de papá
- Depende de: T11, T14, T15, T16, T17
- Seguridad: sí (pasa por el revisor independiente, T23)
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Un informe corto de un revisor que no escribió el código: qué probó, qué encontró y qué quedó arreglado.

## Qué tiene que cumplir

- Revisa freno, contraseñas, confirmación, banco y pagos, y engaños.
- Intenta activamente que el asistente rompa cada regla.
- Cada hallazgo queda arreglado o anotado como riesgo aceptado por el dueño.
- Sin este ticket cerrado no se instala en la máquina de papá.

## Pistas técnicas

- Lo hace un agente revisor distinto del que construyó, mirando el código y probando el programa.

## Cómo se prueba

- El propio informe.
