# T22 · Sin cupo o sin conexión

- Etapa: 5 · Familiar y pasaje a la máquina de papá
- Depende de: T01
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Con el cupo agotado aparece "Por hoy no puedo ayudarte más. Vuelvo a las 18. Si es urgente, llamalo a [familiar]."

## Qué tiene que cumplir

- Distingue sin internet, sin sesión de Claude y cupo agotado, y dice cada uno en palabras simples.
- Con cupo agotado dice a qué hora vuelve, si Claude lo informa.
- Nunca queda colgado ni muestra un error técnico.

## Fuera de este ticket

- Clave de API de respaldo (más adelante).

## Pistas técnicas

- Simular cada caso para poder probarlo sin gastar el cupo.

## Cómo se prueba

- Los tres casos simulados.
