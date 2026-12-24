"""User settings and app paths."""

from __future__ import annotations

import json
import locale as _locale
import os
import sys
import threading
from pathlib import Path

SUPPORTED_LOCALES = ["pt-BR", "en", "es", "es-MX", "fr", "de", "it", "pl", "ru", "tr", "ja", "ko", "zh-CN", "zh-TW", "ar"]


def app_dir() -> Path:
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData/Local")
        d = Path(base) / "PywelCodex"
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
    "siteData": False,      # no game on this PC: guide data and map come from the project's website
    "theme": "dark",        # mode: dark | light | system
    "palette": "stone",     # stone | graphite | gold | forest | crimson | ocean | ... (PALETTES in core.js)
    "look": 2,              # 2: the game-menu look; older files get the new default theme once
    "autoUpdate": True,
    "skipVersion": None,
    "trackedOpen": True,    # open the guide of a newly tracked mission
    "port": 47240,
    "lan": False,
    "nearbyRadius": 1500,
    "followPlayer": True,
    "livePosition": True,   # follow the character in real time by reading the running game (read-only)
    "liveOffsets": {},      # game build -> where its position global was found
    "spoilers": False,
    "overlayOpacity": 0.92,
    "overlayOnTop": True,
    "mapLayers": {},
    "overlay": {},          # overlay: categories shown, mission suggestions, nearby list
    "pins": [],             # my destinations on the Codex map: [{id, pos, label, t}]
    "build": {},            # set builder: {char, lv, slots: {slot: {k, runes}}}
    "firstRun": True,
}


class Settings:
    def __init__(self, path: Path | None = None):
        self.path = path or app_dir() / "settings.json"
        self._lock = threading.Lock()
        self.data = dict(DEFAULTS)
        if self.path.is_file():
            try:
                saved = json.loads(self.path.read_text("utf-8"))
                # every save writes all settings, so an old "graphite" is the former default, not a choice
                if "look" not in saved and saved.get("palette") == "graphite":
                    saved["palette"] = DEFAULTS["palette"]
                self.data.update(saved)
            except (OSError, ValueError):
                pass
        if not self.data.get("locale") or self.data["locale"] not in SUPPORTED_LOCALES:
            self.data["locale"] = system_locale()

    def get(self, key: str):
        return self.data.get(key, DEFAULTS.get(key))

    def set(self, key: str, value) -> None:
        with self._lock:
            self.data[key] = value
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), "utf-8")
            tmp.replace(self.path)
