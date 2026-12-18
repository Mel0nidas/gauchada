# T02 · Activación: estados visibles, minuto y apagado

- Etapa: 1 · Marcar y explicar
- Depende de: T01
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

El botón cambia de aspecto según el estado: apagado, "Te escucho", "Pensando". Si no hago nada durante un minuto se apaga solo. Si lo toco de nuevo, se apaga en el acto.

## Qué tiene que cumplir

- Tres estados visibles y distintos a simple vista: apagado, escuchando, trabajando.
- Se apaga solo tras 1 minuto sin uso. El minuto no corre mientras está trabajando en un pedido.
- Tocar el botón estando activo lo apaga y cancela lo que esté haciendo.
- Fuera de una activación no saca capturas ni manda nada.
- Arranca solo cuando se inicia Windows.

## Fuera de este ticket

- Voz.
- Frenar acciones con "pará" o con el mouse (T11).

## Pistas técnicas

- Una máquina de estados chica y probada con tests, sin depender de la ventana.
- Inicio con Windows: acceso directo en la carpeta de Inicio del usuario; nada que pida permisos de administrador.

## Cómo se prueba

- Activar y esperar: a los 60 segundos vuelve a apagado.
- Activar, mandar un pedido largo y verificar que no se apaga mientras trabaja.
- Reiniciar Windows y ver el botón.

## Resultado

Qué se hizo:

- `src/gauchada/activacion.py` (nuevo, sin Qt): la máquina de estados apagado / escuchando / trabajando, con reloj inyectable. Apaga sola a los 60 segundos sin uso; el minuto no corre mientras trabaja y vuelve a empezar al escribir, al mandar y al llegar la respuesta. Cada pedido lleva un número; apagar invalida el número, así que lo que llega de un pedido viejo se descarta.
- Guardas para el hilo del pedido: `captura_vigilada` y `MotorVigilado`. Si la activación se apagó, no se saca la captura ni se llama al Motor.
- `motor.py`: `MotorClaudeCode.cancelar()` termina el proceso de claude en curso (en Windows con `taskkill /T`, para llevarse también los procesos hijos). Con el ejecutor por defecto se usa uno propio basado en `Popen`; los tests que inyectan su ejecutor no cambian.
- `ventana.py`: el botón de llamada muestra los tres estados con círculo, dibujo y cartel abajo. Apagado: azul, "?" y "Tocame". Escuchando: verde con anillo negro, un lápiz y "Te escucho". Trabajando: amarillo con anillo negro, tres puntos y "Pensando". Tocar el botón estando activo apaga, esconde el panel y cancela el pedido en curso. Un temporizador revisa el minuto cada segundo.
- `inicio.py` (nuevo) y `__main__.py`: `python -m gauchada --instalar-inicio` crea `Gauchada.lnk` en la carpeta Inicio del usuario (pythonw.exe, `-m gauchada`, sin consola), y `--quitar-inicio` lo borra. Usa PowerShell + WScript.Shell; no pide administrador ni suma dependencias.
- Textos nuevos al final de `textos.py`.

Cómo se prueba:

- `pytest` (tests nuevos en `tests/test_activacion.py`, `tests/test_inicio.py` y al final de `tests/test_motor.py`; el de cancelar usa un proceso de Python real que duerme).
- A mano: tocar el botón (verde, "Te escucho"), no hacer nada 60 s y ver que vuelve a azul. Mandar un pedido (amarillo, "Pensando") y tocar el botón: se apaga en el acto.
- Arranque con Windows: `python -m gauchada --instalar-inicio`, reiniciar y ver el botón. No se instaló en la máquina de desarrollo.

Pendiente o fuera:

- Queda una ventana de milisegundos entre que la guarda del Motor da el visto bueno y que arranca el proceso de claude: si la persona apaga justo ahí, el pedido sale igual (la respuesta se descarta). Cerrarla del todo pide que el Motor reciba la guarda; queda para cuando el Motor quede abierto durante la activación.
- El minuto se cuenta en la ventana con un temporizador de 1 segundo: puede apagarse hasta 1 segundo después de los 60.
- Voz (T03): por ahora "Te escucho" quiere decir que la caja está lista para escribir.
