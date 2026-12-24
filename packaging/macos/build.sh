#!/bin/sh
# Builds "Pywel Codex.app" for this Mac's processor and packs it: build.sh AppleSilicon|Intel
set -e
cd "$(dirname "$0")/../.."
python -m PyInstaller --noconfirm --clean --windowed --name "Pywel Codex" \
  --icon pywel_codex/web/icon.png --osx-bundle-identifier io.github.nicknrss.pywel-codex \
  --add-data "pywel_codex/web:web" --add-data "pywel_codex/guides:guides" \
  --collect-submodules webview run_pywel.py
app="dist/Pywel Codex.app"
ver=$(python -c "import pywel_codex; print(pywel_codex.__version__)")
plutil -replace CFBundleShortVersionString -string "$ver" "$app/Contents/Info.plist"
plutil -replace NSHighResolutionCapable -bool true "$app/Contents/Info.plist"
codesign --force --deep --sign - "$app"   # the plist changed: sign again (no paid Apple certificate)
codesign --verify --deep "$app"
rm -rf dist/dmg && mkdir dist/dmg
cp -R "$app" dist/dmg/ && ln -s /Applications dist/dmg/Applications
for i in 1 2 3 4 5; do  # "Resource busy" now and then, while the system looks at the new files
  hdiutil create -volname "Pywel Codex" -srcfolder dist/dmg -ov -format UDZO "PywelCodex-macOS-$1.dmg" && exit 0
  sleep 10
done
exit 1
