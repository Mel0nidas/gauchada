# T21 · Historial de pedidos y acciones

- Etapa: 5 · Familiar y pasaje a la máquina de papá
- Depende de: T20
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

En el panel del familiar hay una lista por día: qué pidió, qué entendió el asistente y qué hizo.

## Qué tiene que cumplir

- Solo texto: sin capturas ni audio.
- Queda en la computadora de la persona asistida.
- Se borra solo a los 30 días.
- No guarda contraseñas ni el texto de los mensajes enviados.
- La primera vez, el asistente le avisa a la persona asistida que este historial existe.

## Cómo se prueba

- Usar el asistente diez minutos y leer el historial.

## Resultado

Hecho por el agente constructor de T21 (2026-12-18).

Qué se hizo:
- `src/gauchada/historial.py` (nuevo): un archivo por día en `%LOCALAPPDATA%\Gauchada\historial\AAAA-MM-DD.txt`, una entrada JSON legible por línea (`momento`, `pedido`, `mensaje`, `acciones`). Solo texto. Borra los días con más de 30 días al arrancar, una vez por día al anotar y al leer. `anotar` nunca levanta: si falla, va al log y sigue. Reloj inyectable.
- Contraseñas: `menciona_contrasena` / `tapar_contrasenas` (funciones puras, con tests). Si el pedido o el mensaje parecen traer una ("mi contraseña es…", "la clave de gmail es…", "el código: 1234", "pin 4321"…), se guarda "[no se guarda: mencionaba una contraseña]". Se aplica también al mensaje y a cada acción.
- `resumir(resultado)`: "Dibujó N marcas", "Error: …" según el texto de error, o "Solo mostró un mensaje". Si un Resultado trae `acciones` (T09 y siguientes), se suman tal cual: tienen que ser descripciones sin contenido (nunca el texto de un mensaje escrito o enviado).
- Panel del familiar: ahora tiene pestañas "Ajustes" (lo de antes) e "Historial" (`src/gauchada/panel_historial.py`): por día, el más reciente arriba, con hora, pedido, mensaje y qué hizo; "Actualizar" y "Borrar historial" (pregunta antes).
- Aviso a la persona asistida: la primera activación muestra en el panel del pedido, antes de la bienvenida, el aviso (`textos.AVISO_HISTORIAL`) con un botón "Entendido". La marca queda en `configuracion.json` (`aviso_historial_visto`); guardar desde el panel del familiar no la pierde.
- Enganche: `ventana.py`, en `_llego_respuesta`, después de comprobar que la activación sigue vigente (los pedidos descartados porque la persona apagó no se anotan). `pedido.py` no se tocó.

Cómo se prueba:
- `pytest`.
- Con `LOCALAPPDATA` apuntando a una carpeta de prueba: `python -m gauchada`, tocar el botón (aparece el aviso), "Entendido", hacer pedidos; después `python -m gauchada --familiar`, pestaña Historial.

Pendiente o fuera de este ticket:
- No se probó con pedidos reales a Claude ni los diez minutos de uso del "Cómo se prueba".
- La detección de contraseñas es por frases: puede tapar de más ("el código postal es…") y no ve una contraseña suelta sin aviso ("entrá con perro123").
- El aviso se muestra con el panel del pedido; si T03 (voz) lee los mensajes en voz alta, debería leer también este.
- El panel del pedido queda con algo de aire arriba y abajo del aviso (cómo calcula Qt el alto de un texto largo con ajuste de línea); no se tocó.
