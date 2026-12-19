# Arma el descargable: dist\Gauchada\ y dist\Gauchada-<version>-windows.zip
# Uso, desde la raíz del proyecto:  powershell -ExecutionPolicy Bypass -File empaquetar\armar.ps1
$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz
$python = Join-Path $raiz '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { $python = 'python' }
& $python -m pip install --quiet 'pyinstaller>=6.10'
& $python -m PyInstaller empaquetar\gauchada.spec --noconfirm --distpath dist --workpath build
if ($LASTEXITCODE -ne 0) { throw 'No se pudo armar el ejecutable.' }
$version = (& $python -c "import tomllib,sys; print(tomllib.load(open('pyproject.toml','rb'))['project']['version'])").Trim()
Copy-Item LICENSE, README.md -Destination dist\Gauchada
$zip = "dist\Gauchada-$version-windows.zip"
if (Test-Path $zip) { Remove-Item $zip }
Compress-Archive -Path dist\Gauchada -DestinationPath $zip
Write-Output "Listo: $zip"
