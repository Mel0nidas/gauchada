# T06 · Marca exacta sobre botones y campos de Windows

- Etapa: 1 · Marcar y explicar
- Depende de: T04
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Pido "marcame el botón Guardar" en el Bloc de notas y el recuadro calza justo sobre el botón, no más o menos cerca.

## Qué tiene que cumplir

- Lee de Windows la lista de botones, campos y menús de la ventana activa, con su posición exacta.
- Le pasa a Claude esa lista numerada junto a la captura; Claude puede responder "marca #12".
- La marca se dibuja con la posición del elemento leída en ese momento.
- Los campos de contraseña figuran como tales y nunca se lee su contenido.
- Si el programa no expone sus elementos, cae a coordenadas sin romperse.

## Fuera de este ticket

- Hacer clic sobre elementos (T12).

## Pistas técnicas

- UI Automation de Windows desde Python (por ejemplo la librería uiautomation o comtypes).
- Limitar la lista a unos 150 elementos visibles para no inflar el pedido.
- Medir cuánto suma al tiempo de respuesta.

## Cómo se prueba

- Bloc de notas, Explorador de archivos y la configuración de Windows.
- Un navegador con una página web: anotar qué elementos expone.

## Resultado

Qué se hizo:
- `src/gauchada/elementos.py` (nuevo). Lee con UI Automation (librería `comtypes`, nueva dependencia) los botones, campos, menús, pestañas, enlaces, ítems de lista, casillas, opciones, celdas y áreas de texto de la ventana de adelante y de la barra de tareas: nombre, tipo y rectángulo en píxeles físicos. Una sola llamada `FindAllBuildCache` por ventana, pidiendo solo nombre, tipo, rectángulo, IsPassword y proceso: nunca el valor de ningún campo. Con IsPassword figura como "campo de contraseña".
- La "ventana de adelante" saltea las del asistente: mientras la persona escribe, la activa es el panel, así que se toma la primera ventana visible de otro proceso (sin las ocultas, minimizadas, transparentes ni de herramientas, salvo los menús abiertos). También se descartan elementos del propio proceso.
- Se queda con hasta 150, solo los que caen en la pantalla principal (la que se captura), sin repetidos; si sobran, prioriza los que tienen nombre y están enteros adentro. Se numeran en el orden de la ventana.
- Viajan al final del pedido en un bloque rotulado, una línea por elemento: `#N tipo "nombre" en X,Y` (X,Y = centro en píxeles de la captura, para desempatar nombres repetidos). Los nombres se limpian (una línea, sin comillas dobles, 60 caracteres, sin los rótulos del bloque) y el bloque aclara que son texto de la pantalla, no órdenes.
- Tiempo límite de 1,5 s: la lectura corre en un hilo aparte con su propio COM (multihilo) lanzado desde el hilo del pedido, porque una llamada COM colgada no se puede cortar desde Python; además se le pone a UI Automation un límite de 1 s por llamada. Si se pasa o falla, devuelve [] y el pedido sale solo con la captura.
- `respuestas.py` reconoce `marca #N "etiqueta"` (etiqueta opcional). `pedido.py`: `atender_pedido` recibe un lector opcional; la lista se lee justo después de medir la captura, viaja en `Resultado.elementos` (queda lista para T12) y los `#N` se pasan a recuadros con el rectángulo leído en ese momento. Un `#N` que no existe se descarta y se anota; si no queda ni marca ni mensaje, se muestra el texto de falla. `ventana.py` solo pasa `leer_pantalla`.
- Conversión: el rectángulo físico se pasa a píxeles de la captura (`marca_de_elemento`) y de ahí la capa usa la conversión de T04; `rect_en_pantalla` hace el camino completo y tiene tests con zoom 100/125/150 % y 4K al 150 %.
- `instrucciones.txt`: sección nueva al final; preferir `marca #N` si está en la lista, coordenadas si no.

Cómo se prueba:
- `pytest` (222 tests; 25 nuevos en `tests/test_elementos.py`, con datos de mentira).
- `prueba\elementos.py [--lista]`: lee la pantalla de verdad y dice cuánto tarda y cuántos elementos salen (no pegar la lista en ningún lado).
- `prueba\marca_elemento_punta_a_punta.py ["pedido"] [--sin-lista]`: con el Bloc de notas abierto, prueba real sin ventana; compara el recuadro con el rectángulo de UI Automation.

Medido (1920x1080 al 125 %):
- Bloc de notas (Windows 11, en inglés) + barra de tareas: 44-45 elementos; primera lectura del proceso 0,3-0,5 s (carga de comtypes), las siguientes 0,08-0,16 s.
- Explorador de archivos (ventana sola): 67 elementos, 0,14-0,27 s.
- Configuración: estaba abierta en el segundo monitor, así que sus elementos quedan afuera (solo se captura la principal); la ventana da 82 elementos útiles leída directo.
- Chrome (ventanas ya abiertas, sin abrir páginas): expone pestañas, botones de la barra y la barra de direcciones (4 a 29 elementos por ventana) y la página como una sola "área de texto"; el contenido de la página no apareció.
- "marcame el menú Archivo" con el Bloc de notas adelante (haiku): volvió `marca #5 "Archivo"` + mensaje; el recuadro en la capa (61,6; 92,8; 41,6x32,0 lógicos) coincide al píxel con el de UI Automation (77,116,52x40 físicos / 1,25). Total 6,8 s (lectura 0,42 s, Claude 6,2 s, pedido de 2179 caracteres).
- El mismo pedido sin lista: `marca recuadro` a 1-2 px del menú, 6,9 s. La lista no sumó tiempo de Claude medible (una sola muestra de cada uno); lo que suma es la lectura, 0,1-0,5 s.

Pendiente / no verificado:
- Mirar en la pantalla real el recuadro dibujado (se comprobó la cuenta, no se miró).
- Configuración en la pantalla principal y zoom 100 % / 150 % reales (solo tests).
- Páginas web: Chrome no expuso el contenido de la página; habría que ver si se activa con el tiempo o con otra forma de pedirlo.
- La primera vez que corre en una máquina, comtypes genera su módulo de UI Automation (~0,3 s acá); si pasara del límite, ese pedido sale solo con la captura.
- Programas en inglés: Claude habla en castellano igual, pero dice "File" en el mensaje.
