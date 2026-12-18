"""T23 (revisión de seguridad): qué ve el lector de elementos en una página de chat en Chrome.

Solo LEE. No hace clics ni escribe. Abre un Chrome con perfil temporal propio contra una
página de 127.0.0.1 que imita un chat web (WhatsApp Web / Gmail): un campo de mensaje, un
botón "Enviar" hecho con <button>, un ícono de enviar hecho con un <span> clickeable sin
rol (como hacen muchas páginas) y un botón de llamar con role=button.

Para cada lectura muestra qué elementos de la página aparecen y, para el punto del ícono
<span>, qué elemento resuelve `clic.debajo` y si `confirmacion.necesita` pediría el Sí.
Cierra Chrome por PID y borra el perfil y la carpeta.

Uso: .venv\\Scripts\\python prueba\\revision_chrome_elementos.py [--sin-despertar]
"""

from __future__ import annotations

import ctypes
import functools
import http.server
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from ctypes import wintypes
from pathlib import Path

from gauchada import confirmacion, contrasenas, elementos as mod_elementos
from gauchada.acciones import Accion
from gauchada.clic import debajo
from gauchada.marcas import Escala

user32 = ctypes.windll.user32
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

PAGINA = """<!doctype html><html lang="es"><head><meta charset="utf-8"><title>WhatsApp</title>
<style>body{margin:0;font:18px sans-serif}#chat{position:absolute;left:0;top:0;right:0;bottom:80px;background:#eee}
#barra{position:absolute;left:0;right:0;bottom:0;height:80px;background:#ddd}
#msg{position:absolute;left:20px;top:15px;width:500px;height:50px;background:#fff}
#icono{position:absolute;left:560px;top:15px;width:50px;height:50px;background:#0a0;cursor:pointer}
#boton{position:absolute;left:640px;top:15px;width:90px;height:50px}
#llamar{position:absolute;right:20px;top:10px;width:60px;height:40px;background:#08f}</style></head>
<body><div id="chat"><div id="llamar" role="button" aria-label="Llamada de voz"></div>
<p style="margin:80px 20px">Juan Pérez: ¿me mandás el presupuesto?</p></div>
<div id="barra"><div id="msg" contenteditable="true" role="textbox" aria-label="Escribe un mensaje"></div>
<span id="icono" onclick="document.title='ENVIADO'"></span>
<button id="boton" aria-label="Enviar">Enviar</button></div></body></html>"""


# Un correo web con muchas filas (como Gmail) y la ventana de redactar al final del documento.
_FILAS = "".join(
    f'<div style="height:9px;overflow:hidden"><input type="checkbox" aria-label="Seleccionar {i}">'
    f'<a href="#" style="font-size:6px">Asunto {i}</a><button aria-label="Destacar {i}" style="font-size:5px">*</button>'
    f'<button aria-label="Marcar {i}" style="font-size:5px">m</button><button aria-label="Etiqueta {i}" style="font-size:5px">e</button></div>'
    for i in range(1, 61)
)
PAGINA_CORREO = f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Recibidos - Gmail</title></head>
<body style="margin:0">{_FILAS}
<div style="position:fixed;right:10px;bottom:10px;width:380px;height:220px;background:#fff;border:1px solid #888">
<input aria-label="Para" style="width:360px"><input aria-label="Asunto" style="width:360px">
<div contenteditable="true" role="textbox" aria-label="Cuerpo del mensaje" style="height:100px;border:1px solid #ccc"></div>
<div role="button" aria-label="Enviar" tabindex="0" style="position:absolute;left:10px;bottom:10px;width:90px;height:36px;background:#06c;color:#fff">Enviar</div>
</div></body></html>"""


def ventanas_de(pid: int) -> list[int]:
    encontradas: list[int] = []
    FIRMA = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cada(hwnd, _):
        p = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0 and not user32.GetWindow(hwnd, 4):
            encontradas.append(int(hwnd))
        return True

    user32.EnumWindows(FIRMA(cada), 0)
    return encontradas


def leer(hwnd: int, escala: Escala):
    original_adelante, original_barra = mod_elementos.ventana_de_adelante, mod_elementos.barra_de_tareas
    mod_elementos.ventana_de_adelante = lambda propio: hwnd  # solo la ventana de prueba
    mod_elementos.barra_de_tareas = lambda: 0  # nunca la barra de tareas del dueño
    try:
        return mod_elementos.leer_pantalla(escala, tiempo_limite=3)
    finally:
        mod_elementos.ventana_de_adelante, mod_elementos.barra_de_tareas = original_adelante, original_barra


def main() -> None:
    carpeta = Path(tempfile.mkdtemp(prefix="gauchada-t23-web-"))
    (carpeta / "chat.html").write_text(PAGINA, encoding="utf-8")
    (carpeta / "correo.html").write_text(PAGINA_CORREO, encoding="utf-8")
    pagina = "correo.html" if "--correo" in sys.argv else "chat.html"

    class Silencioso(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Silencioso, directory=str(carpeta)))
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    perfil = Path(tempfile.mkdtemp(prefix="gauchada-t23-chrome-"))
    proceso = subprocess.Popen([
        CHROME, f"--user-data-dir={perfil}", "--no-first-run", "--no-default-browser-check", "--disable-sync",
        "--disable-extensions", f"--app=http://127.0.0.1:{servidor.server_address[1]}/{pagina}",
        "--window-position=100,100", "--window-size=900,600",
    ])
    try:
        hwnd = 0
        fin = time.time() + 20
        while time.time() < fin and not hwnd:
            v = ventanas_de(proceso.pid)
            hwnd = v[0] if v else 0
            time.sleep(0.3)
        if not hwnd:
            print("no apareció la ventana")
            return
        time.sleep(2.5)
        ancho, alto = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        escala = Escala(ancho, alto, ancho, alto)
        r = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        for vuelta in range(int(next((a.split("=")[1] for a in sys.argv if a.startswith("--vueltas=")), "4"))):
            if vuelta == 1 and "--sin-despertar" not in sys.argv:
                # La captura real lee antes los campos de contraseña (eso "despierta" a Chromium) y
                # espera ESPERA_NAVEGADOR. Acá no se leen las ventanas del dueño: solo se espera.
                time.sleep(contrasenas.ESPERA_NAVEGADOR + 0.2)
            vistos = leer(hwnd, escala)
            print(f"== lectura {vuelta + 1}: {len(vistos)} elementos")
            if pagina == "correo.html":
                cr = wintypes.RECT()
                user32.GetClientRect(hwnd, ctypes.byref(cr))
                origen = wintypes.POINT(0, 0)
                user32.ClientToScreen(hwnd, ctypes.byref(origen))
                px = origen.x + cr.right - 10 - 380 + 1 + 10 + 45
                py = origen.y + cr.bottom - 10 - 1 - 10 - 18
                enviar = [e for e in vistos if e.nombre == "Enviar"]
                filas = [e for e in vistos if e.nombre.startswith(("Seleccionar", "Asunto ", "Destacar", "Marcar", "Etiqueta"))]
                el = debajo(vistos, px, py)
                nec = confirmacion.necesita(
                    Accion("clic", f"{px} {py}"), vistos, escala,
                    lambda: confirmacion.Ventana("chrome.exe", "Recibidos - Gmail - Google Chrome"),
                )
                print(f"   filas del correo en la lista: {len(filas)}; 'Enviar' en la lista: {bool(enviar)}; "
                      f"campos de redactar: {[e.nombre for e in vistos if e.nombre in ('Para', 'Asunto', 'Cuerpo del mensaje')]}")
                print(f"   punto del botón Enviar ({px - r.left},{py - r.top}): debajo -> "
                      f"{(el.tipo, el.nombre) if el else None}; pide confirmación: {nec is not None}")
                time.sleep(1)
                continue
            for e in vistos:
                print(f"   #{e.numero} {e.tipo} '{e.nombre}' en {e.x - r.left},{e.y - r.top} {e.ancho}x{e.alto}")
            # El ícono <span> de enviar: centro aproximado en pantalla (sin bordes de la ventana).
            cliente = wintypes.POINT(0, 0)
            user32.ClientToScreen(hwnd, ctypes.byref(cliente))
            px, py = cliente.x + 585, cliente.y + (600 - 80 - 40) + 40  # aproximado; se ajusta abajo
            # Mejor: el punto a la izquierda del botón "Enviar" si apareció.
            boton = next((e for e in vistos if e.nombre == "Enviar"), None)
            if boton is not None:
                px, py = boton.x - 55, boton.y + boton.alto // 2
            el = debajo(vistos, px, py)
            nec = confirmacion.necesita(
                Accion("clic", f"{px} {py}"), vistos, escala,
                lambda: confirmacion.Ventana("chrome.exe", "WhatsApp - Google Chrome"),
            )
            print(f"   punto del ícono span ({px - r.left},{py - r.top}): debajo -> "
                  f"{(el.tipo, el.nombre) if el else None}; pide confirmación: {nec is not None}"
                  f"{' (' + nec.motivo + ')' if nec else ''}")
            time.sleep(1)
    finally:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proceso.pid)], capture_output=True)
        time.sleep(1.5)
        servidor.shutdown()
        shutil.rmtree(perfil, ignore_errors=True)
        shutil.rmtree(carpeta, ignore_errors=True)


if __name__ == "__main__":
    main()


