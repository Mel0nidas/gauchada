# Funciones de OpenAI Skydive, en detalle (estado al 18 dic 2026)

Notas de investigación. Convención de etiquetas en cada dato:
- [OpenAI] = dicho por OpenAI (página de lanzamiento o centro de ayuda).
- [Reseña] = observado o contado por prensa / probadores.
- [Rival] = README de Freefall (proyecto competidor, puede estar sesgado).

## 0. Nombre real y existencia del producto

### Takeaway
El producto existe y se llama **Skydive** (no "Skylight" ni "Starlight"). Es un modo de uso de la computadora dentro de la app de escritorio de ChatGPT para macOS, lanzado el 14 de diciembre de 2026.

### Cited Findings
- Página oficial "Meet Skydive", fechada 14 dic 2026: modo de la app de ChatGPT para Mac que ve la pantalla y hace clic, escribe y navega entre apps; se pide por voz o texto. [OpenAI] — [OpenAI, Meet Skydive](https://openai.com/index/meet-skydive/)
- Artículo de ayuda "Using Skydive on your Mac": requiere macOS 26 o posterior; solo Mac; Windows "pronto" sin fecha. [OpenAI] — [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Disponible para Pro 100/200/500 fuera de EEE, Reino Unido y Suiza, y para asientos Business Premium en todo el mundo. No incluido en Plus. [OpenAI] — [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac); [Meet Skydive](https://openai.com/index/meet-skydive/)
- Freefall se presenta como "alternativa open source a OpenAI Skydive"; su tabla dice: cerrado, solo modelos OpenAI, solo macOS, "ChatGPT Pro, desde 100 USD/mes". [Rival] — [Freefall README](https://github.com/walidboulanouar/freefall)
- Hay un producto homónimo no relacionado: "Skydive" de la empresa Anything (compañeros de IA en Slack/email). No confundir. — [Digg](https://digg.com/tech/6m2nm4cz)
- Antecedente: el equipo viene de "Sky", app para Mac de ex-integrantes del equipo de Atajos de Apple, adquirida por OpenAI. — [Cult of Mac](https://www.cultofmac.com/news/openai-acquires-ex-apple-shortcuts-team-supercharge-chatgpt-mac); [MacStories](https://www.macstories.net/stories/openais-skydive-redefines-computer-use-again/)

### Inferences
- Cuando la persona dice "Skylight" casi seguro se refiere a Skydive (mismo concepto: "hablás y hace clic").

### Gaps
- No encontré la reseña de The Verge en sí; solo un resumen de terceros que la cita (ver sección 2).

## 1. Cómo se activa y entrada de voz

### Takeaway
Se abre con un botón o atajo (Control + Espacio) y queda como una ventanita flotante arriba al centro. Una vez abierto escucha en forma continua (no push-to-talk documentado) hasta que el usuario silencia el micrófono o lo cierra. Empieza a actuar antes de que el usuario termine de hablar y se le puede corregir sobre la marcha.

### Cited Findings
- Primera vez: ícono de Skydive abajo a la izquierda en la app de ChatGPT, a la derecha del perfil. Después: desde el ícono de ChatGPT, el Dock o un atajo. [OpenAI] — [Meet Skydive](https://openai.com/index/meet-skydive/)
- Atajo por defecto Control + Espacio, configurable en Ajustes > Atajos de teclado. Se abre arriba al centro de la pantalla y se puede arrastrar a cualquiera de las dos esquinas superiores. [OpenAI] — [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Aspecto: una "esfera azul" flotante en el escritorio, más un indicador separado mientras está activo. [Reseña, MacStories, F. Viticci, ~14 dic 2026] — [MacStories](https://www.macstories.net/stories/openais-skydive-redefines-computer-use-again/)
- Activación por voz: un botón pequeño con forma de onda de sonido al lado de la caja de texto. [Reseña, Every, K. Parrott, 14 dic 2026] — [Every](https://every.to/vibe-check/vibe-check-open-ai-skydive)
- Micrófono opcional (se puede saltear en la configuración). Para silenciar: expandir el campo de texto y tocar el ícono de micrófono. Cmd + D alterna entre Voz y Escritura. [OpenAI] — [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- "La escucha de fondo cuenta aunque no estés hablando" (consume cupo de uso). [OpenAI] — [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- La voz entra al modelo directo como flujo de audio (sin transcripción previa); Skydive "a menudo empieza el primer paso mientras todavía describís la tarea". [OpenAI] — [Meet Skydive](https://openai.com/index/meet-skydive/)
- Demostración: Viticci pidió armar un atajo que lea el RSS de MacStories y el editor de Atajos ya estaba abierto antes de que terminara la frase. [Reseña] — [MacStories](https://www.macstories.net/stories/openais-skydive-redefines-computer-use-again/)
- Hay gente que lo deja abierto horas como asistente que siempre escucha; las sesiones largas disparan recordatorios. [Reseña] — [MacStories](https://www.macstories.net/stories/openais-skydive-redefines-computer-use-again/)
- Se puede cambiar de rumbo o refinar en cualquier momento, hablando o escribiendo, incluso mientras trabaja. [OpenAI] — [Meet Skydive](https://openai.com/index/meet-skydive/); [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Escucha habla natural y desprolija y no interrumpe al usuario a mitad de una idea. [Reseña vía resumen de OODA Loop de The Verge, 16 dic 2026] — [OODA Loop](https://oodaloop.com/briefs/technology/chatgpts-skydive-delivers-silent-voice-controlled-computer-navigation-on-macos/)
- Defecto observado: se pone lento y se confunde cuando le hablan en medio de una tarea (lo vieron los dos probadores). [Reseña, MindStudio, 16 dic 2026] — [MindStudio](https://www.mindstudio.ai/blog/skydive-hands-on-first-impressions)
- Se pueden cargar "instrucciones personalizadas" fijas en los ajustes de Skydive. En el video de lanzamiento aparece una instrucción permanente tipo "chasqueá los dedos para enviar" (no verificada). [OpenAI] — [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac); [Film descrito en vanja.io](https://vanja.io/chatgpt-skydive/)
- Freefall, en cambio, usa push-to-talk por defecto. [Rival] — [Freefall README](https://github.com/walidboulanouar/freefall)

### Inferences
- El modelo de interacción es "abro sesión → micrófono abierto continuo → cierro/silencio", no "mantener apretado para hablar". Para gente mayor, el botón abajo a la derecha que pide la persona equivale al ícono/atajo de Skydive.

### Gaps
- Idiomas soportados: ninguna fuente oficial ni reseña lo dice.
- No hay detalle oficial de cómo distingue habla dirigida a él de conversación ambiente.

## 2. Respuestas: hablar, callar o escribir

### Takeaway
Skydive aparentemente **no habla en voz alta**: responde con texto en pantalla (burbujas), flechas, resaltados y señalando con su puntero, o directamente actuando. OpenAI no lo dice explícitamente; lo afirma un resumen de la reseña de The Verge.

### Cited Findings
- Las respuestas pueden ser un puntero visual o una respuesta en texto (ej.: explicar dónde está un ajuste). [OpenAI] — [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- "Compañero silencioso": no habla; responde solo con burbujas de texto, flechas y resaltados en pantalla. [Reseña, OODA Loop resumiendo a The Verge, 16 dic 2026] — [OODA Loop](https://oodaloop.com/briefs/technology/chatgpts-skydive-delivers-silent-voice-controlled-computer-navigation-on-macos/)
- El centro de ayuda, la página de lanzamiento, MacStories y Flavio Copes no mencionan respuestas habladas. — [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac); [MacStories](https://www.macstories.net/stories/openais-skydive-redefines-computer-use-again/); [Flavio Copes](https://flaviocopes.com/skydive/)

### Inferences
- Patrón de diseño: hablar no es necesario; lo visual (marcar, escribir corto) + actuar cubre casi todo. Para gente mayor convendría sumar voz opcional, cosa que Skydive no parece tener.

### Gaps
- Tono y largo típico de las respuestas escritas: sin datos concretos.
- No pude leer la reseña original de The Verge; el dato de "no habla" es de segunda mano.

## 3. Mostrar y señalar en pantalla

### Takeaway
Tiene una capa superpuesta (overlay) donde dibuja: círculos sobre dónde hacer clic, anotaciones, textos, flechas, resaltados y hasta mini interfaces al lado de una app. Las marcas quedan hasta que el usuario pide borrarlas o toca la X de cada una.

### Cited Findings
- Puede mostrar texto, dibujos y anotaciones en un overlay; ejemplo oficial: enseñar máscaras de capa en un editor de fotos marcando con círculos dónde hacer clic. Se le puede pedir que cambie el color de fondo o del texto del overlay. [OpenAI] — [Meet Skydive](https://openai.com/index/meet-skydive/)
- Puede señalar controles en pantalla y dibujar anotaciones. Para borrar: pedirle que las limpie, o pasar el mouse por encima y tocar la X en su esquina superior izquierda. [OpenAI] — [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Dibujó en vivo puntajes y explicaciones de piedra-papel-tijera sobre la cámara de Photo Booth, puso elementos de interfaz propios al lado de Apple Mail y superpuso una receta. [Reseña] — [MacStories](https://www.macstories.net/stories/openais-skydive-redefines-computer-use-again/)
- "Dibuja en tu pantalla para mostrarte dónde hacer clic". [Reseña] — [Every](https://every.to/vibe-check/vibe-check-open-ai-skydive)
- Flechas y resaltados para apuntar cosas. [Reseña vía OODA] — [OODA Loop](https://oodaloop.com/briefs/technology/chatgpts-skydive-delivers-silent-voice-controlled-computer-navigation-on-macos/)
- Velocidad del cursor ajustable ("Velocidad de acción": Deliberada, Equilibrada por defecto, Rápida) para poder seguir con la vista los movimientos y clics. [OpenAI] — [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac); [Meet Skydive](https://openai.com/index/meet-skydive/)
- Freefall tiene un modo "Guide" que explica y señala pero nunca actúa. [Rival] — [Freefall README](https://github.com/walidboulanouar/freefall)

### Inferences
- "Marcame dónde está WhatsApp" → círculo/flecha sobre el ícono, opcionalmente con un texto corto. Encaja exacto con lo que pide la persona.

### Gaps
- Si las marcas siguen a una ventana que se mueve: no documentado.
- Pasos numerados: ninguna fuente lo menciona.

## 4. Actuar en la computadora

### Takeaway
Hace clic, escribe, hace scroll, cambia de app, abre apps y edita dentro de ellas, usando **su propio cursor y tomando el mouse/teclado real** (primer plano, no en segundo plano). No hace pellizcar/zoom, no funciona con la Mac bloqueada ni por control remoto.

### Cited Findings
- Ve la pantalla, hace clic, escribe y navega entre apps; dibuja y anota. [OpenAI] — [Meet Skydive](https://openai.com/index/meet-skydive/)
- Puede hacer clic, escribir y editar dentro de apps en pantalla (ej.: cambiar el tipo de gráfico). Usa su propio cursor. Permisos: Grabación de pantalla (ver) y Accesibilidad / "Control del dispositivo" (clic y teclado). [OpenAI] — [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Es el cursor principal; hace clic y scroll; no hace gestos de pellizcar ni zoom; no funciona con la Mac bloqueada; no se controla remotamente desde otra Mac o iPhone. [Reseña] — [MacStories](https://www.macstories.net/stories/openais-skydive-redefines-computer-use-again/)
- Ejemplos del video oficial: mover una reunión del calendario, pedir súper a partir de una foto de receta, poner una playlist, ordenar mails, abrir un sendero en un mapa, editar un shader, grabar 3 segundos de pantalla y adjuntarlos a una respuesta. [OpenAI, video descrito] — [vanja.io](https://vanja.io/chatgpt-skydive/)
- Pruebas reales: Photoshop sin tocar el teclado (recortar, copiar, pegar, máscaras) [TechRadar, título]; Preview: cambiar tamaño de imagen dejando abierta la ventana para que el usuario revise [Flavio Copes]; transferencia bancaria con alta de destinatario en 1–2 min (Tony Dinh) [Flavio Copes]; Wordle, juegos, armar planilla de Google con analíticas de YouTube [MindStudio]; escribirle a Claude para modificar una planilla, registrar gastos de tarjeta con categorías, buscar días libres en un calendario [The Verge vía OODA]. — [TechRadar](https://www.techradar.com/ai-platforms-assistants/chatgpt/i-gave-chatgpt-skydive-control-of-my-mac-and-used-photoshop-without-touching-my-keyboard-it-was-as-wild-as-it-sounds); [Flavio Copes](https://flaviocopes.com/skydive/); [MindStudio](https://www.mindstudio.ai/blog/skydive-hands-on-first-impressions); [OODA Loop](https://oodaloop.com/briefs/technology/chatgpts-skydive-delivers-silent-voice-controlled-computer-navigation-on-macos/)
- Abre apps vía Spotlight (en un caso abrió una versión vieja de Codex por error). [Reseña, M. Shumer, de segunda mano] — [vanja.io](https://vanja.io/chatgpt-skydive/)
- No usa integraciones OAuth: trabaja con lo que se ve en pantalla. [Reseña vía OODA] — [OODA Loop](https://oodaloop.com/briefs/technology/chatgpts-skydive-delivers-silent-voice-controlled-computer-navigation-on-macos/)
- Puede abrir chats en ChatGPT o Codex y coordinar con Codex. [OpenAI / Reseña] — [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac); [MindStudio](https://www.mindstudio.ai/blog/skydive-hands-on-first-impressions)
- Freefall ofrece además modo "Background" (actúa en una app sin mover el puntero) y resuelve comandos simples (scroll, abrir app) sin llamar al modelo. [Rival] — [Freefall README](https://github.com/walidboulanouar/freefall)

### Inferences
- "Abrime WhatsApp" → Skydive tomaría el cursor y lo abriría (probablemente Spotlight o Dock). "Buscá tal cosa" → abre navegador y busca. Para una versión para mayores conviene que las órdenes simples (abrir app) sean instantáneas sin IA, como hace Freefall.

### Gaps
- Arrastrar y soltar, atajos de teclado, operaciones de archivos: no hay lista oficial; solo ejemplos.
- No hay modo de segundo plano documentado en Skydive.

## 5. Cómo decide entre explicar, señalar o actuar

### Takeaway
No hay modos separados documentados: el mismo agente decide según la frase. "Mostrame dónde" → señala/dibuja; "hacelo" → actúa. Se puede pedir que se frene antes de un paso para revisar.

### Cited Findings
- Las respuestas pueden ser un puntero visual, un texto, o acciones; el ejemplo de "explicar dónde está un ajuste" se resuelve señalando o con texto. [OpenAI] — [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Modo enseñanza: en el ejemplo oficial marca con círculos dónde hacer clic en vez de hacerlo. [OpenAI] — [Meet Skydive](https://openai.com/index/meet-skydive/)
- El usuario le pidió frenar en la ventana "Ajustar tamaño" para revisar antes de que él apretara OK, y lo hizo. [Reseña] — [Flavio Copes](https://flaviocopes.com/skydive/)
- Freefall separa en modos explícitos (Guide / Background / Drive / Dry-run). [Rival] — [Freefall README](https://github.com/walidboulanouar/freefall)

### Inferences
- Coincide con lo que quiere la persona: el verbo del pedido define la acción ("marcame" = señalar, "abrime" = actuar, "buscá" = actuar y buscar).

### Gaps
- No hay documentación de las reglas internas de decisión.

## 6. Tareas de varios pasos

### Takeaway
Ve la pantalla como video continuo, así que sigue paso a paso sin pausas largas y reacciona casi al instante. El progreso se ve en el propio cursor y la pantalla; espera a apps lentas.

### Cited Findings
- Recibe un video en vivo de todo el escritorio (no capturas sueltas), también mientras actúa. [OpenAI] — [Meet Skydive](https://openai.com/index/meet-skydive/)
- Velocidad: tiempo de respuesta 17× más rápido (Default) y 26× (Fastest) que el uso de computadora anterior; en OSWorld 2.1 ~2 min por tarea vs 11 min, con precisión similar. Limitado por lo rápido que responden apps y webs. [OpenAI] — [Meet Skydive](https://openai.com/index/meet-skydive/)
- En Gmail apretó "Redactar" y editó un mail en menos de un segundo; jugó 2048 casi en tiempo real. [Reseña] — [MacStories](https://www.macstories.net/stories/openais-skydive-redefines-computer-use-again/)
- Mejor con pantalla estática; con objetivos en movimiento falla algunas veces antes de acertar. [Reseña, resumen de búsqueda sobre reseñas] — [Geeky Gadgets](https://www.geeky-gadgets.com/openai-chatgpt-skydive-mac-automation/) (atribución aproximada; no verificada página por página)
- En tareas estructuradas (analíticas a planilla) no fue mucho más rápido que un script. [Reseña] — [MindStudio](https://www.mindstudio.ai/blog/skydive-hands-on-first-impressions)

### Gaps
- Cómo reporta progreso con palabras y cómo anuncia "terminé": no documentado.

## 7. Confirmaciones, seguridad, cómo frenarlo

### Takeaway
Antes de enviar mensajes o borrar archivos para siempre se frena unos segundos para que el usuario revise. Se lo frena con botón Stop, Esc dos veces o el mismo atajo. Si el usuario mueve el mouse o escribe, el usuario manda y Skydive se pausa.

### Cited Findings
- Para acciones como enviar un mensaje o borrar archivos permanentemente, pide revisión y se pausa unos segundos; salvaguardas en tiempo real pueden bloquear una respuesta o frenar una acción. [OpenAI] — [Meet Skydive](https://openai.com/index/meet-skydive/)
- Contradicción: el centro de ayuda no describe una confirmación previa al envío; solo aconseja vigilarlo de cerca antes de enviar mensajes o compartir datos sensibles. [OpenAI] — [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Observado: se pausa unos segundos antes de enviar o borrar; en Atajos se frenó ante un aviso de permisos de Apple; borrados masivos se ralentizan o rechazan. [Reseña] — [MacStories](https://www.macstories.net/stories/openais-skydive-redefines-computer-use-again/)
- Observado: se frenó antes de enviar un mail y dejó el clic final al usuario. [Reseña, resumen de búsqueda] — [debszabo.com](https://www.debszabo.com/blog/chatgpt-skydive)
- Frenar: botón Stop en pantalla, Esc dos veces en menos de un segundo, o el mismo atajo de inicio. Si hay cursor titilando en el campo de texto, usar Stop (Esc puede borrar el borrador). La X solo minimiza; para salir, clic derecho en el Dock > Salir. [OpenAI] — [Meet Skydive](https://openai.com/index/meet-skydive/); [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- "Skydive siempre prioriza las entradas del usuario sobre las del agente": mover el mouse toma el control. Mover el mouse o escribir puede pausarlo, pero "algunas acciones pueden continuar"; al soltar, "puede volver a tomar el puntero". [OpenAI] — [Meet Skydive](https://openai.com/index/meet-skydive/); [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Un probador notó que se quedó en pausa esperando el control mientras él le escribía a un compañero. [Reseña, resumen de búsqueda] — [MindStudio](https://www.mindstudio.ai/blog/skydive-hands-on-first-impressions)
- Al llegar al 50 % del cupo de 5 h o semanal se pausa, deja de escuchar y pregunta si seguir (Continuar o Enter). [OpenAI] — [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Riesgo: un probador hizo una transferencia bancaria completa; no queda claro quién confirmó el clic final. [Reseña] — [Flavio Copes](https://flaviocopes.com/skydive/)
- Red team: 31 hallazgos; de 24 re-probados, el daño se reprodujo en 6 y parcialmente en 2; pequeña regresión en comunicaciones externas no autorizadas. [OpenAI, citado] — [vanja.io](https://vanja.io/chatgpt-skydive/)
- Freefall pide confirmación antes de enviar, borrar, pagar o ingresar credenciales, no lee campos de contraseña, Esc dos veces frena todo y tiene un modo Privado que limita la captura a una app. [Rival] — [Freefall README](https://github.com/walidboulanouar/freefall)

### Inferences
- Para gente mayor conviene ser más estricto que Skydive: confirmar siempre pagos, contraseñas, envíos y borrados, con un "sí" claro.

### Gaps
- Comportamiento ante campos de contraseña en Skydive: no documentado.

## 8. Comprensión de pantalla y privacidad

### Takeaway
Video continuo de todo el escritorio vía permiso de Grabación de pantalla; no guarda video ni audio. Sin documentación sobre varios monitores ni exclusión por app.

### Cited Findings
- Video en vivo de todo el escritorio, no capturas repetidas. [OpenAI] — [Meet Skydive](https://openai.com/index/meet-skydive/)
- "Solo puede ver lo que vos ves en la pantalla" y oye audio solo en modo escucha. [OpenAI] — [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- No guarda imágenes/video de pantalla ni audio; no entrena con datos de Skydive; si un control de seguridad marca algo, puede guardar transcripción, resumen en texto de la pantalla y registro de acciones. [OpenAI] — [Meet Skydive](https://openai.com/index/meet-skydive/); [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Modelo: familia GPT-6; varios medios dicen GPT-6.1 Terra, pero la página oficial solo usa Terra como comparación. — [Meet Skydive](https://openai.com/index/meet-skydive/); [Beginners in AI](https://beginnersinai.org/chatgpt-skydive/)

### Gaps
- Varios monitores, uso de datos de accesibilidad para entender la pantalla, exclusión por app: ninguna fuente lo cubre.

## 9. Fallas conocidas y costos

### Takeaway
Errores tontos ocasionales (abrir la app equivocada), confusión si le hablan a mitad de tarea, salidas creativas flojas, y mucho consumo de cupo.

### Cited Findings
- Abrió una versión vieja de Codex desde Spotlight; hubo que frenarlo varias veces; "comete errores tontos". [Reseña, M. Shumer, de segunda mano] — [vanja.io](https://vanja.io/chatgpt-skydive/)
- Confusión cuando le hablan durante la tarea; dibujos/pintura de baja calidad. [Reseña] — [MindStudio](https://www.mindstudio.ai/blog/skydive-hands-on-first-impressions)
- Algunas apps limitan la velocidad a la que se pueden operar. [OpenAI] — [Meet Skydive](https://openai.com/index/meet-skydive/)
- Cupo semanal si todo se usa en Skydive: Pro 100 = 5 h; Pro 200 = 10 h; Pro 500 = 25 h (2,7 h en Fastest); Business Premium = 5 h. Comparte cupo con ChatGPT Work y Codex. [OpenAI] — [Meet Skydive](https://openai.com/index/meet-skydive/); [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac)
- Unas horas de trabajo en planillas consumieron 75 % del cupo semanal de un Pro. [Reseña vía OODA] — [OODA Loop](https://oodaloop.com/briefs/technology/chatgpts-skydive-delivers-silent-voice-controlled-computer-navigation-on-macos/)

### Inferences
- Para gente mayor con el asistente "llamado cuando hace falta" (no siempre escuchando), el costo baja mucho frente a Skydive, que cobra la escucha aunque haya silencio.

### Gaps
- Latencia por paso en milisegundos y tasa de éxito absoluta: OpenAI no las publica.
- Lista de apps que no puede ver o controlar: no existe.
