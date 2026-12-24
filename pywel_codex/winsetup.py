"""Windows install helpers shared by the installer (setup.exe) and the app's own uninstaller.

Everything goes under the current user: no administrator rights, nothing outside
%LOCALAPPDATA%\\Programs\\PywelCodex, the Start menu, the desktop and one HKCU registry key.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from . import APP_NAME, __version__

EXE = "PywelCodex.exe"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\PywelCodex"
NO_WINDOW = 0x08000000


def default_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "Programs" / "PywelCodex"


def start_menu_dir() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs"


def desktop_dir() -> Path:
    try:  # the real desktop (it may be redirected to OneDrive)
        import ctypes
        from ctypes import wintypes
        buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
        ctypes.windll.shell32.SHGetFolderPathW(None, 0x0010, None, 0, buf)
        if buf.value:
            return Path(buf.value)
    except Exception:
        pass
    return Path.home() / "Desktop"


def shortcut_paths() -> list[Path]:
    return [start_menu_dir() / f"{APP_NAME}.lnk", desktop_dir() / f"{APP_NAME}.lnk"]


def make_shortcut(lnk: Path, target: Path, args: str = "", desc: str = APP_NAME) -> None:
    """Create a .lnk through the shell's own COM object (WScript.Shell)."""
    lnk.parent.mkdir(parents=True, exist_ok=True)
    q = lambda s: str(s).replace("'", "''")
    ps = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{q(lnk)}');"
          f"$s.TargetPath='{q(target)}';$s.Arguments='{q(args)}';$s.WorkingDirectory='{q(target.parent)}';"
          f"$s.IconLocation='{q(target)},0';$s.Description='{q(desc)}';$s.Save()")
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                   check=False, creationflags=NO_WINDOW, timeout=30)


def register(install_dir: Path, size_kb: int) -> None:
    import winreg
    exe = install_dir / EXE
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as k:
        vals = {
            "DisplayName": APP_NAME, "DisplayVersion": __version__, "Publisher": "Pywel Codex",
            "DisplayIcon": f'"{exe}",0', "InstallLocation": str(install_dir),
            "UninstallString": f'"{exe}" --uninstall', "QuietUninstallString": f'"{exe}" --uninstall --quiet',
            "URLInfoAbout": "https://github.com/Nicknrss/pywel-codex",
        }
        for n, v in vals.items():
            winreg.SetValueEx(k, n, 0, winreg.REG_SZ, v)
        for n, v in (("NoModify", 1), ("NoRepair", 1), ("EstimatedSize", size_kb)):
            winreg.SetValueEx(k, n, 0, winreg.REG_DWORD, v)


def installed_dir() -> Path | None:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as k:
            p = Path(winreg.QueryValueEx(k, "InstallLocation")[0])
            return p if (p / EXE).is_file() else None
    except OSError:
        return None


def _msg(text: str, flags: int) -> int:
    import ctypes
    return ctypes.windll.user32.MessageBoxW(None, text, APP_NAME, flags | 0x00010000)  # MB_SETFOREGROUND


def _t(key: str) -> str:
    from .settings import Settings
    from .setup_texts import text
    return text(Settings().get("locale"), key)


def uninstall(quiet: bool = False) -> int:
    """Called as ``PywelCodex.exe --uninstall``: remove shortcuts, the registry entry and the program folder."""
    here = Path(sys.executable).resolve().parent
    if not getattr(sys, "frozen", False) or not (here / EXE).is_file():
        print("Só a versão instalada pode ser desinstalada assim.", file=sys.stderr)
        return 1
    if not quiet and _msg(_t("un_ask"), 0x4 | 0x20) != 6:  # MB_YESNO | MB_ICONQUESTION -> IDYES
        return 0
    keep_data, done_text = True, "" if quiet else _t("un_done")  # read before the settings go away
    if not quiet:
        keep_data = _msg(_t("un_keep"), 0x4 | 0x20) == 6
    for lnk in shortcut_paths():
        try:
            lnk.unlink()
        except OSError:
            pass
    try:
        import winreg
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
    except OSError:
        pass
    targets = [here]
    if not keep_data:
        from .settings import app_dir
        targets.append(app_dir())
    # the running exe cannot delete itself: a detached shell waits a moment, then removes the folders
    rm = " & ".join(f'rmdir /s /q "{t}"' for t in targets)
    subprocess.Popen(f'cmd /c ping 127.0.0.1 -n 3 >nul & {rm}', creationflags=NO_WINDOW | 0x00000008,
                     close_fds=True, cwd=os.environ.get("TEMP", "C:\\"))
    if not quiet:
        _msg(done_text, 0x40)
    return 0
