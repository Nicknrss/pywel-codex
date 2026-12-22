#!/bin/sh
# Installs Pywel Codex for the current user: ~/.local/share/pywel-codex-app plus a menu entry.
# Run it from the extracted folder:  ./install.sh      (./install.sh --remove to uninstall)
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="${XDG_DATA_HOME:-$HOME/.local/share}/pywel-codex-app"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
if [ "$1" = "--remove" ]; then
  rm -rf "$DEST" "$APPS/pywel-codex.desktop"
  echo "Pywel Codex removido (ajustes e cache ficam em ~/.local/share/pywel-codex)."
  exit 0
fi
if [ "$SRC" != "$DEST" ]; then
  rm -rf "$DEST"
  mkdir -p "$DEST"
  cp -a "$SRC/." "$DEST/"
fi
mkdir -p "$APPS"
sed "s#@DIR@#$DEST#g" "$SRC/pywel-codex.desktop" > "$APPS/pywel-codex.desktop"
chmod +x "$DEST/PywelCodex" "$APPS/pywel-codex.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS" >/dev/null 2>&1 || true
echo "Instalado em $DEST. Abra \"Pywel Codex\" no menu de aplicativos."
