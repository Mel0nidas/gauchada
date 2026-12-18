# T09 · Abrir programas y pasar de uno a otro

- Etapa: 2 · Abrir y buscar
- Depende de: T02
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Digo "abrime WhatsApp" y se abre WhatsApp. Digo "volvé a la planilla" y trae esa ventana adelante.

## Qué tiene que cumplir

- Abre un programa instalado por su nombre de todos los días ("WhatsApp", "el Excel", "internet").
- Si ya está abierto, lo trae adelante en vez de abrir otro.
- Si no lo encuentra, lo dice y no abre otra cosa parecida.
- "Abrime Claude" abre Claude; "empezá una conversación nueva" queda para T12.

## Fuera de este ticket

- Clics dentro del programa (T12).

## Pistas técnicas

- Buscar en el menú Inicio y en la lista de ventanas abiertas; las notas del familiar pueden fijar equivalencias (T20).

## Cómo se prueba

- Abrir cinco programas distintos por voz.
- Pedir uno que no existe.

## Resultado

Hecho el 2026-12-18 por el agente constructor de T09.

Qué se hizo:
- `abrir "nombre"` en el idioma de respuestas (`respuestas.py`).
- `programas.py`: catálogo con la lista de Inicio (`Get-StartApps`, nombres como los ve la persona) más los accesos directos del menú Inicio del usuario y de todos los usuarios; sin desinstaladores, léames, manuales ni enlaces a sitios web. Se lee en segundo plano al arrancar y se guarda 10 minutos. Lista de ventanas abiertas con su título. Navegador predeterminado leído de Windows.
- A Claude le llega en el pedido un bloque rotulado con los programas, el navegador predeterminado y las ventanas abiertas (`MotorConProgramas`).
- `acciones.py`: el ejecutor, único punto de entrada para acciones. Una función por tipo (por ahora `abrir`), gancho `puede_seguir()` antes de cada acción (hoy siempre sí) y registro de lo hecho.
- `abrir`: coincidencia exacta sin mayúsculas ni acentos. Si hay una ventana de ese programa, la trae adelante (y la restaura si estaba minimizada); si no, lanza el programa del catálogo, sin argumentos. Si no coincide, no abre nada y le dice a la persona que no lo encontró.
- Las acciones se hacen en el hilo del pedido, en orden, y cortan en la primera que falla. Si falla, el mensaje del modelo se cambia por uno de error simple. Si la pantalla cambió, las marcas se descartan.
- Instrucciones al modelo: cuándo usar `abrir` y cuándo no ("marcame dónde está" marca, no abre), con un ejemplo.

Cómo se prueba:
- `pytest`: tests con catálogo y lanzador de mentira (no abren nada).
- `prueba\abrir_punta_a_punta.py`: abre la Calculadora y el Bloc de notas de verdad, los vuelve a pedir (y minimizados) y cierra lo que abrió. Con el argumento `claude` hace además tres pedidos reales.
- En la app: "abrime la calculadora", y después "volvé a la calculadora" con otra ventana adelante.

Pendiente o fuera:
- Las notas del familiar todavía no fijan equivalencias de nombres en código; Claude las lee como cualquier nota.
- Si Windows no deja traer una ventana adelante, no se abre otra: se avisa que no se pudo.
- Varias ventanas del mismo programa: se trae la que estaba más adelante.
- La primera apertura en frío de una app de la Tienda puede tardar más de 10 segundos en mostrar la ventana; el asistente no espera a que aparezca.
- No se probó la prueba de cinco programas por voz (depende de T03).
