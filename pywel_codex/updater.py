"""Updates from the project's GitHub releases.

On every start the app asks GitHub for the latest release. When it is newer than the running
version, the page offers it (or, with auto-update on, installs it right away): on Windows the
release's setup.exe runs in update mode, waits for this process to close and starts the new
version (the portable edition is replaced in its own folder, see portable.py); on Linux the release archive replaces the installed folder and the app restarts.
"""

from __future__ import annotations

import json
import os
import platform
import re
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

from . import __version__, portable
from .edition import OFFLINE
from .settings import app_dir

REPO = "Nicknrss/pywel-codex"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
PAGE = f"https://github.com/{REPO}/releases/latest"


def _ver(v: str) -> tuple:
    """(major, minor, patch, final?, pre-release number): 1.0.0-beta < 1.0.0-beta.2 < 1.0.0."""
    v = (v or "").lower().lstrip("v")
    m = re.match(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?(.*)", v)
    if not m:
        return (0,)
    nums = tuple(int(x or 0) for x in m.group(1, 2, 3))
    rest = m.group(4)
    if re.search(r"(alpha|beta|rc|a|b)", rest):
        pre = re.findall(r"\d+", rest)
        return nums + (0, int(pre[0]) if pre else 0)
    return nums + (1, 0)


def _get(url: str, accept: str = "application/vnd.github+json", timeout: float = 15):
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": "PywelCodex-updater"})
    tok = os.environ.get("PYWEL_GITHUB_TOKEN")
    if tok:
        req.add_header("Authorization", f"Bearer {tok}")
    return urllib.request.urlopen(req, timeout=timeout)


# the release assets with a fixed name (published on every release), for the check without the API
MAC_ASSET = "PywelCodex-macOS-%s.dmg" % ("AppleSilicon" if platform.machine() == "arm64" else "Intel")
FIXED_ASSET = "PywelCodex-Setup.exe" if os.name == "nt" else MAC_ASSET if sys.platform == "darwin" else "PywelCodex-linux-x86_64.tar.gz"


def fixed_asset() -> str:
    return portable.ASSET if portable.home() else FIXED_ASSET


def latest_from_page() -> tuple[str, str]:
    """(tag, page url) from github.com's own /releases/latest redirect: unlike the REST API it has
    no 60-requests-an-hour limit per address, which a shared or busy connection runs out of."""
    req = urllib.request.Request(PAGE, method="HEAD", headers={"User-Agent": "PywelCodex-updater"})
    with urllib.request.urlopen(req, timeout=15) as r:
        url = r.geturl()
    m = re.search(r"/releases/tag/([^/?#]+)", url)
    if not m:
        raise ValueError(f"no release tag in {url}")
    return urllib.parse.unquote(m.group(1)), url


def asset_name_matches(name: str) -> bool:
    n = name.lower()
    if portable.home():
        return n == portable.ASSET.lower()
    if os.name == "nt":
        return n.endswith(".exe") and "setup" in n
    if sys.platform == "darwin":
        return n == MAC_ASSET.lower()
    return n.endswith(".tar.gz") and "linux" in n


class Updater:
    def __init__(self, emit=None):
        self.emit = emit or (lambda *a: None)
        self.state = {"current": __version__, "latest": None, "available": False, "checking": False,
                      "error": None, "notes": "", "url": PAGE, "installing": False, "progress": 0.0,
                      "frozen": bool(getattr(sys, "frozen", False)), "checked": None,
                      "manual": sys.platform == "darwin"}
        self._asset = None
        self._lock = threading.Lock()

    def check(self) -> dict:
        if OFFLINE:
            return self.state
        with self._lock:
            self.state.update(checking=True, error=None)
        try:
            try:
                with _get(API) as r:
                    rel = json.loads(r.read())
                tag = rel.get("tag_name") or ""
                self._asset = next((a for a in rel.get("assets", []) if asset_name_matches(a["name"])), None)
                notes, url = (rel.get("body") or "")[:4000], rel.get("html_url") or PAGE
            except Exception:  # the API's hourly limit (403), or it is down: the release page still answers
                tag, url = latest_from_page()
                self._asset = {"name": fixed_asset(), "size": 0,
                               "browser_download_url": f"https://github.com/{REPO}/releases/download/{tag}/{fixed_asset()}"}
                notes = ""
            if portable.home() and portable.failed(tag, app_dir()):
                self._asset = None  # could not take its place last time: by hand, from the release page
            newer = _ver(tag) > _ver(__version__)
            self.state.update(latest=tag.lstrip("v"), available=newer, notes=notes, url=url, hasAsset=bool(self._asset))
        except Exception as e:  # offline, private repository…
            code = getattr(e, "code", None)
            self.state["error"] = "not-found" if code == 404 else "offline"
        finally:
            self.state.update(checking=False, checked=time.time())
        self.emit("update", self.state)
        return self.state

    def check_async(self) -> None:
        threading.Thread(target=self.check, daemon=True, name="update-check").start()

    # -- install ------------------------------------------------------------------
    def install(self, on_quit) -> dict:
        """Download the release asset and hand over to it. on_quit() closes the app."""
        if not self._asset or not self.state["available"]:
            return {"ok": False, "error": "no-update"}
        if sys.platform == "darwin":  # a Mac app is replaced by dragging the new one over it
            return {"ok": False, "error": "manual", "url": self._asset["browser_download_url"]}
        if not self.state["frozen"]:
            return {"ok": False, "error": "source", "url": self.state["url"]}
        if self.state["installing"]:
            return {"ok": True}
        self.state["installing"] = True
        threading.Thread(target=self._install, args=(on_quit,), daemon=True, name="update-install").start()
        return {"ok": True}

    def _download(self) -> Path:
        a = self._asset
        dest = Path(tempfile.gettempdir()) / "PywelCodex-update" / a["name"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        with _get(a["browser_download_url"], accept="application/octet-stream", timeout=60) as r, open(dest, "wb") as f:
            total = int(r.headers.get("Content-Length") or a.get("size") or 0)
            got = 0
            while True:
                chunk = r.read(1 << 16)
                if not chunk:
                    break
                f.write(chunk)
                got += len(chunk)
                if total:
                    self.state["progress"] = got / total
                    if got % (1 << 20) < (1 << 16):
                        self.emit("update", self.state)
        return dest

    def _install(self, on_quit) -> None:
        try:
            f = self._download()
            if portable.home():
                new = portable.stage(f, app_dir())
                f.unlink(missing_ok=True)
                portable.launch(new / portable.EXE, "--swap", str(portable.home()), "--wait", str(os.getpid()))
                time.sleep(0.5)
                on_quit()
            elif os.name == "nt":
                # the installer waits for this process, installs silently and starts the new version
                flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
                subprocess.Popen([str(f), "/update", f"/wait={os.getpid()}", f"/dir={Path(sys.executable).resolve().parent}"], creationflags=flags, close_fds=True)
                time.sleep(0.5)
                on_quit()
            else:
                target = Path(sys.executable).resolve().parent
                with tarfile.open(f) as tf:
                    root = os.path.commonpath([m.name for m in tf.getmembers()])
                    for m in tf.getmembers():
                        rel = Path(m.name).relative_to(root) if root else Path(m.name)
                        if not rel.parts or m.issym() or m.islnk() or ".." in rel.parts:
                            continue
                        out = target / rel
                        if m.isdir():
                            out.mkdir(parents=True, exist_ok=True)
                            continue
                        out.parent.mkdir(parents=True, exist_ok=True)
                        tmp = out.with_name(out.name + ".new")
                        with tf.extractfile(m) as src, open(tmp, "wb") as dst:
                            dst.write(src.read())
                        os.chmod(tmp, m.mode | 0o200)
                        os.replace(tmp, out)
                os.execv(sys.executable, [sys.executable] + sys.argv[1:])
        except Exception as e:
            self.state.update(installing=False, error="install-failed: " + str(e)[:200])
            self.emit("update", self.state)
