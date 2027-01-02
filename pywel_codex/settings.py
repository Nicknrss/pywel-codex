"""User settings and app paths."""

from __future__ import annotations

import json
import locale as _locale
import os
import sys
import threading
from pathlib import Path

from . import portable

SUPPORTED_LOCALES = ["pt-BR", "en", "es", "es-MX", "fr", "de", "it", "pl", "ru", "tr", "ja", "ko", "zh-CN", "zh-TW", "ar"]


def app_dir() -> Path:
    if portable.data():
        return portable.data()
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData/Local")
        d = Path(base) / "PywelCodex"
    elif sys.platform == "darwin":
        d = Path.home() / "Library" / "Application Support" / "PywelCodex"
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local/share")
        d = Path(base) / "pywel-codex"
    d.mkdir(parents=True, exist_ok=True)
    return d


def resource(name: str) -> Path:
    """Bundled read-only resources (works from source and from PyInstaller)."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / name if (base / name).exists() else Path(__file__).resolve().parent / name


def system_locale() -> str:
    try:
        lang = (_locale.getlocale()[0] or os.environ.get("LANG") or "").replace("_", "-")
    except ValueError:
        lang = ""
    if sys.platform == "darwin":  # an app opened from the Finder has no LANG
        try:
            import subprocess
            out = subprocess.run(["/usr/bin/defaults", "read", "-g", "AppleLanguages"], capture_output=True, text=True, timeout=5).stdout
            first = out.strip("()\n ").split(",")[0].strip().strip('"')
            if first:
                lang = first.replace("zh-Hant", "zh-TW").replace("zh-Hans", "zh-CN")
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    if os.name == "nt":
        try:
            import ctypes
            k32, buf = ctypes.windll.kernel32, ctypes.create_unicode_buffer(85)
            # the language Windows is shown in; the regional format (dates, currency) only when that fails
            if k32.LCIDToLocaleName(k32.GetUserDefaultUILanguage(), buf, 85, 0) or k32.GetUserDefaultLocaleName(buf, 85):
                lang = buf.value
        except (AttributeError, OSError):
            pass
    return match_locale(lang.split(".")[0])


def match_locale(lang: str) -> str:
    """The app language for a system one ("de-AT" -> "de"), English when there is none."""
    if lang.lower().startswith("zh") and any(x in lang.lower() for x in ("tw", "hk", "mo", "hant")):
        return "zh-TW"
    for cand in (lang, lang.split("-")[0]):
        for s in SUPPORTED_LOCALES:
            if s.lower() == cand.lower():
                return s
    if lang.lower().startswith("pt"):
        return "pt-BR"
    if lang.lower().startswith("zh"):
        return "zh-CN"
    return "en"


DEFAULTS = {
    "locale": None,
    "gameDir": None,
    "saveDir": None,
    "slot": "auto",
    "badGame": None,        # the game version whose files gave no whole guide: the website's is used
    "siteData": False,      # no game on this PC: guide data and map come from the project's website
    "theme": "dark",        # mode: dark | light | system
    "palette": "stone",     # stone | graphite | gold | forest | crimson | ocean | ... (PALETTES in core.js)
    "look": 2,              # 2: the game-menu look; older files get the new default theme once
    "autoUpdate": True,
    "skipVersion": None,
    "trackedOpen": True,    # open the guide of a newly tracked mission
    "port": 47240,
    "lan": False,
    "lanControl": False,    # devices that hold the key may open pages and move the map of this PC
    "lanKey": None,         # made the first time; a new one whenever control is turned off
    "nearbyRadius": 1500,
    "followPlayer": True,
    "smartView": False,     # the map keeps the character and the destination in view, and zooms to do it
    "livePosition": False,  # follow the character in real time by reading the running game (read-only)
    "hero": None,           # whose place the map shows (kliff | damian | oongka); None: who the save says is being played
    "liveAsked": False,     # 3.0 turned it off for everyone once: it is the player's choice from then on
    "liveOffsets": {},      # game build -> where its position global was found
    "spoilers": False,
    "overlayOpacity": 0.92,
    "overlayOnTop": True,
    "mapLayers": {},
    "overlay": {},          # overlay: categories shown, mission suggestions, nearby list
    "overlayWin": {},       # overlay window as the player left it: {w, h, x, y}
    "pins": [],             # my destinations on the Codex map: [{id, pos, label, t}]
    "build": {},            # set builder: {char, lv, slots: {slot: {k, runes}}}
    "news": None,           # not used since 3.6.2; settings of older versions still have it
    "firstRun": True,
}


class Settings:
    def __init__(self, path: Path | None = None):
        self.path = path or app_dir() / "settings.json"
        self._lock = threading.Lock()
        self.data = dict(DEFAULTS)
        if portable.home():
            self.data["port"] = portable.PORT
        self.live_was_on = False
        if self.path.is_file():
            try:
                saved = json.loads(self.path.read_text("utf-8"))
                # every save writes all settings, so an old "graphite" is the former default, not a choice
                if "look" not in saved and saved.get("palette") == "graphite":
                    saved["palette"] = DEFAULTS["palette"]
                if not saved.get("liveAsked"):
                    self.live_was_on = saved.get("livePosition") is not False
                    saved["livePosition"] = False
                self.data.update(saved)
            except (OSError, ValueError):
                pass
        if not self.data.get("locale") or self.data["locale"] not in SUPPORTED_LOCALES:
            self.data["locale"] = system_locale()
        self.data["liveAsked"] = True

    def get(self, key: str):
        return self.data.get(key, DEFAULTS.get(key))

    def set(self, key: str, value) -> None:
        with self._lock:
            if key in self.data and self.data[key] == value and self.path.is_file():
                return
            self.data[key] = value
            self._write()

    def save(self) -> None:
        with self._lock:
            self._write()

    def _write(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), "utf-8")
        tmp.replace(self.path)
