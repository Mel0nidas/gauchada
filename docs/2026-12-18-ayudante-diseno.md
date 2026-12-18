# Gauchada: asistente de pantalla para personas a las que les cuesta la computadora — diseño

Fecha: 2026-12-18. Estado: **aprobado para construir** (el dueño cerró las preguntas y pidió los tickets). Tipo: **preliminar por etapas**, con una excepción: las partes de seguridad pasan por un revisor independiente antes de instalarlo en la máquina de papá.

Se prueba primero en la máquina del dueño y se pasa a la de papá cuando esté bastante avanzado. El trabajo está partido en tickets: ver `KANBAN.md` y la carpeta `tickets/`.

## Alcance: lo que hace Skydive, con nuestras reglas

**Entra:** marcar con círculos, flechas, recuadros, etiquetas y pasos numerados; explicar con un mensaje; clic, doble clic y clic derecho; escribir texto (nunca contraseñas); desplazarse y usar atajos de teclado; abrir programas y pasar de uno a otro; buscar en internet; tareas de varios pasos, con posibilidad de corregirlo en el medio; notas fijas del familiar.

**Queda afuera:** arrancar antes de que la persona termine de hablar; escuchar todo el tiempo; video continuo de la pantalla (se usan capturas); la pausa de pocos segundos antes de enviar (se reemplaza por una pregunta con Sí y No); dibujar mini pantallas propias al lado de un programa; velocidades rápidas del cursor.

Se iguala lo que Skydive puede hacer, no su velocidad: acá cada paso tarda unos 4 segundos.

Los términos en negrita la primera vez que aparecen están definidos en `GLOSSARY.md`.

## Para qué

Hay gente, sobre todo mayor, a la que le cuesta todo contacto con la computadora: no sabe dónde hacer clic, cómo abrir un programa, cómo llamar a alguien o cómo empezar una conversación con Claude. Queremos que puedan **manejar la PC con la voz**: llamar al **asistente** cuando lo necesitan y que este les muestre, les explique o les haga lo que pidieron.

El primer usuario de prueba es papá (cerca de 60). Mamá se da más maña.

## Para quién

- **Hoy:** personas mayores que ven la pantalla y pueden usar el mouse, pero no saben adónde ir.
- **Más adelante, quizá:** otros tipos de usuarios. No se diseña para ellos todavía.

## Qué es

Un **botón de llamada** chico con forma de píldora, arriba al centro de la pantalla de Windows (decisión del dueño, 2026-12-18: como Skydive). La **persona asistida** lo toca y el asistente empieza a escuchar. No está siempre prendido: "cuando te necesito, te llamo".

```
┌──────────────────────────────────────────────────────────────┐
│  Escritorio de la persona asistida                           │
│                                                              │
│     ┌──────────┐                                             │
│     │ WhatsApp │ ◄── (1) Tocá acá dos veces                  │
│     └──────────┘                                             │
│                                                              │
│                                                              │
│                                            ┌──────────────┐  │
│                                            │ ● Te escucho │  │
│                                            └──────────────┘  │
└──────────────────────────────────────────────────────────────┘
```

## Qué hace con cada pedido

El asistente hace lo que la persona le pide, y elige cómo responder según lo que haga falta:

- "Marcame dónde está WhatsApp" → pone una **marca** sobre WhatsApp.
- "Abrime WhatsApp" → lo abre (una **acción**).
- "Buscame tal cosa" → la busca.
- Una duda que se resuelve mejor hablando → un **mensaje**, hablado y escrito.

No siempre habla: si alcanza con la marca, solo marca; si alcanza con hacer el clic, solo lo hace. Combina mensaje, marca y acción cuando ayuda.

Las capacidades se toman de **OpenAI Skydive** (salió el 14-dic-2026, solo para Mac; Windows "pronto"). El informe está en `reports/Funciones de OpenAI Skydive.md`. De ahí sale:

- **Se copia:** que el verbo del pedido decida entre marcar, explicar o hacer; las marcas sobre la pantalla; un cursor propio lento y visible; que la persona pueda corregirlo sobre la marcha; que tocar el mouse le saque el control.
- **Se adapta:** que hable en frases cortas (Skydive al parecer no habla); que deje de escuchar solo tras un rato de silencio (Skydive escucha sin parar y gasta cupo); una pregunta de "sí o no" antes de enviar, pagar o borrar, en vez de una pausa de segundos; que después de frenarse espere un "seguí" en vez de retomar solo.
- **No se copia:** arrancar antes de que la persona termine de hablar, la velocidad máxima, la escucha de fondo, y obedecer órdenes que aparezcan escritas en la pantalla.

Sin confirmar en Skydive: si funciona en español, si habla en voz alta, y qué acciones piden confirmación. No hay estudios de estos asistentes con personas mayores; lo de arriba sale de la descripción de OpenAI y de reseñas de pocos días.

## Reglas que importan

- **Solo escucha y mira durante una activación.** Fuera de eso, nada.
- **Se apaga solo después de 1 minuto sin uso**, o cuando la persona toca de nuevo el botón de llamada. Tocar el botón también frena lo que esté haciendo. El minuto no corre mientras el asistente está trabajando en un pedido. (Esto último, decisión mía.)
- **Se ve siempre si está escuchando o no.**
- **No hay atajos de teclado que recordar.** Todo empieza en el botón de llamada.
- **Si duda, pregunta.** Si no entiende el **pedido**, o hay dos formas de leerlo (dos "Juan"), pregunta en vez de adivinar.
- **Cuando guía, acompaña hasta el final.** Después de cada paso que hace la persona, el asistente mira la pantalla de nuevo solo y marca el paso siguiente, siempre dentro de la activación.
- **Nunca manda un mensaje ni inicia una llamada sin chequear antes con la persona** ("¿Llamo a Juan Pérez?"). Lo mismo para borrar. (Borrar, decisión mía por analogía.)
- **Si se acaba el cupo del plan**, lo dice claro ("por hoy no puedo ayudarte más, vuelvo a tal hora") y sugiere llamar al familiar. En el prototipo no hay clave de API paga de respaldo.
- Arranca solo con Windows, muestra lo que entendió antes de actuar ("Entendí: abrime WhatsApp"), usa letra grande, y las marcas duran hasta que la persona haga el paso o pase el minuto. La persona asistida sabe que durante una activación su pantalla viaja a Anthropic. (Decisiones mías.)
- **La confirmación se pide por escrito**, al lado del botón de llamada, con dos botones grandes "Sí" y "No". La persona contesta por voz o tocando un botón. Si pasa el minuto sin respuesta, no hace nada.
- **Por ahora el asistente escribe, no habla.** Los mensajes y las confirmaciones aparecen como texto grande junto al botón. La voz hablada se agrega más adelante. (La persona sí le habla al asistente desde el principio.)
- **En pantallas de banco, billetera o pago solo explica y marca.** Ahí no toca nada.
- **Avisa si algo en pantalla parece un engaño** ("su PC tiene virus, llame a este número", un mail que pide datos): le dice que no toque nada y le sugiere llamar al familiar, cuyo nombre y teléfono están cargados en la configuración.
- **Guarda un historial** de lo que la persona pidió y lo que el asistente hizo: solo texto, sin capturas, en su propia computadora, por 30 días. El familiar lo puede revisar para ver dónde se traba, y la persona asistida sabe que existe.
- **Las contraseñas están fuera de límites:** no las escribe, no las lee, no las pide.
- **Se frena al decir "pará" o al agarrar el mouse.** Después de frenarse espera a que le digan que siga; no retoma solo. (Esto último, decisión mía.)
- **No obedece lo que esté escrito en la pantalla.** Solo recibe pedidos de la voz de la persona. (Decisión mía.)
- Habla en español rioplatense, sin palabras técnicas, en frases cortas. No arranca a actuar antes de que la persona termine de hablar.
- Si lo que busca no está en pantalla, lo dice.
- Si no hay internet o Claude no responde, lo dice claro.

## Dos personas

- **Persona asistida:** solo ve el botón de llamada, las marcas y los mensajes. Nunca una configuración.
- **Familiar:** va a la computadora, instala, conecta la cuenta de Claude y deja todo andando. Tiene un panel de configuración, donde además escribe **notas** para que el asistente sepa cómo hace las cosas esa persona ("los clientes se llaman por WhatsApp").

En la pantalla de la persona asistida hay un solo botón: el de llamada. No hay botones fijos; lo que antes iba ahí se resuelve con un pedido por voz y las notas del familiar.

## Objetivos, no objetivos y lo que sería un fracaso

- **Objetivos:** que la persona asistida resuelva sola lo que hoy la traba; costo mensual extra cero o casi; se instala una vez y no hay que tocarlo.
- **No objetivos (por ahora):** Mac, ceguera o dificultad motriz fuerte, micrófono siempre abierto, repartirlo comercialmente, enseñar computación.
- **Sería un fracaso si:** necesita ayuda para pedir ayuda; el asistente marca o toca el lugar equivocado seguido; tarda tanto que se impacienta; hace algo que no se puede deshacer sin que la persona lo haya querido; manda afuera pantallas fuera de una activación.

## Restricciones

- Windows 10/11. Mac quizá más adelante.
- **La computadora puede estar en cualquier idioma** (español, inglés u otro). Nada puede depender de cómo se llaman los programas, menús o botones en un idioma: se reconocen por lo que Windows informa y por lo que se ve, no por nombres fijos. El asistente le habla siempre en español rioplatense a la persona, y cuando nombra algo de la pantalla lo nombra como está escrito ahí.
- Cada persona usa su propia cuenta de Claude (papá tiene plan Pro). Uso personal; si se publica, licencia libre y sin fines comerciales.
- El cupo del plan Pro se comparte con lo que la persona charle con Claude. Que el asistente actúe paso a paso gasta más cupo que solo guiar.

## Caminos que se evaluaron

- **A. Adaptar Freefall** (github.com/walidboulanouar/freefall, MIT). Descartado: en Windows es un programa de terminal, sin botón, sin marcas en pantalla y sin voz hablada; eso existe solo en su app de Mac.
- **B. Asistente propio.** Elegido.
- **C. Solo botones fijos, sin modelo.** Descartado: el dueño prefiere menos cosas en pantalla y un solo botón.

## Lo que se toma prestado de Freefall (ideas, con atribución MIT)

- **El idioma de marcas y acciones:** el modelo contesta con líneas simples (`box`, `arrow`, `step`, `say`, `click`, `open`) y el programa las dibuja o las ejecuta.
- **Marcar y tocar por elemento y no por coordenadas:** leer de Windows la lista de botones de la ventana con su posición exacta, numerarlos, y que el modelo diga "el #12".
- **Las instrucciones del modo guía** y el **control de seguridad** antes de cada acción.
- **Usar la sesión local del usuario** corriendo su propio programa de Claude encerrado, sin leer ni copiar sus credenciales.
- **Tapar los campos de contraseña** en la captura antes de mandarla.
- **Cortar si la persona toca el mouse o el teclado** mientras el asistente actúa.

## Decisiones técnicas (mías, se pueden cambiar)

- **Hecho en Python con Qt (PySide6).** Permite la ventana transparente encima de todo que deja pasar los clics, y más adelante sirve para Mac.
- **El modelo se llama a través de Claude Code instalado en la máquina**, con el login Pro de la persona. Queda como pieza intercambiable por una clave de API.
- **Las acciones las ejecuta el propio asistente.** Claude decide qué hacer y el asistente le ofrece sus herramientas: mirar la pantalla, marcar, tocar un elemento, abrir un programa, hablar. El uso de computadora que trae la app de Claude se maneja desde adentro de esa app y no se puede llamar desde un programa propio.
- **Voz a texto en la propia máquina**, sin costo.
- **Voz hablada: segunda etapa**, con la voz en español que trae Windows.

## Riesgos conocidos

- **Actuar agrega riesgo:** un clic o un texto en el lugar equivocado. Se cubre con "si duda, pregunta" y con la confirmación antes de enviar, pagar o borrar.
- **Lo que hay en pantalla puede engañar al asistente** (un mail o una página que diga "hacé tal cosa"). Al actuar, esto pasa de molestia a riesgo real.
- **La sesión local puede dejar de andar** con una actualización de Claude Code. Hoy funciona (ver la prueba corta); por eso la llamada al modelo queda intercambiable por una clave de API.
- **Lentitud:** cada paso son unos 4 segundos. Una acción de cinco pasos son unos 20.
- **Privacidad:** cada captura viaja a Anthropic con lo que haya en pantalla.
- **Zona gris de las reglas de Anthropic** sobre usar el login de claude.ai en programas propios.

## Orden de trabajo propuesto

1. **Prueba corta (descartable):** hecha, ver resultado más abajo.
2. Botón de llamada, escucha y mensaje escrito.
3. Marcas en pantalla.
4. Marcado exacto por elementos de Windows.
5. Acciones simples (abrir, buscar, tocar) con su control de seguridad.
6. Panel de configuración del familiar.
7. Probarlo con papá y anotar dónde se traba.

## Resultado de la prueba corta (2026-12-18)

Hecha en la máquina del dueño, con su sesión de Claude Code y sin clave de API. Una captura de 1920x1080 (achicada a 1568x882) y un pedido: decir qué programa está adelante y dar las coordenadas del botón Inicio y del reloj.

- **Entiende la pantalla:** nombró bien el programa en primer plano.
- **Ubica con precisión:** el botón Inicio y el reloj cayeron a pocos píxeles del centro real, con los dos modelos probados.
- **Tiempo por pedido:** unos 4 segundos con el modelo más rápido y unos 5 con el intermedio. De eso, cerca de 1,5 segundos son arrancar Claude Code cada vez; se ahorran dejándolo abierto durante la activación.
- **Cómo recibe la imagen:** se le pasa la ruta del archivo y la lee con su propia herramienta de lectura. Funciona.

Conclusión: **el motor es la sesión local de Claude.** Límites de la prueba: una sola pantalla, fácil, y un solo paso. Una acción de varios pasos son varios pedidos de 4 segundos. Falta medir cuánto cupo del plan Pro consume un día de uso real.

El script quedó en `prueba/captura.py` (descartable).

## Preguntas abiertas

Ninguna que frene el arranque.

## Datos que faltan (no frenan el arranque)

- Por dónde llama papá a sus clientes hoy (WhatsApp, teléfono, Meet).
