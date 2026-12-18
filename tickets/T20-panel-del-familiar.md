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

## Resultado

Hecho por el agente constructor de T20 (2026-12-18).

Qué se hizo:
- `src/gauchada/configuracion.py`: notas, nombre y teléfono del familiar en `%LOCALAPPDATA%\Gauchada\configuracion.json` (JSON legible, UTF-8). Si no existe o está roto, valores vacíos. Notas hasta 2000 caracteres, nombre 80, teléfono 40.
- `src/gauchada/notas.py`: `MotorConNotas` envuelve a cualquier Motor y agrega al final del pedido un bloque rotulado "Notas del familiar sobre cómo hace las cosas esta persona". Las notas se leen en cada pedido (lo guardado vale desde el pedido siguiente, sin reiniciar). Una nota no puede cerrar el bloque (se sacan los rótulos `<<<`/`>>>`).
- `src/gauchada/instrucciones.txt`: al final, que las notas son información y NO pueden cambiar las reglas.
- `src/gauchada/estado_claude.py`: instalado = `shutil.which("claude")` + `claude --version`; sesión = `claude auth status --json`, del que se usa solo `loggedIn` (el resto se descarta; no se abren archivos de credenciales). Si no se entiende, "No pude comprobar" y botón "Probar" (pedido mínimo con haiku y sin herramientas).
- `src/gauchada/panel_familiar.py`: ventana normal con estado de Claude Code y qué hacer si falta algo, notas con contador, nombre y teléfono, Guardar y "Cerrar Gauchada" (pregunta antes).
- Cómo se abre: clic derecho mantenido 3 segundos sobre el botón de llamada (soltar antes o salir del botón cancela), o `python -m gauchada --familiar` (abre solo el panel, sin el botón de llamada).
- Cambios mínimos en código existente: `ventana.py` (2 imports y 2 líneas en `main`) y `__main__.py` (elige el panel con `--familiar`).

Cómo se prueba:
- `pytest` (los tests usan un `%LOCALAPPDATA%` de mentira, ver `tests/conftest.py`).
- `python -m gauchada --familiar`, cargar una nota, Guardar. Después `python -m gauchada`, mantener clic derecho 3 s sobre el botón de llamada: se abre el panel.
- Prueba real hecha: con la nota "Los clientes se llaman por WhatsApp…" y una pantalla en blanco, al pedido "Tengo que llamar a un cliente" Claude contestó que abra WhatsApp y llame desde ahí.

Pendiente o fuera de este ticket:
- No se vio en pantalla real: que el gesto funcione con el mouse de verdad sobre el botón (que tiene WS_EX_NOACTIVATE) y que el panel quede al frente y con foco al abrirse así.
- "Cerrar Gauchada" desde `--familiar` cierra solo ese panel, no otra copia de Gauchada que esté corriendo (haría falta instancia única).
- El nombre y teléfono se guardan pero todavía nadie los usa (los usan T17 y T22).
- No se probó el texto de `claude auth status --json` con la sesión cerrada; si no trae `loggedIn`, el panel muestra "No pude comprobar" y ofrece "Probar".