import os, subprocess, sys, tempfile, shutil, json, pathlib
from PIL import Image
from gauchada.motor import MotorClaudeCode, entorno_limpio
quitar = sys.argv[1] == "sin"
restringido = sys.argv[2] == "restricted"
d = pathlib.Path(tempfile.mkdtemp(prefix="gauchada-prueba-")); r = d / "captura.png"
Image.new("RGB", (400, 200), "white").save(r)
m = MotorClaudeCode()
cmd = m.armar_comando("Decí solo: mensaje \"hola\"", r, shutil.which("claude"))
if not restringido:
    cmd = [c for c in cmd if c != "--restricted"]
env = entorno_limpio(dict(os.environ))
if quitar:
    env = {k: v for k, v in env.items() if not any(x in k.upper() for x in ("CLAUDE", "ANTHROPIC"))}
with tempfile.TemporaryDirectory() as vacia:
    p = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, cwd=vacia, env=env, timeout=120)
out = p.stdout.decode("utf-8", "replace")
try:
    j = json.loads(out); out = {k: j.get(k) for k in ("is_error", "subtype", "result")}
except Exception:
    out = out[:300]
print(sys.argv[1:], "codigo", p.returncode, "|", str(out)[:300], "|", p.stderr.decode("utf-8", "replace")[:300])
