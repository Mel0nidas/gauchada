"""Qué ventanas hay en cada pantalla y cuánto tarda leerle los campos a cada una."""
import ctypes
import os
import sys
import time
from ctypes import wintypes

from gauchada import _ventanas_windows, contrasenas, elementos, pantalla

user32 = ctypes.windll.user32
user32.SetProcessDpiAwarenessContext = getattr(user32, "SetProcessDpiAwarenessContext", None)
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass
sys.coinit_flags = 0
import comtypes


U, uia = elementos._uia()
cond = uia.CreateOrCondition(uia.CreatePropertyCondition(U.UIA_IsPasswordPropertyId, True), uia.CreatePropertyCondition(U.UIA_ControlTypePropertyId, 50004))
pedido = contrasenas._pedido_de_cache(U, uia)
solo_clave = uia.CreatePropertyCondition(U.UIA_IsPasswordPropertyId, True)
for n, p in enumerate(pantalla.listar(), 1):
    pantalla.elegir(p.nombre)
    print(f"== pantalla {n}: adelante = {elementos.ventana_de_adelante(os.getpid())}, barra = {elementos.barra_de_tareas()}")
    for hwnd in contrasenas.ventanas_visibles(os.getpid(), 0, 0):
        r = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        clase = ctypes.create_unicode_buffer(128)
        user32.GetClassNameW(hwnd, clase, 128)
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        exe = os.path.basename(_ventanas_windows._datos_del_proceso(pid.value)[0] or "?")
        t = time.perf_counter()
        try:
            cuantos = uia.ElementFromHandle(hwnd).FindAllBuildCache(U.TreeScope_Descendants, cond, pedido).Length
        except Exception as e:
            cuantos = type(e).__name__
        print(f"   {hwnd:>9} {exe:<24} {clase.value[:28]:<28} ({r.left},{r.top})-({r.right},{r.bottom})  campos={cuantos}  {time.perf_counter() - t:.2f} s")
        t2 = time.perf_counter()
        try:
            solo = uia.ElementFromHandle(hwnd).FindAllBuildCache(U.TreeScope_Descendants, solo_clave, pedido).Length
        except Exception as e:
            solo = type(e).__name__
        t2 = time.perf_counter() - t2
        estilo = user32.GetWindowLongW(hwnd, -20)
        print(f"      solo contraseñas: {solo} en {t2:.2f} s | capas={bool(estilo & 0x80000)} transparente={bool(estilo & 0x20)} siempre_arriba={bool(estilo & 0x8)}")
