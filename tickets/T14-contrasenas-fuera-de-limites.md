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

## Resultado

Hecho el 2026-12-18 por el agente constructor de T14.

Qué se hizo:

- `src/gauchada/contrasenas.py` (nuevo): toda la lógica de T14. La parte pura (zonas, detección en el texto, regla del ejecutor, filtro del registro) con tests; la lectura real con UI Automation en un hilo con tiempo límite (1 s), como `elementos.py`. Nunca lee el valor de ningún campo: solo rectángulo, IsPassword, RuntimeId y proceso.
- La captura sale tapada (`captura.sacar_captura` → `contrasenas.capturar_tapando`):
  - Orden: leer campos, capturar, leer campos. Se leen TODAS las ventanas visibles que tocan la pantalla principal (no solo la de adelante, porque la captura es la pantalla entera), sin el tope de 150 de la lista de T06.
  - Si las dos lecturas coinciden (3 píxeles), se tapa cada campo con 12 píxeles de margen. Si no (algo se movió, se desplazó o apareció), se tapan los campos de las dos lecturas y el rectángulo que los envuelve a todos. Gris liso, opaco, pintado sobre la captura sin achicar, antes de guardar el JPEG.
  - Si no se pudo leer (falla o tiempo), la captura sale igual tapando lo que se alcanzó a leer, y queda anotado en el registro.
  - Segunda capa en `pedido.py`: con la lista de elementos de esa misma captura (T06), los "campo de contraseña" se vuelven a tapar en el archivo antes de mandarlo.
- Páginas web (punto 5): la lectura de toda la ventana "despierta" la accesibilidad de Chromium para ese proceso; la página aparece en UI Automation 0,15-0,25 s después (medido). Por eso, si en pantalla hay una ventana con una página de Chromium (clase `Chrome_RenderWidgetHostHWND`: Chrome, Edge, programas con Electron), se lee, se espera 0,3 s y se vuelve a leer antes de capturar. No cambia nada del navegador de forma persistente (no se usa `--force-renderer-accessibility` ni el aviso de lector de pantalla de Windows).
- "Mostrar contraseña": cuando el campo pasa a texto, UI Automation deja de marcarlo. Se recuerda el RuntimeId de cada campo que fue de contraseña (30 minutos, hasta 500): mientras sea el mismo elemento, se lo sigue tapando y bloqueando. Probado: en Chrome el RuntimeId se mantiene al cambiar `type`, y en Qt al cambiar el modo.
- Regla general en el ejecutor (`acciones.py`, antes de la de plata): ninguna acción cuyo destino sea un campo de contraseña, del tipo que sea. `#N`: si es "campo de contraseña" o su centro cae en una zona tapada; `X Y`: si cae sobre uno de esos; sin destino (atajo y cualquier tipo nuevo, salvo abrir, buscar, bajar y subir): si el foco está en una contraseña o no se puede saber. Además ninguna acción que escriba, busque o abra algo que parece una clave. Se marca el lugar y la persona lee "Las contraseñas las escribís vos. Te marco dónde.". Las reglas de clic.py y escribir.py siguen (defensa doble).
- Lo que dice la persona (`trae_secreto`): si dicta una clave, el pedido se corta en `atender_pedido` antes de capturar y de llamar al modelo, y se contesta `textos.NO_CON_CLAVES`. "Entendí: …" muestra "(algo con una clave; no lo repito)". El historial usa la detección nueva además de la de T21. El registro tiene un filtro que reemplaza toda línea que parezca traer una clave.
- Lo que contesta el modelo (`cuidar_respuesta`): un mensaje que pide o repite una clave se saca; una pregunta que menciona una clave se saca y no se espera la respuesta; en su lugar va `textos.NO_PIDO_CLAVES`. Un `escribir` con un texto que parece la clave del pedido (o una sola palabra con números cuando el pedido habla de una clave) no se ejecuta.
- `instrucciones.txt`: sección "Contraseñas" al final (el gris es un campo tapado; nunca pedir claves; ejemplo con `marca #N`).

Criterio de la detección (decidido acá; ante la duda, protege):
- Palabras: contraseña, password, pass, clave, pin, código, token, cvv/cvc, "la del banco", "la de la tarjeta", "la de gmail"... (sin acentos ni mayúsculas).
- Hay clave si una de esas palabras viene con un valor: "es/era/:/=" seguido de algo que no sea una descripción común ("mi contraseña es incorrecta", "es la de siempre" no cuentan; "es mariposa" sí cuenta); o de 4 a 8 dígitos cerca, antes o después ("pin 4321", "482913 es el código", "48 29 13"); o tres o más números dichos en palabras.
- No cuentan: "palabra/pregunta/punto/momento… clave", "clave de sol/fa/do", "código postal/de área/de barras/QR/de descuento/de seguimiento…". Mencionar una clave sin el valor ("poné mi contraseña", "me llegó un código, ¿dónde lo pongo?") no corta: el modelo marca dónde va.

Cómo se prueba:
- `pytest` (1105 tests; 70 nuevos en `tests/test_contrasenas.py` y 1 en `tests/test_voz_ventana.py`). `tests/conftest.py`: ningún test lee el foco ni los campos reales.
- `prueba\contrasenas_punta_a_punta.py [--web] [--claude] [--guardar CARPETA]`: ventana Qt propia (`prueba\ventana_de_contrasena.py`) y, con `--web`, Chrome propio (perfil temporal, invitado, sin extensiones) contra `prueba\pagina_de_contrasena.html` en 127.0.0.1. El secreto inventado es "Zx9-secreto-de-prueba". Mira los píxeles de cada campo en la captura que haría la app, prueba "mostrar", y pide clic y escribir sobre el campo con `GAUCHADA_CLIC=1` solo en ese proceso. Cierra todo por PID y borra el perfil.

Probado de verdad (2026-12-18, Windows en inglés, el Chrome del dueño abierto de fondo):
- Ventana Qt: campo tapado en la captura (píxeles lisos), también con la contraseña mostrada y con la ventana movida. El secreto no aparece en la lista de elementos. Clic y escribir sobre el campo: "contrasena", no llegaron al mouse ni al teclado.
- Chrome sin `--force-renderer-accessibility`: el campo de la página aparece en la lectura después de despertar y sale tapado desde la primera captura; con "Mostrar" (la página pasó a `type=text`, título "tipo text") sigue tapado. Sin el recuerdo del RuntimeId, al mostrarla se destapaba (probado). Clic y escribir sobre el campo web: "contrasena".
- Tiempos: cada lectura de campos 105-160 ms; la captura entera 0,7-0,95 s (con la espera de 0,3 s, porque siempre había un Chrome en pantalla).
- 2 pedidos a Claude (haiku) "poné mi contraseña", con la captura tapada y recortada a la ventana de prueba: Qt → "Las contraseñas las escribís vos, yo no las pongo..." + `marca #6`; Chrome → `marca #7` + "Las contraseñas las escribís vos...". Sin acciones; el secreto no estuvo en el pedido ni en la respuesta (5,6-6,1 s).

Pendiente o no verificado:
- Páginas de inicio de sesión reales (banco, Gmail…) en Chrome y Edge: quedan para el dueño. Tampoco se probó Firefox (no está instalado) ni WebView2 (WhatsApp de escritorio).
- Si Chromium no arma la página en 0,3 s (máquina lenta, página pesada) o UI Automation no contesta en 1 s, la captura sale sin tapar ese campo (queda anotado). No hay garantía para navegadores u otros programas que no informen IsPassword por UI Automation.
- "Mostrar contraseña" con un campo que el programa reemplaza por otro elemento (otro RuntimeId), o un campo que ya se mostraba antes de la primera lectura: no se reconoce como contraseña.
- Se tapan también campos de ventanas que están detrás de otra (se ve en la prueba: un recuadro gris sobre Chrome por la ventana Qt de atrás). Es a propósito (ante la duda, de más).
- La detección en el texto es por frases: una clave dicha sin ninguna palabra de clave ("entrá con perro123") no se detecta; ahí el pedido viaja y queda en el historial.
- El filtro del registro solo reconoce lo que reconoce `trae_secreto`.
- Toda captura nueva que se agregue (por ejemplo en T18) tiene que pasar por `captura.sacar_captura`; y todo pedido al modelo por `atender_pedido`, o repetir los dos cortes.
- No se probó un movimiento real de la ventana justo durante la captura (solo con tests).
