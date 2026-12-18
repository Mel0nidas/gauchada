# T22 · Sin cupo o sin conexión

- Etapa: 5 · Familiar y pasaje a la máquina de papá
- Depende de: T01
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Con el cupo agotado aparece "Por hoy no puedo ayudarte más. Vuelvo a las 18. Si es urgente, llamalo a [familiar]."

## Qué tiene que cumplir

- Distingue sin internet, sin sesión de Claude y cupo agotado, y dice cada uno en palabras simples.
- Con cupo agotado dice a qué hora vuelve, si Claude lo informa.
- Nunca queda colgado ni muestra un error técnico.

## Fuera de este ticket

- Clave de API de respaldo (más adelante).

## Pistas técnicas

- Simular cada caso para poder probarlo sin gastar el cupo.

## Cómo se prueba

- Los tres casos simulados.

## Resultado

Qué se hizo:

- `src/gauchada/diagnostico.py` (nuevo, funciones puras): reconoce en la salida de `claude` si fue sin sesión o sin cupo, saca la hora a la que vuelve el cupo y arma los mensajes.
- `motor.py`: dos tipos de error nuevos al final (`SIN_SESION`, `SIN_CUPO`); `ErrorDelMotor` lleva `vuelve_a` (opcional). Si no está el programa `claude`, cuenta como sin sesión. Lee la variable `GAUCHADA_SIMULAR`.
- `pedido.py`: `mensaje_de_error(error, familiar=None)` da el mensaje de los dos casos nuevos.
- `textos.py`: textos nuevos al final.
- Mensajes: sin sesión: "Todavía no puedo ayudarte: me falta que me conecten. Llamá a tu familiar para que lo arregle." Sin cupo: "Por hoy no puedo ayudarte más. Vuelvo a las 18. Si es urgente, llamá a tu familiar." Si no se sabe la hora: "Vuelvo más tarde". Si vuelve otro día: "mañana a las 9" o "el lunes a las 9" (y arranca "Por ahora…"). Hora local, 24 h.
- Sin nombre del familiar dice "tu familiar"; cuando exista (T20) se pasa con `familiar=`.

Cómo se prueba:

- `pytest` (95 tests).
- Sin ventana ni gastar cupo: `GAUCHADA_SIMULAR` con `sin_internet`, `sin_sesion`, `sin_cupo`, `falla` o `demora` hace que el motor devuelva ese error sin llamar a Claude. Con `sin_cupo` simula que vuelve dentro de 3 horas. En pantalla: poner la variable y abrir Gauchada como siempre.

Observado y supuesto (Claude Code 2.1.332):

- Observado, sin sesión (probado con una carpeta de configuración vacía, sin tocar la sesión del dueño): código de salida 1 y JSON con `"is_error": true`, `"subtype": "success"`, `"terminal_reason": "api_error"`, `"result": "Not logged in · Please run /login"`. No gasta cupo.
- Supuesto, sin cupo: no se puede ver sin agotar el plan. Según los textos que trae el propio programa, el aviso es "You've hit your session limit · resets 6pm" o "... · resets Dec 20, 9am (zona)"; versiones viejas decían "Claude AI usage limit reached|<hora epoch>". También se reconocen `api_error_status` 401/429, "rate limit", "429", "resets at" y frases en español. Se ignora la zona horaria entre paréntesis (se toma la hora de la computadora; en Windows Python no trae base de zonas sin agregar `tzdata`).
- "Server is temporarily limiting requests (not your usage limit)" y "overloaded" no cuentan como cupo: siguen como falla.
- Solo se diagnostica cuando hubo error (código distinto de 0, `is_error` o salida que no es JSON): una respuesta buena que hable de "límites" no se confunde.

Decisiones:

- "Llamá a [familiar]" en lugar de "llamalo a": sirve para cualquier familiar.
- Claude Code no instalado cuenta como sin sesión (lo arregla el familiar igual). Se cambiaron dos tests de T01 que esperaban falla.

Pendiente:

- Confirmar el texto real del cupo agotado la primera vez que pase (queda en el registro: "El motor falló: sin_cupo…").
