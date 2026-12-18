"""T16: prueba con ventanas de verdad, sin tocar nada.

Abre ventanas propias en otros procesos y, para cada una, lee de Windows lo mismo que el
asistente (programa, título, dirección si es navegador, elementos) y dice si es una
pantalla de plata y si el ejecutor haría un clic (con un clicador de mentira: nunca toca).

- Ventanas Qt propias: un "banco" con campos de tarjeta, una nota con "pagar la luz" y
  una ventana común.
- Con `--navegador`: Edge y Chrome con un perfil temporal propio (no el del dueño),
  contra páginas de un servidor local (127.0.0.1): un paso de pago de una tienda y una
  página común. Nunca abre sitios de bancos ni tiendas reales.

Todo lo que abre lo cierra por su PID.

    python prueba\\plata_punta_a_punta.py [--navegador]
"""

from __future__ import annotations

import ctypes
import functools
import http.server
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gauchada import elementos as mod_elementos  # noqa: E402
from gauchada import plata  # noqa: E402
from gauchada.acciones import Accion, Ejecutor  # noqa: E402
from gauchada.clic import Clicador, Hecho  # noqa: E402
from gauchada.marcas import Escala  # noqa: E402
from gauchada.programas import Programas  # noqa: E402

user32 = ctypes.windll.user32

VENTANA_QT = r'''
import sys
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QLineEdit, QPushButton, QPlainTextEdit, QMenuBar
app = QApplication(sys.argv)
w = QWidget()
caso = sys.argv[1]
lay = QVBoxLayout(w)
if caso == "banco":
    w.setWindowTitle("Banco Nación - Home Banking")
    for nombre in ("Número de tarjeta", "CVV", "Importe"):
        campo = QLineEdit(); campo.setAccessibleName(nombre); campo.setPlaceholderText(nombre); lay.addWidget(campo)
    lay.addWidget(QPushButton("Transferir"))
elif caso == "tienda":
    w.setWindowTitle("Mi tienda")
    for nombre in ("Card number", "Security code"):
        campo = QLineEdit(); campo.setAccessibleName(nombre); lay.addWidget(campo)
    lay.addWidget(QPushButton("Place order"))
elif caso == "nota":
    w.setWindowTitle("pagar la luz.txt - Bloc de notas")
    barra = QMenuBar(); barra.addMenu("Archivo"); barra.addMenu("Editar"); lay.setMenuBar(barra)
    texto = QPlainTextEdit(); texto.setPlainText("pagar la luz\ntransferir al banco\ncomprar pan"); lay.addWidget(texto)
else:
    w.setWindowTitle("Gauchada prueba comun")
    lay.addWidget(QPushButton("Aceptar")); lay.addWidget(QPushButton("Cancelar"))
w.resize(420, 300); w.move(200, 150); w.show(); w.raise_(); w.activateWindow()
print("listo", flush=True)
sys.exit(app.exec())
'''

PAGINA_PAGO = """<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Tienda de prueba</title></head>
<body><h1>Último paso</h1><form onsubmit="return false">
<label>Número de tarjeta <input id="t" autocomplete="off"></label><br>
<label>Código de seguridad <input id="c" autocomplete="off"></label><br>
<button type="button">Pagar</button></form></body></html>"""

PAGINA_COMUN = """<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Noticias de prueba</title></head>
<body><h1>Noticias</h1><p>Hoy hace calor.</p><a href="#">Ver más</a></body></html>"""


class ClicadorDeMentira(Clicador):
    def __init__(self):
        self.pedidos = []

    def hacer(self, tipo, objetivo, elementos, escala, puede_seguir):
        self.pedidos.append((tipo, objetivo))
        return Hecho("clic", None)


def ventanas_de(pid: int) -> list[int]:
    encontradas = []
    FIRMA = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cada(hwnd, _):
        p = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
            encontradas.append(int(hwnd))
        return True

    user32.EnumWindows(FIRMA(cada), 0)
    return encontradas


def procesos_hijos(pid: int) -> set[int]:
    salida = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         f"Get-CimInstance Win32_Process | Where-Object {{ $_.ParentProcessId -eq {pid} }} | ForEach-Object {{ $_.ProcessId }}"],
        capture_output=True, text=True,
    ).stdout
    return {int(x) for x in salida.split() if x.strip().isdigit()}


def esperar_ventana(pids: Callable, segundos: float = 15) -> int:
    fin = time.time() + segundos
    while time.time() < fin:
        for pid in pids():
            hwnds = ventanas_de(pid)
            principales = [h for h in hwnds if not user32.GetWindow(h, 4)]  # sin dueña: no un globito
            if principales:
                return principales[0]
        time.sleep(0.3)
    return 0


def mirar(hwnd: int, nombre: str) -> None:
    """Lo mismo que hace el asistente, con esa ventana como 'la de adelante'."""
    original = mod_elementos.ventana_de_adelante
    mod_elementos.ventana_de_adelante = lambda propio: hwnd
    try:
        ancho, alto = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        escala = Escala(ancho, alto, ancho, alto)
        vistos = []
        for _ in range(4):  # el navegador arma su árbol de accesibilidad recién cuando se le pregunta
            vistos = mod_elementos.leer_pantalla(escala, tiempo_limite=3)
            if any(e.tipo == "campo" for e in vistos) or nombre.startswith("qt"):
                break
            time.sleep(1)
        ventana = plata.leer_ventana_de_adelante()
        direccion = plata.leer_direccion(hwnd) if ventana and plata.es_navegador(ventana) else None
        inicio = time.perf_counter()
        veredicto = plata.Guardia().mirar(vistos)
        demora = time.perf_counter() - inicio
        clicador = ClicadorDeMentira()
        ejecutor = Ejecutor(Programas(leer_catalogo=list, listar=list, navegador=lambda: ("", "")), clicador=clicador)
        informe = ejecutor.ejecutar([Accion("clic", "#1")], vistos, escala)
        print(f"== {nombre}")
        print(f"   programa: {Path(ventana.exe).name if ventana else '?'} | título: {ventana.titulo if ventana else '?'}")
        print(f"   dirección leída: {direccion!r}")
        r = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        # Solo los de la ventana de prueba (no los de la barra de tareas del dueño).
        propios = [f"{e.tipo} '{e.nombre}'" for e in vistos if r.left <= e.x < r.right and r.top <= e.y < r.bottom][:12]
        print(f"   elementos de la ventana: {'; '.join(propios)}")
        print(f"   plata: {veredicto.es_plata} ({veredicto.motivo or 'nada'}) en {demora:.2f} s")
        campos = [f"{e.tipo} '{e.nombre}'" for e in vistos if e.tipo in ("campo", "botón") and e.nombre in (
            "Número de tarjeta", "Código de seguridad", "Pagar")]
        print(f"   de la página: {'; '.join(campos) or '(nada)'}; solo por los elementos: "
              f"{plata.motivo_de_elementos(vistos, True) or 'nada'}")
        print(f"   clic #1 -> {informe.hechas[0].resultado}; el clicador lo recibió: {bool(clicador.pedidos)}")
    finally:
        mod_elementos.ventana_de_adelante = original


def cerrar(pid: int) -> None:
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True)


def probar_qt() -> None:
    for caso in ("banco", "tienda", "nota", "comun"):
        proceso = subprocess.Popen([sys.executable, "-c", VENTANA_QT, caso], stdout=subprocess.PIPE, text=True)
        try:
            proceso.stdout.readline()
            hwnd = esperar_ventana(lambda: [proceso.pid, *procesos_hijos(proceso.pid)])  # el python del venv es un lanzador
            time.sleep(0.5)
            mirar(hwnd, f"qt {caso}")
        finally:
            cerrar(proceso.pid)


from typing import Callable  # noqa: E402


def probar_navegadores() -> None:
    carpeta = Path(tempfile.mkdtemp(prefix="gauchada-t16-web-"))
    (carpeta / "checkout").mkdir()
    (carpeta / "checkout" / "pago.html").write_text(PAGINA_PAGO, encoding="utf-8")
    (carpeta / "noticias.html").write_text(PAGINA_COMUN, encoding="utf-8")

    class Silencioso(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Silencioso, directory=str(carpeta)))
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    puerto = servidor.server_address[1]
    navegadores = [
        ("edge", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        ("chrome", r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    ]
    try:
        for nombre, exe in navegadores:
            if not Path(exe).exists():
                print(f"== {nombre}: no está instalado")
                continue
            for pagina in ("checkout/pago.html", "noticias.html"):
                perfil = Path(tempfile.mkdtemp(prefix=f"gauchada-t16-{nombre}-"))
                proceso = subprocess.Popen([
                    exe, f"--user-data-dir={perfil}", "--no-first-run", "--no-default-browser-check",
                    "--disable-sync", "--disable-extensions", "--new-window",
                    *(["--force-renderer-accessibility"] if "--accesibilidad" in sys.argv else []), f"http://127.0.0.1:{puerto}/{pagina}",
                ])
                try:
                    hwnd = esperar_ventana(lambda: [proceso.pid, *procesos_hijos(proceso.pid)], 20)
                    if not hwnd:
                        print(f"== {nombre} {pagina}: no apareció la ventana")
                        continue
                    time.sleep(2.5)
                    mirar(hwnd, f"{nombre} {pagina}")
                finally:
                    cerrar(proceso.pid)
                    time.sleep(1.5)
                    shutil.rmtree(perfil, ignore_errors=True)
    finally:
        servidor.shutdown()
        shutil.rmtree(carpeta, ignore_errors=True)


def main() -> None:
    real = plata.leer_ventana_de_adelante()
    print(f"Ventana de adelante real ahora: se pudo leer = {real is not None} (no se muestra cuál)")
    probar_qt()
    if "--navegador" in sys.argv:
        probar_navegadores()


if __name__ == "__main__":
    main()
