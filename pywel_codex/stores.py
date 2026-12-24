"""Find the game and its saves whatever the store: Steam, Epic Games or the Xbox app (Microsoft Store).

Steam and Epic builds write to the same folder, ``%LOCALAPPDATA%\\Pearl Abyss\\CD\\save``. Games from
the Xbox app may keep theirs in Windows' "connected storage" instead: a ``wgs`` folder with an index
(``containers.index``) and files named by GUID. The save inside is the same ``SAVE`` file, so once
found it is read like any other. Everything here only reads.
"""

from __future__ import annotations

import json
import os
import re
import struct
import uuid
from pathlib import Path

from . import steam
from .gentle import open_shared, read_shared

GAME = "crimson desert"


def valid(d: Path | str | None) -> Path | None:
    """The folder that holds the game's packs, given the game folder or one around it."""
    if not d:
        return None
    d = Path(str(d).strip().strip('"'))
    for c in (d, d / "Content", d / "Crimson Desert", d / "Crimson Desert" / "Content", d / "steamapps" / "common" / "Crimson Desert",
              d / "common" / "Crimson Desert", d.parent, d.parent.parent):
        try:
            if (c / "meta" / "0.papgt").is_file():
                return c
        except OSError:
            continue
    return None


# --------------------------------------------------------------------------
# The game
# --------------------------------------------------------------------------

def epic_dirs() -> list[Path]:
    """Install folders of the game in the Epic launcher's own records."""
    out = []
    base = Path(os.environ.get("ProgramData") or r"C:\ProgramData") / "Epic"
    for f in (base / "EpicGamesLauncher" / "Data" / "Manifests").glob("*.item"):
        try:
            m = json.loads(f.read_text("utf-8", "replace"))
        except (OSError, ValueError):
            continue
        loc = str(m.get("InstallLocation") or "")
        if loc and GAME.replace(" ", "") in (str(m.get("DisplayName")) + loc).lower().replace(" ", "").replace("_", ""):
            out.append(Path(loc))
    try:  # the launcher's list of installed apps, when the manifests are gone
        lst = json.loads((base / "UnrealEngineLauncher" / "LauncherInstalled.dat").read_text("utf-8", "replace"))
        out += [Path(i["InstallLocation"]) for i in lst.get("InstallationList", []) if i.get("InstallLocation")]
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return out


def _drives() -> list[Path]:
    return [Path(f"{c}:\\") for c in "CDEFGHIJKLMNOPQRSTUVWXYZ" if os.path.exists(f"{c}:\\")] if os.name == "nt" else []


def xbox_dirs(drives: list[Path] | None = None) -> list[Path]:
    """Game folders of the Xbox app: each drive's ``.GamingRoot`` names its library (XboxGames by default)."""
    out = []
    for drive in _drives() if drives is None else drives:
        libs = [drive / "XboxGames"]
        try:
            d = (drive / ".GamingRoot").read_bytes()
            if d[:4] == b"RGBX":
                for name in d[8:].decode("utf-16-le", "ignore").split("\0"):
                    if name.strip():
                        libs.insert(0, drive / name.strip("\\/"))
        except OSError:
            pass
        for lib in libs:
            try:
                out += [g for g in lib.iterdir() if GAME.replace(" ", "") in g.name.lower().replace(" ", "")]
            except OSError:
                continue
    return out


def known_dirs() -> list[Path]:
    """Where Windows itself has seen the game: its list of played games and of installed programs."""
    if os.name != "nt":
        return []
    import winreg
    out = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"System\GameConfigStore\Children") as k:
            for i in range(winreg.QueryInfoKey(k)[0]):
                try:
                    with winreg.OpenKey(k, winreg.EnumKey(k, i)) as g:
                        exe = str(winreg.QueryValueEx(g, "MatchedExeFullPath")[0])
                except OSError:
                    continue
                if exe.lower().endswith("crimsondesert.exe"):
                    out.append(Path(exe).parent.parent)
    except OSError:
        pass
    base = r"Microsoft\Windows\CurrentVersion\Uninstall\Steam App %d" % steam.APP_IDS[0]
    for hive, soft in ((winreg.HKEY_LOCAL_MACHINE, "SOFTWARE"), (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node"), (winreg.HKEY_CURRENT_USER, "Software")):
        try:
            with winreg.OpenKey(hive, soft + "\\" + base) as k:
                loc = str(winreg.QueryValueEx(k, "InstallLocation")[0]).strip()
                if loc:
                    out.append(Path(loc))
        except OSError:
            pass
    return out


def usual_dirs(drives: list[Path] | None = None) -> list[Path]:
    """The folders people keep games in, on every drive."""
    libs = ("SteamLibrary/steamapps/common", "Steam/steamapps/common", "Games/Steam/steamapps/common", "Games/SteamLibrary/steamapps/common",
            "Program Files (x86)/Steam/steamapps/common", "Program Files/Steam/steamapps/common", "Program Files/Epic Games", "Epic Games",
            "Games/Epic Games", "Games", "Jogos", "")
    return [d / lib / name for d in (_drives() if drives is None else drives) for lib in libs for name in ("Crimson Desert", "CrimsonDesert")]


def find_game_dir() -> Path | None:
    found = steam.find_game_dir()
    if found:
        return found
    for d in (known_dirs() + epic_dirs() + xbox_dirs() + usual_dirs()) if os.name == "nt" else []:
        for c in (d, d / "Content"):
            try:
                if (c / "meta" / "0.papgt").is_file():
                    return c
            except OSError:
                continue
    return None


# --------------------------------------------------------------------------
# Saves of the Xbox app
# --------------------------------------------------------------------------

class _R:
    def __init__(self, d: bytes):
        self.d, self.p = d, 0

    def take(self, n: int) -> bytes:
        b = self.d[self.p:self.p + n]
        if len(b) != n:
            raise ValueError("truncated container index")
        self.p += n
        return b

    def u32(self) -> int:
        return struct.unpack("<I", self.take(4))[0]

    def text(self) -> str:
        n = self.u32()
        if n > 4096:
            raise ValueError("bad string in container index")
        return self.take(n * 2).decode("utf-16-le", "replace").rstrip("\0")


def _folder(guid: bytes) -> str:
    return uuid.UUID(bytes_le=guid).hex.upper()


def wgs_files(user: Path) -> list[tuple[str, Path]]:
    """[(name the game gave it, file on disk)] of one user's connected storage."""
    r = _R(read_shared(user / "containers.index"))
    r.take(4)
    count = r.u32()
    r.text(), r.text()   # package names
    r.take(12)           # last change, state
    r.text()             # id
    r.take(8)
    out = []
    for _ in range(count):
        name = r.text()
        r.text(), r.text()
        num = r.take(1)[0]
        r.take(4)
        guid = r.take(16)
        r.take(24)       # date, reserved, size
        box = user / _folder(guid)
        try:
            c = _R(read_shared(box / f"container.{num}"))
            c.take(4)
            for _ in range(c.u32()):
                fname = c.take(128).decode("utf-16-le", "replace").split("\0")[0]
                ids = [c.take(16), c.take(16)]
                f = next((box / _folder(g) for g in reversed(ids) if (box / _folder(g)).is_file()), None)
                if f:
                    out.append((f"{name}/{fname}", f))
        except (OSError, ValueError):
            continue
    return out


def wgs_users(base: Path | None = None) -> list[Path]:
    """The game's connected-storage folders on this PC, one per Xbox account."""
    if base is None:
        if os.name != "nt":
            return []
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local") / "Packages"
    out = []
    try:
        packs = [p for p in base.iterdir() if "crimsondesert" in p.name.lower().replace(" ", "")]
    except OSError:
        return []
    for p in packs:
        out += [i.parent for i in (p / "SystemAppData" / "wgs").glob("*/containers.index")]
    return out


def wgs_slots(user: Path) -> list[dict]:
    """Save slots of one Xbox account, like the folders the other stores use."""
    try:
        return slots_of(wgs_files(user))
    except (OSError, ValueError):
        return []


def slots_of(files: list[tuple[str, Path]]) -> list[dict]:
    """The save slots among an Xbox storage's files, by the names the game gave them."""
    slots: dict[str, dict] = {}
    for name, f in files:
        try:
            with open_shared(f) as h:
                if h.read(4) != b"SAVE":
                    continue
            st = f.stat()
        except OSError:
            continue
        m = re.search(r"slot\W?(\d+)", name, re.I)
        slot = f"slot{m.group(1)}" if m else re.sub(r"[/\\]+(save|lobby)(\.save)?$", "", name, flags=re.I) or "save"
        s = slots.setdefault(slot, {})
        kind = "lobby" if "lobby" in name.lower() else "save"
        if kind not in s or st.st_size > s[kind][1].st_size:
            s[kind] = (f, st)
    return [{"slot": k, "save": s["save"][0], "stat": s["save"][1], "lobby": (s.get("lobby") or [None])[0]}
            for k, s in slots.items() if "save" in s]
