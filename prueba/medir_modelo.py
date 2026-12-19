"""Mide la llamada a Claude: tiempos y tokens (entrada, de caché, salida). Uso: medir_modelo.py [modelo] [veces]"""
import json, shutil, subprocess, sys, tempfile, time
from pathlib import Path

from gauchada.captura import activar_dpi, sacar_captura
from gauchada.elementos import agregar_elementos, leer_pantalla
from gauchada.marcas import medir_captura
from gauchada.motor import MotorClaudeCode, armar_mensaje, entorno_limpio
import os

activar_dpi()
modelo = sys.argv[1] if len(sys.argv) > 1 else "haiku"
veces = int(sys.argv[2]) if len(sys.argv) > 2 else 3
carpeta = Path(tempfile.mkdtemp(prefix="gauchada-medir-"))
ruta = sacar_captura(carpeta / "pantalla.jpg")
escala = medir_captura(ruta)
elementos = leer_pantalla(escala)
pedido = sys.argv[3] if len(sys.argv) > 3 else "Marcame dónde está el reloj"
esfuerzo = sys.argv[4] if len(sys.argv) > 4 else ""
sin_pensar = len(sys.argv) > 5
texto = agregar_elementos(pedido, elementos, escala)
print("elementos", len(elementos), "| pedido", len(texto), "caracteres | imagen", os.path.getsize(ruta) // 1024, "KB", escala)
motor = MotorClaudeCode(modelo=modelo)
trabajo, archivo = motor._carpetas()
comando = motor.armar_comando(shutil.which("claude"), archivo)
if esfuerzo and esfuerzo != "-":
    comando += ["--effort", esfuerzo]
opciones = motor._opciones(trabajo)
if sin_pensar:
    ajustes = carpeta / "ajustes.json"
    ajustes.write_text('{"alwaysThinkingEnabled": false}', encoding="utf-8")
    comando += ["--settings", str(ajustes)]
print("pedido:", pedido, "| esfuerzo:", esfuerzo or "(el de siempre)", "| sin pensar:", sin_pensar)
for i in range(veces):
    a = time.perf_counter()
    p = subprocess.Popen(comando, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **opciones)
    time.sleep(2.5)  # precalentado
    b = time.perf_counter()
    p.stdin.write(armar_mensaje(texto, ruta)); p.stdin.close()
    primero = None; resultado = None
    for linea in p.stdout:
        d = json.loads(linea)
        if d.get("type") == "assistant" and primero is None:
            primero = time.perf_counter() - b
        if d.get("type") == "result":
            resultado = d
    fin = time.perf_counter() - b
    u = resultado.get("usage", {})
    print(f"#{i+1} total {fin:.2f}s | primer mensaje {primero or 0:.2f}s | api {resultado.get('duration_api_ms')}ms | turnos {resultado.get('num_turns')}"
          f" | entrada {u.get('input_tokens')} caché-leída {u.get('cache_read_input_tokens')} caché-creada {u.get('cache_creation_input_tokens')} salida {u.get('output_tokens')}")
    print("   ", str(resultado.get("result"))[:160].replace("\n", " | "))
shutil.rmtree(carpeta, ignore_errors=True)
