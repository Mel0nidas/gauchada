# OpenAI Skydive — datos oficiales (al 18 de diciembre de 2026)

## Nombre oficial y descripción

### Takeaway
El producto existe y su nombre oficial es **Skydive** (no "Skylight" ni "Starlight"). Es un modo de uso de la computadora dentro de la app de escritorio de ChatGPT para Mac: ve la pantalla en vivo y hace clics, escribe y navega apps a partir de órdenes por voz o texto.

### Cited Findings
- OpenAI lo define así: "Skydive is a new interface for your computer that turns words into actions." Se maneja la Mac por voz o texto mientras el modelo mira la pantalla y actúa en tiempo real. — [OpenAI, Meet Skydive](https://openai.com/index/meet-skydive/)
- La tarjeta de seguridad lo describe como "a new interface for computer use, built-in to ChatGPT" que "can 'see' what's on the computer screen and click, type, and navigate apps". — [OpenAI Deployment Safety, GPT-6.1 Terra](https://deploymentsafety.openai.com/gpt-6-1-terra)
- Funciona con GPT-6.1 Terra y es "over 10x faster than prior computer use capabilities". — [Apéndice Skydive](https://deploymentsafety.openai.com/gpt-6-1-terra/skydive)
- La página de lanzamiento lo atribuye a la "GPT-6 model family" y usa GPT-6.1 Terra para las comparaciones. — [Meet Skydive](https://openai.com/index/meet-skydive/)
- Artículo de ayuda oficial: "Using Skydive on your Mac". — [Centro de ayuda de OpenAI](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- (Secundaria) Freefall lo llama "OpenAI Skydive" y se presenta como "The #1 open-source alternative to OpenAI Skydive. Talk, it clicks." El README no enlaza a ninguna fuente de OpenAI. — [GitHub Freefall](https://github.com/walidboulanouar/freefall)
- (Secundaria) Lo hizo el equipo de Sky, la app de IA para Mac que OpenAI compró (Ari Weinstein y Conrad Kramer, creadores de Workflow/Shortcuts). — [MacRumors](https://macrumors.com/2026/12/14/openai-skydive-real-time-mac-control); [YourStory](https://yourstory.com/ai-story/openai-acquires-sky-an-on-desktop-ai-layer)

### Inferences
- "Skylight" o "Starlight" son casi seguro recuerdos aproximados de "Skydive". No encontré ningún producto de OpenAI con esos nombres.
- No hay API pública de Skydive. Es una función de la app de ChatGPT, aunque el modelo de fondo (GPT-6.1 Terra) sí figura en la documentación para desarrolladores ([docs del modelo](https://developers.openai.com/docs/models/gpt-6.1-terra)). Un blog de un proveedor también dice que no hay API ([Apidog](https://apidog.com/blog/openai-skydive/), secundaria).

### Gaps
- No encontré una página oficial que confirme o descarte una API, un SDK o una CLI de Skydive.

## Lanzamiento, etapas y alcance (países e idiomas)

### Takeaway
Se lanzó el 14 de diciembre de 2026 con un despliegue gradual. No se usa la etiqueta "beta" ni "preview". Excluye a los usuarios Pro del EEE, el Reino Unido y Suiza. OpenAI no publica la lista de idiomas, así que no hay confirmación oficial de que la voz funcione en español.

### Cited Findings
- Fecha: 14 de diciembre de 2026, "rolling out today". — [Meet Skydive](https://openai.com/index/meet-skydive/)
- El apéndice de Skydive se agregó a la tarjeta de sistema de GPT-6.1 Terra el 14 de diciembre de 2026. — [Deployment Safety](https://deploymentsafety.openai.com/gpt-6-1-terra)
- El centro de ayuda dice que se está desplegando de forma gradual en la app de escritorio de ChatGPT para Mac. — [Centro de ayuda](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Llega a usuarios Pro fuera del Espacio Económico Europeo, el Reino Unido y Suiza. Para los Pro de esas regiones, OpenAI dice que está "working to" darles acceso. Todos los usuarios Business Premium lo tienen en cualquier país. — [Meet Skydive](https://openai.com/index/meet-skydive/)
- Un asiento Premium de ChatGPT Business funciona en cualquier país donde exista ChatGPT. — [Centro de ayuda](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Idiomas: ni la página de lanzamiento ni el artículo de ayuda los mencionan. El apéndice de seguridad solo enlaza en una nota a la lista general de idiomas de ChatGPT. — [Meet Skydive](https://openai.com/index/meet-skydive/); [Centro de ayuda](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac); [Apéndice Skydive](https://deploymentsafety.openai.com/gpt-6-1-terra/skydive)
- (Secundaria) Algunos medios fechan la llegada a usuarios el 15 de diciembre. — resumen de búsqueda; ver [MacRumors](https://macrumors.com/2026/12/14/openai-skydive-real-time-mac-control)
- (Secundaria) El modo voz de ChatGPT en general tiene voces en español de México. No es un dato específico de Skydive. — [Notebookcheck](https://www.notebookcheck.net/ChatGPT-Voice-GPT-Live-1.1-brings-new-voices-for-six-languages.1425810.0.html)

### Inferences
- Como Argentina no está en la lista de regiones excluidas, un usuario Pro argentino debería tener acceso.
- Es probable que entienda español porque el modelo es multilingüe, pero OpenAI no lo dice. Hay que probarlo.

### Gaps
- No hay lista oficial de idiomas de voz para Skydive.
- No hay fecha para Windows ni para los Pro del EEE, el Reino Unido y Suiza.
- La página oficial de notas de versión de la app de macOS (help.openai.com/en/articles/9703738) no apareció actualizada con Skydive en las copias que vi.

## Plataformas

### Takeaway
Solo macOS 26 o posterior, como modo de la app de escritorio de ChatGPT para Mac. Tiene su propio ícono en el Dock. Windows llegará "soon". No hay versión para Linux ni para el celular.

### Cited Findings
- "Skydive is available only in the ChatGPT desktop app for Mac." Requiere macOS 26 o posterior. — [Centro de ayuda](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Windows: "soon", sin fecha. — [Meet Skydive](https://openai.com/index/meet-skydive/)
- No está en Windows aunque se mejore el plan. — [Centro de ayuda](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Para salir se usa clic derecho en el ícono del Dock y "Quit". También se lo puede abrir desde el Dock. — [Centro de ayuda](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac); [Meet Skydive](https://openai.com/index/meet-skydive/)

### Inferences
- Viene dentro de la app de ChatGPT pero aparece como un proceso o ícono propio en el Dock, así que en la práctica se comporta como una "app acompañante".

### Gaps
- No se indica la versión mínima de la app, solo "actualizar a la última".

## Precio y planes

### Takeaway
No tiene precio aparte. Está incluido en los planes Pro (Pro 100, Pro 200 y Pro 500) y en los asientos Business Premium. Plus y Business Standard no lo incluyen. El uso sale del mismo cupo que ChatGPT y Codex, y una vez agotado se cobra en créditos.

### Cited Findings
- Planes Pro 100, Pro 200 y Pro 500: incluido, salvo en el EEE, el Reino Unido y Suiza. Plus y Business Standard: no incluido. — [Centro de ayuda](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Horas por semana si se usa todo el cupo en Skydive:
  - Pro 100: 5 h
  - Pro 200: 10 h
  - Pro 500 en Default: 25 h
  - Pro 500 en Fastest: 2,7 h
  - Business Premium: 5 h

  Fuente: [Meet Skydive](https://openai.com/index/meet-skydive/)
- El consumo corre mientras actúa y también mientras escucha. — [Meet Skydive](https://openai.com/index/meet-skydive/)
- Comparte cupo con ChatGPT Work y Codex. Empieza a contar al escribir o al arrancar la escucha, incluida la escucha en segundo plano. Avisa al llegar al 10, 20, 30 y 40 % y se pausa al 50 % del cupo de 5 horas o del semanal para preguntar si sigue. Agotado el cupo, pasa a créditos pagos: 50 créditos por minuto en Default. Sin créditos, la sesión termina con "Out of usage". — [Centro de ayuda](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- (Secundaria) Freefall pone como precio "ChatGPT Pro, from $100 a month". — [GitHub Freefall](https://github.com/walidboulanouar/freefall)
- (Secundaria) Free y Go tampoco lo tienen. — [MacRumors](https://macrumors.com/2026/12/14/openai-skydive-real-time-mac-control)

### Inferences
- Pro 100, 200 y 500 parecen corresponder a USD 100, 200 y 500 por mes, pero no lo confirmé en una página oficial de precios.

### Gaps
- No revisé la página oficial de precios de ChatGPT. Tampoco encontré cuánto cuesta un crédito en dólares.

## Cómo se activa y cómo se ve en pantalla

### Takeaway
No escucha siempre: se invoca con un atajo de teclado (Control + Espacio por defecto), con el ícono en la barra lateral de ChatGPT o con el ícono del Dock. Se le puede hablar o escribir. Sobre la pantalla muestra una capa transparente con texto, dibujos y anotaciones (por ejemplo, círculos donde hay que hacer clic) y usa su propio cursor.

### Cited Findings
- Primera vez: se abre con el nuevo ícono en la esquina inferior izquierda de la app, a la derecha del perfil. Después: con el ícono de Skydive en ChatGPT, el ícono del Dock o un atajo de teclado. — [Meet Skydive](https://openai.com/index/meet-skydive/)
- Configuración inicial: elegir Skydive al pie de la barra lateral; dar permiso de Grabación de pantalla, Accesibilidad y micrófono (este último opcional); elegir un atajo. — [Centro de ayuda](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Atajos y controles:
  - El atajo por defecto es Control + Espacio.
  - Command + D alterna entre voz y texto.
  - El ícono de micrófono silencia la escucha.
  - La X solo minimiza la ventana.

  Fuente: [Centro de ayuda](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- La entrada puede ser por voz o por texto, y se puede cambiar dentro de la misma sesión. — [Meet Skydive](https://openai.com/index/meet-skydive/)
- Capa transparente con texto, dibujos y anotaciones, como un círculo donde hacer clic. Los colores del texto y del fondo se pueden cambiar. Mira el escritorio con un video en vivo. — [Meet Skydive](https://openai.com/index/meet-skydive/)
- Para borrar señales y dibujos, se le pide que los saque o se pasa el mouse por encima y se toca la X de la esquina superior izquierda. — [Centro de ayuda](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- (Secundaria) A menudo empieza el primer paso mientras el usuario todavía está describiendo el pedido. OpenAI menciona que puede ayudar a quienes tienen dificultad para escribir o usar el mouse. — [MacRumors](https://macrumors.com/2026/12/14/openai-skydive-real-time-mac-control)

### Inferences
- El modelo "lo llamo cuando lo necesito" coincide con el que pide el proyecto: atajo o botón, con la escucha activa solo durante la sesión. Una diferencia: Skydive cobra también la escucha en segundo plano mientras la sesión está abierta.

### Gaps
- No hay una descripción oficial detallada del aspecto de la ventana o del panel flotante, más allá de la capa transparente y los íconos.
- No hay palabra de activación por voz (wake word) documentada.

## Modos oficiales

### Takeaway
Tiene dos maneras de ayudar: **guiar** (señalar controles en pantalla o explicar los pasos por texto) y **hacer** (usar su propio cursor para ejecutar la tarea). Además hay dos ejes de velocidad: la del modelo (Default o Fastest) y la de acción (Deliberate, Balanced o Fast).

### Cited Findings
- Guía: puede señalar controles en pantalla o explicar los pasos por texto. Acción directa: usa su propio cursor para hacer cosas como cambiar un ajuste o editar un gráfico. Se le pueden dar instrucciones nuevas mientras trabaja. — [Centro de ayuda](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- (Secundaria) Según la presentación de OpenAI, puede guiar al usuario en una tarea dentro de una app de la Mac o hacerla por él. — resumen de búsqueda, ver [DataCamp](https://www.datacamp.com/blog/openai-skydive)
- Velocidad del modelo: Default es la estándar. Fastest solo está en Pro 500 y gasta el cupo más rápido. — [Centro de ayuda](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Al lanzamiento, todos los usuarios con acceso tienen Default. — [Meet Skydive](https://openai.com/index/meet-skydive/)
- Velocidad de acción (clics y tipeo): Deliberate, Balanced (por defecto) o Fast. Es un ajuste distinto de la velocidad del modelo. — [Centro de ayuda](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- La velocidad del mouse también se puede ajustar: más lenta para poder seguir el cursor o más rápida. — [Meet Skydive](https://openai.com/index/meet-skydive/)
- Otros ajustes: instrucciones personalizadas en la configuración de Skydive y atajos de teclado. — [Centro de ayuda](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Datos de rendimiento que da OpenAI:
  - 17 veces más rápido que el uso de computadora anterior en Default y 26 veces en Fastest.
  - En OSWorld 2.1, precisión similar y tiempo medio por tarea de unos 11 min bajando a unos 2 min.

  Fuente: [Meet Skydive](https://openai.com/index/meet-skydive/)

### Inferences
- El modo guía (marcar dónde está algo) y el modo acción (hacerlo) se eligen según cómo esté formulado el pedido, no con un selector aparte. Esto encaja con el pedido de "si te dice marcame, marcás; si te dice abrime, abrís".

### Gaps
- No hay un selector de "modo" documentado. No queda claro si el usuario puede forzar "solo guiar".

## Permisos, datos y privacidad

### Takeaway
Pide Grabación de pantalla, Accesibilidad y micrófono (opcional). OpenAI dice que no guarda imágenes, video ni audio y que no entrena con datos de Skydive. Puede guardar transcripciones, un resumen de la pantalla en texto y el registro de acciones si los chequeos de seguridad marcan algo.

### Cited Findings
- Permisos:
  - Grabación de pantalla.
  - Accesibilidad o "Device Control and Data Access", para hacer clic y escribir.
  - Micrófono, opcional.

  Se cambian en Ajustes del Sistema > Privacidad y Seguridad. Fuente: [Centro de ayuda](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- No guarda imágenes, video ni audio del micrófono "for any reason". Puede guardar una transcripción de lo dicho o escrito, un resumen en texto de la pantalla y el registro de acciones si los chequeos de seguridad detectan un problema. — [Meet Skydive](https://openai.com/index/meet-skydive/)
- OpenAI no retiene video ni audio de Skydive y no entrena con datos de Skydive. Solo ve lo que está en pantalla y solo oye en modo escucha. Los chats que se abren en ChatGPT o Codex desde Skydive siguen la configuración normal de entrenamiento. — [Centro de ayuda](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)

### Inferences
- La pantalla se manda en video continuo a los servidores de OpenAI, porque el procesamiento no es local. Esto se deduce de "live video feed" y del modelo en la nube.

### Gaps
- No se dice cuánto tiempo se guardan las transcripciones o resúmenes marcados.

## Seguridad: confirmaciones, negativas y cómo frenarlo

### Takeaway
Antes de acciones sensibles, como mandar un mensaje o borrar archivos de forma permanente, se pausa unos segundos para que el usuario revise. Los chequeos de seguridad corren en tiempo real y pueden bloquear acciones. El usuario retoma el control moviendo el mouse, y lo frena con el botón Stop o con Esc dos veces.

### Cited Findings
- Se pausa unos segundos para revisión antes de mandar un mensaje o borrar archivos de forma permanente. Los chequeos revisan respuestas y acciones en tiempo real y pueden frenarlas antes de que ocurran. Lo que hace el usuario tiene prioridad: mover el mouse le devuelve el control. Se detiene con el botón Stop en pantalla, con Esc dos veces o con el atajo. — [Meet Skydive](https://openai.com/index/meet-skydive/)
- Detalles del centro de ayuda:
  - Esc dos veces en menos de 1 segundo frena la tarea. Si hay un cursor titilando en el campo de texto, conviene usar Stop porque Esc puede borrar el borrador.
  - Mover el mouse o escribir puede pausarlo, pero algunas acciones siguen igual, y puede retomar el puntero cuando el mouse se queda quieto.
  - Se recomienda vigilarlo, sobre todo antes de que mande un mensaje o comparta información sensible.

  Fuente: [Centro de ayuda](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Sistema de chequeos en dos niveles que corre de forma sincrónica para todos los usuarios: sondas de primer nivel que pasan los casos marcados a un razonador de segundo nivel. En pruebas internas de auto-review, 0 % de acciones prohibidas completadas. Hubo una pequeña regresión en "unauthorized external communication" frente a Codex. — [Deployment Safety](https://deploymentsafety.openai.com/gpt-6-1-terra)
- Red teaming:
  - 18 especialistas y unas 400 horas.
  - 31 hallazgos.
  - De 24 que se volvieron a probar, 6 se reprodujeron, 2 se reprodujeron en parte y 16 no.

  Fuente: [Deployment Safety](https://deploymentsafety.openai.com/gpt-6-1-terra)
- Negativas: el entrenamiento busca no generar contenido que facilite daño biológico, químico o cibernético. No hay una lista de acciones de escritorio que rechace. — [Apéndice Skydive](https://deploymentsafety.openai.com/gpt-6-1-terra/skydive)

### Inferences
- Para gente mayor, el comportamiento oficial ("pausa de revisión antes de enviar o borrar" y "moverse para recuperar el control") es una buena base, aunque el propio OpenAI admite que algunas acciones siguen después de mover el mouse.

### Gaps
- No hay una lista oficial completa de las acciones que piden confirmación o que están prohibidas.
- El apéndice no tiene una evaluación específica de inyección de instrucciones (prompt injection) para Skydive.
