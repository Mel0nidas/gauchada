"""Cuánto tarda leer la ventana de WhatsApp y sus partes. No muestra nombres ni textos."""
import ctypes
import os
import sys
import time
from ctypes import wintypes

sys.coinit_flags = 0
from gauchada import _ventanas_windows, elementos

user32 = ctypes.windll.user32
U, uia = elementos._uia()
tipos = [uia.CreatePropertyCondition(U.UIA_ControlTypePropertyId, t) for t in elementos.TIPOS]
cond = uia.CreateAndCondition(uia.CreateOrConditionFromArray(tipos), uia.CreatePropertyCondition(U.UIA_IsOffscreenPropertyId, False))
pedido = uia.CreateCacheRequest()
for prop in (U.UIA_ControlTypePropertyId, U.UIA_BoundingRectanglePropertyId, U.UIA_IsPasswordPropertyId):
    pedido.AddProperty(prop)
pedido.AutomationElementMode = U.AutomationElementMode_None
FIRMA = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def clase(h):
    b = ctypes.create_unicode_buffer(128)
    user32.GetClassNameW(h, b, 128)
    return b.value


def medir(h, etiqueta):
    t = time.perf_counter()
    try:
        n = uia.ElementFromHandle(h).FindAllBuildCache(U.TreeScope_Descendants, cond, pedido).Length
    except Exception as e:
        n = type(e).__name__
    print(f"{etiqueta:<60} elementos={n}  {time.perf_counter() - t:.2f} s")


raices = []


def cada(h, _):
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
    exe = os.path.basename(_ventanas_windows._datos_del_proceso(pid.value)[0] or "").lower()
    if user32.IsWindowVisible(h) and ("whatsapp" in exe or (exe == "msedgewebview2.exe")):
        raices.append((h, exe))
    return True


user32.EnumWindows(FIRMA(cada), 0)
print('ventanas encontradas:', [(e, clase(h), bool(user32.IsIconic(h))) for h, e in raices])
for h, exe in raices:
    medir(h, f"{exe} {clase(h)}")
    medir(h, f"{exe} {clase(h)} (segunda vez)")
    hijos = []
    user32.EnumChildWindows(h, FIRMA(lambda c, _: hijos.append(c) or True), 0)
    for c in hijos:
        if user32.IsWindowVisible(c):
            medir(c, f"   hijo {clase(c)}")
