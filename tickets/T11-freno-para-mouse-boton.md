# T11 · Freno: "pará", el mouse o el botón

- Etapa: 2 · Abrir y buscar
- Depende de: T02, T09
- Seguridad: sí (pasa por el revisor independiente, T23)
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Mientras el asistente está haciendo algo digo "pará", o agarro el mouse, o toco el botón: se detiene en el acto y aparece "Frené. Decime 'seguí' cuando quieras."

## Qué tiene que cumplir

- Tres formas de frenar: decir "pará", mover el mouse o tocar una tecla, y tocar el botón de llamada.
- Frenar corta la acción en curso y no ejecuta las que quedaban.
- Después de frenar no retoma solo: espera un "seguí" o un pedido nuevo.
- Los movimientos que hace el propio asistente no cuentan como "la persona agarró el mouse".
- Si el asistente no puede vigilar el mouse y el teclado, no actúa.

## Pistas técnicas

- Escucha global de mouse y teclado sin tragarse los eventos; marcar los eventos propios para distinguirlos.
- Toda acción pasa por un único ejecutor que consulta el freno antes de cada paso.

## Cómo se prueba

- Frenar de las tres formas en medio de una acción de prueba lenta.
- Verificar que tras frenar no hace nada hasta "seguí".

## Resultado

Qué se hizo:

- `src/gauchada/freno.py` (nuevo, sin ventanas):
  - Las palabras de freno y de "seguí" en un solo lugar (`PALABRAS_DE_FRENO`, `PALABRAS_DE_SEGUIR`, `RELLENO`), comparadas sin acentos, sin signos y en minúscula. `clasificar()` decide: trabajando, todo lo que nombre un freno frena y lo demás se ignora (nunca es pedido); escuchando, un "pará" solo frena y no se manda, un "seguí" retoma si había algo frenado.
  - `VigiaDelMouse`: sondea a Windows (GetCursorPos y GetAsyncKeyState; solo lee, no intercepta ni se traga eventos). Cuenta como uso: mover el cursor más de 12 píxeles desde el principio del pedido, o apretar cualquier tecla o botón del mouse. Lo que ya estaba apretado al empezar (el Enter o el clic de "Mandar") no cuenta hasta que se suelta. Lo que haga el asistente dentro de `propio()` no cuenta.
  - `Freno`: el estado. Frenado se queda hasta un pedido nuevo o un "seguí". `puede_seguir()` da False si está frenado, si el hilo no es el del pedido vigente, si la activación ya no vale, si la persona tocó el mouse o el teclado, si no se puede saber, o ante cualquier error.
- `ventana.py`: el ejecutor usa `freno.puede_seguir` (se chequea justo antes de cada acción, como ya hacía el ejecutor). Mientras trabaja, cada 100 ms se mira el mouse: si la persona lo agarra, se frena en el acto (aunque Claude todavía esté pensando: se cancela el proceso). El botón de llamada sigue apagando, y ahora además deja el freno puesto. Frenar muestra "Frené. Decime "seguí" cuando quieras." y vuelve a "Te escucho".
- `voz_ventana.py`: mientras trabaja, el micrófono queda abierto (siempre dentro de la activación) solo para oír un freno; lo que se oye trabajando va a `oir_trabajando` y nunca se manda como pedido. Al terminar de trabajar, el micrófono se cierra y se vuelve a abrir, así nada de lo oído trabajando se vuelve pedido.
- `activacion.py`: `frenar_pedido()` corta el pedido en curso sin apagar.
- `textos.py`: `FRENADO` pasa a decir lo que pide el ticket.

"Seguí": vuelve a mandar el pedido frenado, con una captura nueva y una aclaración para que el modelo mire cómo quedó la pantalla y no repita lo ya hecho. No se retoman las acciones viejas a ciegas.

Cómo se prueba:

- `pytest tests/test_freno.py`: palabras (con y sin acento, mayúsculas, signos), vigía con un mouse de mentira, estado del freno (se mantiene, hilo viejo no sigue, sin vigía no sigue), ejecutor con acciones lentas de mentira frenado por voz, mouse, teclado y botón en medio de la acción, y el asistente entero sin pantalla (frenar mientras piensa, en medio de las acciones, "pará" escuchando no se manda, lo oído trabajando no es pedido, tras frenar no hace nada hasta "seguí").
- A mano: arrancar el asistente, pedir "abrime la calculadora y el bloc de notas" y, mientras dice "Pensando", decir "pará", mover el mouse o tocar el botón.

Pendiente:

- No se probó a mano con voz real ni con el asistente andando en pantalla (sí la vigía real leyendo el mouse, sin moverlo).
- La rueda del mouse sola no cuenta como uso (Windows no la muestra como tecla). Mover el mouse o tocar una tecla sí.
- Un toque de tecla muy corto puede perderse si otro programa también consulta las teclas en ese momento (así funciona GetAsyncKeyState). Un "gancho" global de Windows lo vería siempre, pero si Python tarda, Windows lo saca en silencio y además puede trabar el mouse de toda la computadora; por eso se eligió sondear.
- Mientras el asistente mueva el mouse o escriba él mismo (T12, T13) no se ve a la persona: esas acciones deben ir dentro de `freno.accion_propia()`, ser cortas y, si escriben mucho, consultar `puede_seguir()` entre tramos. Un hilo que haga acciones tiene que llamar `freno.atender_hilo(numero)`; si no, el freno no lo deja actuar.
- Si no se puede vigilar el mouse (por ejemplo, con la pantalla bloqueada) el ejecutor no actúa y muestra el mismo "Frené"; podría tener un texto propio.
- El historial no anota los pedidos frenados ni los "seguí" con sus palabras; un "seguí" se anota con el texto que se mandó al modelo.
- El "pará" por voz tarda lo que tarda en terminar la frase (más o menos 1,5 s). El mouse y el botón son en el acto.

### Cambio al integrar (coordinador)

- El mouse y el teclado frenan solo desde que el asistente empieza a hacer acciones (la base se toma justo antes de la primera acción). Mientras Claude piensa no frenan: la persona acaba de tocar "Mandar" o de hacer un paso que se le marcó (T07), y frenar ahí rompía el acompañamiento. "Pará" y el botón frenan siempre.
- Una mirada de seguimiento (T07) y la respuesta a una pregunta (T08, que puede ser "no") no se leen como freno ni como "seguí".
- Al frenar se corta el acompañamiento.
- Pendiente para T15: el "no" de una confirmación.
