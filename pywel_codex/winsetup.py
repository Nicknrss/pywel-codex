"""Windows install helpers shared by the installer (setup.exe) and the app's own uninstaller.

Everything goes under the current user: no administrator rights, nothing outside
%LOCALAPPDATA%\\Programs\\PywelCodex, the Start menu, the desktop and one HKCU registry key.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from . import APP_NAME, __version__, portable

EXE = "PywelCodex.exe"
OURS = (EXE, "_internal", "ps5")  # all the installer puts in the install folder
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


def own_folder(d: Path) -> Path:
    """The folder to install in for the one chosen: a folder that already holds other things gets a
    PywelCodex folder inside, so installing and uninstalling never touch what is not ours."""
    try:
        if d.is_dir() and not (d / EXE).is_file() and any(d.iterdir()):
            return d / "PywelCodex"
    except OSError:
        pass
    return d


def close_running() -> None:
    """Ask the open copy of the app, if there is one, to quit."""
    import json
    import time
    import urllib.request
    from .settings import Settings
    url = f"http://127.0.0.1:{Settings().get('port')}"
    try:
        with urllib.request.urlopen(url + "/api/status", timeout=2) as r:
            if "version" not in json.loads(r.read()):
                return
        req = urllib.request.Request(url + "/api/quit", data=b"{}", method="POST", headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=3).close()
        time.sleep(1.5)
    except (OSError, ValueError):
        pass


def cleanup_script(here: Path, data: Path | None, pid: int) -> str:
    """What removes the program once it has closed (a running exe cannot delete itself): only the files the
    installer put there, and the folder itself when nothing else is left in it."""
    q = lambda p: "'" + str(p).replace("'", "''") + "'"
    whole = [data] if data else []
    return ("$ErrorActionPreference='SilentlyContinue';"
            f"Wait-Process -Id {pid} -Timeout 120;"
            f"$t=@({','.join(q(p) for p in [here / n for n in OURS] + whole)});"
            "for($i=0;$i -lt 20;$i++){"
            "$t|Where-Object{Test-Path -LiteralPath $_}|ForEach-Object{Remove-Item -LiteralPath $_ -Recurse -Force};"
            "if(-not($t|Where-Object{Test-Path -LiteralPath $_})){break};Start-Sleep -Milliseconds 500};"
            f"if((Test-Path -LiteralPath {q(here)}) -and -not(Get-ChildItem -LiteralPath {q(here)} -Force))"
            f"{{Remove-Item -LiteralPath {q(here)} -Force}}")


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
    if not getattr(sys, "frozen", False) or not (here / EXE).is_file() or portable.home():  # portable: its folder is deleted by hand
        print("Só a versão instalada pode ser desinstalada assim.", file=sys.stderr)
        return 1
    if not quiet and _msg(_t("un_ask"), 0x4 | 0x20) != 6:  # MB_YESNO | MB_ICONQUESTION -> IDYES
        return 0
    keep_data, done_text = True, "" if quiet else _t("un_done")  # read before the settings go away
    if not quiet:
        keep_data = _msg(_t("un_keep"), 0x4 | 0x20) == 6
    close_running()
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
    from .settings import app_dir
    # NO_WINDOW alone: together with DETACHED_PROCESS Windows ignores it, and a console window showed up
    subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                      cleanup_script(here, None if keep_data else app_dir(), os.getpid())],
                     creationflags=NO_WINDOW, close_fds=True, cwd=os.environ.get("TEMP", "C:\\"),
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not quiet:
        _msg(done_text, 0x40)
    return 0
