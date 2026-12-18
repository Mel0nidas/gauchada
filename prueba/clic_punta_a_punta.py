"""Prueba real de T12: clics de verdad, solo sobre ventanas que abre esta prueba.

Activa GAUCHADA_CLIC=1 solo dentro de este proceso. Abre una ventana Qt chica en otro
proceso (`ventana_de_prueba.py`, que anota cada clic que recibe) y, con `--bloc`, un
Bloc de notas. Usa las piezas de verdad: la capa con el cursor propio, el freno de T11,
la lectura de elementos de T06 y el clic por SendInput. Cierra solo lo que abrió (por PID).

Clics reales: uno, doble, derecho y coordenadas en la ventana de prueba (4), y el menú
del Bloc de notas con `--bloc` (1). Las pruebas de ventana movida, mouse agarrado y
ventana del asistente encima no deben tocar nada.

    python prueba\\clic_punta_a_punta.py [--bloc] [--seco]

Con --seco hace todo menos el clic (para probar sin tocar nada).

No toques el mouse mientras corre (si lo tocás, el freno corta: es lo esperado).
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

os.environ["GAUCHADA_CLIC"] = "1"  # solo en esta prueba

from PySide6.QtCore import QObject, Qt, QTimer, Signal  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from gauchada import _ventanas_windows  # noqa: E402
from gauchada.acciones import Accion, Ejecutor  # noqa: E402
from gauchada.capa import Capa  # noqa: E402
from gauchada.clic import Clicador, SistemaWindows  # noqa: E402
from gauchada.elementos import leer_pantalla  # noqa: E402
from gauchada.freno import Freno  # noqa: E402
from gauchada.marcas import Escala  # noqa: E402
from gauchada.programas import Programas, armar_catalogo  # noqa: E402

user32 = ctypes.windll.user32
AQUI = Path(__file__).parent


class Puente(QObject):
    cursor = Signal(object, bool)
    cubrir = Signal(object)
    fin = Signal()


def escala_actual() -> Escala:
    w, h = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    return Escala(w, h, w, h)  # captura sin achicar: píxeles de la captura = físicos


def ventanas_de(pid: int) -> list[int]:
    encontradas = []
    FIRMA = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cada(hwnd, _):
        p = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd):
            encontradas.append(hwnd)
        return True

    user32.EnumWindows(FIRMA(cada), 0)
    return encontradas


def pid_de(hwnd: int) -> int:
    p = wintypes.DWORD()
    user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(p))
    return p.value


def rect_de(hwnd: int) -> tuple[int, int, int, int]:
    r = wintypes.RECT()
    user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def main() -> None:
    con_bloc = "--bloc" in sys.argv
    # --solo 1,2: hace solo esas pruebas (para no gastar clics de más).
    solo = set(sys.argv[sys.argv.index("--solo") + 1].split(",")) if "--solo" in sys.argv else set()
    if "--seco" in sys.argv:  # todo igual, pero el clic no se manda a Windows
        SistemaWindows.tocar = lambda self, x, y, tipo: print(f"(seco) tocaría {tipo} en {x},{y}")
    app = QApplication(sys.argv)
    capa = Capa()
    capa.preparar()
    puente = Puente()
    puente.cursor.connect(capa.mostrar_cursor)
    tapa = QLabel("Ventana del asistente (prueba)")
    tapa.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
    tapa.setAttribute(Qt.WA_ShowWithoutActivating)
    tapa.setStyleSheet("background: #0b3d91; color: white; font-size: 14pt;")

    def cubrir(rect):
        if rect is None:
            tapa.hide()
            return
        ratio = app.primaryScreen().devicePixelRatio()
        x, y, w, h = (v / ratio for v in rect)
        tapa.setGeometry(int(x), int(y), int(w), int(h))
        tapa.show()

    puente.cubrir.connect(cubrir)
    puente.fin.connect(app.quit)

    prueba = subprocess.Popen(
        [sys.executable, str(AQUI / "ventana_de_prueba.py")], stdout=subprocess.PIPE, text=True, encoding="utf-8"
    )
    eventos: list[str] = []
    threading.Thread(target=lambda: [eventos.append(l.strip()) for l in prueba.stdout], daemon=True).start()
    resumen: list[str] = []
    reales = [0]

    def trabajar() -> None:
        bloc_pid = None
        try:
            fin = time.monotonic() + 15
            while not any(e.startswith("lista") for e in eventos) and time.monotonic() < fin:
                time.sleep(0.1)
            time.sleep(0.8)
            pid_prueba = int(next(e for e in eventos if e.startswith("lista")).split()[1])
            hwnd = ventanas_de(pid_prueba)[0]
            freno = Freno()
            c = Clicador(propio=freno.accion_propia, frenar=freno.frenar)
            programas = Programas(leer_catalogo=lambda: armar_catalogo([], []), listar=lambda: [], navegador=lambda: ("", ""), existe=lambda h: False)
            numero = [0]

            def intentar(titulo, tipo, nombre=None, coordenadas=False, gancho=None, ventana=None, espera=None, real=True):
                if solo and titulo.split()[0] not in solo:
                    return None
                ventana = ventana or hwnd
                adelante = _ventanas_windows.traer_adelante(ventana)
                time.sleep(0.5)
                numero[0] += 1
                freno.empezar(numero[0], titulo)
                freno.atender_hilo(numero[0])
                escala = escala_actual()
                elementos = leer_pantalla(escala)
                izq, arr, der, aba = rect_de(ventana)
                if callable(nombre):
                    candidatos = [e for e in elementos if nombre(e)]
                else:
                    candidatos = [e for e in elementos if e.nombre == nombre]
                candidatos = [e for e in candidatos if izq <= e.x < der and arr <= e.y < aba]
                if not candidatos:
                    resumen.append(f"{titulo}: NO ENCONTRÉ el elemento (adelante={adelante}, {len(elementos)} elementos)")
                    return None
                e = candidatos[0]
                objetivo = f"{e.x + e.ancho // 2 + 3} {e.y + e.alto // 2}" if coordenadas else f"#{e.numero}"
                pasos = [0]

                def dibujar(punto, tocando):
                    puente.cursor.emit(punto, tocando)
                    if punto is not None and not tocando:
                        pasos[0] += 1
                        if gancho is not None:
                            gancho(pasos[0], e)

                c.dibujar = dibujar
                antes = len(eventos)
                t0 = time.monotonic()
                informe = Ejecutor(programas, puede_seguir=freno.puede_seguir, clicador=c).ejecutar(
                    [Accion(tipo, objetivo)], elementos, escala
                )
                hecha = informe.hechas[-1]
                if hecha.resultado == "clic":
                    reales[0] += 1
                time.sleep(espera or 0.6)
                nuevos = eventos[antes:]
                resumen.append(
                    f"{titulo}: {tipo} {objetivo} ({e.tipo} {e.nombre!r}) -> {hecha.resultado} {hecha.detalle!r}; "
                    f"eventos={nuevos}; {time.monotonic() - t0:.1f} s; tramos={pasos[0]}"
                )
                return hecha

            intentar("1 clic", "clic", "Boton uno")
            intentar("2 doble", "doble", "Item doble")
            intentar("3 derecho", "derecho", "Boton derecho")

            def mover(paso, e):
                if paso == 10:
                    x, y, _, _ = rect_de(hwnd)
                    user32.SetWindowPos(wintypes.HWND(hwnd), None, x + 250, y + 60, 0, 0, 0x0001 | 0x0004 | 0x0010)

            intentar("4 ventana movida en el viaje", "clic", "Boton uno", gancho=mover)
            x, y, _, _ = rect_de(hwnd)
            user32.SetWindowPos(wintypes.HWND(hwnd), None, x - 250, y - 60, 0, 0, 0x0001 | 0x0004 | 0x0010)

            def agarrar(paso, e):
                if paso == 10:
                    p = wintypes.POINT()
                    user32.GetCursorPos(ctypes.byref(p))
                    agarrado.append((p.x, p.y))
                    user32.SetCursorPos(p.x + 40, p.y + 25)  # como si la persona moviera el mouse

            agarrado: list[tuple[int, int]] = []
            intentar("5 mouse agarrado en el viaje", "clic", "Boton uno", gancho=agarrar)
            if agarrado:
                user32.SetCursorPos(*agarrado[0])  # el mouse vuelve a donde lo había dejado la persona

            def tapar(paso, e):
                if paso == 2:
                    puente.cubrir.emit((e.x - 10, e.y - 10, e.ancho + 20, e.alto + 20))

            intentar("6 ventana del asistente encima", "clic", "Boton uno", gancho=tapar)
            puente.cubrir.emit(None)
            time.sleep(0.3)
            intentar("7 coordenadas", "clic", "Boton uno", coordenadas=True)
            prueba.terminate()
            prueba.wait(5)

            if con_bloc and (not solo or "8" in solo):
                antes_bloc = {pid_de(h) for h in _ventanas_de_bloc()}
                subprocess.Popen(["notepad.exe"])
                fin = time.monotonic() + 10
                ventana = None
                while time.monotonic() < fin and ventana is None:
                    time.sleep(0.3)
                    nuevas = [h for h in _ventanas_de_bloc() if pid_de(h) not in antes_bloc]
                    ventana = nuevas[0] if nuevas else None
                if ventana is None:
                    resumen.append("8 Bloc de notas: no apareció la ventana")
                else:
                    bloc_pid = pid_de(ventana)
                    time.sleep(1.0)
                    menus_antes = []

                    def primer_menu(e):
                        return e.tipo == "menú"

                    escala = escala_actual()
                    menus_antes = [e for e in leer_pantalla(escala) if e.tipo == "menú"]
                    hecha = intentar("8 menú del Bloc de notas", "clic", primer_menu, ventana=ventana, espera=1.0)
                    menus_despues = [e for e in leer_pantalla(escala) if e.tipo == "menú"]
                    resumen.append(f"   menús antes {len(menus_antes)}, después {len(menus_despues)} (si aumentan: se abrió el menú)")
                    if hecha is not None and hecha.resultado == "clic":
                        user32.keybd_event(0x1B, 0, 0, 0)  # Escape: cierra el menú sin elegir nada
                        user32.keybd_event(0x1B, 0, 2, 0)
                        time.sleep(0.5)
        except Exception as e:  # noqa: BLE001
            import traceback

            resumen.append("ERROR " + "".join(traceback.format_exception(e)))
        finally:
            if prueba.poll() is None:
                prueba.terminate()
            if bloc_pid:
                try:
                    os.kill(bloc_pid, 15)
                    resumen.append(f"   Bloc de notas cerrado (PID {bloc_pid})")
                except OSError as e:
                    resumen.append(f"   no se pudo cerrar el Bloc de notas: {e}")
            puente.fin.emit()

    QTimer.singleShot(300, lambda: threading.Thread(target=trabajar, daemon=True).start())
    app.exec()
    print("\n".join(resumen))
    print(f"Clics reales hechos: {reales[0]}")


def _ventanas_de_bloc() -> list[int]:
    """Ventanas visibles del Bloc de notas (por el nombre del ejecutable, no del título)."""
    salida = []
    FIRMA = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cada(hwnd, _):
        if not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, 4):  # sin dueño
            return True
        exe, _ruta = _ventanas_windows._datos_del_proceso(pid_de(hwnd))
        if exe.lower().endswith("\\notepad.exe") and not _ventanas_windows._encubierta(hwnd):
            salida.append(hwnd)
        return True

    user32.EnumWindows(FIRMA(cada), 0)
    return salida


if __name__ == "__main__":
    main()
