"""Prueba real de T13: escribir, bajar, subir y atajos de verdad, solo en ventanas de esta prueba.

Activa GAUCHADA_CLIC=1 solo dentro de este proceso. Abre:
- una ventana Qt chica en otro proceso (`ventana_de_escritura.py`, anota lo que recibe
  cada campo y si le llega un Enter, Tab o Escape);
- con `--web`, un Chrome con un perfil temporal propio y sin extensiones, en modo
  aplicación, con `pagina_de_escritura.html` (no manda nada a ningún lado).
Usa las piezas de verdad: el ejecutor, el clic de T12 con el cursor propio en la capa, el
freno de T11, la lectura de elementos de T06 y el teclado por SendInput. Cierra solo lo
que abrió (por PID). No usa el portapapeles.

    python prueba\\escribir_punta_a_punta.py [--web] [--seco] [--solo 1,2]

Escrituras reales: 3 en la ventana Qt (una cortada por el freno) y 2 en Chrome con --web.
Atajos reales: deshacer en la ventana Qt y cerrar pestaña en Chrome (cierra la ventana de
la prueba). Con --seco hace todo menos mandar teclas, ruedita y clics.

No toques el mouse ni el teclado mientras corre (si los tocás, el freno corta: es lo esperado).
"""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from ctypes import wintypes
from pathlib import Path

os.environ["GAUCHADA_CLIC"] = "1"  # solo en esta prueba

from PySide6.QtCore import QObject, QTimer, Signal  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from gauchada import _ventanas_windows  # noqa: E402
from gauchada.acciones import Accion, Ejecutor  # noqa: E402
from gauchada.capa import Capa  # noqa: E402
from gauchada.clic import Clicador, SistemaWindows  # noqa: E402
from gauchada.elementos import leer_pantalla  # noqa: E402
from gauchada.escribir import Escritor, TecladoWindows  # noqa: E402
from gauchada.freno import Freno  # noqa: E402
from gauchada.marcas import Escala  # noqa: E402
from gauchada.programas import Programas, armar_catalogo  # noqa: E402

user32 = ctypes.windll.user32
AQUI = Path(__file__).parent
CHROME = Path(os.environ.get("ProgramFiles", "C:\\Program Files")) / "Google" / "Chrome" / "Application" / "chrome.exe"


class Puente(QObject):
    cursor = Signal(object, bool)
    fin = Signal()


def escala_actual() -> Escala:
    w, h = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    return Escala(w, h, w, h)


def ventanas_de(pid: int) -> list[int]:
    encontradas = []
    FIRMA = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cada(hwnd, _):
        p = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd) and not user32.GetWindow(hwnd, 4):
            encontradas.append(hwnd)
        return True

    user32.EnumWindows(FIRMA(cada), 0)
    return encontradas


def titulo(hwnd: int) -> str:
    b = ctypes.create_unicode_buffer(300)
    user32.GetWindowTextW(wintypes.HWND(hwnd), b, 300)
    return b.value


def rect_de(hwnd: int) -> tuple[int, int, int, int]:
    r = wintypes.RECT()
    user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    con_web = "--web" in sys.argv
    solo = set(sys.argv[sys.argv.index("--solo") + 1].split(",")) if "--solo" in sys.argv else set()
    if "--seco" in sys.argv:
        SistemaWindows.tocar = lambda self, x, y, tipo: print(f"(seco) tocaría {tipo} en {x},{y}")
        TecladoWindows.escribir = lambda self, texto, pausa: print(f"(seco) escribiría {len(texto)} letras")
        TecladoWindows.teclas = lambda self, teclas: print(f"(seco) apretaría {teclas}")
        TecladoWindows.rueda = lambda self, x, y, toques: print(f"(seco) ruedita {toques} en {x},{y}")
    app = QApplication(sys.argv)
    capa = Capa()
    capa.preparar()
    puente = Puente()
    puente.cursor.connect(capa.mostrar_cursor)
    puente.fin.connect(app.quit)

    prueba = subprocess.Popen(
        [sys.executable, str(AQUI / "ventana_de_escritura.py")], stdout=subprocess.PIPE, text=True, encoding="utf-8"
    )
    eventos: list[str] = []
    threading.Thread(target=lambda: [eventos.append(l.rstrip("\n")) for l in prueba.stdout], daemon=True).start()
    resumen: list[str] = []
    cuenta = {"escrituras": 0, "atajos": 0}

    def trabajar() -> None:
        chrome = None
        perfil = None
        try:
            fin = time.monotonic() + 15
            while not any(e.startswith("lista") for e in eventos) and time.monotonic() < fin:
                time.sleep(0.1)
            time.sleep(0.8)
            pid_prueba = int(next(e for e in eventos if e.startswith("lista")).split()[1])
            hwnd = ventanas_de(pid_prueba)[0]
            from gauchada.freno import VigiaDelMouse, leer_windows

            lecturas: list = []

            def leer_y_anotar():
                lectura = leer_windows()
                lecturas.append(lectura)
                del lecturas[:-3]
                return lectura

            vigia = VigiaDelMouse(leer_y_anotar)
            freno = Freno(vigia)
            c = Clicador(propio=freno.accion_propia, frenar=freno.frenar, dibujar=puente.cursor.emit)
            escritor = Escritor(clicador=c)
            programas = Programas(leer_catalogo=lambda: armar_catalogo([], []), listar=lambda: [], navegador=lambda: ("", ""), existe=lambda h: False)
            numero = [0]

            def intentar(titulo_prueba, accion: Accion, nombre=None, ventana=None, gancho=None, espera=0.8):
                if solo and titulo_prueba.split()[0] not in solo:
                    return None
                ventana = ventana or hwnd
                _ventanas_windows.traer_adelante(ventana)
                time.sleep(0.6)
                numero[0] += 1
                freno.empezar(numero[0], titulo_prueba)
                freno.atender_hilo(numero[0])
                escala = escala_actual()
                elementos = leer_pantalla(escala)
                if nombre is not None:
                    izq, arr, der, aba = rect_de(ventana)
                    candidatos = [e for e in elementos if e.nombre == nombre and izq <= e.x < der and arr <= e.y < aba]
                    if not candidatos:  # Chrome arma sus elementos recién cuando alguien los pide
                        time.sleep(1.5)
                        elementos = leer_pantalla(escala)
                        candidatos = [e for e in elementos if e.nombre == nombre and izq <= e.x < der and arr <= e.y < aba]
                    if not candidatos:
                        adentro = [(e.tipo, e.nombre) for e in elementos if izq <= e.x < der and arr <= e.y < aba]
                        resumen.append(
                            f"{titulo_prueba}: NO ENCONTRÉ {nombre!r} ({len(elementos)} elementos; "
                            f"adelante={titulo(user32.GetForegroundWindow())!r}; en la ventana: {adentro[:8]})"
                        )
                        return None
                    accion = Accion(accion.tipo, f"#{candidatos[0].numero}", accion.texto)
                puede = freno.puede_seguir
                if gancho is not None:
                    def puede():  # noqa: F811
                        gancho()
                        return freno.puede_seguir()
                ejecutor = Ejecutor(programas, puede_seguir=puede, clicador=c, escritor=escritor)
                antes = len(eventos)
                t0 = time.monotonic()
                informe = ejecutor.ejecutar([accion], elementos, escala)
                hecha = informe.hechas[-1]
                if hecha.resultado in ("escrito", "frenado", "cortado") and accion.tipo == "escribir":
                    cuenta["escrituras"] += 1 if "escribió 0 " not in hecha.detalle else 0
                if hecha.resultado == "atajo":
                    cuenta["atajos"] += 1
                time.sleep(espera)
                resumen.append(
                    f"{titulo_prueba}: {accion.tipo} {accion.objetivo} -> {hecha.resultado} {hecha.detalle!r}; "
                    f"mensaje={informe.mensaje_de_error!r}; {time.monotonic() - t0:.1f} s"
                )
                resumen.append(f"   la ventana recibió: {eventos[antes:][-3:]}")
                if hecha.resultado == "frenado":
                    base = vigia._base
                    resumen.append(f"   freno: {freno.motivo}; base={base}; últimas lecturas={lecturas}")
                return hecha

            texto1 = "Hola Juan, llegó en diez minutos ¿sí? Ñandú 😀"
            intentar("1 escribir en un campo", Accion("escribir", "", texto1), "Campo nombre")
            ultimo = [e for e in eventos if e.startswith("campo ")]
            resumen.append(f"   igual al pedido: {bool(ultimo) and ultimo[-1] == 'campo ' + repr(texto1)}")

            intentar("2 escribir con saltos de línea", Accion("escribir", "", "Primera línea\nSegunda\tlínea"), "Area notas")
            resumen.append(f"   Enter o Tab recibidos: {[e for e in eventos if e.startswith('tecla')]}")

            intentar("3 campo de contraseña", Accion("escribir", "", "no se escribe"), "Campo clave")
            resumen.append(f"   la clave recibió: {[e for e in eventos if e.startswith('clave')]}")

            intentar("4 atajo deshacer", Accion("atajo", "ctrl+z"))
            intentar("5 atajo enter (se rechaza)", Accion("atajo", "enter"))
            resumen.append(f"   Enter o Tab recibidos: {[e for e in eventos if e.startswith('tecla')]}")

            movido: list[tuple[int, int]] = []

            desde = [0]

            def agarrar_mouse():
                if not desde[0]:
                    desde[0] = len(eventos)
                campos = [e for e in eventos[desde[0]:] if e.startswith("campo ")]
                if not movido and len(campos) >= 8:  # ya escribió unas 8 letras
                    p = wintypes.POINT()
                    user32.GetCursorPos(ctypes.byref(p))
                    movido.append((p.x, p.y))
                    user32.SetCursorPos(p.x + 40, p.y + 25)  # como si la persona agarrara el mouse

            intentar("6 freno en el medio", Accion("escribir", "", " y esto es un texto largo que se corta en el medio"), "Campo nombre", gancho=agarrar_mouse)
            if movido:
                user32.SetCursorPos(*movido[0])
            prueba.terminate()
            prueba.wait(5)

            if con_web:
                perfil = tempfile.mkdtemp(prefix="gauchada-t13-chrome-")
                pagina = (AQUI / "pagina_de_escritura.html").resolve().as_uri()
                chrome = subprocess.Popen(
                    [
                        str(CHROME), f"--user-data-dir={perfil}", "--no-first-run", "--no-default-browser-check",
                        "--disable-extensions", "--disable-sync", "--guest", "--disable-features=Translate", "--window-size=900,800", f"--app={pagina}",
                    ]
                )
                fin = time.monotonic() + 15
                web = None
                while web is None and time.monotonic() < fin:
                    time.sleep(0.5)
                    web = next((h for h in ventanas_de(chrome.pid) if "Gauchada prueba" in titulo(h)), None)
                if web is None:
                    resumen.append("web: no apareció la ventana de Chrome")
                    return
                time.sleep(1.0)
                texto7 = "Buenos días, ¿cómo andás? 10 €"
                intentar("7 escribir en un campo web", Accion("escribir", "", texto7), "Campo web", ventana=web)
                resumen.append(f"   título: {titulo(web)!r}; igual al pedido: {titulo(web).endswith('campo: ' + texto7)}")
                intentar("8 escribir en un mensaje web", Accion("escribir", "", "Hola Juan, llego en diez minutos"), "Mensaje web", ventana=web)
                resumen.append(f"   título: {titulo(web)!r}")
                intentar("9 bajar", Accion("bajar", ""), ventana=web, espera=1.0)
                resumen.append(f"   título: {titulo(web)!r}")
                intentar("10 subir", Accion("subir", ""), ventana=web, espera=1.0)
                resumen.append(f"   título: {titulo(web)!r}")
                intentar("11 cerrar pestaña", Accion("atajo", "ctrl+w"), ventana=web, espera=1.5)
                resumen.append(f"   ¿sigue la ventana de Chrome?: {bool(user32.IsWindow(wintypes.HWND(web)) and user32.IsWindowVisible(wintypes.HWND(web)))}")
        except Exception as e:  # noqa: BLE001
            import traceback

            resumen.append("ERROR " + "".join(traceback.format_exception(e)))
        finally:
            if prueba.poll() is None:
                prueba.terminate()
            if chrome is not None:
                subprocess.run(["taskkill", "/PID", str(chrome.pid), "/T", "/F"], capture_output=True)
                time.sleep(1.0)
            if perfil:
                shutil.rmtree(perfil, ignore_errors=True)
            puente.fin.emit()

    QTimer.singleShot(300, lambda: threading.Thread(target=trabajar, daemon=True).start())
    app.exec()
    print("\n".join(resumen))
    print(f"Escrituras reales: {cuenta['escrituras']}; atajos reales: {cuenta['atajos']}")


if __name__ == "__main__":
    main()
