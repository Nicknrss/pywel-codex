# Builds the Windows app and its installer:
#   dist\PywelCodex\PywelCodex.exe             (the app folder)
#   dist\PywelCodex-Setup.exe                 (the installer that goes on the GitHub release, always this name)
$ErrorActionPreference = 'Continue'  # native tools print warnings on stderr; failures are checked by exit code
Set-Location $PSScriptRoot
$py = '.\.venv\Scripts\python'
& $py -m pip install -q pyinstaller
$ver = (& $py -c "import pywel_codex; print(pywel_codex.__version__)").Trim()

# 1. the app
& $py -m PyInstaller --noconfirm --clean --windowed --name PywelCodex `
  --icon pywel_codex\web\icon.ico `
  --add-data "pywel_codex\web;web" --add-data "pywel_codex\guides;guides" `
  --collect-submodules webview `
  run_pywel.py
if ($LASTEXITCODE) { throw "PyInstaller (app) falhou" }

# 2. payload for the installer
$payload = 'build\payload.zip'
if (Test-Path $payload) { Remove-Item $payload }
Compress-Archive -Path 'dist\PywelCodex\*' -DestinationPath $payload -CompressionLevel Optimal

# 3. the installer (one file)
& $py -m PyInstaller --noconfirm --clean --onefile --windowed --name PywelCodex-Setup `
  --icon pywel_codex\web\icon.ico `
  --add-data "$payload;." --add-data "pywel_codex\web\icon.ico;." --add-data "pywel_codex\web\icon.png;." `
  --paths . installer\setup_main.py
if ($LASTEXITCODE) { throw "PyInstaller (instalador) falhou" }
Write-Host "Pronto: dist\PywelCodex\PywelCodex.exe e dist\PywelCodex-Setup.exe (versão $ver)"

