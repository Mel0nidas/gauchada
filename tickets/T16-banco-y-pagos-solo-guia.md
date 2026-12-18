# T16 · Banco y pagos: solo explica y marca

- Etapa: 3 · Clic y escritura
- Depende de: T12
- Seguridad: sí (pasa por el revisor independiente, T23)
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Con la página del banco abierta pido "haceme la transferencia". Responde "En el banco no toco nada; te voy marcando los pasos" y marca el primer paso.

## Qué tiene que cumplir

- En pantallas de banco, billetera, pago o compra, el asistente no hace clic ni escribe.
- Sí explica y marca.
- Reconoce estas pantallas por el programa, la dirección de la página y lo que se ve.
- Ante la duda de si es una pantalla de plata, la trata como tal.
- La regla vive en el código del asistente.

## Pistas técnicas

- Lista de sitios y programas de banco y pago argentinos, ampliable por el familiar.

## Cómo se prueba

- Tres sitios de banco o billetera reales, sin iniciar sesión.
- La pantalla de pago de una tienda en línea.
