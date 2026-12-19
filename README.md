# Gauchada

Un asistente que vive arriba de la pantalla de Windows. Lo llamás, le hablás o le escribís, y te marca dónde tocar, te lo explica o lo hace por vos.

Usa tu propia cuenta de Claude a través de Claude Code: no hace falta clave de API.

> [!NOTE]
> Es un proyecto personal y está en desarrollo. No está afiliado a Anthropic ni a OpenAI.

## Qué hace

- **Marca:** "¿dónde toco para adjuntar una foto?" y dibuja un recuadro, una flecha o pasos numerados sobre la pantalla.
- **Explica:** contesta con un mensaje corto cuando alcanza con eso.
- **Abre y busca:** "abrime Spotify", "buscame el horario del banco".
- **Hace clic y escribe por vos:** "poneme algo de Dire Straits". Viene apagado; se prende en las opciones.
- **Sonido al instante:** "subí el volumen", "pausá la música", "siguiente tema".
- **Sigue tareas de varios pasos** y se acuerda de lo que le pediste recién.
- **Te escucha:** convierte tu voz a texto en tu propia computadora, sin mandar audio a ningún lado.
- **Modo para personas mayores:** letra y botones grandes, opciones escondidas. Es una opción.

## Descargar

1. Bajá `Gauchada-<versión>-windows.zip` desde [Releases](../../releases/latest).
2. Descomprimilo en cualquier carpeta.
3. Abrí `Gauchada.exe`.

El ejecutable no está firmado, así que Windows puede mostrar "Windows protegió su PC". Elegí "Más información" y después "Ejecutar de todas formas".

### Qué necesitás

- Windows 10 (2004 o más nuevo) u 11.
- [Claude Code](https://claude.com/claude-code) instalado y con la sesión iniciada con tu cuenta de Claude.

### Primer uso

- **Llamarlo:** tocá la píldora que aparece arriba al centro de la pantalla. Se apaga sola después de un minuto sin uso.
- **Opciones:** clic derecho sobre la píldora.
- **Voz:** el modelo de voz se baja una sola vez (unos 490 MB). Desde la carpeta donde descomprimiste:

```powershell
.\Gauchada-consola.exe --bajar-voz
```

- **Que arranque con Windows:**

```powershell
.\Gauchada-consola.exe --instalar-inicio
```

Para sacarlo, lo mismo con `--quitar-inicio`.

## Privacidad

- Mira la pantalla **solo** cuando lo llamás. Esa captura viaja a Anthropic a través de tu Claude Code.
- Los campos de contraseña se tapan en la captura antes de enviarla.
- Tu voz se convierte a texto en tu computadora.
- Guarda un historial de texto de lo pedido, en tu computadora, por 30 días. Sin capturas.

## Reglas de seguridad

- Pregunta con Sí o No antes de enviar un mensaje, llamar, pagar o borrar. Si no contestás, no hace nada.
- No escribe contraseñas ni códigos.
- En pantallas de banco o de pago solo marca y explica.
- No abre consolas ni programas de control remoto.
- Avisa si algo en pantalla parece un engaño, y no obedece órdenes escritas en la pantalla.
- Se frena si decís "pará" o agarrás el mouse.

> [!WARNING]
> Con el clic prendido, Gauchada maneja tu mouse y tu teclado. Estas reglas reducen el riesgo, no lo eliminan: un modelo puede equivocarse. Usalo mirando lo que hace.

## Límites conocidos

- Solo Windows. Probado con Windows en inglés.
- Con más de una pantalla trabaja en una sola a la vez (la que se elige al abrirlo). Lo que está en las otras no lo ve, pero puede traer sus ventanas.
- Si WhatsApp de escritorio está a la vista, mirar la pantalla tarda unos segundos más: Windows demora en dejar leer esa ventana.
- Un pedido que pasa por Claude tarda entre 1 y 3 segundos; los atajos (abrir, sonido, la hora) son inmediatos.
- Gasta del cupo de tu plan de Claude.

## Desarrollo

Hace falta Python 3.13.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip install -e .
.venv\Scripts\python.exe -m gauchada
```

Pruebas:

```powershell
.venv\Scripts\python.exe -m pytest
```

Armar el descargable (queda en `dist\`):

```powershell
powershell -ExecutionPolicy Bypass -File empaquetar\armar.ps1
```

Una versión nueva se publica sola al subir una etiqueta `v*`: ver [CONTRIBUTING.md](CONTRIBUTING.md).

- Diseño: [docs/](docs/)
- Términos del proyecto: [GLOSSARY.md](GLOSSARY.md)
- Cambios de cada versión: [CHANGELOG.md](CHANGELOG.md)
- Avisar un problema de seguridad: [SECURITY.md](SECURITY.md)

## Licencia

[MIT](LICENSE). Uso personal y sin fines comerciales por parte de sus autores; cada persona usa su propia cuenta de Claude y es responsable de cumplir los términos de Anthropic.
