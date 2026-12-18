# OpenAI Skydive: límites, uso real, accesibilidad y alternativas (al 18-dic-2026)

Nota de nombre: el producto existe y se llama **Skydive** (no "Skylight" ni "Starlight"). Lo lanzó OpenAI el 14-dic-2026 dentro de la app de escritorio de ChatGPT para macOS — [OpenAI, "Meet Skydive", 14-dic-2026](https://openai.com/index/meet-skydive/). Toda la cobertura tiene entre 1 y 4 días: todavía casi no hay experiencia de usuarios comunes.

## 1. ¿Está en Windows? ¿Qué le falta frente a Mac? ¿Hoja de ruta?

### Takeaway
No. Al 18-dic-2026 Skydive solo funciona en la app de ChatGPT para macOS. OpenAI dice que llega a Windows "pronto", sin fecha y sin lista de funciones. Como no hay versión para Windows, no hay nada que comparar.

### Cited Findings
- [Hecho, oficial] Sale "hoy" (14-dic-2026) en la app de ChatGPT para macOS. Dice que viene a Windows y a usuarios Pro de EEE/Reino Unido/Suiza "pronto", sin fecha — [OpenAI, 14-dic-2026](https://openai.com/index/meet-skydive/)
- [Hecho] Windows no está disponible. OpenAI dice que trabaja en Windows sin dar fecha — [Help Net Security, 15-dic-2026](https://www.helpnetsecurity.com/2026/12/15/openai-skydive-chatgpt-feature/); [ITPro, 15-dic-2026](https://www.itpro.com/artificial-intelligence/agentic-ai/everything-you-need-to-know-about-skydive-openais-new-computer-agent)
- [Hecho] Windows, Enterprise y una disponibilidad más amplia en Europa quedan para más adelante — [Welcome.ai resumiendo a VentureBeat, 14-dic-2026](https://welcome.ai/content/openai-skydive-speeds-desktop-automation-but-raises-privacy-and-access-concerns.md)
- [Hecho, fuente secundaria] Requiere macOS 26 o posterior. En Mac pide por separado permiso de grabación de pantalla y permiso para controlar la Mac — [The Hack Academy, 16-dic-2026](https://thehackacademy.com/chatgpt-skydive-handover-speed.htm)
- [Hecho] Acceso: todos los Pro fuera de EEE/Reino Unido/Suiza y todos los Business Premium del mundo. No es gratis y consume la cuota de ChatGPT/Codex — [OpenAI](https://openai.com/index/meet-skydive/); [ITPro](https://www.itpro.com/artificial-intelligence/agentic-ai/everything-you-need-to-know-about-skydive-openais-new-computer-agent)
- [Hecho] Precio: según la comparación de Freefall, ChatGPT Pro arranca en USD 100 por mes. Es la fuente rival — [README de Freefall, dic-2026](https://github.com/walidboulanouar/freefall)
- [Hecho, oficial] Horas por semana si se usa toda la cuota en Skydive: Pro 100 = 5 h; Pro 200 = 10 h; Pro 500 = 25 h (Default) o 2,7 h (Fastest); Business Premium = 5 h — [OpenAI](https://openai.com/index/meet-skydive/)
- [Hecho, secundaria] Escuchar en segundo plano cuenta como uso aunque el usuario esté callado — [The Hack Academy](https://thehackacademy.com/chatgpt-skydive-handover-speed.htm)

### Inferences
- Para una persona mayor con Windows hoy no hay Skydive. Además el costo (≥ USD 100 por mes con unas 5 h semanales) y el consumo por escucha en segundo plano chocan con un uso de "llamarlo cuando lo necesito". Eso respalda el diseño de botón para activar, sin escucha permanente.

### Gaps
- No hay lista de funciones para Windows ni fecha. Tampoco se sabe si Windows tendrá las mismas superposiciones en pantalla ni el mismo control del mouse.

## 2. Experiencia de usuarios comunes: usos, lo que gusta, lo que frustra, errores y lentitud

### Takeaway
Casi todo lo publicado son reseñas de periodistas y resúmenes del anuncio. No encontré hilos de Reddit o Hacker News con usuarios comunes. Gusta la sensación de "Jarvis" y poder corregirlo a mitad de una frase. Frustran el costo, los permisos y la confianza a ciegas. No hay tasas de error independientes.

### Cited Findings
- [Opinión, reseña práctica] TechRadar lo usó para manejar Photoshop sin teclado. Según el resumen del buscador: no pidió confirmación al empezar, encontró los archivos de Google Drive, se pausaba cuando el reseñista tecleaba y seguía cuando paraba. Lo califica de "salto de fe". No pude leer el cuerpo de la nota — [TechRadar, dic-2026](https://www.techradar.com/ai-platforms-assistants/chatgpt/i-gave-chatgpt-skydive-control-of-my-mac-and-used-photoshop-without-touching-my-keyboard-it-was-as-wild-as-it-sounds)
- [Opinión, reseña de The Verge vía terceros] Lo usó con una planilla de presupuesto y un calendario compartido. Ajustó una tabla mientras ella todavía corregía la instrucción y entendió que una cita del calendario compartido no era suya. Unas horas de trabajo con la planilla consumieron el 75 % de la cuota semanal del plan Pro de USD 100. Conclusión: usarlo de forma "estratégica", no como asistente para todo. No conseguí la URL original de The Verge — [The Hack Academy, 16-dic-2026](https://thehackacademy.com/chatgpt-skydive-handover-speed.htm)
- [Opinión] MindStudio: resolvió rápido un Wordle cronometrado y anduvo flojo en arte digital. "Orquestador capaz, artista digital todavía no confiable" (resumen del buscador) — [MindStudio](https://www.mindstudio.ai/blog/skydive-hands-on-first-impressions)
- [Medición del fabricante, sin verificar] OSWorld 2.1: unos 2 min por tarea contra 11 min de la función anterior, con precisión parecida. Mediana humana: 1,6 h. Responde 17× más rápido en Default y 26× en Fastest — [OpenAI](https://openai.com/index/meet-skydive/)
- [Crítica] Los 17× y 26× miden la demora hasta el clic, no el tiempo total de la tarea. No hubo benchmark independiente — [resultado de búsqueda citando sureprompts/ibl.ai](https://ibl.ai/blog/openai-skydive-computer-use-speed-vs-reliability.md)
- [Opinión] Si se equivoca en un porcentaje fijo de tareas, hacer 5× más tareas por hora deja 5× más errores por hora para encontrar y deshacer. Un clic equivocado llega antes y los pasos siguientes se apilan encima — [ibl.ai](https://ibl.ai/blog/openai-skydive-computer-use-speed-vs-reliability.md); [The Neuron](https://www.theneuron.ai/newsletter/openai-s-new-skydive-runs-your-mac/)
- [Hecho, oficial] Límite reconocido: depende de lo rápido que carguen las apps y webs, y algunas apps limitan la velocidad de interacción — [OpenAI](https://openai.com/index/meet-skydive/)
- [Hecho] Puede arrancar el primer paso mientras el usuario todavía describe el pedido. Usa video continuo del escritorio en vez de capturas — [ITPro](https://www.itpro.com/artificial-intelligence/agentic-ai/everything-you-need-to-know-about-skydive-openais-new-computer-agent)
- [Titular] "Puede hacer 300 clics por minuto. ¿Cómo recuperás el control?" — [Open The Magazine](https://openthemagazine.com/technology/chatgpts-skydive-can-click-300-times-a-minute-how-do-you-take-back-control-of-your-mac)

### Inferences
- Lo que gustó (corregir a mitad de frase, que se frene al tocar el mouse o el teclado) se puede copiar. Lo que preocupa (velocidad que tapa errores, empezar antes de que el usuario termine) es justo lo que conviene evitar con personas mayores.

### Gaps
- No encontré reportes de Reddit, Hacker News ni del foro de OpenAI sobre Skydive: el producto tiene 4 días.
- No hay tasa de clics equivocados medida por terceros ni segundos por paso en uso real.

## 3. Personas mayores y con poca práctica digital

### Takeaway
No hay estudios ni reseñas de Skydive, ni de agentes de voz que manejen la pantalla, con personas mayores. Lo más cercano es investigación de 2026 sobre asistentes de voz y confianza: piden explicaciones basadas en lo que pasó, respuestas directas en situaciones urgentes y que se los incluya en el diseño. OpenAI muestra casos de discapacidad motora, no de vejez.

### Cited Findings
- [Evidencia, estudio cualitativo] Georgia Tech/AI Caring, CHI 2026, con 23 personas mayores que viven solas y usan Alexa o Google Home. Confían más en explicaciones basadas en su historial, en el entorno o en su actividad. Los porcentajes de confianza les generan desconfianza. En situaciones urgentes quieren respuestas directas y sin charla; en momentos tranquilos, más conversación. Se sienten excluidos del diseño — [Georgia Tech, 31-mar-2026](https://news.gatech.edu/news/2026/03/31/new-study-shows-explainability-must-older-adults-trust-ai)
- [Evidencia, muestra muy chica] Póster HCII 2026 con 5 personas de 75 a 82 años usando Gemini en casa. Las respuestas emocionalmente contenedoras aumentaron la confianza incluso en temas médicos de alto riesgo. Los autores piden mecanismos para una confianza "informada" (resumen del buscador) — [Springer, HCII 2026](https://link.springer.com/chapter/10.1007/978-3-032-30833-7_44)
- [Hecho, oficial] OpenAI destaca a Steve Way y Danny Kurtzman (discapacidad). Way no puede usar teclado por una lesión medular y edita video en Premiere por voz — [OpenAI](https://openai.com/index/meet-skydive/); [Welcome.ai/VentureBeat](https://welcome.ai/content/openai-skydive-speeds-desktop-automation-but-raises-privacy-and-access-concerns.md)
- [Hecho, oficial] Ajustes que sirven para accesibilidad aunque OpenAI no los presenta así: velocidad del mouse regulable (más lenta para seguir con la vista lo que hace) y color del texto y del fondo en pantalla configurables — [OpenAI](https://openai.com/index/meet-skydive/)
- [Opinión] Un blog de edtech señala que la nota no trata a usuarios que no saben describir la tarea o verificar lo que hizo el agente. Marca además el costo y la falta de Windows y Chromebook como problemas de equidad — [EdTech IRL, 14-dic-2026](https://www.edtechirl.com/p/chatgpts-skydive-ai-at-the-speed)
- [Hecho] Copilot Vision en Windows tiene "Highlights / show me how": marca dónde hacer clic y no actúa solo — [resumen de búsqueda sobre Copilot Vision](https://freakyjolly.com/copilot-vision-guide/); [Thurrott](https://www.thurrott.com/a-i/322087/copilot-vision-on-windows-is-now-available-in-the-us)

### Inferences
- Para gente mayor convienen: que explique en una frase qué va a hacer y por qué ("veo el ícono verde de WhatsApp, lo abro"), sin porcentajes; un paso por vez; mouse lento y visible; dejar elegir entre "solo marcar" y "hacerlo"; respuestas cortas cuando la persona está apurada o asustada.
- Riesgo de confusión sobre quién manda: Skydive retoma solo cuando el usuario deja de mover el mouse. Para alguien mayor puede parecer que "la computadora se mueve sola". Es mejor que el asistente se detenga y espere a que la persona diga "seguí".

### Gaps
- No hay material de AARP ni de Nielsen Norman Group sobre agentes de voz que manejan la pantalla con mayores: no apareció en las búsquedas.
- No hay reportes de cuidadores.

## 4. Seguridad: inyección de instrucciones, envíos o compras sin querer, privacidad

### Takeaway
OpenAI pone una pausa de unos segundos para revisar antes de mandar mensajes o borrar para siempre, y chequeos en tiempo real. El anuncio no menciona la inyección de instrucciones desde lo que aparece en pantalla. Las críticas de privacidad apuntan a que todo el escritorio se manda a la nube y a que no se pueden ocultar ventanas.

### Cited Findings
- [Hecho, oficial] Antes de ciertas acciones, como mandar un mensaje o borrar archivos para siempre, pide revisión y se pausa unos segundos. Los chequeos en tiempo real pueden bloquear respuestas o frenar acciones. Lo que haga el usuario tiene prioridad: mover el mouse le devuelve el control. Se para con el botón en pantalla, con Esc dos veces o con el mismo atajo que lo abrió — [OpenAI](https://openai.com/index/meet-skydive/)
- [Hecho] El anuncio no dice nada sobre inyección de instrucciones. Remite al apéndice Skydive de la ficha técnica (system card) de GPT-6.1 Terra — [OpenAI](https://openai.com/index/meet-skydive/); [Help Net Security](https://www.helpnetsecurity.com/2026/12/15/openai-skydive-chatgpt-feature/)
- [Hecho, secundaria, sin verificar en la ficha técnica] El red team de OpenAI registró 31 hallazgos. De 24 que se volvieron a probar, 6 seguían reproduciendo el daño y 2 lo hacían en parte. La pausa es un punto de control, no una garantía — [The Hack Academy](https://thehackacademy.com/chatgpt-skydive-handover-speed.htm)
- [Hecho, oficial] No guarda imágenes, video ni audio. Si los chequeos detectan algo, puede guardar la transcripción, un resumen en texto de la pantalla y el registro de acciones — [OpenAI](https://openai.com/index/meet-skydive/)
- [Hecho/crítica] Los registros marcados se guardan 30 días. Los chequeos de seguridad pueden revisar ventanas de fondo y otros monitores. No hay zonas tapadas en el equipo para apps sensibles. Los revisores humanos ven resúmenes en texto. VentureBeat cree que esto puede frenar su uso en lugares con datos confidenciales — [Welcome.ai/VentureBeat](https://welcome.ai/content/openai-skydive-speeds-desktop-automation-but-raises-privacy-and-access-concerns.md)
- [Opinión] Escuela: puede ver notas y legajos de alumnos. Que no retenga ni entrene con lo que ve es palabra de la empresa — [EdTech IRL](https://www.edtechirl.com/p/chatgpts-skydive-ai-at-the-speed)
- [Hecho, contexto Windows] Copilot Actions de Microsoft corre en un "Agent Workspace" aislado, apagado por defecto. Solo accede a carpetas conocidas (Documentos, Descargas, Escritorio, Imágenes). Microsoft publicó advertencias de seguridad. Según SC World las capturas se guardan hasta 30 días — [Windows Insider Blog, 17-nov-2025](https://blogs.windows.com/windows-insider/2025/11/17/copilot-on-windows-copilot-actions-begins-rolling-out-to-windows-insiders/); [Microsoft Support](https://support.microsoft.com/en-us/windows/ai/ai-features/experimental-agentic-features); [SC World](https://www.scworld.com/news/new-agent-workspace-feature-comes-with-security-warning-from-microsoft)

### Inferences
- Para una persona mayor (blanco típico de estafas), un texto en pantalla que dé órdenes, como un email falso o un pop-up, es el riesgo principal. Conviene una lista cerrada de acciones que siempre piden confirmación por voz: enviar, pagar, borrar, instalar, dar permisos. También conviene no actuar nunca por instrucciones leídas en pantalla.
- La pausa de "unos segundos" de Skydive es poca para alguien lento. Mejor una confirmación explícita ("¿Lo mando? Decí sí o no") sin que se cancele por tiempo.

### Gaps
- No leí el apéndice Skydive de la ficha técnica de GPT-6.1 Terra. Las cifras del red team vienen de un sitio secundario.
- No encontré incidentes reales (envíos o compras sin querer) con Skydive: tiene 4 días.
- No pude leer R&D World (403), que en el título menciona CAPTCHA y ARC-AGI.

## 5. Productos comparables: ¿solo explican y señalan, o también actúan? Plataforma y precio

### Takeaway
En Windows, hoy: Copilot Vision explica y marca sin actuar. Claude computer use actúa (beta, planes pagos). Gemini en Windows solo comparte ventanas y su control del equipo es únicamente para Mac. Freefall promete un modo "Guide" y un modo "Drive", pero en Windows está en preview. Ninguno de los que actúan está pensado para personas mayores.

### Cited Findings
- **Microsoft Copilot Vision + voz (Windows)**: [Hecho] Highlights marca dónde hacer clic. No actúa en la PC, explica y muestra. Disponible en más de 170 mercados en todas las PC con Windows 11. Funciona durante una conversación de voz — [ghacks, 16-oct-2025](https://www.ghacks.net/2025/10/16/windows-11-microsoft-expands-copilot-voice-and-vision-to-all-pcs/); [Microsoft Windows 11](https://www.microsoft.com/en-us/windows/windows-11). [Precio en conflicto] Microsoft dice que Copilot es gratis en Windows. Una guía de terceros dice que desde nov-2026 Vision requiere Microsoft 365 Personal/Family/Premium. No está verificado — [freakyjolly](https://freakyjolly.com/copilot-vision-guide/)
- **Microsoft Copilot Actions (Windows)**: [Hecho] Actúa sobre archivos locales en un Agent Workspace aislado. Es experimental, viene apagado por defecto y es para Insiders — [Windows Insider Blog](https://blogs.windows.com/windows-insider/2025/11/17/copilot-on-windows-copilot-actions-begins-rolling-out-to-windows-insiders/)
- **Anthropic Claude computer use**: [Hecho, oficial] Actúa. Está en beta en Cowork y Claude Code de la app de escritorio para macOS y Windows, para los planes Pro, Max y Ultra (Team/Enterprise todavía no). Se activa en Settings > Capabilities y necesita la app abierta y la PC despierta — [Claude Help Center](https://support.claude.com/en/articles/12622703); [Thurrott](https://www.thurrott.com/a-i/anthropic/334498/anthropic-brings-claude-computer-use-to-windows)
- **Google Gemini**: [Hecho] La app para Windows salió en sep-2026 (Alt+Space). En dic-2026 sumó mini chat y compartir ventanas: ve una ventana y ayuda, sin actuar. El control del equipo (clic, escribir, desplazarse) se hizo gratis en Mac el 15-dic-2026 en EE. UU., India, Japón y Corea. No hay informes de control del equipo en Windows. Gemini Live con pantalla en escritorio no está confirmado — [Google blog](https://blog.google/innovation-and-ai/products/gemini-app/gemini-app-now-on-windows/); [Workspace Updates, 11-sep-2026](https://workspaceupdates.googleblog.com/2026/09/the-gemini-desktop-app-is-now-available-for-Windows.html?hl=en&m=0); [Let's Data Science](https://letsdatascience.com/news/google-makes-gemini-mac-computer-use-free-adds-apple-app-int-77f8d045); [Android Authority](https://androidauthority.com/gemini-desktop-updates-mac-windows-3746881)
- **Freefall (open source, MIT)** [Vista de un rival, posible sesgo]: se presenta como "la alternativa open source #1 a OpenAI Skydive". Funciona con cualquier modelo (OpenAI, Anthropic, Gemini, OpenRouter o uno local). Pulsar para hablar. Cuatro modos: Dry-run, Background, Drive y Guide. Servidor MCP. Esc dos veces para frenar todo. macOS 14 o posterior en Apple Silicon; Windows y Linux en preview. Gratis; se paga el uso del modelo — [GitHub Freefall](https://github.com/walidboulanouar/freefall)
- **Otros open source para Windows** [Opinión, sitios de proveedores]: UI-TARS, Agent S3, Microsoft UFO y Cua. Una prueba de abr-2026 puso a UI-TARS como el más fuerte en escritorio Windows — [Fazm](https://fazm.ai/blog/best-open-source-computer-use-agent-windows-2026); [CoworkOS](https://coworkosapp.com/guides/computer-use-agents/)
- **Apple**: no encontré información.

### Inferences
- La mezcla que pidió el dueño (marcar si pide "marcame", abrir si pide "abrime", buscar si pide "buscá") equivale a juntar Copilot Highlights con Claude computer use o los modos Guide y Drive de Freefall. Ninguno de esos productos lo hace con un solo botón y para gente mayor en Windows: ahí está el hueco.

### Gaps
- Apple: sin datos.
- Precio exacto actual de Copilot Vision: hay fuentes en conflicto.

## 6. Funciones de Skydive que los reseñistas destacan y las que llaman truco

### Takeaway
Destacan la velocidad con video continuo, que se pueda corregir y tomar el control con el mouse, y los dibujos en pantalla para enseñar (circular dónde hacer clic). Nadie lo llama "truco" en forma explícita. Las críticas van al costo, a los permisos y a que la velocidad sirve de poco si hay que revisar todo.

### Cited Findings
- [Hecho, oficial] Superposiciones: dibuja en pantalla, anota apps y circula dónde hacer clic (ejemplo: enseñar máscaras de capa en Photoshop). Cambia entre voz y texto en la misma sesión — [OpenAI](https://openai.com/index/meet-skydive/); [ITPro](https://www.itpro.com/artificial-intelligence/agentic-ai/everything-you-need-to-know-about-skydive-openais-new-computer-agent)
- [Opinión] Lo que decide si sirve es que se pueda pasar la tarea y recuperarla sin ambigüedad, más que la velocidad. Retomar cuando el usuario se pausa no es devolverle el mando; lo que más importa es poder frenarlo — [The Hack Academy](https://thehackacademy.com/chatgpt-skydive-handover-speed.htm)
- [Opinión] VentureBeat: los controles en el propio equipo, como excluir ventanas, van a decidir si se vuelve una herramienta de todos los días — [Welcome.ai/VentureBeat](https://welcome.ai/content/openai-skydive-speeds-desktop-automation-but-raises-privacy-and-access-concerns.md)
- [Opinión] La Verge: herramienta para usar "estratégicamente" por el costo — [The Hack Academy](https://thehackacademy.com/chatgpt-skydive-handover-speed.htm)

### Inferences
- Para copiar: dibujos que marcan dónde hacer clic, mouse lento y visible, frenarse en cuanto la persona toca el mouse, una salida simple (un botón grande; Esc dos veces es difícil para mayores), poder interrumpir por voz y confirmar antes de enviar o borrar.
- Para no copiar: arrancar antes de que la persona termine de hablar, velocidad máxima y escucha permanente.

### Gaps
- No encontré reseñas que llamen "truco" a alguna función en concreto.
