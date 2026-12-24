"""Steam integration: locate the install, read achievement schema and unlocks.

Steam caches each game's achievement schema (names, descriptions and icons in
every language) and the signed-in user's unlock bits under
``<Steam>/appcache/stats``. Reading those local files needs no network access
and no API key.
"""

from __future__ import annotations

import os
import re
import struct
import sys
from pathlib import Path

from .gentle import read_shared

APP_IDS = (3321460,)  # Crimson Desert (store name "Crimson Desert Enhanced")


def steam_root() -> Path | None:
    candidates = []
    if os.name == "nt":
        try:
            import winreg
            for hive, key in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
                              (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam")):
                try:
                    with winreg.OpenKey(hive, key) as k:
                        for name in ("SteamPath", "InstallPath"):
                            try:
                                candidates.append(Path(winreg.QueryValueEx(k, name)[0]))
                            except OSError:
                                pass
                except OSError:
                    pass
        except ImportError:
            pass
        candidates.append(Path(r"C:\Program Files (x86)\Steam"))
    elif sys.platform == "darwin":
        candidates.append(Path.home() / "Library" / "Application Support" / "Steam")
    else:
        home = Path.home()
        candidates += [home / ".steam/steam", home / ".local/share/Steam",
                       home / ".var/app/com.valvesoftware.Steam/.local/share/Steam"]
    for c in candidates:
        if (c / "steamapps").is_dir() or (c / "appcache").is_dir():
            return c
    return None


def library_folders(root: Path) -> list[Path]:
    libs = [root]
    vdf = root / "steamapps" / "libraryfolders.vdf"
    if vdf.is_file():
        for m in re.finditer(r'"path"\s+"([^"]+)"', vdf.read_text("utf-8", "replace")):
            p = Path(m.group(1).replace("\\\\", "\\"))
            if p not in libs:
                libs.append(p)
    return libs


def find_game_dir() -> Path | None:
    root = steam_root()
    if not root:
        return None
    for lib in library_folders(root):
        for app in APP_IDS:
            man = lib / "steamapps" / f"appmanifest_{app}.acf"
            if man.is_file():
                m = re.search(r'"installdir"\s+"([^"]+)"', man.read_text("utf-8", "replace"))
                if m:
                    d = lib / "steamapps" / "common" / m.group(1)
                    if (d / "meta" / "0.papgt").is_file():
                        return d
    return None


# --------------------------------------------------------------------------
# Binary KeyValues
# --------------------------------------------------------------------------

def _read_kv(data: bytes, pos: int = 0):
    out: dict = {}
    n = len(data)
    while pos < n:
        t = data[pos]
        pos += 1
        if t in (8, 11):
            return out, pos
        end = data.index(b"\0", pos)
        name = data[pos:end].decode("utf-8", "replace")
        pos = end + 1
        if t == 0:
            val, pos = _read_kv(data, pos)
        elif t == 1:
            end = data.index(b"\0", pos)
            val = data[pos:end].decode("utf-8", "replace")
            pos = end + 1
        elif t in (2, 4, 6):
            val = struct.unpack_from("<i", data, pos)[0]
            pos += 4
        elif t == 3:
            val = struct.unpack_from("<f", data, pos)[0]
            pos += 4
        elif t == 7:
            val = struct.unpack_from("<Q", data, pos)[0]
            pos += 8
        elif t == 10:
            val = struct.unpack_from("<q", data, pos)[0]
            pos += 8
        else:
            raise ValueError(f"unknown KeyValues type {t}")
        out[name] = val
    return out, pos


def read_kv(path: Path) -> dict:
    return _read_kv(read_shared(path))[0]


STEAM_LANG = {
    "pt-BR": "brazilian", "en": "english", "es": "spanish", "es-MX": "latam", "fr": "french",
    "de": "german", "it": "italian", "pl": "polish", "ru": "russian", "tr": "turkish",
    "ja": "japanese", "ko": "koreana", "zh-CN": "schinese", "zh-TW": "tchinese", "ar": "arabic",
}


ICON_CDN = "https://shared.fastly.steamstatic.com/community_assets/images/apps/{app}/{name}"


def _icon_url(app, name: str) -> str:
    """Achievement icons are public Steam CDN files named by hash."""
    if not name or name.startswith("http"):
        return name
    return ICON_CDN.format(app=app, name=name)


def achievements(locale: str = "pt-BR", account_id: str | None = None) -> dict:
    """Return {'available': bool, 'items': [...], 'unlocked': n, 'total': n}."""
    root = steam_root()
    if not root:
        return {"available": False, "items": [], "unlocked": 0, "total": 0}
    stats = root / "appcache" / "stats"
    lang = STEAM_LANG.get(locale, "english")
    for app in APP_IDS:
        schema_p = stats / f"UserGameStatsSchema_{app}.bin"
        if not schema_p.is_file():
            continue
        schema = read_kv(schema_p)
        game = schema.get(str(app), schema)
        user_files = sorted(stats.glob(f"UserGameStats_*_{app}.bin"), key=lambda p: p.stat().st_mtime, reverse=True)
        if account_id:
            user_files = [p for p in user_files if p.name.split("_")[1] == str(account_id)] or user_files
        user = read_kv(user_files[0]) if user_files else {}
        user = user.get("cache", user)
        items = []
        for stat_id, stat in (game.get("stats") or {}).items():
            if not isinstance(stat, dict) or str(stat.get("type")) not in ("4", "ACHIEVEMENTS"):
                continue
            bits = stat.get("bits") or {}
            ustat = None
            for k, v in user.items():
                if k == stat_id or (isinstance(v, dict) and str(v.get("id", k)) == stat_id):
                    ustat = v
            for bit_id, bit in bits.items():
                disp = bit.get("display") or {}
                name = disp.get("name") or {}
                desc = disp.get("desc") or {}
                pick = lambda d: d.get(lang) or (d.get("spanish") if lang == "latam" else None) or d.get("english") or next(iter(d.values()), "") if isinstance(d, dict) else str(d)
                unlocked = False
                when = 0
                if isinstance(ustat, dict):
                    data = int(ustat.get("data", 0)) & 0xFFFFFFFF
                    unlocked = bool(data >> int(bit_id) & 1)
                    at = ustat.get("AchievementTimes") or {}
                    when = int(at.get(str(bit_id), 0) or 0)
                items.append({
                    "id": bit.get("name", f"{stat_id}_{bit_id}"),
                    "name": pick(name),
                    "desc": pick(desc),
                    "hidden": bool(int(disp.get("hidden", 0) or 0)),
                    "icon": _icon_url(app, disp.get("icon", "")),
                    "icon_gray": _icon_url(app, disp.get("icon_gray", "")),
                    "unlocked": unlocked,
                    "time": when,
                    "app": app,
                })
        return {"available": True, "items": items,
                "unlocked": sum(i["unlocked"] for i in items), "total": len(items)}
    return {"available": False, "items": [], "unlocked": 0, "total": 0}


# --------------------------------------------------------------------------
# Play time and library art (local Steam files only)
# --------------------------------------------------------------------------

def _num(block: str, key: str) -> int | None:
    m = re.search(r'"%s"\s+"(\d+)"' % re.escape(key), block)
    return int(m.group(1)) if m else None


def play_info() -> dict:
    """Total play time, last launch and the last session's length, from Steam's localconfig.vdf."""
    root = steam_root()
    best: dict = {}
    if not root or not (root / "userdata").is_dir():
        return best
    for cfg in (root / "userdata").glob("*/config/localconfig.vdf"):
        try:
            text = read_shared(cfg).decode("utf-8", "replace")
        except OSError:
            continue
        for app in APP_IDS:
            for m in re.finditer(r'"%d"\s*\{' % app, text):
                block = text[m.end():m.end() + 1500]
                last = _num(block, "LastPlayed")
                if last is None:
                    continue
                cur = {"minutes": _num(block, "Playtime") or 0, "lastPlayed": last,
                       "lastLaunch": _num(block, "lastlaunch"), "lastExit": _num(block, "lastexit")}
                if cur["lastLaunch"] and cur["lastExit"] and cur["lastExit"] >= cur["lastLaunch"]:
                    cur["lastSession"] = cur["lastExit"] - cur["lastLaunch"]
                if not best or last > best["lastPlayed"]:
                    best = cur
    return best


ART_NAMES = {"hero": "library_hero.jpg", "header": "library_header.jpg", "capsule": "library_capsule.jpg",
             "logo": "logo.png", "header_old": "header.jpg", "capsule_old": "library_600x900.jpg"}


def art_file(kind: str) -> Path | None:
    """The game's library artwork from Steam's local cache (the same images the Steam client shows)."""
    root = steam_root()
    name = ART_NAMES.get(kind)
    if not root or not name:
        return None
    cache = root / "appcache" / "librarycache"
    for app in APP_IDS:
        d = cache / str(app)
        if d.is_dir():
            hits = sorted(d.rglob(name), key=lambda p: p.stat().st_mtime, reverse=True)
            if hits:
                return hits[0]
        flat = cache / f"{app}_{name}"
        if flat.is_file():
            return flat
    if kind in ("header", "capsule"):
        return art_file(kind + "_old")
    return None
