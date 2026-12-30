"""Pack the edition without internet access, for Nexus Mods: a plain zip, no installer, no PS5 program.

    python tools/nexus.py        after build.ps1: dist/PywelCodex-<version>-offline.zip
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pywel_codex import __version__  # noqa: E402
from pywel_codex.settings import SUPPORTED_LOCALES  # noqa: E402

NOTE = f"""Pywel Codex {__version__}, offline edition

1. Extract the whole folder anywhere, for example in Documents. Do not put it in the game's folder.
2. Open PywelCodex.exe with the game closed. The first time, it reads the game's files and draws the map: a few minutes.
3. Play. Your progress updates each time the game saves.

This edition does not connect to the internet: it does not download anything or update itself.
For a new version, download it again and replace the folder. Your settings and marks are kept.
It only reads: it never changes the game or your saves.
To remove it, delete the folder and %LOCALAPPDATA%\\PywelCodex.

Not in this edition, because they need the internet: bringing saves from Xbox and PS5, achievement pictures.
Source code (MIT): https://github.com/Nicknrss/pywel-codex
"""


def main() -> None:
    src, out = ROOT / "dist" / "PywelCodex", ROOT / "build" / "offline" / "PywelCodex"
    shutil.rmtree(out.parent, ignore_errors=True)
    shutil.copytree(src, out, ignore=lambda d, names: ["ps5"] if Path(d) == src else [])
    data = out / "_internal" / "offline"
    shutil.copytree(ROOT / "docs" / "community", data / "community", ignore=shutil.ignore_patterns(".*"))
    (data / "data").mkdir()
    for loc in SUPPORTED_LOCALES:
        name = f"data/achievements_{loc}.json"
        (data / name).write_bytes(subprocess.run(["git", "show", f"origin/gh-pages:{name}"], cwd=ROOT, check=True, capture_output=True).stdout)
    (out / "README.txt").write_text(NOTE, "utf-8")
    for f in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        shutil.copyfile(ROOT / f, out / f)
    z = ROOT / "dist" / f"PywelCodex-{__version__}-offline.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as a:
        for f in sorted(out.rglob("*")):
            if f.is_file():
                a.write(f, f.relative_to(out.parent))
    print(z, round(z.stat().st_size / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
