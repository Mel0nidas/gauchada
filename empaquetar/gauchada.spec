# Arma el descargable de Windows: una carpeta con Gauchada.exe (sin consola) y
# Gauchada-consola.exe (con consola, para --bajar-voz, --instalar-inicio y --quitar-inicio).
#   .venv\Scripts\python.exe -m PyInstaller empaquetar\gauchada.spec --noconfirm
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

raiz = Path(SPECPATH).parent
datos = collect_data_files("gauchada", includes=["*.txt"])
binarios = collect_dynamic_libs("sherpa_onnx") + collect_dynamic_libs("sounddevice")
datos += collect_data_files("sounddevice") + collect_data_files("_sounddevice_data")
ocultos = collect_submodules("gauchada") + ["comtypes.stream", "sherpa_onnx", "sounddevice"]
# Lo de Qt que Gauchada no usa: el descargable pesa mucho menos.
fuera = [
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick", "PySide6.QtQml",
    "PySide6.QtQuick", "PySide6.QtQuick3D", "PySide6.Qt3DCore", "PySide6.QtMultimedia", "PySide6.QtPdf",
    "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtDesigner", "PySide6.QtSql", "PySide6.QtTest",
    "PySide6.QtBluetooth", "PySide6.QtNfc", "PySide6.QtPositioning", "PySide6.QtSensors", "PySide6.QtSerialPort",
    "tkinter", "pytest", "matplotlib",
]

a = Analysis(
    [str(raiz / "empaquetar" / "arrancar.py")],
    pathex=[str(raiz / "src")],
    binaries=binarios,
    datas=datos,
    hiddenimports=ocultos,
    excludes=fuera,
    noarchive=False,
)
pyz = PYZ(a.pure)
comun = dict(exclude_binaries=True, bootloader_ignore_signals=False, strip=False, upx=False)
ventana = EXE(pyz, a.scripts, [], name="Gauchada", console=False, **comun)
consola = EXE(pyz, a.scripts, [], name="Gauchada-consola", console=True, **comun)
COLLECT(ventana, consola, a.binaries, a.datas, strip=False, upx=False, name="Gauchada")
