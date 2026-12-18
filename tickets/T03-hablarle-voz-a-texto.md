# T03 · Hablarle: el pedido por voz

- Etapa: 1 · Marcar y explicar
- Depende de: T02
- Seguridad: no
- Construye: un agente constructor, en su propia copia del proyecto
- Revisa e integra: el coordinador

Leer antes: `tickets/LEEME.md`, `docs/2026-12-18-ayudante-diseno.md` y `GLOSSARY.md`.

## Qué se ve cuando está listo

Toco el botón y hablo: "¿qué programa tengo abierto?". Aparece "Entendí: ¿qué programa tengo abierto?" y después la respuesta. La caja para escribir sigue estando por si no me entiende.

## Qué tiene que cumplir

- Durante la activación el micrófono está abierto; fuera de ella, cerrado.
- El audio se pasa a texto en la propia máquina: no sale de la computadora.
- Espera a que la persona termine de hablar (una pausa) antes de mandar el pedido.
- Muestra lo que entendió antes de responder.
- Entiende español rioplatense dicho a ritmo normal por una persona mayor.
- Si no hay micrófono o no entiende nada, lo dice y deja escribir.

## Fuera de este ticket

- Que el asistente hable (más adelante).
- Palabra de activación.

## Pistas técnicas

- Elegir un modelo abierto de voz a texto que corra en CPU con Python 3.13 (familia Whisper o Parakeet por ONNX). Medir y anotar en el ticket cuál y cuánto tarda.
- Detección de fin de frase por silencio.
- El modelo se baja una vez; anotar tamaño y de dónde.

## Cómo se prueba

- Decir cinco pedidos distintos y comparar con lo que muestra "Entendí".
- Probar con ruido de fondo (tele prendida).

## Resultado

Hecho por el agente constructor de T03 (2026-12-18).

### Qué se hizo

- Tocás el botón y, si la voz está lista, el panel dice "¿En qué te ayudo? Decímelo o escribilo acá abajo." y el micrófono queda abierto. Al callarte (pausa de 1,2 s) se cierra el micrófono, el audio pasa a texto en la máquina, aparece "Entendí: …" en negrita arriba del mensaje y se manda el pedido. "Entendí" queda a la vista junto a la respuesta.
- El micrófono está abierto solo con la activación en "escuchando": se cierra al mandar (trabajando), al apagar y cuando pasa el minuto; se vuelve a abrir cuando llega la respuesta.
- Hablar cuenta como uso: el minuto vuelve a empezar mientras se oye voz.
- La caja para escribir sigue igual. Si no hay micrófono, no está el modelo, se está cargando o no se entendió, lo dice en una línea y deja escribir.
- `python -m gauchada --bajar-voz` baja el modelo una vez a `%LOCALAPPDATA%\Gauchada\modelos\parakeet-tdt-0.6b-v3-int8`, comprueba la suma SHA-256 y abre solo los 4 archivos que hacen falta. Si el modelo no está, la app anda solo con la caja.
- El modelo se carga una vez, en otro hilo, al arrancar: la ventana no se congela.

Archivos: `src/gauchada/voz.py` (fin de frase, transcriptor, descarga, oído; sin Qt), `src/gauchada/voz_ventana.py` (une el oído con el panel), cambios chicos en `ventana.py`, `textos.py` (al final) y `__main__.py`; tests en `tests/test_voz.py` y `tests/test_voz_ventana.py`.

### Modelo elegido y medidas

Medido en esta máquina (Intel i7-11800H, 8 núcleos, sin GPU), con frases de 3 a 5 s:

- **Parakeet TDT 0.6B v3, int8, por sherpa-onnx** (elegido): 0,2 a 0,46 s por frase (promedio 0,28 s), carga 2,5 a 4 s. Acertó 9 de 10 frases palabra por palabra.
- Whisper base (faster-whisper, int8): 0,7 a 1 s por frase; varios errores ("Aurime whatsapp", "miñeta por Dios Amado").
- Whisper small (faster-whisper, int8): 2,2 s por frase: pasa el límite de 2 s.
- Whisper tiny: 0,4 s, pero entiende mal ("Ahora y me vas a…").

Origen: NVIDIA Parakeet TDT 0.6B v3 (licencia CC-BY-4.0), convertido por el proyecto sherpa-onnx: https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8.tar.bz2. Se bajan 488 MB; abierto ocupa unos 670 MB. En esta máquina bajó en 82 s.

De punta a punta: el texto aparece unos 1,3 s después de que la persona se calla (1,2 s de pausa + 0,1 a 0,2 s de voz a texto).

Dependencias nuevas: `numpy`, `sounddevice` (micrófono; trae PortAudio) y `sherpa-onnx` (voz a texto, trae su propio ONNX Runtime).

### Cómo se probó

- `pytest`: 226 pasan. Los de voz usan audio sintético, un micrófono y un transcriptor de mentira; no abren el micrófono ni bajan modelos.
- Windows no trae voz en español en esta máquina (solo David, Zira y Mark, en inglés), así que los WAV se generaron con Piper (voces `es_AR-daniela` y `es_MX-claude`), fuera del proyecto. Cinco pedidos por voz, pasados por el detector de fin de frase y el modelo reales, a ritmo real:
  - "abrime WhatsApp" → "Abrime WhatsApp." (las dos voces)
  - "¿qué programa tengo abierto?" → "¿Qué programa tengo abierto?" (las dos)
  - "¿dónde está el botón para mandar el mail?" → "…mandar el MAI?" (es_AR) y "…mandar el mail?" (es_MX)
  - "quiero llamar a mi nieta por videollamada" → igual (las dos)
  - "buscame el pronóstico del tiempo para mañana" → "Búscame el pronóstico…" (las dos)
- La app de verdad con un micrófono que reproduce el WAV de "¿qué programa tengo abierto?" y una llamada real a Claude: apareció "Entendí: ¿Qué programa tengo abierto?" y después la respuesta; el micrófono estuvo cerrado mientras pensaba y se volvió a abrir con la respuesta.
- El micrófono real de esta máquina abre bien a 16 kHz (3 s, sin guardar el audio).
- `python -m gauchada` arranca sin errores con el modelo bajado y sin él.

### Pendiente

- Probarlo con una persona mayor de verdad hablando al micrófono, con los cinco pedidos y con la tele prendida. El detector de fin de frase mira la energía: mide el ruido de la sala al abrir y se adapta, pero una tele fuerte con voces puede no dejar que la frase termine (se corta sola a los 15 s) o colarse en el pedido.
- La pausa de 1,2 s puede quedar corta para alguien que habla despacio; se ajusta en `FinDeFrase(silencio_fin=…)`.
- Medir en la máquina de papá cuánto tarda (cargar el modelo y pasar a texto) y cuánta memoria usa: no se midió la memoria.
- Que diga en el panel del familiar si la voz está bajada (hoy solo queda en el registro).
