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
