# Gauchada

Asistente de pantalla para Windows, para personas a las que les cuesta la computadora. Diseño en `docs/`, trabajo en `KANBAN.md` y `tickets/`.

## Qué hace hoy (T01)

Un botón redondo abajo a la derecha. Al tocarlo aparece una caja: se escribe el pedido, el asistente mira la pantalla, le pregunta a Claude y muestra el mensaje en letra grande.

## Requisitos

- Windows 10 (2004 o más nuevo) u 11, Python 3.13.
- Claude Code instalado (`claude` en el PATH) y con la sesión iniciada. No usa clave de API.

## Instalar

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip install -e .
```

## Correr

```
.venv\Scripts\python.exe -m gauchada
```

Para cerrarlo: Ctrl+C en la terminal donde se arrancó. El registro técnico queda en `%LOCALAPPDATA%\Gauchada\gauchada.log`.

## Probar

```
.venv\Scripts\python.exe -m pytest
```

Prueba real sin ventana (gasta cupo del plan y la captura viaja a Anthropic):

```
.venv\Scripts\python.exe prueba\punta_a_punta.py "¿qué programa tengo abierto?"
```

## Dónde está cada cosa

- `src/gauchada/motor.py`: el Motor (la única pieza que habla con Claude).
- `src/gauchada/instrucciones.txt`: las instrucciones de fondo para el modelo.
- `src/gauchada/respuestas.py`: interpreta el idioma de respuestas.
- `src/gauchada/pedido.py`: atiende un pedido (captura, Motor, mensaje).
- `src/gauchada/captura.py`: captura de pantalla.
- `src/gauchada/ventana.py`: botón de llamada y caja del pedido.
- `src/gauchada/textos.py`: los textos que ve la persona.
