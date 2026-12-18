# T01 · Esqueleto: botón, pedido escrito y respuesta escrita

- Etapa: 1 · Marcar y explicar
- Depende de: ninguno
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Hay un botón redondo abajo a la derecha, siempre encima de todo. Lo toco, aparece una caja para escribir, pongo "¿qué programa tengo abierto?" y en unos segundos la respuesta aparece en letra grande al lado del botón.

## Qué tiene que cumplir

- El botón de llamada está siempre visible, encima de las demás ventanas, y no le saca el foco al programa que se está usando.
- Al mandar el pedido saca UNA captura de la pantalla principal, sin que el propio asistente salga en ella.
- Manda captura y pedido a Claude por la sesión local de Claude Code y muestra el mensaje que vuelve.
- Si Claude falla, tarda más de 30 segundos o no hay internet, muestra un mensaje claro en vez de quedarse colgado.
- La llamada al modelo vive detrás de una sola pieza (el Motor), para poder cambiarla por una clave de API sin tocar el resto.
- Deja el proyecto armado: repositorio git, estructura de carpetas, dependencias y un comando para correrlo.

## Fuera de este ticket

- Voz.
- Marcas y acciones.
- Apagarse al minuto.

## Pistas técnicas

- PySide6: ventana sin marco, siempre encima, de tipo herramienta para que no aparezca en la barra de tareas.
- Captura: ver prueba/captura.py (PIL ImageGrab con DPI awareness, lado mayor 1568).
- Motor: el comando exacto y los tiempos medidos están en tickets/LEEME.md. Correrlo en un hilo aparte para no congelar el botón.

## Cómo se prueba

- Correr el programa, tocar el botón, escribir el pedido y ver la respuesta en menos de 8 segundos.
- Cortar internet y repetir: aparece el mensaje de error claro.

## Resultado

### Qué se hizo

- Paquete `gauchada` en `src/gauchada/`, con `pyproject.toml`, `requirements.txt`, `README.md` y tests en `tests/`. Arranca con `python -m gauchada`.
- Botón de llamada redondo (azul con "?", amarillo cuando está activo), abajo a la derecha, sin marco, siempre encima, de tipo herramienta y con `WS_EX_NOACTIVATE` para no sacarle el foco al programa en uso.
- Al tocarlo aparece al lado una caja blanca con borde azul: mensaje en 22 pt, caja de texto y botón "Mandar" en 20 pt. Enter también manda. Tocar de nuevo el botón la cierra (y descarta la respuesta de un pedido en curso).
- Al mandar: UNA captura de la pantalla principal (Pillow, lado mayor 1568, JPEG) en una carpeta temporal propia que se borra después de cada pedido. Las dos ventanas del asistente se excluyen de las capturas con `SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)`; si Windows no lo permite, se esconden 200 ms para capturar.
- Motor (`motor.py`): interfaz `responder(pedido, ruta_captura) -> str`, con `MotorClaudeCode` (comando del LEEME, modelo haiku, entrada estándar vacía, carpeta de trabajo vacía aparte de la de la captura, sin variables `CLAUDE*`/`ANTHROPIC*`, sin ventana de consola, límite de 30 s) y `MotorDeMentira` para tests. Corre en un hilo aparte.
- Errores: si Claude falla o tarda más de 30 s, se prueba una conexión a `api.anthropic.com:443`; sin conexión se muestra el mensaje de internet, si no el de demora o el de falla. Textos en `textos.py`.
- Idioma de respuestas: se interpretan `mensaje "..."` y `listo`; lo demás se descarta y se anota en `%LOCALAPPDATA%\Gauchada\gauchada.log`. Sin líneas válidas, se muestra el texto crudo.
- Instrucciones para el modelo en `src/gauchada/instrucciones.txt`.

### Cómo se prueba

- `.venv\Scripts\python.exe -m pytest`: 33 tests, sin llamar a Claude ni abrir ventanas.
- `.venv\Scripts\python.exe prueba\punta_a_punta.py "¿qué programa tengo abierto?"`: captura y pedido real sin ventana. Resultado del 2026-12-18: nombró bien el programa en primer plano, en 9,1 s en total (captura 1,0 s).
- `.venv\Scripts\python.exe -m gauchada`, tocar el botón, escribir el pedido. Ctrl+C en la terminal lo cierra.
- Comprobado con un script: con la exclusión activa, el botón y la caja no salen en la captura; sin ella, sí salen.

### Qué quedó pendiente

- Verificación visual por una persona: aspecto, que tocar el botón no le saque el foco al programa en uso, y que la caja tome el teclado al abrirse.
- La prueba real tardó 9,1 s, por encima de los 8 s pedidos (la prueba corta midió 4 s con una pantalla más simple). La captura sola tarda 1 s. Ver si se puede bajar (achicar más la imagen, o dejar Claude Code abierto durante la activación, que ahorra 1,5 s).
- No se probó cortando internet de verdad; la clasificación de errores está cubierta por tests con un ejecutor falso.
- No hay forma de cerrar el asistente desde la pantalla (solo Ctrl+C o terminar el proceso). Cerrarlo es cosa del familiar; queda para el panel del familiar.
