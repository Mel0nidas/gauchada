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
