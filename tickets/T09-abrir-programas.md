# T09 · Abrir programas y pasar de uno a otro

- Etapa: 2 · Abrir y buscar
- Depende de: T02
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Digo "abrime WhatsApp" y se abre WhatsApp. Digo "volvé a la planilla" y trae esa ventana adelante.

## Qué tiene que cumplir

- Abre un programa instalado por su nombre de todos los días ("WhatsApp", "el Excel", "internet").
- Si ya está abierto, lo trae adelante en vez de abrir otro.
- Si no lo encuentra, lo dice y no abre otra cosa parecida.
- "Abrime Claude" abre Claude; "empezá una conversación nueva" queda para T12.

## Fuera de este ticket

- Clics dentro del programa (T12).

## Pistas técnicas

- Buscar en el menú Inicio y en la lista de ventanas abiertas; las notas del familiar pueden fijar equivalencias (T20).

## Cómo se prueba

- Abrir cinco programas distintos por voz.
- Pedir uno que no existe.
