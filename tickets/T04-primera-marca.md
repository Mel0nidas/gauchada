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
