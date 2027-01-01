# Builds the Windows app and its installer:
#   dist\PywelCodex\PywelCodex.exe             (the app folder)
#   dist\PywelCodex-Portable.zip             (the same app with no installer, also on the release, always this name)
#   dist\PywelCodex-Setup.exe                 (the installer that goes on the GitHub release, always this name)
$ErrorActionPreference = 'Continue'  # native tools print warnings on stderr; failures are checked by exit code
Set-Location $PSScriptRoot
$py = '.\.venv\Scripts\python'
& $py -m pip install -q pyinstaller
$ver = (& $py -c "import pywel_codex; print(pywel_codex.__version__)").Trim()

# what Windows shows in each program's properties
New-Item -ItemType Directory -Force build | Out-Null
& $py tools\version_info.py build\v_app.txt PywelCodex 'Pywel Codex'
& $py tools\version_info.py build\v_ps5.txt PywelPS5 'Pywel Codex PS5 helper'
& $py tools\version_info.py build\v_setup.txt PywelCodex-Setup 'Pywel Codex installer'
if ($LASTEXITCODE) { throw 'version_info falhou' }

# 1. the app
& $py -m PyInstaller --noconfirm --clean --noupx --windowed --name PywelCodex --version-file build\v_app.txt `
  --icon pywel_codex\web\icon.ico `
  --add-data "pywel_codex\web;web" --add-data "pywel_codex\guides;guides" `
  --collect-submodules webview `
  run_pywel.py
if ($LASTEXITCODE) { throw "PyInstaller (app) falhou" }

# 1b. the PS5 helper: a separate GPL-3.0 program in its own folder, with its licence and source
& $py -m pip install -q 'psutil>=7,<8'
& $py -m PyInstaller --noconfirm --clean --noupx --console --name PywelPS5 --version-file build\v_ps5.txt --distpath build\ps5 --paths ps5helper --icon pywel_codex\web\icon.ico ps5helper\ps5helper.py
if ($LASTEXITCODE) { throw "PyInstaller (PS5) falhou" }
New-Item -ItemType Directory -Force dist\PywelCodex\ps5\source\poc | Out-Null
Copy-Item -Recurse -Force build\ps5\PywelPS5\* dist\PywelCodex\ps5
Copy-Item -Force ps5helper\LICENSE, ps5helper\README.md, ps5helper\NOTICE-save-garage.txt dist\PywelCodex\ps5
Copy-Item -Force ps5helper\ps5helper.py dist\PywelCodex\ps5\source
Copy-Item -Force ps5helper\poc\*.py dist\PywelCodex\ps5\source\poc

# 2. payload for the installer
$payload = 'build\payload.zip'
if (Test-Path $payload) { Remove-Item $payload }
Compress-Archive -Path 'dist\PywelCodex\*' -DestinationPath $payload -CompressionLevel Optimal

# 2b. the portable edition: the same folder in a zip, with the file that makes it portable
& $py tools\portable.py
if ($LASTEXITCODE) { throw 'portable falhou' }

# 3. the installer (one file)
& $py -m PyInstaller --noconfirm --clean --noupx --onefile --windowed --name PywelCodex-Setup --version-file build\v_setup.txt `
  --icon pywel_codex\web\icon.ico `
  --add-data "$payload;." --add-data "pywel_codex\web\icon.ico;." --add-data "pywel_codex\web\icon.png;." `
  --paths . installer\setup_main.py
if ($LASTEXITCODE) { throw "PyInstaller (instalador) falhou" }
Write-Host "Pronto: dist\PywelCodex\PywelCodex.exe e dist\PywelCodex-Setup.exe (versão $ver)"

