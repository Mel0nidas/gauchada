# T03 · Hablarle: el pedido por voz

- Etapa: 1 · Marcar y explicar
- Depende de: T02
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Toco el botón y hablo: "¿qué programa tengo abierto?". Aparece "Entendí: ¿qué programa tengo abierto?" y después la respuesta. La caja para escribir sigue estando por si no me entiende.

## Qué tiene que cumplir

- Durante la activación el micrófono está abierto; fuera de ella, cerrado.
- El audio se pasa a texto en la propia máquina: no sale de la computadora.
- Espera a que la persona termine de hablar (una pausa) antes de mandar el pedido.
- Muestra lo que entendió antes de responder.
- Entiende español rioplatense dicho a ritmo normal por una persona mayor.
- Si no hay micrófono o no entiende nada, lo dice y deja escribir.

## Fuera de este ticket

- Que el asistente hable (más adelante).
- Palabra de activación.

## Pistas técnicas

- Elegir un modelo abierto de voz a texto que corra en CPU con Python 3.13 (familia Whisper o Parakeet por ONNX). Medir y anotar en el ticket cuál y cuánto tarda.
- Detección de fin de frase por silencio.
- El modelo se baja una vez; anotar tamaño y de dónde.

## Cómo se prueba

- Decir cinco pedidos distintos y comparar con lo que muestra "Entendí".
- Probar con ruido de fondo (tele prendida).
