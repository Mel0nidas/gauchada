"""Lo que se le pregunta a Windows sobre las ventanas abiertas (solo Windows, con ctypes)."""

from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes

from gauchada.programas import Ventana

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi")

GW_OWNER = 4
GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
DWMWA_CLOAKED = 14
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SW_RESTORE = 9
SW_SHOW = 5
SW_MINIMIZE = 6
_CLASES_FUERA = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
user32.EnumChildWindows.argtypes = [wintypes.HWND, WNDENUMPROC, wintypes.LPARAM]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsIconic.argtypes = [wintypes.HWND]
user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetWindow.restype = wintypes.HWND
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = ctypes.c_long
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.BringWindowToTop.argtypes = [wintypes.HWND]
user32.GetForegroundWindow.restype = wintypes.HWND
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
dwmapi.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
_get_aumid = getattr(kernel32, "GetApplicationUserModelId", None)
if _get_aumid is not None:
    _get_aumid.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_uint32), wintypes.LPWSTR]
    _get_aumid.restype = ctypes.c_long


def _texto(funcion, hwnd, largo: int = 512) -> str:
    buffer = ctypes.create_unicode_buffer(largo)
    funcion(hwnd, buffer, largo)
    return buffer.value


def _pid(hwnd) -> int:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def _datos_del_proceso(pid: int) -> tuple[str, str]:
    """(ejecutable en minúscula, AUMID) de un proceso, o vacíos."""
    proceso = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not proceso:
        return "", ""
    try:
        largo = wintypes.DWORD(1024)
        buffer = ctypes.create_unicode_buffer(1024)
        exe = buffer.value.lower() if kernel32.QueryFullProcessImageNameW(proceso, 0, buffer, ctypes.byref(largo)) else ""
        aumid = ""
        if _get_aumid is not None:
            largo_id = ctypes.c_uint32(512)
            buffer_id = ctypes.create_unicode_buffer(512)
            if _get_aumid(proceso, ctypes.byref(largo_id), buffer_id) == 0:
                aumid = buffer_id.value
        return exe, aumid
    finally:
        kernel32.CloseHandle(proceso)


def _encubierta(hwnd) -> bool:
    valor = ctypes.c_int(0)
    if dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(valor), ctypes.sizeof(valor)) != 0:
        return False
    return valor.value != 0


def _proceso_de_app_moderna(hwnd, pid_marco: int) -> int:
    """Las apps de la Tienda viven dentro de un marco (ApplicationFrameHost): el proceso de
    verdad es el de la ventana hija."""
    encontrado = []

    @WNDENUMPROC
    def cada(hijo, _):
        pid = _pid(hijo)
        if pid and pid != pid_marco:
            encontrado.append(pid)
            return False
        return True

    user32.EnumChildWindows(hwnd, cada, 0)
    return encontrado[0] if encontrado else 0


def listar() -> list[Ventana]:
    propio = os.getpid()
    ventanas: list[Ventana] = []

    @WNDENUMPROC
    def cada(hwnd, _):
        try:
            if not hwnd or not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, GW_OWNER):
                return True
            estilo = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            if estilo & WS_EX_TOOLWINDOW or (estilo & WS_EX_NOACTIVATE):
                return True
            if user32.GetWindowTextLengthW(hwnd) == 0 or _encubierta(hwnd):
                return True
            if _texto(user32.GetClassNameW, hwnd, 256) in _CLASES_FUERA:
                return True
            pid = _pid(hwnd)
            if pid == propio:
                return True
            titulo = _texto(user32.GetWindowTextW, hwnd).strip()
            if not titulo:
                return True
            exe, aumid = _datos_del_proceso(pid)
            if exe.endswith("\\applicationframehost.exe"):
                hijo = _proceso_de_app_moderna(hwnd, pid)
                exe, aumid = _datos_del_proceso(hijo) if hijo else ("", "")
            ventanas.append(Ventana(int(hwnd), titulo, exe, aumid))
        except Exception:
            pass
        return True

    user32.EnumWindows(cada, 0)
    return ventanas


def traer_adelante(hwnd: int) -> bool:
    """Restaura la ventana si está minimizada y la pone adelante. True si quedó adelante."""
    if not user32.IsWindow(hwnd):
        return False
    user32.ShowWindow(hwnd, SW_RESTORE if user32.IsIconic(hwnd) else SW_SHOW)
    user32.BringWindowToTop(hwnd)
    if user32.SetForegroundWindow(hwnd) and user32.GetForegroundWindow() == hwnd:
        return True
    # Windows no deja que cualquiera cambie la ventana de adelante: se engancha al hilo
    # de la que está adelante ahora, que sí puede.
    adelante = user32.GetForegroundWindow()
    hilo_adelante = user32.GetWindowThreadProcessId(adelante, None) if adelante else 0
    hilo_propio = kernel32.GetCurrentThreadId()
    enganchado = bool(hilo_adelante and hilo_adelante != hilo_propio and user32.AttachThreadInput(hilo_propio, hilo_adelante, True))
    try:
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
    finally:
        if enganchado:
            user32.AttachThreadInput(hilo_propio, hilo_adelante, False)
    if user32.GetForegroundWindow() == hwnd:
        return True
    # Último recurso, sin tocar mouse ni teclado: minimizarla y restaurarla la activa.
    user32.ShowWindow(hwnd, SW_MINIMIZE)
    user32.ShowWindow(hwnd, SW_RESTORE)
    for _ in range(10):
        if user32.GetForegroundWindow() == hwnd:
            return True
        time.sleep(0.05)
    return False
