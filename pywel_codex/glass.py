"""The overlay on top of the game itself (Windows): no frame, see-through, and clicks and keys go to the game.

It is an ordinary window with a few of Windows' own styles; nothing is put into the game or drawn by it. So it
shows over a game in a window or in borderless full screen, not over exclusive full screen.
As the window then takes no clicks, a key combination brings it back (and the main window can always close it).
"""

from __future__ import annotations

import os
import threading
from typing import Callable

HOTKEY = "Ctrl+Shift+F9"
OPACITY = (0.3, 1.0)

if os.name == "nt":
    import ctypes
    import ctypes.wintypes as wt

    _u32 = ctypes.WinDLL("user32", use_last_error=True)
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _u32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    _u32.GetWindowLongPtrW.argtypes = [wt.HWND, ctypes.c_int]
    _u32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    _u32.SetWindowLongPtrW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_ssize_t]
    _u32.SetLayeredWindowAttributes.argtypes = [wt.HWND, wt.DWORD, ctypes.c_ubyte, wt.DWORD]
    _u32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT]
    _u32.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
    _u32.UnregisterHotKey.argtypes = [wt.HWND, ctypes.c_int]
    _u32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
    _u32.PostThreadMessageW.argtypes = [wt.DWORD, wt.UINT, wt.WPARAM, wt.LPARAM]

GWL_STYLE, GWL_EXSTYLE = -16, -20
FRAME = 0x00C00000 | 0x00040000            # WS_CAPTION | WS_THICKFRAME
GLASS = 0x00080000 | 0x20 | 0x08000000     # WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE
TOPMOST, NOTOPMOST = -1, -2
SAME_BOX = 0x1 | 0x2 | 0x10 | 0x20         # SWP_NOSIZE | NOMOVE | NOACTIVATE | FRAMECHANGED


def opacity(v) -> float:
    return min(OPACITY[1], max(OPACITY[0], float(v))) if isinstance(v, (int, float)) else 0.92


def put_on(hwnd: int, see: float) -> tuple[int, int]:
    """Make the window glass; returns the styles it had, for `take_off`."""
    was = _u32.GetWindowLongPtrW(hwnd, GWL_STYLE), _u32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
    _u32.SetWindowLongPtrW(hwnd, GWL_STYLE, was[0] & ~FRAME)
    _u32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, was[1] | GLASS)
    _u32.SetLayeredWindowAttributes(hwnd, 0, round(opacity(see) * 255), 0x2)
    _u32.SetWindowPos(hwnd, TOPMOST, 0, 0, 0, 0, SAME_BOX)
    return was


def take_off(hwnd: int, was: tuple[int, int], on_top: bool) -> None:
    _u32.SetLayeredWindowAttributes(hwnd, 0, 255, 0x2)
    _u32.SetWindowLongPtrW(hwnd, GWL_STYLE, was[0])
    _u32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, was[1])
    _u32.SetWindowPos(hwnd, TOPMOST if on_top else NOTOPMOST, 0, 0, 0, 0, SAME_BOX)


class Hotkey:
    """Ctrl+Shift+F9 anywhere in Windows, for as long as the overlay is open."""

    def __init__(self, pressed: Callable[[], None]):
        self.pressed, self.ok, self._tid = pressed, False, 0
        ready = threading.Event()
        self._t = threading.Thread(target=self._run, args=(ready,), daemon=True, name="hotkey")
        self._t.start()
        ready.wait(2)

    def _run(self, ready) -> None:
        self._tid = _k32.GetCurrentThreadId()
        self.ok = bool(_u32.RegisterHotKey(None, 1, 0x2 | 0x4 | 0x4000, 0x78))  # Ctrl, Shift, no repeat; F9
        msg = wt.MSG()
        _u32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)  # the thread has a message queue from here on
        ready.set()
        if not self.ok:
            return
        while _u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0312:  # WM_HOTKEY
                try:
                    self.pressed()
                except Exception:
                    import traceback
                    traceback.print_exc()
        _u32.UnregisterHotKey(None, 1)

    def stop(self) -> None:
        if self.ok:
            _u32.PostThreadMessageW(self._tid, 0x12, 0, 0)  # WM_QUIT
            self.ok = False
