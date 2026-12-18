# T05 · Marcas completas: flecha, etiqueta y pasos numerados

- Etapa: 1 · Marcar y explicar
- Depende de: T04
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Pregunto "¿cómo cambio el fondo de pantalla?" y aparecen un "1" sobre el primer lugar a tocar y una flecha con una etiqueta de pocas palabras. Las marcas se van cuando hago el paso o cuando pasa el minuto.

## Qué tiene que cumplir

- Tipos de marca: recuadro, círculo, flecha, etiqueta y paso numerado.
- Como máximo unas pocas marcas a la vez, con etiquetas de 1 a 5 palabras.
- Una marca dura hasta que la persona hace el paso, hace otro pedido o se apaga la activación.
- Mensaje y marcas pueden ir juntos o separados, según haga falta.

## Fuera de este ticket

- Seguir solo al paso siguiente (T07).

## Pistas técnicas

- Tomar como referencia el idioma de dibujo de Freefall (ver el diseño); no copiar código, sí la idea.

## Cómo se prueba

- Tres preguntas de "¿cómo hago…?" sobre la configuración de Windows y revisar que las marcas caen bien.

## Resultado

Qué se hizo:
- `respuestas.py` reconoce `marca flecha X1 Y1 X2 Y2 "etiqueta"` (punta en X2 Y2) y `marca paso K X Y "etiqueta"` (K de 1 a 99). Como mucho 4 marcas por respuesta (las que sobran se descartan y se anotan en el log) y etiquetas de hasta 5 palabras (más largas se recortan y se anota).
- `marcas.py` (todo puro, con tests): formas `FLECHA` y `PASO`; conversión de puntos a la pantalla; flecha corta se alarga (mínimo 70 px lógicos) y la cola se mete en la pantalla; triángulo de la punta; lugar del número del paso; `ubicar_etiquetas` ubica todas las etiquetas juntas para que no se pisen entre sí, no tapen otras marcas y no se salgan de la pantalla (prueba arriba, abajo, derecha, izquierda y, si está ocupado, un poco más lejos); `marca_tocada` y `DetectorDeClics` para saber si la persona hizo el paso.
- `capa.py` dibuja la flecha (palo amarillo con borde negro y punta llena; la etiqueta va junto a la cola) y el paso (anillo alrededor del punto, que queda a la vista, y un círculo lleno con el número grande arriba a la izquierda del anillo). Mismo estilo de T04.
- "Hizo el paso": mientras hay marcas, un temporizador de 30 ms mira el botón principal del mouse (`GetAsyncKeyState`, respeta el mouse para zurdos) y la posición del cursor. Un clic dentro de la marca o a menos de 24 px borra esa marca (con pasos pegados, el de centro más cercano). El clic no se intercepta: sigue llegando al programa. Clics sobre el panel o el botón del asistente no cuentan. Con la última marca borrada, la capa se esconde y el sondeo se apaga. Las otras dos salidas (otro pedido, se apaga la activación) ya borraban la capa desde T04.
- `instrucciones.txt`: las dos órdenes nuevas, cómo usar flecha y paso, máximo 4 marcas, y para "¿cómo hago…?" pasos numerados solo de lo que ya se ve, sin inventar pantallas futuras, con ejemplos.
- `ventana.py` y `pedido.py` no se tocaron.

Cómo se prueba:
- `pytest` (221 tests).
- `prueba\marca_punta_a_punta.py "¿cómo cambio el fondo de pantalla?" dibujo.png` (PNG fuera del repo).

Prueba real (zoom 125 %, 1920x1080, haiku; Spotify adelante y Configuración abierta pero tapada):
- "¿cómo cambio el fondo de pantalla?" (dos veces): `marca paso 1 377 857 "Inicio"` y un mensaje que dice que toque Inicio y vuelva a preguntar. No inventó pasos de pantallas futuras. El logo de Windows está en x≈399 de la captura: el anillo lo rodea pero corrido unos 20 px a la izquierda. 7 s.
- "¿cómo le bajo el volumen a la computadora?": `marca circulo 1399 857 22 "Volumen"`, justo sobre el parlante. 9 s.
- Configuración no vino adelante al abrirla (ya estaba abierta), así que no se pudo probar un caso con varios pasos visibles ni que el modelo elija flecha. El dibujo de flecha y tres pasos se comprobó con `grab()` a PNG.

Pendiente / no verificado:
- Hacer clic de verdad sobre una marca en la pantalla y ver que se borra y que el clic llega al programa (probado con el sondeo simulado en tests; no se pudo usar el mouse).
- Que el modelo use flecha y varios pasos en una pantalla real con más de un paso visible.
- Precisión de los puntos: sigue dependiendo de las coordenadas del modelo (T06).
- Un clic muy corto entre dos miradas del sondeo se toma por el bit "se apretó desde la última vez" de Windows, que no es 100 % confiable.
