# T20 · Panel del familiar: cuenta, notas y contacto

- Etapa: 5 · Familiar y pasaje a la máquina de papá
- Depende de: T01
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Con un gesto que la persona asistida no hace por accidente abro un panel. Veo si Claude está conectado, escribo notas ("los clientes se llaman por WhatsApp") y cargo mi nombre y teléfono.

## Qué tiene que cumplir

- El panel no se abre por accidente y no aparece en la pantalla de todos los días.
- Muestra si Claude Code está instalado y con sesión iniciada, y qué hacer si no.
- Notas en texto libre, que el asistente tiene en cuenta en cada pedido.
- Nombre y teléfono del familiar.
- Las notas no pueden cambiar las reglas de seguridad.

## Fuera de este ticket

- Historial (T21).

## Pistas técnicas

- Guardar la configuración en un archivo de texto legible en la carpeta del usuario.

## Cómo se prueba

- Cargar una nota y verificar que cambia cómo resuelve un pedido.
