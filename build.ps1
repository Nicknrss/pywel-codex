# Builds dist\PywelCodex\PywelCodex.exe with PyInstaller (Windows).
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
.\.venv\Scripts\python -m pip install -q pyinstaller
.\.venv\Scripts\python -m PyInstaller --noconfirm --clean --windowed --name PywelCodex `
  --icon pywel_codex\web\icon.ico `
  --add-data "pywel_codex\web;web" --add-data "pywel_codex\guides;guides" `
  --collect-submodules webview `
  run_pywel.py
Write-Host "Pronto: dist\PywelCodex\PywelCodex.exe"
