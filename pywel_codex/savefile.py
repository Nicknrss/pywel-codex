"""A save file the player brings by hand: GeForce NOW keeps the saves in the Steam Cloud, and Steam's own
site lets anyone download theirs. It is kept next to the saves that come from a console."""

from __future__ import annotations

import os
import re
import shutil
import sys
import time
from pathlib import Path

from .gentle import read_shared
from .save.progress import extract
from .save.reader import SaveBody, SaveError, decrypt
from .xbox import cloud_dir

STEAM_CLOUD = "https://store.steampowered.com/account/remotestorageapp/?appid=3321460"
LIMIT = 64_000_000
BOX = "file"


def take(raw: bytes) -> str:
    """Check the file and keep it in place of the previous one. Returns the slot's name; ValueError("bad" | "lobby")."""
    try:
        body = SaveBody(decrypt(raw))
        names = {o.get("_type") for o in body.objects}
        prog = extract(body) if "QuestSaveData" in names else {}
    except (SaveError, ValueError, IndexError, KeyError, OverflowError) as e:
        raise ValueError("bad") from e
    except Exception as e:  # struct errors of a damaged file
        raise ValueError("bad") from e
    if "QuestSaveData" not in names:
        raise ValueError("lobby" if "LobbySaveData" in names else "bad")
    if not prog["quests"] and not prog["missions"]:
        raise ValueError("bad")  # not "Save read" and then 0%
    dest, new = cloud_dir(BOX), cloud_dir(BOX + ".new")
    shutil.rmtree(new, ignore_errors=True)
    (new / "slot0").mkdir(parents=True)
    (new / "slot0" / "save.save").write_bytes(raw)
    shutil.rmtree(dest, ignore_errors=True)
    new.replace(dest)
    return "slot0"


def fetch(url: str) -> bytes:
    """The save another PC of the player's shows (Settings, "Send the save to another device"): home network only."""
    import ipaddress
    import urllib.request
    from urllib.parse import parse_qs, urlparse
    u = urlparse(url.strip())
    ip = ipaddress.ip_address(u.hostname or "")  # ValueError: a name, not an address
    key = parse_qs(u.query).get("key", [""])[0]
    if u.scheme != "http" or not ip.is_private or ip.is_loopback or ip.is_link_local or u.path != "/api/save.save" or not re.fullmatch(r"[\w-]{8,64}", key):
        raise ValueError("address")

    class Stay(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *_):
            return None

    get = urllib.request.build_opener(urllib.request.ProxyHandler({}), Stay)
    with get.open(f"http://{ip}:{u.port or 80}/api/save.save?key={key}", timeout=20) as r:
        raw = r.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("bad")
    return raw


def downloads() -> Path:
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
                p = os.path.expandvars(winreg.QueryValueEx(k, "{374DE290-123F-4565-9164-39C4925E467B}")[0])
                if os.path.isdir(p):
                    return Path(p)
        except OSError:
            pass
    elif sys.platform.startswith("linux"):
        try:
            import re
            m = re.search(r'XDG_DOWNLOAD_DIR="([^"]+)"', (Path.home() / ".config/user-dirs.dirs").read_text("utf-8"))
            p = Path(m.group(1).replace("$HOME", str(Path.home()))) if m else None
            if p and p.is_dir():
                return p
        except OSError:
            pass
    return Path.home() / "Downloads"


def look(since: float) -> str | None:
    """Take the newest save downloaded after `since` (the moment the window was opened), if there is one."""
    found = []
    try:
        for f in downloads().iterdir():
            try:
                st = f.stat()
                fresh = max(st.st_mtime, st.st_ctime) >= since and time.time() - st.st_mtime > 1
                if fresh and 0x90 < st.st_size <= LIMIT and f.suffix.lower() in (".save", ".sav", "") and f.is_file():
                    found.append((st.st_ctime, f))
            except OSError:
                continue
    except OSError:
        return None
    for _, f in sorted(found, reverse=True):
        try:
            return take(read_shared(f))
        except (OSError, ValueError):
            continue
    return None
