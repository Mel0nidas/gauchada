# Cambios

## 0.3.1 · 2026-12-19

No corta la oración y lee WhatsApp.

- Si lo dicho quedó a medias ("Quiero que…", una frase sin cerrar), sigue escuchando y lo junta con lo que viene, en vez de mandar media oración.
- La pausa que da por terminada una orden corta pasa de 1,1 a 1,3 segundos.
- Los botones de la ventana de adelante se esperan hasta 5 segundos (antes 1,5). Con WhatsApp de escritorio nunca llegaban, y sin ellos el asistente no toca ni escribe.
- Las lecturas de campos de contraseña que ya nadie espera dejan de trabajar, para no frenar más a los programas lentos.

## 0.3.0 · 2026-12-19

Varias pantallas y mejor oído.

- Con más de una pantalla, al abrir pregunta en cuál trabajar (cada pantalla muestra su número). Queda guardado y se cambia en las opciones. `--pantalla=N` elige sin preguntar.
- Mira, marca y toca solo en esa pantalla. "Abrime X" trae la ventana si estaba en otra.
- Entiende mejor lo dictado: las órdenes en voseo que el reconocedor escribe mal ("quiero que hablas WhatsApp"), las muletillas y los nombres parecidos de programas ("chrome", "calculadora").
- Hace lo que se le pide en vez de ofrecerlo con una pregunta.
- En frases largas espera una pausa más larga antes de dar el pedido por terminado.
- La píldora apagada dice "¿Te ayudo?".
- El chequeo de bancos también se adelanta mientras la persona habla.
- Si la pantalla elegida se apaga o se desenchufa, pasa sola a la principal.

## 0.2.0 · 2026-12-19

Más rápido y con más contexto.

- La pantalla se mira apenas se llama al asistente, mientras la persona habla. Si no cambió, el pedido sale sin esperar esa mirada.
- La respuesta se usa apenas llega, sin esperar a que Claude Code cierre.
- Claude razona menos antes de contestar (esfuerzo bajo).
- Atajos que no pasan por el modelo: volumen, pausa, tema siguiente y anterior, la hora, la fecha y "buscame X en internet".
- Acción nueva de sonido (teclas de volumen y música), que anda con el clic apagado.
- Cada pedido lleva la fecha, la hora y el programa que está adelante.
- Se corre solo cuando tapa el lugar que va a tocar; despierta a los programas tipo Chrome (Spotify, WhatsApp).
- Cursor y escritura más rápidos fuera del modo para personas mayores.

## 0.1.0 · 2026-12-19

Primera versión pública.

- Píldora arriba al centro para llamar al asistente, por voz o por escrito.
- Marca, explica, abre programas y busca en internet.
- Clic y escritura como opción, apagada por defecto.
- Tareas de varios pasos y memoria corta de lo pedido.
- Confirmación con Sí o No antes de enviar, llamar, pagar o borrar.
- Contraseñas tapadas en la captura; bancos solo con marcas; aviso de engaños.
- Modo para personas mayores como opción.
- Descargable para Windows.
