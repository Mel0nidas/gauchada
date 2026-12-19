"""Trae un programa adelante y cuenta los elementos que Windows deja leer de él."""
import ctypes, sys, time
from collections import Counter
from gauchada.captura import activar_dpi
from gauchada.elementos import leer_pantalla
from gauchada.marcas import Escala
from gauchada.programas import Programas, traer_adelante

activar_dpi()
p = Programas(); d = p.buscar(sys.argv[1])
print("destino:", d and (d.programa and d.programa.nombre, d.ventana and d.ventana.titulo))
if d and d.ventana: traer_adelante(d.ventana.hwnd)
time.sleep(1.5)
u = ctypes.windll.user32; an, al = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
for i in range(4):
    t = time.perf_counter(); e = leer_pantalla(Escala(an, al, an, al), tiempo_limite=5)
    print(f"lectura {i+1}: {time.perf_counter()-t:.2f} s, {len(e)} elementos", dict(Counter(x.tipo for x in e)))
    time.sleep(0.6)
print([ (x.tipo, x.nombre[:25]) for x in e if x.tipo in ("campo", "área de texto")][:8])
print([ x.nombre[:20] for x in e if x.tipo == "botón"][:25])
