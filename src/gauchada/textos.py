"""Textos que ve la persona asistida. Español rioplatense, frases cortas, sin palabras técnicas."""

BIENVENIDA = "¿En qué te ayudo? Escribilo acá abajo."
AYUDA_CAJA = "Escribí qué necesitás"
BOTON_MANDAR = "Mandar"
TRABAJANDO = "Estoy mirando tu pantalla…"
PEDIDO_VACIO = "Escribí qué necesitás y tocá Mandar."
LISTO = "Listo."

SIN_INTERNET = "No me puedo conectar a internet. Fijate que el wifi ande y probá de nuevo."
DEMORA = "Estoy tardando demasiado. Probá de nuevo en un ratito."
FALLA = "Ahora no puedo ayudarte. Probá de nuevo en un ratito. Si sigue sin andar, llamá a tu familiar."
SIN_CAPTURA = "No pude mirar tu pantalla. Probá de nuevo."

# Sin sesión de Claude o sin cupo. {familiar} es el nombre del familiar o "tu familiar".
SIN_SESION = "Todavía no puedo ayudarte: me falta que me conecten. Llamá a {familiar} para que lo arregle."
SIN_CUPO_HOY = "Por hoy no puedo ayudarte más."
SIN_CUPO_POR_AHORA = "Por ahora no puedo ayudarte más."
SIN_CUPO = "Vuelvo {cuando}. Si es urgente, llamá a {familiar}."

# T02: lo que dice el botón de llamada en cada estado de la activación.
BOTON_APAGADO = "¿Te ayudo?"
BOTON_ESCUCHANDO = "Te escucho"
BOTON_TRABAJANDO = "Pensando"

# T04: cuando Claude solo marca, sin mensaje.
MIRA_LA_MARCA = "Mirá lo que te marqué en la pantalla."

# T21: aviso del historial, se muestra una sola vez.
AVISO_HISTORIAL = (
    "Antes de empezar, te cuento algo.\n\n"
    "Voy a anotar lo que me pidas, para que tu familiar pueda ayudarte mejor.\n\n"
    "No guardo fotos de tu pantalla ni tus contraseñas. Y todo se borra solo al mes."
)
BOTON_ENTENDIDO = "Entendido"

# T09: abrir programas. {nombre} es el nombre que se pidió.
NO_ENCONTRE_PROGRAMA = "No encontré {nombre} en tu computadora. No abrí nada."
NO_PUDE_ABRIR = "No pude abrir {nombre}. Probá de nuevo en un ratito."
FRENADO = 'Frené. Decime "seguí" cuando quieras.'  # T11

# T10: buscar en internet.
NO_PUDE_BUSCAR = "No pude abrir la búsqueda. Probá de nuevo en un ratito."

# T03: el pedido por voz.
BIENVENIDA_CON_VOZ = "¿En qué te ayudo? Decímelo o escribilo acá abajo."
ENTENDI = "Entendí: {texto}"
NO_TE_ENTENDI = "No te entendí. Decilo de nuevo o escribilo acá abajo."
SIN_MICROFONO = "No encuentro el micrófono. Escribilo acá abajo."
VOZ_CARGANDO = "En un ratito te puedo oír. Mientras, escribilo acá abajo."
VOZ_SIN_MODELO = "Todavía no puedo oírte. Escribilo acá abajo."
VOZ_FALLA = "Ahora no puedo oírte. Escribilo acá abajo."

# T08: si duda, pregunta.
AYUDA_CAJA_RESPUESTA = "Escribí tu respuesta"
NO_TE_ENTENDI_EL_PEDIDO = "No te entendí bien. ¿Me lo pedís de otra forma?"

# T07: acompañar paso a paso. Se llegó al tope de pasos.
ACOMPANAR_TOPE = "Hasta acá te acompañé. Si necesitás más ayuda, pedímela de nuevo."

# T17: engaños en la pantalla. {nombre} y {telefono} son los del familiar en la configuración.
ENGANO_TITULO = "\u26a0 Esto parece un engaño."
ENGANO_NO_TOQUES = "No toques nada ahí. No llames a ningún número que diga, no des datos ni instales nada."
ENGANO_LLAMA = "Si querés, llamá a {nombre} al {telefono}."
ENGANO_LLAMA_SIN_TELEFONO = "Si querés, llamá a {nombre}."
ENGANO_LLAMA_SIN_NOMBRE = "Si querés, llamá a tu familiar al {telefono}."
ENGANO_LLAMA_SIN_CONTACTO = "Si querés, consultalo con alguien de tu familia antes de tocar nada."
ENGANO_HISTORIAL = "Le avisé que en la pantalla parecía haber un engaño y que no toque nada."
NO_ABRO_CONTROL_REMOTO = (
    "Ese programa deja que otra persona maneje tu computadora. No lo abrí. "
    "Si alguien te pidió que lo abras, puede ser un engaño: consultalo con tu familiar."
)

# T12: hacer clic. Cuando no toca, lo dice y (si puede) marca el lugar.
CLIC_APAGADO = "Eso todavía no lo puedo hacer yo. Te lo marco para que lo toques vos."
CLIC_CONTRASENA = "Ahí va una contraseña: eso no lo toco yo. Te lo marco."
CLIC_CAMBIO = "La pantalla cambió justo antes de tocar. No toqué nada. Miro de nuevo."
CLIC_DUDA = "No estoy seguro de dónde tocar. Te lo marco para que lo toques vos."
CLIC_NO_PUDE = "No pude tocar eso. No toqué nada."
ETIQUETA_CLIC = {"clic": "Tocá acá", "doble": "Dos toques acá", "derecho": "Botón derecho acá"}

# T15: confirmación con Sí y No antes de enviar, llamar, borrar, pagar o aceptar.
BOTON_SI = "Sí"
BOTON_NO = "No"
AYUDA_CAJA_CONFIRMACION = "Tocá Sí o No"
# La pregunta cuando la arma el asistente. {que}: 'el botón "Enviar"'; {en}: ' en "WhatsApp"' o nada.
CONFIRMAR_PREGUNTA = "¿Toco {que}{en}?"
CONFIRMAR_EN = ' en "{ventana}"'
CONFIRMAR_LINEA = "Voy a tocar {que}."  # debajo de la pregunta del modelo: lo que va a tocar de verdad
CONFIRMAR_LO_MARCADO = "lo que te marqué"
CONFIRMAR_ESTO = "esto"
CONFIRMAR_ENTER = "Enter, después de escribir"
CONFIRMAR_TECLAS = "las teclas {teclas}"
ETIQUETA_CONFIRMAR = "Esto"
CONFIRMACION_HECHA = "Listo."
CONFIRMACION_NO = "Listo, no lo hice."
CONFIRMACION_SIN_RESPUESTA = "No me contestaste, así que no hice nada."
CONFIRMACION_REPREGUNTA = "No te entendí."  # va arriba de la pregunta, que ya dice "Tocá Sí o No."
CONFIRMACION_NO_ENTENDI = "No te entendí, así que no hice nada. Si querés, pedímelo de nuevo."
CONFIRMACION_PEDIDO_NUEVO = "No hice lo que te pregunté recién."
CONFIRMACION_CAMBIO = "La pantalla cambió desde que te pregunté. No hice nada."
NADA_PARA_CONFIRMAR = "Ahora no tengo nada para hacer. ¿En qué te ayudo?"
# Para el historial: sin el contenido del mensaje.
CONFIRMACION_HISTORIAL_PEDIDA = "Le preguntó si lo hacía, con Sí y No."
CONFIRMACION_HISTORIAL_RESPUESTA = "Respuesta a la confirmación"
CONFIRMACION_HISTORIAL_SI = "Contestó que sí a la confirmación"
CONFIRMACION_HISTORIAL = {
    "no hacer": "Contestó que no. No lo hizo.",
    "no entendida": "No se entendió la respuesta. No lo hizo.",
    "pedido nuevo": "Pidió otra cosa. No lo hizo.",
    "vencida": "No contestó en un minuto. No lo hizo.",
    "apagar": "Se apagó antes de que contestara. No lo hizo.",
    "freno": "Frenó antes de contestar. No lo hizo.",
    "otra": "Se cortó antes de que contestara. No lo hizo.",
}

# T16: pantallas de banco, billetera, pago o compra. El asistente no toca nada ahí.
PLATA_NO_TOCO = "Acá hay plata en juego: en esta pantalla no toco nada yo. Te lo marco para que lo hagas vos."
PLATA_NO_TOCO_SIN_MARCA = (
    "Acá hay plata en juego: en esta pantalla no toco nada yo. Si querés, te marco los pasos para que lo hagas vos."
)
PLATA_ETIQUETA = "Acá"

# T13: escribir, desplazarse y atajos. Cuando no lo hace, lo dice y (si puede) marca el campo.
ETIQUETA_ESCRIBIR = "Escribí acá"
ESCRIBIR_APAGADO = "Eso todavía no lo puedo escribir yo. Te marco dónde va. Escribí: {texto}"
ESCRIBIR_CONTRASENA = "Ahí va una contraseña: eso no lo escribo yo. Te lo marco."
ESCRIBIR_DUDA = "Ahí no se puede escribir. Te marco lo que encontré."
ESCRIBIR_NO_PUDE = "No pude escribir eso. No escribí nada."
ESCRIBIR_CORTADO = "Paré de escribir porque cambió la pantalla. Fijate cómo quedó."
ESCRIBIR_MUY_LARGO = "Es mucho para escribir de una vez. Pedímelo de a partes."
BAJAR_APAGADO = "Eso todavía no lo puedo hacer yo. Para bajar, girá la ruedita del mouse hacia vos."
SUBIR_APAGADO = "Eso todavía no lo puedo hacer yo. Para subir, girá la ruedita del mouse hacia adelante."
DESPLAZAR_NO_PUDE = "No pude mover la pantalla. No toqué nada."
ATAJO_APAGADO = "Eso todavía no lo puedo hacer yo. Para {nombre}, apretá juntas las teclas {teclas}."
ATAJO_NO = "Esa tecla no la aprieto yo. Si hay que mandar algo, mandalo vos cuando estés seguro."
ATAJO_SOLO_NAVEGADOR = "Eso lo hago solo en el navegador de internet. No toqué nada."
ATAJO_CONTRASENA = "Ahí hay una contraseña: no toco nada."
ATAJO_NO_PUDE = "No pude hacer eso. No toqué nada."

# T14: contraseñas fuera de límites.
NO_CON_CLAVES = (
    "Las claves y los códigos no me los digas: no los uso ni los guardo. "
    "Escribilos vos donde te los piden. Si querés, pedime que te marque dónde."
)
NO_PIDO_CLAVES = "Las claves y los códigos no me los digas a mí. Los escribís vos donde te los piden."
CONTRASENA_LA_ESCRIBIS_VOS = "Las contraseñas las escribís vos. Te marco dónde."

# T18: tarea de varios pasos. La línea de en qué paso está, al lado del botón.
TAREA_PASO = "Paso {numero}: {que}"
TAREA_ABRIENDO = "Abriendo {nombre}…"
TAREA_TOCANDO = "Tocando {nombre}…"
TAREA_TOCANDO_ALGO = "Tocando…"
TAREA_TRABAJANDO = "Haciendo el paso…"
TAREA_HACIENDO = {
    "buscar": "Buscando en internet…",
    "escribir": "Escribiendo…",
    "bajar": "Bajando…",
    "subir": "Subiendo…",
    "atajo": "Usando el teclado…",
    "sonido": "Tocando el sonido…",
}
TAREA_NO_INSISTO = "Probé lo mismo dos veces y no pasó nada. Paré para no insistir. Fijate cómo quedó."
TAREA_OTRA_VENTANA = "Apareció otra ventana adelante. Paré para no tocar algo que no es."
TAREA_TOPE = "Hice varios pasos y todavía no terminé. Fijate cómo quedó y, si querés, pedímelo de nuevo."
TAREA_HISTORIAL = "{pedido} (paso {numero})"
TAREA_RETOMAR = "La persona te frenó en el medio y después dijo que sigas. Puede haber tocado algo: mirá bien la pantalla."

# T19: corregirlo en el medio de una tarea.
TAREA_CAMBIO = "Cambio: ahora {que}"  # la línea de paso cuando cambia el rumbo
TAREA_DUDA = '¿Me dijiste algo? Me pareció oír: "{texto}".\nSi era para mí, decí "sí". Si no, decí "seguí".'
TAREA_CORRECCION_HISTORIAL = "{pedido} (corrección)"
TAREA_CORRECCION_HISTORIAL_MENSAJE = "Corrigió en el medio: {texto}"

# Revisión de seguridad (docs/revision-seguridad.md).
# H07: el Sí se toca con el botón; por voz o escrito solo vale el No.
CONFIRMAR_TOCA = "Tocá Sí o No."
CONFIRMACION_SI_CON_EL_BOTON = "Para que lo haga, tocá el botón Sí. Si no, tocá No."
# H06 y H02: el asistente no sabe qué es lo que va a tocar. {en}: ' en "WhatsApp"' o nada.
CONFIRMAR_SIN_SABER = "No sé bien qué es lo que te marqué. ¿Lo toco igual{en}?"
# H04: pegar pregunta siempre (sin mostrar lo copiado). Va dentro de "¿Toco {que}?".
CONFIRMAR_PEGAR = "las teclas Ctrl y V, que pegan lo que está copiado"
# H04: consolas y el cuadro Ejecutar.
NO_ABRO_CONSOLA = (
    "Ese programa sirve para darle órdenes a la computadora. No lo abrí. "
    "Si alguien te pidió que lo abras, puede ser un engaño: consultalo con tu familiar."
)
NO_TOCO_CONSOLA = "Esa ventana sirve para darle órdenes a la computadora: ahí no toco nada."

# Atajo: "abrime X" sin pasar por el modelo.
ATAJO_ABRI = "Listo, te abrí {nombre}."

# Sonido y atajos sin modelo
SONIDO_NO = "Eso del sonido no lo sé hacer."
SONIDO_NO_PUDE = "No pude tocar el sonido."
ATAJO_SONIDO = {
    "subir": "Listo, subí el volumen.",
    "bajar": "Listo, bajé el volumen.",
    "silenciar": "Listo, toqué el botón de silencio.",
    "pausa": "Listo, toqué pausa.",
    "siguiente": "Listo, pasé al siguiente.",
    "anterior": "Listo, volví al anterior.",
}
ATAJO_BUSCAR = "Listo, te lo busqué en internet."
DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")

# Elegir pantalla al arrancar
INICIADOR_TITULO = "¿En qué pantalla querés a Gauchada?"
INICIADOR_AYUDA = "Va a mirar y a trabajar solo en esa. Cada pantalla muestra su número."
INICIADOR_PANTALLA = "Pantalla {numero}"
INICIADOR_PRINCIPAL = "principal"
VARIAS_PANTALLAS = (
    "La computadora tiene {cuantas} pantallas y vos ves y manejás UNA sola (la de la captura). "
    "Las ventanas de la lista pueden estar en otra pantalla: abrir \"nombre\" las trae a esta. "
    "Si la persona pide traer algo de la otra pantalla, usá abrir."
)
