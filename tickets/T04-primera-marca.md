# T04 · Primera marca sobre la pantalla

- Etapa: 1 · Marcar y explicar
- Depende de: T01
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Pido "marcame dónde está el botón Inicio" y aparece un recuadro de color fuerte alrededor del botón Inicio, con una etiqueta corta. Puedo seguir haciendo clic normalmente a través de la marca.

## Qué tiene que cumplir

- Una capa transparente cubre la pantalla, siempre encima, y deja pasar los clics.
- Claude responde con líneas del idioma de respuestas (ver LEEME) y el asistente dibuja un recuadro o un círculo donde indica.
- Las coordenadas de la captura se convierten bien a la pantalla real, también con zoom de Windows distinto de 100 %.
- La marca no sale en las capturas siguientes (o el modelo sabe que es propia).
- El pedido decide: "marcame" produce una marca, una pregunta produce un mensaje.

## Fuera de este ticket

- Flechas, pasos numerados y duración de las marcas (T05).
- Precisión por elementos (T06).

## Pistas técnicas

- Ventana Qt transparente con WA_TransparentForMouseEvents y WS_EX_TRANSPARENT en Windows.
- Colores de alto contraste y trazo grueso: lo va a mirar una persona mayor.

## Cómo se prueba

- Pedir marcar el botón Inicio, el reloj y un ícono del escritorio.
- Repetir con el zoom de Windows en 125 % y 150 %.

## Resultado

Qué se hizo:
- `src/gauchada/capa.py` (nuevo): la capa. Ventana Qt sin marco, siempre encima, del tamaño de la pantalla principal, con `WA_TransparentForMouseEvents` y `WindowTransparentForInput`; en Windows queda con WS_EX_LAYERED, WS_EX_TRANSPARENT, WS_EX_NOACTIVATE y WS_EX_TOOLWINDOW (comprobado leyendo el estilo: 0x80800a8). Se excluye de las capturas con `excluir_de_capturas`. Solo se muestra cuando hay marcas.
- Dibujo: núcleo amarillo #ffd400 de 8 px sobre borde negro de 14 px (se ve sobre fondo claro y oscuro), con 8 px de aire para no tapar lo marcado; etiqueta en Segoe UI 22 pt negrita, negro sobre amarillo, arriba de la marca (abajo si no entra), siempre dentro de la pantalla. Una marca pegada al borde no se corta.
- `src/gauchada/marcas.py` (nuevo, puro y con tests): `Marca`, `Escala`, conversión captura → pantalla (`a_pantalla`), ubicación de la etiqueta. La conversión es una regla de tres entre el tamaño de la captura y la geometría lógica de la pantalla según Qt, así da bien con cualquier zoom de Windows.
- La escala viaja dentro del JPEG de cada captura (comentario `gauchada pantalla=ANCHOxALTO`), así sigue pegada a la captura aunque el archivo se mueva (plan B de la ventana). `medir_captura` la lee.
- `respuestas.py` reconoce `marca recuadro X Y ANCHO ALTO "etiqueta"` y `marca circulo X Y RADIO "etiqueta"` (también `círculo`; etiqueta opcional). Las mal escritas se descartan y se anotan.
- `atender_pedido` devuelve un `Resultado` (texto, marcas en píxeles de la captura y escala). Si solo vino una marca, el panel dice "Mirá lo que te marqué en la pantalla." Si no se pudo medir la captura, no se dibuja nada.
- Las marcas se borran al mandar otro pedido y al cerrar el panel.
- `instrucciones.txt`: cuándo marcar y cuándo solo mandar un mensaje, que pueden ir juntos, cómo dar las coordenadas, y que "el botón Inicio" es el de Windows en la barra de tareas.

Cómo se prueba:
- `pytest` (68 tests).
- `prueba\marca_punta_a_punta.py ["pedido"] [dibujo.png]`: prueba real sin ventana; dice si la marca cae en la barra de tareas y, si se le da un PNG fuera del repo, guarda cómo quedaría la capa.
- En la app: tocar el botón, escribir "marcame dónde está el botón Inicio".

Prueba real (zoom 125 %, 1920x1080, haiku):
- "marcame dónde está el botón Inicio", primera vez: marcó la "casita" de otro programa arriba. Se agregó a las instrucciones qué es el botón Inicio.
- Segunda vez: `marca circulo 399 857 22 "Inicio"`, centro convertido (391, 840) lógicos; el botón Inicio según UI Automation está en (392, 840). 9,9 s.
- "¿qué programa tengo abierto?": solo mensaje, sin marca. 4,4 s.

Pendiente / no verificado:
- Mirar la marca en la pantalla de verdad y hacer clic a través de ella (no se pudo ver la pantalla; el dibujo se comprobó con `grab()` a PNG).
- Zoom 100 % y 150 % en la máquina real: solo con tests de la conversión.
- Que la capa no salga en las capturas: `SetWindowDisplayAffinity` devolvió que sí, no se miró una captura.
- El reloj y un ícono del escritorio (no se probaron, para no gastar cupo).
- Pantallas que no son la principal: la capa y la captura cubren solo la principal.
