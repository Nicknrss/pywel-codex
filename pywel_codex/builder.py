"""The heavy work (reading the game's packs, drawing the map) in a process of its own.

It runs at a low priority, gives every byte back to the system when it ends, and can be stopped at once:
the server stops it when the game is opened and starts it again when the game is closed.
"""

from __future__ import annotations

import json
import multiprocessing
import time
import traceback
from pathlib import Path
from typing import Callable

from . import gentle


def _catalog(game: str, locale: str, out: str, log, progress) -> None:
    from .data.extract import build_catalog
    build_catalog(Path(game), locale, Path(out), log=log)


def _map(game: str, catalog: str, out: str, log, progress) -> None:
    from .mapgen import render
    render(Path(game), Path(out), log=log, progress=progress, catalog=json.loads(Path(catalog).read_text("utf-8")))


def _names(game: str, catalog: str, out: str, log, progress) -> None:
    from .data import aliases
    from .gamefs.archive import GameFS
    aliases.build(GameFS(game), json.loads(Path(catalog).read_text("utf-8")), Path(out), log)


def _images(game: str, catalog: str, out: str, log, progress) -> None:
    from .data import images
    from .gamefs.archive import GameFS
    fs = GameFS(game)
    images.write(fs, images.index(fs), images.used_in(json.loads(Path(catalog).read_text("utf-8"))), Path(out))


TASKS = {"catalog": _catalog, "map": _map, "names": _names, "images": _images}


def _child(conn, stop, task: str, args: dict) -> None:
    gentle.end_with_parent()
    gentle.lower_priority()

    def check():
        if stop.is_set():
            raise gentle.Cancelled
    gentle.checkpoint = check
    last = [0.0]

    def log(msg):
        check()
        conn.send(("log", str(msg)))

    def progress(p):
        check()
        if time.monotonic() - last[0] > 0.25:  # hundreds of tiles: the window needs only a few of these
            last[0] = time.monotonic()
            conn.send(("progress", float(p)))
    try:
        check()
        TASKS[task](**args, log=log, progress=progress)
        conn.send(("done", None))
    except gentle.Cancelled:
        conn.send(("stopped", None))
    except Exception as e:
        traceback.print_exc()
        conn.send(("error", f"{type(e).__name__}: {e}"))
    finally:
        conn.close()


def run(task: str, args: dict, log: Callable = lambda m: None, progress: Callable = lambda p: None,
        should_stop: Callable[[], bool] = lambda: False) -> bool:
    """Do one task; True when it finished, False when `should_stop` called it off. Errors come back as RuntimeError."""
    ctx = multiprocessing.get_context("spawn")
    mine, theirs = ctx.Pipe(duplex=False)
    stop = ctx.Event()
    p = ctx.Process(target=_child, args=(theirs, stop, task, args), name=f"pywel-{task}")
    p.start()
    theirs.close()
    result, stopping = None, 0.0
    try:
        while result is None:
            if not stopping and should_stop():
                stop.set()
                stopping = time.monotonic()
            if stopping and time.monotonic() - stopping > 3:
                result = ("stopped", None)
                break
            try:
                if not mine.poll(0.5):
                    if not p.is_alive() and not mine.poll(0):
                        result = ("error", f"the reader closed by itself (code {p.exitcode})")
                    continue
                kind, value = mine.recv()
            except (EOFError, OSError):
                p.join(5)
                result = ("error", f"the reader closed by itself (code {p.exitcode})")
                break
            if kind == "log":
                log(value)
            elif kind == "progress":
                progress(value)
            else:
                result = (kind, value)
    finally:
        if result and result[0] == "done":
            p.join(10)
        if p.is_alive():
            p.terminate()
            p.join(5)
        mine.close()
    if result[0] == "error":
        raise RuntimeError(result[1])
    return result[0] == "done"
