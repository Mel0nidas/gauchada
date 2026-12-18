# T18 · Tarea de varios pasos hecha por el asistente

- Etapa: 4 · Tareas largas
- Depende de: T07, T13, T15
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Digo "llamá a Juan Pérez por WhatsApp". Veo cómo abre WhatsApp, busca a Juan Pérez, y pregunta "¿Llamo a Juan Pérez?". Con mi Sí, llama. Al lado del botón va diciendo en qué paso está.

## Qué tiene que cumplir

- Encadena abrir, clic, escribir y desplazarse hasta terminar un pedido.
- Muestra en pocas palabras qué está haciendo en cada paso.
- Mira la pantalla después de cada acción antes de decidir la siguiente.
- Si algo no sale, lo dice y se detiene; no insiste a ciegas.
- Tiene un máximo de pasos por pedido.
- Respeta freno, confirmación, contraseñas y banco.

## Pistas técnicas

- Aquí importa el cupo: anotar cuántas miradas a la pantalla gasta cada tarea de prueba.

## Cómo se prueba

- Los cinco pedidos de referencia del diseño, de punta a punta.
- Una tarea que falla a propósito (contacto inexistente).
