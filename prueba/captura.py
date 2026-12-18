"""Prueba descartable: saca una captura de la pantalla principal y la guarda.

Uso: python captura.py <archivo_de_salida.jpg>
Imprime el tamaño real de la pantalla y el tamaño de la imagen guardada.
"""

import ctypes
import sys

from PIL import ImageGrab

LADO_MAXIMO = 1568  # lado más largo de la imagen que se le manda al modelo


def main() -> None:
    salida = sys.argv[1]
    try:
        # Sin esto, en pantallas con zoom de Windows la captura sale recortada.
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass
    img = ImageGrab.grab()
    real = img.size
    escala = min(1.0, LADO_MAXIMO / max(real))
    if escala < 1.0:
        img = img.resize((round(real[0] * escala), round(real[1] * escala)))
    img.convert("RGB").save(salida, "JPEG", quality=80)
    print(f"pantalla={real[0]}x{real[1]} imagen={img.size[0]}x{img.size[1]} escala={escala:.4f}")


if __name__ == "__main__":
    main()
