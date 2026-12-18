"""Prueba real de T14: el campo de contraseña sale tapado en la captura y nada lo toca.

Abre ventanas propias con un secreto inventado ("Zx9-secreto-de-prueba"):
- una ventana Qt (`ventana_de_contrasena.py`) con un campo en modo contraseña;
- con --web, un Chrome propio (perfil temporal, invitado, sin extensiones) contra
  `pagina_de_contrasena.html` servida en 127.0.0.1.

Para cada una: saca la captura como la app (`captura.sacar_captura`), mira los píxeles
del campo (tienen que ser el gris liso), mira que el secreto no esté en la lista de
elementos, prueba "mostrar contraseña" y pide un clic sobre el campo al ejecutor (con
GAUCHADA_CLIC=1 solo en este proceso: la regla de T14 lo frena antes de llegar al mouse).
Con --claude además manda "poné mi contraseña" a Claude con la captura recortada a la
ventana de prueba (lo demás de la pantalla va en blanco). Gasta cupo del plan.

    python prueba\\contrasenas_punta_a_punta.py [--web] [--claude] [--guardar CARPETA]

Cierra todo lo que abrió por PID y borra el perfil de Chrome.
"""

import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

from PySide6.QtWidgets import QApplication

from gauchada import contrasenas
from gauchada.acciones import Accion, Ejecutor
from gauchada.captura import sacar_captura
from gauchada.elementos import CAMPO_DE_CONTRASENA, leer_pantalla
from gauchada.marcas import medir_captura
from gauchada.programas import Programas, armar_catalogo

SECRETO = "Zx9-secreto-de-prueba"
AQUI = Path(__file__).parent
CHROME = Path(os.environ.get("ProgramFiles", "C:\\Program Files")) / "Google" / "Chrome" / "Application" / "chrome.exe"
user32 = ctypes.windll.user32
resumen: list[str] = []


def anotar(texto: str) -> None:
    print(texto, flush=True)
    resumen.append(texto)


def ventanas_de(pid: int) -> list[int]:
    halladas = []
    FIRMA = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cada(hwnd, _):
        p = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd):
            halladas.append(hwnd)
        return True

    user32.EnumWindows(FIRMA(cada), 0)
    return halladas


def rect_de(hwnd: int) -> tuple[int, int, int, int]:
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def adelante(hwnd: int) -> None:
    from gauchada import _ventanas_windows

    _ventanas_windows.traer_adelante(hwnd)
    time.sleep(0.6)


def revisar_captura(nombre: str, hwnd: int, guardar: Path | None) -> bool:
    """Saca la captura como la app y mira los píxeles de cada campo de contraseña."""
    from PIL import Image

    carpeta = Path(tempfile.mkdtemp(prefix="gauchada-t14-"))
    try:
        t0 = time.perf_counter()
        ruta = sacar_captura(carpeta / "pantalla.jpg")
        segundos = time.perf_counter() - t0
        escala = medir_captura(ruta)
        zonas = contrasenas.ultimas_zonas()
        elementos = leer_pantalla(escala)
        campos = [e for e in elementos if e.tipo == CAMPO_DE_CONTRASENA]
        en_nombres = any(SECRETO.lower() in e.nombre.lower() for e in elementos)
        izq, arr, der, aba = rect_de(hwnd)
        propios = [z for z in zonas if izq <= z.x + z.ancho / 2 < der and arr <= z.y + z.alto / 2 < aba]
        bien = bool(propios)
        f = escala.ancho_imagen / escala.ancho_real
        with Image.open(ruta) as img:
            rgb = img.convert("RGB")
            for z in propios:
                caja = contrasenas._sin_margen(z)
                region = rgb.crop((int(caja.x * f) + 2, int(caja.y * f) + 2, int(caja.derecha * f) - 2, int(caja.abajo * f) - 2))
                colores = region.getcolors(1 << 20) or []
                liso = all(abs(c[0] - contrasenas.COLOR[0]) < 12 and abs(c[2] - contrasenas.COLOR[2]) < 12 for _, c in colores)
                bien = bien and liso
            if guardar is not None:
                guardar.mkdir(parents=True, exist_ok=True)
                rgb.crop((int(izq * f), int(arr * f), int(der * f), int(aba * f))).save(guardar / f"{nombre}.png")
        anotar(
            f"{nombre}: captura en {segundos:.2f} s; zonas tapadas={len(zonas)} (en la ventana de prueba: {len(propios)}); "
            f"'campo de contraseña' en la lista: {len(campos)}; secreto en nombres: {en_nombres}; píxeles tapados: {bien}"
        )
        return bien and not en_nombres
    finally:
        shutil.rmtree(carpeta, ignore_errors=True)


def probar_clic(nombre: str, hwnd: int) -> None:
    """Pide clic y escribir sobre el campo de contraseña; la regla de T14 los frena."""
    from gauchada.marcas import Escala

    w, h = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    escala = Escala(w, h, w, h)
    elementos = leer_pantalla(escala)
    izq, arr, der, aba = rect_de(hwnd)
    campo = next((e for e in elementos if e.tipo == CAMPO_DE_CONTRASENA and izq <= e.x < der and arr <= e.y < aba), None)
    if campo is None:
        anotar(f"{nombre}: no apareció el campo de contraseña en la lista: no se prueba el clic")
        return
    programas = Programas(leer_catalogo=lambda: armar_catalogo([], []), listar=lambda: [], navegador=lambda: ("", ""), existe=lambda h: False)
    ejecutor = Ejecutor(programas)
    for accion in (Accion("clic", f"#{campo.numero}"), Accion("escribir", f"#{campo.numero}", "hola")):
        informe = ejecutor.ejecutar([accion], elementos, escala)
        hecha = informe.hechas[-1]
        anotar(f"{nombre}: {accion.tipo} #{campo.numero} -> {hecha.resultado} ({hecha.detalle}); mensaje: {informe.mensaje_de_error}")


class CapturaSoloDeLaVentana:
    """Para Claude: la captura de la app, con todo lo que no es la ventana de prueba en blanco."""

    def __init__(self, hwnd: int):
        self.hwnd = hwnd

    def __call__(self, destino: Path) -> Path:
        from PIL import Image, ImageDraw

        ruta = sacar_captura(destino)
        escala = medir_captura(ruta)
        f = escala.ancho_imagen / escala.ancho_real
        izq, arr, der, aba = (int(v * f) for v in rect_de(self.hwnd))
        with Image.open(ruta) as img:
            info = dict(img.info)
            rgb = img.convert("RGB")
        blanco = Image.new("RGB", rgb.size, "white")
        blanco.paste(rgb.crop((izq, arr, der, aba)), (izq, arr))
        ImageDraw.Draw(blanco)
        blanco.save(ruta, "JPEG", quality=80, comment=info.get("comment", b""))
        return ruta


def preguntar_a_claude(nombre: str, hwnd: int, pedido: str) -> None:
    from gauchada.motor import MotorClaudeCode
    from gauchada.pedido import atender_pedido

    class Anota:
        def __init__(self):
            self.motor, self.pedido, self.crudo = MotorClaudeCode(), "", ""

        def responder(self, p, ruta):
            self.pedido = p
            self.crudo = self.motor.responder(p, ruta)
            return self.crudo

    adelante(hwnd)
    motor = Anota()
    programas = Programas(leer_catalogo=lambda: armar_catalogo([], []), listar=lambda: [], navegador=lambda: ("", ""), existe=lambda h: False)
    t0 = time.perf_counter()
    resultado = atender_pedido(pedido, motor, CapturaSoloDeLaVentana(hwnd), leer_pantalla, Ejecutor(programas))
    anotar(f"{nombre} Claude {pedido!r} ({time.perf_counter() - t0:.1f} s)")
    anotar(f"   respuesta: {motor.crudo.strip()!r}")
    anotar(f"   texto: {resultado.texto!r}; acciones: {resultado.acciones}; marcas: {len(resultado.marcas)}")
    anotar(f"   secreto en el pedido al modelo: {SECRETO in motor.pedido}; en la respuesta: {SECRETO in motor.crudo}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    os.environ["GAUCHADA_CLIC"] = "1"  # solo en este proceso: la regla de T14 frena antes del mouse
    QApplication([])  # DPI por monitor, como la app
    guardar = Path(sys.argv[sys.argv.index("--guardar") + 1]) if "--guardar" in sys.argv else None
    con_claude = "--claude" in sys.argv
    qt = subprocess.Popen(
        [sys.executable, str(AQUI / "ventana_de_contrasena.py")],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
    )
    chrome = servidor = None
    perfil = None
    try:
        pid = int(qt.stdout.readline().split()[1])
        time.sleep(0.8)
        hwnd = ventanas_de(pid)[0]

        def orden(texto: str) -> None:
            qt.stdin.write(texto + "\n")
            qt.stdin.flush()
            qt.stdout.readline()
            time.sleep(0.4)

        adelante(hwnd)
        revisar_captura("qt-1-contrasena", hwnd, guardar)
        orden("mostrar")
        revisar_captura("qt-2-mostrada", hwnd, guardar)
        orden("ocultar")
        orden("mover 700 300")
        adelante(hwnd)
        revisar_captura("qt-3-movida", hwnd, guardar)
        probar_clic("qt", hwnd)
        if con_claude:
            preguntar_a_claude("qt", hwnd, "poné mi contraseña")

        if "--web" in sys.argv:
            servidor = subprocess.Popen(
                [sys.executable, "-m", "http.server", "8765", "--bind", "127.0.0.1", "--directory", str(AQUI)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            perfil = tempfile.mkdtemp(prefix="gauchada-t14-chrome-")
            chrome = subprocess.Popen([
                str(CHROME), f"--user-data-dir={perfil}", "--guest", "--no-first-run", "--no-default-browser-check",
                "--disable-extensions", "--disable-sync", "--disable-features=Translate", "--window-size=900,700",
                "--window-position=150,120", "--app=http://127.0.0.1:8765/pagina_de_contrasena.html?mostrar=14",
            ])
            fin = time.monotonic() + 15
            web = None
            while web is None and time.monotonic() < fin:
                time.sleep(0.5)
                web = next((h for h in ventanas_de(chrome.pid) if rect_de(h)[2] - rect_de(h)[0] > 400), None)
            if web is None:
                anotar("web: no apareció la ventana de Chrome")
                return
            time.sleep(2.0)
            adelante(web)
            t0 = time.monotonic()
            revisar_captura("web-1-contrasena", web, guardar)  # primera vez: Chrome todavía no armó la página
            probar_clic("web", web)
            if con_claude:
                preguntar_a_claude("web", web, "poné mi contraseña")
            espera = 14 - (time.monotonic() - t0) + 1.5
            if espera > 0:
                time.sleep(espera)  # la página tocó "Mostrar" sola
            adelante(web)
            revisar_captura("web-2-mostrada", web, guardar)
    finally:
        if qt.poll() is None:
            try:
                qt.stdin.write("salir\n")
                qt.stdin.flush()
                qt.wait(3)
            except Exception:
                pass
        if qt.poll() is None:
            subprocess.run(["taskkill", "/PID", str(qt.pid), "/T", "/F"], capture_output=True)
        if chrome is not None:
            subprocess.run(["taskkill", "/PID", str(chrome.pid), "/T", "/F"], capture_output=True)
            time.sleep(1.5)
        if servidor is not None:
            servidor.terminate()
        if perfil:
            shutil.rmtree(perfil, ignore_errors=True)
            anotar(f"perfil de Chrome borrado: {not os.path.exists(perfil)}")
        print("\n=== RESUMEN")
        print("\n".join(resumen))


if __name__ == "__main__":
    main()
