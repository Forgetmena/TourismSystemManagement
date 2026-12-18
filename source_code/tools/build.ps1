$ErrorActionPreference = 'Stop'
$workspace = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
Set-Location -LiteralPath $workspace
$staticPath = Join-Path $workspace 'source_code/static'
$mapsPath = Join-Path $workspace 'source_code/maps'
python -m PyInstaller --noconfirm --onefile --name run --distpath _build/exe --workpath _build/pyinstaller --specpath _build --add-data "$staticPath;static" --add-data "$mapsPath;maps" --exclude-module numpy --exclude-module matplotlib --exclude-module pandas --exclude-module tkinter --exclude-module IPython --exclude-module PyQt5 --exclude-module PySide6 --exclude-module torch --exclude-module scipy --exclude-module cv2 source_code/app.py
if ($LASTEXITCODE -ne 0) { throw 'Executable build failed' }
Write-Host 'Executable: _build/exe/run.exe'
