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
