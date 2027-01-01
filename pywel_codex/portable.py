"""The portable edition (tools/portable.py): the same program in a plain folder, with no installer.

It is known by the file `portable.txt` next to PywelCodex.exe. With it there, everything the app keeps (settings,
marks, map, saves it brought) goes to the folder `data` beside the program instead of %LOCALAPPDATA%, no shortcut or
registry entry is made, and an update replaces the program inside that same folder.

A running program cannot replace itself: the new version is extracted to data/update and started from there with
`--swap <folder> --wait <pid>`; it waits for the old one to close, takes its place and opens it.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
import zipfile
from functools import lru_cache
from pathlib import Path

MARK = "portable.txt"
ASSET = "PywelCodex-Portable.zip"
EXE = "PywelCodex.exe"
PARTS = (EXE, "_internal", "ps5")      # the program; anything else in the folder is the player's
NOTES = (MARK, "LICENSE", "THIRD_PARTY_NOTICES.md")
PORT = 47250                           # the installed app uses 47240, and 47241 for the phone: both can be open
_lock, _clean = threading.Lock(), True


@lru_cache(1)
def home() -> Path | None:
    """The program's folder when this is the portable edition."""
    if os.name != "nt" or not getattr(sys, "frozen", False):
        return None
    d = Path(sys.executable).resolve().parent
    return d if (d / MARK).is_file() else None


@lru_cache(1)
def data() -> Path | None:
    """Where it keeps its things; None when it is not portable, or its folder cannot be written to."""
    d = home()
    if not d:
        return None
    try:
        (d / "data").mkdir(exist_ok=True)
        probe = d / "data" / ".write"
        probe.write_text("")
        probe.unlink()
    except OSError:  # a protected folder, a read-only disk: %LOCALAPPDATA%, as the installed app
        return None
    return d / "data"


def unblock() -> None:
    """Windows marks every file of a downloaded zip as coming from the internet, and .NET refuses to load the window's
    own libraries with that mark: the app would open in the browser. Only those libraries lose it."""
    d = home()
    for lib in ("webview", "pythonnet", "clr_loader") if d else ():
        for f in (d / "_internal" / lib).rglob("*.dll"):
            try:
                os.remove(f"{f}:Zone.Identifier")
            except OSError:
                pass


# -- updates -------------------------------------------------------------------
def stage(archive: Path, root: Path) -> Path:
    """Extract the new version to root/update; returns its folder."""
    global _clean
    with _lock:
        _clean = False
        out = root / "update"
        shutil.rmtree(out, ignore_errors=True)
        with zipfile.ZipFile(archive) as z:
            z.extractall(out)
    new = out / "PywelCodex"
    if not (new / EXE).is_file() or not (new / "_internal").is_dir() or not (new / MARK).is_file():
        raise OSError("incomplete package")
    return new


def launch(exe: Path, *args: str) -> None:
    env = {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}  # another program, not a part of this one
    subprocess.Popen([str(exe), *args], cwd=str(Path(args[1]) if args else exe.parent), env=env, close_fds=True,
                     creationflags=0x00000008 | 0x00000200)  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP


def _patient(do, tries: int = 60) -> None:
    """Antivirus programs and a helper that is still closing hold files for a moment."""
    for i in range(tries):
        try:
            return do()
        except OSError:
            if i == tries - 1:
                raise
            time.sleep(0.5)


def replace(new: Path, target: Path, tries: int = 60) -> None:
    """Put the program of `new` in `target`. All of it or nothing: on any error the old one is back in place."""
    moved, made = [], []
    try:
        for n in PARTS:
            old, kept = target / n, target / (n + ".old")
            if kept.is_dir():
                shutil.rmtree(kept)
            elif kept.exists():
                kept.unlink()
            if old.exists():
                _patient(lambda: os.rename(old, kept), tries)
                moved.append((old, kept))
        for n in PARTS:
            if (new / n).exists():
                made.append(target / n)
                (shutil.copytree if (new / n).is_dir() else shutil.copy2)(new / n, target / n)
    except BaseException:
        for p in made:
            shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
        for old, kept in reversed(moved):
            os.rename(kept, old)
        raise
    for n in NOTES:
        try:
            if (new / n).is_file():
                shutil.copy2(new / n, target / n)
        except OSError:
            pass
    for _, kept in moved:
        shutil.rmtree(kept, ignore_errors=True) if kept.is_dir() else kept.unlink(missing_ok=True)


def swap(target: Path, pid: int) -> int:
    """`PywelCodex.exe --swap`, run from data/update: the new version takes the old one's place."""
    from . import __version__
    new = Path(sys.executable).resolve().parent
    if not home() or new == target.resolve() or not (target / MARK).is_file() or not (target / EXE).is_file():
        return 1
    import ctypes
    k32 = ctypes.WinDLL("kernel32")
    k32.OpenProcess.restype = ctypes.c_void_p
    h = k32.OpenProcess(0x00100000, False, pid) if pid else None  # SYNCHRONIZE
    if h:
        k32.WaitForSingleObject(ctypes.c_void_p(h), 60_000)
        k32.CloseHandle(ctypes.c_void_p(h))
    ok = True
    try:
        replace(new, target)
    except Exception as e:
        ok = False
        try:  # not tried again by itself: it would close and open the app for ever
            (new.parents[1] / "update-failed").write_text(f"{__version__}\n{e}", "utf-8")
        except OSError:
            pass
    launch(target / EXE)
    return 0 if ok else 1


def failed(version: str, root: Path) -> bool:
    try:
        return (root / "update-failed").read_text("utf-8").split("\n")[0] == version.lstrip("v")
    except OSError:
        return False


def tidy(root: Path) -> None:
    """After an update: remove what it was extracted to, as soon as the copy that ran from there has closed."""
    def run():
        for _ in range(60):
            with _lock:
                if not _clean or not (root / "update").exists():
                    return
                shutil.rmtree(root / "update", ignore_errors=True)
            time.sleep(1)
    threading.Thread(target=run, daemon=True, name="tidy").start()
