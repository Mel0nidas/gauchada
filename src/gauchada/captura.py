"""Captura de la pantalla principal y exclusión de las ventanas del asistente."""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path

LADO_MAXIMO = 1568  # lado más largo de la imagen que se le manda al modelo

# SetWindowDisplayAffinity: la ventana no sale en capturas (Windows 10 2004 o más nuevo).
_WDA_EXCLUDEFROMCAPTURE = 0x00000011


def activar_dpi() -> None:
    """Sin esto, en pantallas con zoom de Windows la captura sale recortada.

    Qt ya lo activa al arrancar; esto es para usar la captura sin ventana.
    """
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass


def excluir_de_capturas(hwnd: int) -> bool:
    """Pide a Windows que la ventana no salga en capturas. Devuelve si pudo."""
    if sys.platform != "win32":
        return False
    try:
        return bool(ctypes.windll.user32.SetWindowDisplayAffinity(ctypes.c_void_p(hwnd), _WDA_EXCLUDEFROMCAPTURE))
    except Exception:
        return False


def sacar_captura(destino: Path) -> Path:
    """Saca UNA captura de la pantalla principal, la achica y la guarda en JPEG."""
    from PIL import ImageGrab

    from gauchada.marcas import comentario_de_escala, escala_de_imagen

    from gauchada import contrasenas  # T14

    # sin all_screens: solo la pantalla principal. T14: con los campos de contraseña tapados.
    from gauchada import pantalla

    img = contrasenas.capturar_tapando(ImageGrab.grab if pantalla.activa().principal else pantalla.agarrar)
    ancho, alto = img.size
    escala = escala_de_imagen(ancho, alto, LADO_MAXIMO)
    if escala.factor < 1.0:
        img = img.resize((escala.ancho_imagen, escala.alto_imagen))
    # El tamaño real de la pantalla queda guardado dentro del JPEG (ver marcas.medir_captura).
    img.convert("RGB").save(destino, "JPEG", quality=80, comment=comentario_de_escala(ancho, alto))
    return destino
