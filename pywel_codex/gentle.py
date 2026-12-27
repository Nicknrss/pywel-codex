"""Being a good neighbour to the running game.

Three things of this app could get in the game's way, and this module holds the answer to each:

* a file opened the usual way cannot be deleted or renamed by anyone else on Windows, and the game makes
  its save files anew each time it saves: `read_shared` allows both. Replacing a file in one go fails
  even so while it is open, so saves are also left alone until the game is done (`save.reader.settled`)
  and are open only for the few milliseconds it takes to copy them to memory;
* reading the game's packs and drawing the map takes gigabytes of memory and every core: `game_running`
  tells the server to wait until the game is closed;
* what still runs next to the game does so at a low priority (`lower_priority`) and in few workers (`workers`).
"""

from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

GAME_EXE = "crimsondesert.exe"

if os.name == "nt":
    import ctypes
    import ctypes.wintypes as wt

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class _PE32(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                    ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD),
                    ("szExeFile", ctypes.c_wchar * 260)]

    class _MEM(ctypes.Structure):
        _fields_ = [("dwLength", wt.DWORD), ("dwMemoryLoad", wt.DWORD)] + [(n, ctypes.c_ulonglong) for n in (
            "ullTotalPhys", "ullAvailPhys", "ullTotalPageFile", "ullAvailPageFile", "ullTotalVirtual", "ullAvailVirtual",
            "ullAvailExtendedVirtual")]

    _k32.CreateFileW.restype = wt.HANDLE
    _k32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, wt.LPVOID, wt.DWORD, wt.DWORD, wt.HANDLE]
    _k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    _k32.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
    _k32.Process32FirstW.argtypes = _k32.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(_PE32)]
    _k32.CloseHandle.argtypes = [wt.HANDLE]
    _k32.GetCurrentProcess.restype = wt.HANDLE
    _k32.SetPriorityClass.argtypes = [wt.HANDLE, wt.DWORD]
    _INVALID = wt.HANDLE(-1).value


def open_shared(path: str | Path):
    """Open a file for reading while letting everyone else write, rename or delete it."""
    if os.name != "nt":
        return open(path, "rb")  # these systems never lock a file that is being read
    import msvcrt
    # GENERIC_READ, FILE_SHARE_READ | WRITE | DELETE, OPEN_EXISTING, FILE_FLAG_SEQUENTIAL_SCAN
    h = _k32.CreateFileW(str(path), 0x80000000, 0x7, None, 3, 0x08000000, None)
    if h is None or h == _INVALID:
        err = ctypes.get_last_error()
        raise OSError(None, ctypes.FormatError(err), str(path), err)
    try:
        fd = msvcrt.open_osfhandle(h, os.O_RDONLY | os.O_BINARY)
    except OSError:
        _k32.CloseHandle(h)
        raise
    return os.fdopen(fd, "rb")


def read_shared(path: str | Path) -> bytes:
    with open_shared(path) as f:
        return f.read()


# --------------------------------------------------------------------------
# Is the game running?
# --------------------------------------------------------------------------

def _pid_windows() -> int | None:
    """From the system's list of programs: the game itself is not opened or touched."""
    snap = _k32.CreateToolhelp32Snapshot(0x2, 0)
    if not snap or snap == _INVALID:
        return None
    try:
        e = _PE32()
        e.dwSize = ctypes.sizeof(e)
        ok = _k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            if e.szExeFile.lower() == GAME_EXE:
                return int(e.th32ProcessID)
            ok = _k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        _k32.CloseHandle(snap)
    return None


def _pid_linux() -> int | None:
    for d in Path("/proc").iterdir():
        if d.name.isdigit():
            try:
                if (d / "comm").read_text().strip().lower() == GAME_EXE[:15]:  # the kernel keeps 15 letters
                    return int(d.name)
            except (OSError, ValueError):
                continue
    return None


def _pid_mac() -> int | None:
    import subprocess
    out = subprocess.run(["/bin/ps", "-axo", "pid=,comm="], capture_output=True, text=True, timeout=5).stdout
    for line in out.splitlines():
        pid, _, comm = line.strip().partition(" ")
        if comm.rsplit("/", 1)[-1].lower().replace(" ", "") in ("crimsondesert", "crimsondesert-macos"):
            return int(pid)
    return None


_seen: tuple[float, int | None] = (-1e9, None)
_seen_lock = threading.Lock()


def game_pid(max_age: float = 2.0) -> int | None:
    """The running game's process id, None when it is closed (looked up at most every `max_age` seconds)."""
    global _seen
    with _seen_lock:
        if time.monotonic() - _seen[0] > max_age:
            try:
                pid = _pid_windows() if os.name == "nt" else _pid_mac() if sys.platform == "darwin" else _pid_linux()
            except Exception:
                pid = None
            _seen = (time.monotonic(), pid)
        return _seen[1]


def game_running() -> bool:
    return game_pid() is not None


# --------------------------------------------------------------------------
# Heavy work
# --------------------------------------------------------------------------

def free_memory() -> int | None:
    """Bytes of memory nobody is using."""
    try:
        if os.name == "nt":
            m = _MEM()
            m.dwLength = ctypes.sizeof(m)
            return int(m.ullAvailPhys) if _k32.GlobalMemoryStatusEx(ctypes.byref(m)) else None
        if sys.platform.startswith("linux"):
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) * 1024
    except (OSError, ValueError):
        pass
    return None


def total_memory() -> int | None:
    if os.name != "nt":
        return None
    m = _MEM()
    m.dwLength = ctypes.sizeof(m)
    return int(m.ullTotalPhys) if _k32.GlobalMemoryStatusEx(ctypes.byref(m)) else None


def workers(most: int = 6, each: float = 0.4) -> int:
    """How many things to do at once: one next to the game, else what the cores and the free memory
    (`each`: gigabytes one of them needs) allow, always leaving room for everything else."""
    if game_running():
        return 1
    n = min(most, max(1, (os.cpu_count() or 2) - 2))
    free = free_memory()
    if free is not None:
        n = min(n, int((free / 2 ** 30 - 2) / each))  # 2 GB stay free
    return max(1, n)


def lower_priority() -> None:
    """This process only gets the processor time nobody else wants."""
    try:
        if os.name == "nt":
            _k32.SetPriorityClass(_k32.GetCurrentProcess(), 0x4000)  # BELOW_NORMAL
        else:
            os.nice(10)
    except OSError:
        pass


class Cancelled(BaseException):
    """The work was called off (the game was opened). Not an Exception: nothing that carries on after errors catches it."""


def checkpoint() -> None:
    """Called often by the heavy work; `builder` puts here the check that calls it off."""


def end_with_parent() -> None:
    """A worker never outlives the program that started it."""
    import multiprocessing
    parent = multiprocessing.parent_process()
    if parent is not None:
        threading.Thread(target=lambda: (parent.join(), os._exit(1)), daemon=True, name="parent").start()
