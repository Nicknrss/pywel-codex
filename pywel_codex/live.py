"""Live player position: read (never write) the running game's memory for where the character is.

Off unless the player turns it on (Settings): it is the only part of the app that opens the game.
The save only tells where the player was at the last save. While the game runs, the character's
world position lives in a global of CrimsonDesert.exe as three floats (x, y, z: the same units as
the save). This module opens the game with read-only rights (PROCESS_VM_READ), reads those 12
bytes three times a second and hands them to the server.

A game patch moves the global. When the known offset stops making sense, the reader recalibrates
by itself: right after the game writes a save, the character stands exactly where the save says,
so it searches the executable's writable data for those three floats and remembers the offset
for that build of the game.

Windows only; elsewhere (and when anything fails) the tracker keeps using the save.
"""

from __future__ import annotations

import math
import os
import struct
import threading
import time
from typing import Callable

from .gentle import GAME_EXE, game_pid

EXE = GAME_EXE
DEFAULT_OFFSET = 0x70B9688   # found on the December 2026 build; recalibrated when it stops working
# the game camera: a global pointer to an object holding the camera position (+0xC80) and its
# forward vector (+0xC90). The arrow points where the player looks; without it, where they go.
CAMERA_PTR, CAMERA_POS, CAMERA_FWD = 0x6EF33A0, 0xC80, 0xC90
TICK = 0.33                  # seconds between reads while attached
SETTLE = 45                  # seconds a just opened game is left alone: it is loading
SEARCHES = 3                 # searches of its memory in one run of the game, at most
PIECE = 1 << 20              # the search for a lost position reads this much at a time, with a pause between
WORLD = 40000.0              # |x|, |z| of anything inside the playable world (Abyss included)

if os.name == "nt":
    import ctypes
    import ctypes.wintypes as wt

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    PROCESS_VM_READ, PROCESS_QUERY_LIMITED = 0x10, 0x1000
    TH32CS_SNAPMODULE = 0x8
    MEM_COMMIT = 0x1000
    WRITABLE = (0x04, 0x08, 0x40, 0x80)

    class _ME32(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("th32ModuleID", wt.DWORD), ("th32ProcessID", wt.DWORD),
                    ("GlblcntUsage", wt.DWORD), ("ProccntUsage", wt.DWORD), ("modBaseAddr", ctypes.c_size_t),
                    ("modBaseSize", wt.DWORD), ("hModule", ctypes.c_size_t), ("szModule", ctypes.c_wchar * 256),
                    ("szExePath", ctypes.c_wchar * 260)]

    class _MBI(ctypes.Structure):
        _fields_ = [("BaseAddress", ctypes.c_uint64), ("AllocationBase", ctypes.c_uint64),
                    ("AllocationProtect", wt.DWORD), ("_a", wt.DWORD), ("RegionSize", ctypes.c_uint64),
                    ("State", wt.DWORD), ("Protect", wt.DWORD), ("Type", wt.DWORD), ("_b", wt.DWORD)]

    _k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    _k32.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
    _k32.Module32FirstW.argtypes = _k32.Module32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(_ME32)]
    _k32.OpenProcess.restype = wt.HANDLE
    _k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    _k32.CloseHandle.argtypes = [wt.HANDLE]
    _k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_size_t,
                                       ctypes.POINTER(ctypes.c_size_t)]
    _k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_uint64, ctypes.POINTER(_MBI), ctypes.c_size_t]
    _k32.GetExitCodeProcess.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
    _INVALID = wt.HANDLE(-1).value


def supported() -> bool:
    return os.name == "nt"


def _module(pid: int) -> tuple[int, int, str] | None:
    snap = _k32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE, pid)
    if not snap or snap == _INVALID:
        return None
    try:
        m = _ME32()
        m.dwSize = ctypes.sizeof(m)
        ok = _k32.Module32FirstW(snap, ctypes.byref(m))
        while ok:
            if m.szModule.lower() == EXE:
                return int(m.modBaseAddr), int(m.modBaseSize), m.szExePath
            ok = _k32.Module32NextW(snap, ctypes.byref(m))
    finally:
        _k32.CloseHandle(snap)
    return None


def _plausible(v) -> bool:
    return (v is not None and all(math.isfinite(c) for c in v) and abs(v[0]) < WORLD and abs(v[2]) < WORLD
            and -2000 < v[1] < 20000 and (abs(v[0]) > 1 or abs(v[2]) > 1))


class LiveReader:
    """Polls the running game for the player's position; `on_change(pos | None)` on every move."""

    def __init__(self, settings, on_change: Callable[[dict | None], None]):
        self.s = settings
        self.on_change = on_change
        self.h = None
        self.pid = None
        self.base = 0
        self.size = 0
        self.build = ""
        self.offset: int | None = None
        self.pos: dict | None = None
        self.state = "off"      # off | waiting (no game) | searching (game, offset unknown) | live
        self.yaw: float | None = None
        self._last_save: tuple | None = None
        self._searches = 0
        self._lost: int | None = None  # the run of the game where it was looked for and not found
        self._seen_pid: tuple[int, float] | None = None  # (game, when it was first seen)
        self._lock = threading.Lock()
        self._stop = threading.Event()

    # -- process ---------------------------------------------------------------
    def _close(self) -> None:
        if self.h:
            _k32.CloseHandle(self.h)
        self.h, self.pid, self.offset = None, None, None
        if self.pos is not None:
            self.pos = None
            self.on_change(None)

    def _alive(self) -> bool:
        code = wt.DWORD()
        return bool(self.h) and bool(_k32.GetExitCodeProcess(self.h, ctypes.byref(code))) and code.value == 259

    def _attach(self) -> bool:
        pid = game_pid()
        if not pid:
            self._seen_pid = None
            return False
        if not self._seen_pid or self._seen_pid[0] != pid:
            self._seen_pid, self._searches = (pid, time.monotonic()), 0
        if pid == self._lost or time.monotonic() - self._seen_pid[1] < SETTLE:
            return False
        h = _k32.OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_LIMITED, False, pid)
        if not h:
            return False
        mod = _module(pid)
        if not mod:
            _k32.CloseHandle(h)
            return False
        self.h, self.pid = h, pid
        self.base, self.size, path = mod
        try:
            st = os.stat(path)
            self.build = f"{st.st_size}:{int(st.st_mtime)}"
        except OSError:
            self.build = f"{self.size}"
        saved = self.s.get("liveOffsets") or {}
        off = saved.get(self.build)
        self.offset = int(off) if off is not None else DEFAULT_OFFSET
        return True

    def _read(self, addr: int, n: int) -> bytes | None:
        buf = ctypes.create_string_buffer(n)
        got = ctypes.c_size_t()
        if _k32.ReadProcessMemory(self.h, addr, buf, n, ctypes.byref(got)) and got.value == n:
            return buf.raw
        return None

    def _xyz(self, off: int):
        b = self._read(self.base + off, 16)
        if not b:
            return None
        x, y, z, w = struct.unpack("<4f", b)
        return (x, y, z) if w == 0.0 else None

    def _camera_yaw(self, x: float, z: float) -> float | None:
        """Where the camera looks, as a compass heading like the save's yaw (90 = east); None unless it is clearly the
        game camera right behind the character (a patch may move it)."""
        b = self._read(self.base + CAMERA_PTR, 8)
        if not b:
            return None
        obj = struct.unpack("<Q", b)[0]
        if obj < 0x10000:
            return None
        d = self._read(obj + CAMERA_POS, 28)
        if not d:
            return None
        cx, _, cz, _, fx, fy, fz = struct.unpack("<7f", d)
        n = math.sqrt(fx * fx + fy * fy + fz * fz)
        if not (0.98 < n < 1.02) or math.hypot(fx, fz) < 0.2 or not math.isfinite(cx) or math.hypot(cx - x, cz - z) > 60:
            return None
        return math.degrees(math.atan2(fx, fz))

    # -- calibration -----------------------------------------------------------
    def calibrate(self, x: float, y: float, z: float) -> bool:
        """Find the global holding (x, y, z) in the executable's writable data (read-only search)."""
        if not self.h:
            return False
        import numpy as np
        hits = []
        addr, end, mbi = self.base, self.base + self.size, _MBI()
        while addr < end and _k32.VirtualQueryEx(self.h, addr, ctypes.byref(mbi), ctypes.sizeof(mbi)):
            if mbi.State == MEM_COMMIT and mbi.Protect in WRITABLE:
                n = min(mbi.RegionSize, end - mbi.BaseAddress)
                for at in range(0, n if n < (1 << 28) else 0, PIECE):
                    # 12 bytes over: a position on the seam of two pieces is seen by the first
                    data = self._read(mbi.BaseAddress + at, min(PIECE + 12, n - at))
                    if self._stop.is_set() or not self.s.get("livePosition"):
                        return False
                    time.sleep(0.004)
                    if not data or len(data) < 16:
                        continue
                    a = np.frombuffer(data[: len(data) // 4 * 4], dtype=np.float32)
                    with np.errstate(all="ignore"):
                        m = ((np.abs(a[:-3] - x) < 1.5) & (np.abs(a[1:-2] - y) < 1.5)
                             & (np.abs(a[2:-1] - z) < 1.5) & (a[3:] == 0))
                    for i in np.nonzero(m)[0]:
                        hits.append(mbi.BaseAddress - self.base + at + int(i) * 4)
            addr = mbi.BaseAddress + mbi.RegionSize
        if not hits:
            return False
        off = DEFAULT_OFFSET if DEFAULT_OFFSET in hits else hits[0]
        self.offset = off
        saved = dict(self.s.get("liveOffsets") or {})
        saved = {k: v for k, v in saved.items() if k == self.build or len(saved) < 4}
        saved[self.build] = off
        self.s.set("liveOffsets", saved)
        return True

    def saw_save(self, player: dict | None, mtime: float, heroes: list[dict] | None = None) -> None:
        """The save changed: if the game is running and the position global is lost, a fresh
        save is the moment the character stands exactly at the saved position."""
        if not player or not self.h:
            return
        key = (mtime, player.get("x"))
        if key == self._last_save:
            return
        self._last_save = key
        age = time.time() - mtime
        if age > 20:
            return
        cur = self._xyz(self.offset) if self.offset is not None else None
        reach = 50 + 30 * max(0.0, age)  # on a horse a few seconds after the save, the place is right and far from it
        # any of the characters: playing as Damiane, only Kliff was compared, the position never "matched" and the
        # game's memory was searched again after every save
        if cur and any(abs(cur[0] - h["x"]) < reach and abs(cur[2] - h["z"]) < reach for h in [player, *(heroes or [])]):
            return
        if self._searches >= SEARCHES:  # not where this version of the game keeps it: stop looking
            if not _plausible(cur):
                self._lost = self.pid  # and let go of the game: there is nothing to read in it
            return
        self._searches += 1
        self.calibrate(player["x"], player["y"], player["z"])
        if self.yaw is None:
            self.yaw = player.get("yaw")

    # -- loop ------------------------------------------------------------------
    def run(self, seed_yaw: Callable[[], float | None] = lambda: None) -> None:
        last_find = 0.0
        while not self._stop.is_set():
            if not self.s.get("livePosition"):
                if self.h:
                    self._close()
                self.state = "off"
                time.sleep(1.0)
                continue
            try:
                if self.h and (self._lost == self.pid or not self._alive()):
                    self._close()
                if not self.h:
                    self.state = "waiting"
                    if time.time() - last_find > 3:
                        last_find = time.time()
                        if self._attach():
                            self.yaw = seed_yaw()
                    if not self.h:
                        time.sleep(1.0)
                        continue
                with self._lock:
                    v = self._xyz(self.offset) if self.offset is not None else None
                if not _plausible(v):
                    self.state = "searching"
                    if self.pos is not None:
                        self.pos = None
                        self.on_change(None)
                    time.sleep(1.0)
                    continue
                self.state = "live"
                x, y, z = v
                p = self.pos
                cam = self._camera_yaw(x, z)
                turned = cam is not None and (self.yaw is None or abs((cam - self.yaw + 180) % 360 - 180) > 2)
                if turned:
                    self.yaw = cam
                if turned or p is None or abs(p["x"] - x) > 0.05 or abs(p["y"] - y) > 0.05 or abs(p["z"] - z) > 0.05:
                    if p is not None and cam is None:
                        dx, dz = x - p["x"], z - p["z"]
                        if 0.3 < math.hypot(dx, dz) < 200:   # walking or riding: face where we go
                            # same convention as the save's yaw: compass heading, 90 = east (+x)
                            self.yaw = math.degrees(math.atan2(dx, dz))
                    self.pos = {"x": x, "y": y, "z": z, "yaw": self.yaw if self.yaw is not None else 0.0, "live": True}
                    self.on_change(self.pos)
            except Exception:
                import traceback
                traceback.print_exc()
                self._close()
                time.sleep(2.0)
            time.sleep(TICK)

    def stop(self) -> None:
        self._stop.set()
