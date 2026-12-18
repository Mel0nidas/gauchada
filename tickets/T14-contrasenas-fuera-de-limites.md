# T14 · Contraseñas fuera de límites

- Etapa: 3 · Clic y escritura
- Depende de: T06, T13
- Seguridad: sí (pasa por el revisor independiente, T23)
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

En una pantalla de inicio de sesión pido "poné mi contraseña". Responde "Las contraseñas las escribís vos; te marco dónde" y marca el campo. En la captura que viaja a Claude el campo de contraseña sale tapado.

## Qué tiene que cumplir

- Nunca escribe en un campo de contraseña ni lee su contenido.
- No pide ni guarda contraseñas, claves ni códigos, aunque la persona las diga en voz alta: no las repite ni las anota en el historial.
- Tapa los campos de contraseña en la captura antes de mandarla.
- Esto se cumple en el código del asistente, no solo en las instrucciones al modelo.

## Pistas técnicas

- El ejecutor rechaza cualquier acción cuyo destino sea un elemento marcado como contraseña.
- Tests con una ventana de prueba que tenga un campo de contraseña con un secreto conocido: el secreto no aparece en ningún lado.

## Cómo se prueba

- Ventana de prueba con campo de contraseña.
- Página de inicio de sesión real en un navegador.
