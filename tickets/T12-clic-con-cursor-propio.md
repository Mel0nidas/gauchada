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
