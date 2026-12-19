"""Prueba: la imagen va adentro del mensaje (sin la herramienta Read) y el proceso se arranca antes."""
import base64, json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path
from PIL import Image, ImageDraw
from gauchada.motor import MotorClaudeCode, entorno_limpio

d = Path(tempfile.mkdtemp(prefix="gauchada-prueba-")); r = d / "c.jpg"
im = Image.new("RGB", (900, 500), "white"); ImageDraw.Draw(im).rectangle((100, 100, 300, 180), fill="#2b6cb0")
ImageDraw.Draw(im).text((130, 130), "Aceptar", fill="white"); im.save(r, "JPEG")
m = MotorClaudeCode()
ins = d / "instrucciones.txt"; ins.write_text(m.instrucciones, encoding="utf-8")
extra = sys.argv[2:]
cmd = [shutil.which("claude"), "-p", "--model", m.modelo, "--tools", "", "--restricted", "--permission-prompts", "none",
       "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
       "--system-prompt-file", str(ins), "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", *extra]
espera = float(sys.argv[1]) if len(sys.argv) > 1 else 0
vacia = tempfile.mkdtemp()
t0 = time.perf_counter()
p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=vacia, env=entorno_limpio(dict(os.environ)))
time.sleep(espera)  # el proceso ya está arrancando mientras la persona habla
t1 = time.perf_counter()
msg = {"type": "user", "message": {"role": "user", "content": [
    {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(r.read_bytes()).decode()}},
    {"type": "text", "text": "Pedido de la persona: ¿qué dice el botón azul?\nLa captura de su pantalla es la imagen de este mensaje. Respondé con el idioma de respuestas."}]}}
p.stdin.write((json.dumps(msg) + "\n").encode()); p.stdin.close()
primero = None
for linea in p.stdout:
    try: j = json.loads(linea)
    except Exception: continue
    if j.get("type") == "assistant" and primero is None:
        primero = time.perf_counter() - t1
    if j.get("type") == "result":
        u = j.get("usage", {})
        print(f"espera {espera}: desde el pedido {time.perf_counter()-t1:.2f} s (primer texto {primero and round(primero,2)}); adentro {j.get('duration_ms')} ms, API {j.get('duration_api_ms')} ms, turnos {j.get('num_turns')}, salida {u.get('output_tokens')} tokens")
        print("   ", (j.get("result") or "")[:160].replace("\n", " | "))
p.wait(); err = p.stderr.read().decode("utf-8", "replace")[:300]
if err.strip(): print("stderr:", err)
