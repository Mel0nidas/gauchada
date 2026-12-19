"""Mira 10 segundos si el mouse se mueve o hay teclas apretadas (solo lee)."""
import ctypes, time
from ctypes import wintypes
u = ctypes.windll.user32; p = wintypes.POINT(); vistos = set(); teclas = set()
for _ in range(50):
    u.GetCursorPos(ctypes.byref(p)); vistos.add((p.x, p.y))
    teclas |= {k for k in range(1, 255) if u.GetAsyncKeyState(k) & 0x8000}
    time.sleep(0.2)
print("posiciones distintas del mouse:", len(vistos), "| teclas o botones apretados (códigos):", sorted(teclas))
