"""The edition without internet access (tools/nexus.py): sites such as Nexus Mods do not take programs that go online.

It is the same program with a folder `offline` next to its code, holding what would come from the project's website.
With it there, nothing is downloaded, no update is looked for and no console is reached; server.py also forbids the
pages to load anything from outside."""

from __future__ import annotations

import sys
from pathlib import Path

DATA = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "offline"
OFFLINE = DATA.is_dir()


def site_file(rel: str) -> bytes:
    """A file of the website that came with the program."""
    f = (DATA / rel).resolve()
    if DATA.resolve() not in f.parents or not f.is_file():
        raise OSError("this edition does not go online")
    return f.read_bytes()
