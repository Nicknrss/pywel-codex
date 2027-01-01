"""Local HTTP server: serves the web UI, the JSON API and live updates (SSE)."""

from __future__ import annotations

import hmac
import json
import secrets
import re
import math
import mimetypes
mimetypes.add_type("image/webp", ".webp")  # Windows registries may not know it
import os
import queue
import shutil
import socket
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from . import __version__, builder, gentle, portable, savefile, steam, stores
from .compute import Model
from .gamewatch import GameWatch, report as game_report
from .live import LiveReader, supported as live_supported
from .manual import Manual
from .data import aliases as aliases_mod
from .data import images as images_mod
from .data.extract import CATALOG_REV, CATALOG_VERSION, fingerprint
from .edition import OFFLINE, site_file as packed_file
from .mapgen import MAP_VERSION
from .save.progress import list_slots, read_progress
from .save.reader import SaveError, settled
from .settings import Settings, app_dir, resource
from .updater import Updater
from .ps5 import Ps5, supported as ps5_supported
from .xbox import Cloud

WEB = resource("web")
GUIDES = resource("guides")
PLATFORM = "windows" if os.name == "nt" else "macos" if sys.platform == "darwin" else "linux"
SITE = "https://pywel-codex.github.io/"


def site_get(rel: str, limit: int = 40_000_000) -> bytes | None:
    """A file of the project's own website (None when it has no such file)."""
    if OFFLINE:
        return packed_file(rel)
    import gzip
    import urllib.error
    import urllib.request
    req = urllib.request.Request(SITE + quote(rel), headers={"User-Agent": "PywelCodex", "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read(limit + 1)
            if len(raw) > limit:
                raise OSError("file too big")
            return gzip.decompress(raw) if r.headers.get("Content-Encoding") == "gzip" else raw
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def put(path: Path, raw: bytes) -> None:
    """Write whole or not at all: another request may be reading it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{threading.get_ident()}.tmp")
    tmp.write_bytes(raw)
    try:
        os.replace(tmp, path)
    except OSError:
        tmp.unlink(missing_ok=True)


REVEAL_UNITS = 100  # the game's map clears this far around the walked trail (fitted on its map screen)


def veil_png(fog, leaf_png) -> bytes | None:
    import io
    import numpy as np
    from PIL import Image, ImageFilter
    rgb = np.asarray(Image.open(leaf_png).convert("RGB"))
    leaf = rgb[..., 0].astype(np.int32) + rgb[..., 1].astype(np.int32) * 256
    if leaf.shape != fog.shape:  # regions.png of the website's map: the same land on another grid
        from . import mapgen as g
        at = (np.arange(fog.shape[0]) + 0.5) * g.BMP_UPP
        px = ((g.BMP_X0 + at - g.ORIGIN_X) / g.GRID_UNITS * leaf.shape[1]).astype(int)
        py = ((g.ORIGIN_Z - g.BMP_Z0 + at) / g.GRID_UNITS * leaf.shape[0]).astype(int)
        inside = lambda v, n: (v >= 0) & (v < n)
        leaf = np.where(inside(py, leaf.shape[0])[:, None] & inside(px, leaf.shape[1])[None],
                        leaf[np.ix_(py.clip(0, leaf.shape[0] - 1), px.clip(0, leaf.shape[1] - 1))], 0)
    n = leaf.shape[0] // 2
    walked = fog.reshape(n, 2, n, 2).any(axis=(1, 3))
    play = (leaf > 0).reshape(n, 2, n, 2).any(axis=(1, 3))  # off-limits and unmapped: never veiled
    r = max(1, REVEAL_UNITS // 20)
    near = Image.fromarray(walked.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(2 * r + 1))
    veil = (play & ~(np.asarray(near) > 0)).astype(np.uint8) * 255
    a = Image.fromarray(veil, "L").filter(ImageFilter.GaussianBlur(1.6))
    im = Image.merge("RGBA", (Image.new("L", (n, n), 255),) * 3 + (a,))
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def sound(model: Model) -> bool:
    """Whether the game's files gave a whole guide. Another version of the game can read "fine" and come out
    empty, and then every page says 0% whatever is in the save."""
    try:
        o = model.overview(None, {"available": False, "items": [], "unlocked": 0, "total": 0})
        return o["main"][1] >= 20 and o["challenges"][1] >= 200 and o["knowledge"][1] >= 2000
    except Exception:
        traceback.print_exc()
        return False


class State:
    """Everything the server knows; guarded by one lock."""

    def __init__(self, settings: Settings):
        self.s = settings
        self.lock = threading.RLock()
        self.manual = Manual(app_dir() / "manual.json")
        self.catalog: dict | None = None
        self.catalog_raw: bytes | None = None
        self.model: Model | None = None
        self.progress: dict | None = None
        self.progress_slot: str | None = None
        self.progress_mtime = 0.0
        self.progress_error: str | None = None
        self.job = {"running": False, "step": "", "pct": 0.0, "error": None, "waiting": False}
        self.poor = False  # the catalog made from this game is not whole
        self.build_now = False  # the player asked to read the game's files with the game open
        self.listeners: list[queue.Queue] = []
        self.steam_cache: tuple[float, str, dict] | None = None
        self.game_dir: Path | None = None
        self.xbox = Cloud(lambda names, asked: self._on_console("xbox", names, asked))
        self.ps5 = Ps5(lambda names, asked: self._on_console("ps5", names, asked))
        self.site_missing: set[str] = set()
        self.play_cache: tuple[float, dict] | None = None
        self.reveal_cache: tuple | None = None
        self.updater = Updater(self.emit)
        self.lan_httpd: ThreadingHTTPServer | None = None
        self.handler = None
        self.on_quit = lambda: os._exit(0)
        self.on_show = None  # bring the UI to the front when a second copy is started
        self.windowed = False
        self._game_was = False
        self.live = LiveReader(settings, self._on_live) if live_supported() else None
        self.other_at = -1e9  # when a phone or another device last asked for something
        self.gamewatch = GameWatch(app_dir() / "game-runs.json", self._facts, self._on_game_end)

    def _on_game_end(self, r: dict) -> None:
        """The game did not close the usual way. After a crash the only part of the app that reads the running game
        stays off until the player turns it on again (#21)."""
        if r["state"] == "crash" and r.get("live") and self.s.get("livePosition"):
            self.s.set("livePosition", False)
            r = {**r, "liveOff": True}
        self.emit("gameclosed", r)

    def _facts(self) -> dict:
        """What the app is doing next to the game, for the notes on how its runs end."""
        return {"live": bool(self.live and self.live.h), "searches": self.live._searches if self.live else 0,
                "other": time.monotonic() - self.other_at < 60}

    def drop_empty_answers(self) -> None:
        """At the start: a questionnaire with nothing in it must not hide a save that is there."""
        if self.manual.data.get("enabled") and not self.manual.has_marks() and self.current_slot():
            self.use_save()

    def _on_live(self, pos: dict | None) -> None:
        self.emit("live", {"player": pos})

    def use_save(self) -> None:
        """The save takes over from the questionnaire; the marks stay."""
        if self.manual.data.get("enabled"):
            self.manual.update({"enabled": False, "asked": True})

    def _on_console(self, box: str, names: list[str], asked: bool) -> None:
        """Saves came from the Xbox cloud or a PS5: show the newest of them, when the player asked for it."""
        ids = {f"{box}-cloud/{n}" for n in names}
        every = list_slots(Path(self.s.get("saveDir")) if self.s.get("saveDir") else None)
        mine = [sl for sl in every if sl["id"] in ids]
        cur = self.current_slot()
        if asked and mine:
            if cur["id"] not in ids:
                # the PC's own saves stay out of the way; with none, "most recent" lets them in if they show up later
                self.s.set("slot", mine[0]["id"] if every[0] is not mine[0] or any("-cloud/" not in x["id"] for x in every) else "auto")
            self.use_save()
        elif not names and str(self.s.get("slot")).startswith(f"{box}-cloud/"):
            self.s.set("slot", "auto")
        if names and not self.game_dir and not self.resolve_game() and not self.s.get("siteData"):
            self.s.set("siteData", True)
            self.ensure_data()
        self.refresh_progress(force=True)
        self.emit("progress", {})

    # -- no game on this PC: the website's copy of the data -----------------------
    def from_site(self) -> bool:
        return not self.own_game() and bool(self.s.get("siteData") or self.game_dir)

    def own_game(self) -> Path | None:
        """The installed game, unless its files could not be read whole (until it is updated or read again by hand)."""
        return self.game_dir if self.game_dir and self.s.get("badGame") != fingerprint(self.game_dir) else None

    def map_from_site(self) -> bool:
        try:
            return bool(json.loads((self.map_dir() / "map.json").read_text("utf-8")).get("site"))
        except (OSError, ValueError):
            return False

    def site_file(self, rel: str, dest: Path) -> None:
        """Bring one picture or map tile from the website the first time it is asked for."""
        if dest.is_file() or rel in self.site_missing or not (self.from_site() or rel.startswith("itemicons/web_")):
            return
        try:
            raw = site_get(rel, 8_000_000)
        except OSError:
            return  # offline: asked again next time
        if raw is None:
            self.site_missing.add(rel)
        else:
            put(dest, raw)

    def _data_from_site(self, need_cat: bool, need_map: bool) -> None:
        if need_cat:
            loc = self.s.get("locale")
            raw = site_get(f"data/catalog_{loc}.json")
            if raw is None or json.loads(raw).get("version") != CATALOG_VERSION:
                raise RuntimeError("site-version")
            put(self.catalog_path(), raw)
            names = site_get("data/search_names.json")
            if names:
                put(self.names_path(), names)
            self.load_catalog()
            self.job["pct"] = 0.7
            self.emit("catalog", {})
            self.refresh_progress(force=True)
        if need_map:
            meta = json.loads(site_get("map/map.json") or b"{}")
            if meta.get("version") != MAP_VERSION:
                raise RuntimeError("site-version")
            self.site_missing.clear()
            tmp = self.map_dir().with_name("map.new")
            shutil.rmtree(tmp, ignore_errors=True)
            put(tmp / "map.json", json.dumps({**meta, "site": True}, ensure_ascii=False).encode())
            self.swap_map(tmp)
            self.emit("map", {})

    def live_player(self) -> dict | None:
        """Where the character is right now (the running game), else None."""
        if self.live and self.live.state == "live" and not self.manual.data.get("enabled"):
            return self.live.pos
        return None

    # -- events ----------------------------------------------------------------
    def emit(self, kind: str, data: dict | None = None) -> None:
        msg = f"event: {kind}\ndata: {json.dumps(data or {}, ensure_ascii=False)}\n\n".encode()
        for q in list(self.listeners):
            try:
                q.put_nowait(msg)
            except queue.Full:
                pass

    # -- game ------------------------------------------------------------------
    def resolve_game(self) -> Path | None:
        p = self.s.get("gameDir")
        self.game_dir = stores.valid(p) or stores.find_game_dir()
        if not self.game_dir and sys.platform == "darwin" and not self.s.get("siteData"):
            self.s.set("siteData", True)  # the Mac game packs its files another way: the website has the same data
        if self.game_dir != (Path(p) if p else None):
            if self.game_dir:
                self.s.set("gameDir", str(self.game_dir))
        return self.game_dir

    def cache_dir(self) -> Path:
        return app_dir() / "cache"

    def catalog_path(self) -> Path:
        return self.cache_dir() / f"catalog_{self.s.get('locale')}.json"

    def map_dir(self) -> Path:
        return self.cache_dir() / "map"

    def map_usable(self) -> bool:
        """A map is there to show (maybe an older version while the new one is drawn)."""
        return (self.map_dir() / "map.json").is_file()

    def swap_map(self, new: Path) -> None:
        """Put a freshly drawn map in place of the old one (which kept being served meanwhile)."""
        cur, old = self.map_dir(), self.map_dir().with_name("map.old")
        shutil.rmtree(old, ignore_errors=True)
        for i in range(20):  # a tile being served right now can hold the folder for a moment
            try:
                if cur.exists():
                    cur.rename(old)
                new.rename(cur)
                break
            except OSError:
                time.sleep(0.25)
        else:
            raise OSError("could not replace the map folder")
        shutil.rmtree(old, ignore_errors=True)

    def map_ready(self) -> bool:
        mj = self.map_dir() / "map.json"
        if not mj.is_file():
            return False
        try:
            meta = json.loads(mj.read_text("utf-8"))
            return meta.get("version") == MAP_VERSION and not (meta.get("site") and self.own_game())
        except (OSError, ValueError):
            return False

    def must_wait(self) -> bool:
        """Reading the packs next to the running game could take the memory it needs."""
        return gentle.game_running() and not self.build_now

    def load_catalog(self, stale: bool = False) -> bool:
        """`stale`: one of an older game version, or in another language, is better than none while the right
        one waits its turn."""
        self.poor = False
        p, game = self.catalog_path(), self.own_game()
        if not p.is_file():
            if not stale:
                return False
            others = sorted(self.cache_dir().glob("catalog_*.json"), key=lambda f: f.stat().st_mtime, reverse=True)
            if not others:
                return False
            p = others[0]
        try:
            raw = p.read_bytes()
            cat = json.loads(raw)
        except (OSError, ValueError):
            return False
        if cat.get("version") != CATALOG_VERSION:
            return False
        fresh = p == self.catalog_path() and (not game or cat.get("fingerprint") == fingerprint(game))
        if not fresh and not stale:
            return False
        try:
            model = Model(cat)
        except Exception:
            traceback.print_exc()
            model = None
        if not model or (game and not sound(model)):
            self.poor = True
            return False
        with self.lock:
            self.catalog = cat
            self.catalog_raw = raw
            self.model = model
        if fresh:
            self.ensure_extras(cat)
        return True

    def ensure_extras(self, cat: dict) -> None:
        """The cards' pictures at the game's own size and every language's names for search: made once per
        game version, in the background, with the game closed."""
        if not self.own_game() or getattr(self, "_extras_job", False):
            return
        out = self.cache_dir() / images_mod.CACHE
        todo = [] if images_mod.complete(out, images_mod.used_in(cat)) else [("images", out)]
        if not aliases_mod.fresh(self.names_path(), cat.get("fingerprint")):
            todo.append(("names", self.names_path()))
        if not todo:
            return
        self._extras_job = True
        args = {"game": str(self.game_dir), "catalog": str(self.catalog_path())}

        def run():
            try:
                for task, dest in todo:
                    while self.job["running"] or self.must_wait() or not builder.run(
                            task, {**args, "out": str(dest)}, should_stop=self.must_wait):
                        time.sleep(5)
                    self.emit(task, {})
            except Exception:
                traceback.print_exc()
            finally:
                self._extras_job = False
        threading.Thread(target=run, daemon=True, name="extras").start()

    def names_path(self) -> Path:
        return self.cache_dir() / "search_names.json"

    def ensure_data(self, force: bool = False) -> None:
        """Build the catalog and map in the background when missing or stale."""
        if self.job["running"]:
            return
        if not self.resolve_game() and not self.s.get("siteData"):
            self.job.update(error="game-not-found")
            self.emit("status", self.status())
            return
        if force:
            self.s.set("badGame", None)  # asked by hand: the game gets another chance
        need_cat = force or not self.load_catalog()
        if not need_cat and self.from_site() and (self.catalog or {}).get("rev", 0) < CATALOG_REV and not getattr(self, "_rev_asked", False):
            need_cat = self._rev_asked = True  # the website may have more by now: asked once per run
        need_map = force or not self.map_ready()
        if not need_cat and not need_map:
            return

        def wait() -> None:
            """Until the game is closed, or the player says not to wait."""
            if not self.must_wait():
                return
            self.job.update(waiting=True, step="")
            self.emit("status", self.status())
            while self.must_wait():
                time.sleep(1)
            self.job.update(waiting=False)
            self.emit("status", self.status())

        def heavy(task: str, args: dict, **kw) -> None:
            wait()
            while not builder.run(task, {"game": str(self.game_dir), **args}, should_stop=self.must_wait, **kw):
                wait()

        def run():
            try:
                if self.from_site():
                    self._data_from_site(need_cat, need_map)
                    return
                if need_cat:
                    def log(msg):
                        self.job["step"] = msg
                        self.emit("status", self.status())
                    loc, path = self.s.get("locale"), self.catalog_path()
                    try:
                        heavy("catalog", {"locale": loc, "out": str(path)}, log=log)
                        self.load_catalog() or self.poor or self.load_catalog(stale=True)
                        bad = self.poor
                    except RuntimeError:  # the reader gave up on these files
                        traceback.print_exc()
                        bad = True
                    if bad:  # another version of the game: the website has the whole guide
                        self.s.set("badGame", fingerprint(self.game_dir))
                        self._data_from_site(True, not self.map_ready())
                        return
                    self.job["pct"] = 0.4
                    self.emit("catalog", {})
                    self.refresh_progress(force=True)
                if need_map:
                    def prog(p):
                        self.job["pct"] = 0.4 + 0.6 * p
                        self.emit("status", self.status())
                    def log(msg):
                        self.job["step"] = msg
                    # drawn aside: the old map stays on screen until the new one is complete
                    tmp = self.map_dir().with_name("map.new")
                    shutil.rmtree(tmp, ignore_errors=True)
                    heavy("map", {"catalog": str(self.catalog_path()), "out": str(tmp)}, log=log, progress=prog)
                    self.swap_map(tmp)
                    self.reveal_cache = None
                    self.emit("map", {})
            except Exception as e:  # surfaced in the UI
                traceback.print_exc()
                self.job["error"] = str(e) if str(e) == "site-version" else "offline" if self.from_site() and isinstance(e, OSError) else str(e) if isinstance(e, RuntimeError) else f"{type(e).__name__}: {e}"
            finally:
                self.build_now = False
                self.job.update(running=False, waiting=False, pct=1.0, step="")
                self.emit("status", self.status())
                if not self.job["error"] and self.s.get("locale") != started:
                    self.ensure_data()  # the language was changed meanwhile

        started = self.s.get("locale")
        # taken here, not in the thread: two calls in a row must not both start
        self.job.update(running=True, waiting=False, pct=0.0, error=None, step="Preparando")
        self.emit("status", self.status())
        threading.Thread(target=run, daemon=True, name="build").start()

    # -- save ----------------------------------------------------------------
    def current_slot(self) -> dict | None:
        slots = list_slots(Path(self.s.get("saveDir")) if self.s.get("saveDir") else None)
        want = self.s.get("slot")
        if want and want != "auto":
            for sl in slots:
                if sl["id"] == want:
                    return sl
        return slots[0] if slots else None

    def refresh_progress(self, force: bool = False) -> bool:
        sl = self.current_slot()
        if not sl:
            changed = self.progress is not None
            self.progress = None
            return changed
        if not force and sl["id"] == self.progress_slot and sl["mtime"] == self.progress_mtime:
            return False
        if self.progress is not None and "-cloud/" not in sl["id"] and not settled(sl["path"]):
            return False  # the game is still writing: read on one of the next rounds
        try:
            prog = read_progress(sl["path"])
        except (SaveError, OSError, ValueError) as e:
            self.progress_error = str(e)
            return False
        except Exception as e:  # a save unlike any known one: said on screen, not a 0% without a reason
            traceback.print_exc()
            self.progress_error = f"{type(e).__name__}: {e}"[:200]
            return False
        self.who_moved(prog, sl["id"])
        with self.lock:
            self.progress = prog
            self.progress_slot = sl["id"]
            self.progress_mtime = sl["mtime"]
            self.progress_error = None
        return True

    def who_moved(self, prog: dict, slot: str) -> None:
        """The save names Kliff whoever is played. The one who walked since the save before, alone, is the one
        being played: the map goes to them, and a choice made by hand for somebody else is over."""
        old = {h["id"]: h for h in (self.progress or {}).get("heroes") or []}
        now = {h["id"]: h for h in prog.get("heroes") or []}
        same_game = slot.rsplit("/", 1)[0] == str(self.progress_slot or "").rsplit("/", 1)[0]
        moved = [k for k, h in now.items() if k in old and same_game and math.hypot(h["x"] - old[k]["x"], h["z"] - old[k]["z"]) > 5]
        if len(moved) == 1:
            self.playing = moved[0]
            if self.s.get("hero") not in (None, moved[0]):
                self.s.set("hero", None)
        elif getattr(self, "playing", None) not in now:
            self.playing = None
        if self.playing:
            prog["player"] = now[self.playing]

    def watch(self) -> None:
        while True:
            try:
                if self.refresh_progress():
                    self.emit("progress", {"slot": self.progress_slot, "mtime": self.progress_mtime})
                    if self.live and self.progress:
                        self.live.saw_save(self.progress.get("player"), self.progress_mtime, self.progress.get("heroes"))
            except Exception:
                traceback.print_exc()
            running = gentle.game_running()
            try:
                self.gamewatch.tick(gentle.game_pid())
            except Exception:
                traceback.print_exc()
            if self._game_was != running:
                self.emit("game", {"running": running})  # an update that waited for the game to close can go on
            self._game_was = running
            time.sleep(1.5)

    def steam_data(self) -> dict:
        loc = self.s.get("locale")
        now = time.time()
        if self.steam_cache and now - self.steam_cache[0] < 20 and self.steam_cache[1] == loc:
            return self.steam_cache[2]
        try:
            data = steam.achievements(loc)
        except Exception:
            traceback.print_exc()
            data = {"available": False, "items": [], "unlocked": 0, "total": 0}
        if not data["items"]:  # Epic, Xbox app: no Steam record, only the list of what there is to earn
            items = self.achievement_list(loc)
            data = {**data, "available": False, "items": items, "total": len(items)}
        self.steam_cache = (now, loc, data)
        return data

    def achievement_list(self, loc: str) -> list[dict]:
        """Names, texts and icons of the achievements for who has no Steam: the file the project's own
        website serves, fetched once in the background and kept."""
        f = self.cache_dir() / f"achievements_{loc}.json"
        try:
            return [{**a, "unlocked": False, "time": 0} for a in json.loads(f.read_text("utf-8"))["items"]]
        except (OSError, ValueError, KeyError):
            pass
        if time.time() - getattr(self, "_ach_try", 0) > 300:
            self._ach_try = time.time()

            def fetch():
                try:
                    raw = site_get(f"data/achievements_{loc}.json", 4_000_000)
                    if json.loads(raw).get("items"):
                        f.parent.mkdir(parents=True, exist_ok=True)
                        f.write_bytes(raw)
                        self.steam_cache = None
                        self.emit("progress", {})
                except Exception:
                    pass  # offline: tried again later
            threading.Thread(target=fetch, daemon=True, name="achievements").start()
        return []

    def land_file(self) -> Path | None:
        """The playable land the veil may cover: drawn from the game, or the regions of the website's map."""
        return next((f for f in (self.map_dir() / "leaf.png", self.map_dir() / "regions.png") if f.is_file()), None)

    def fog_png(self) -> bytes | None:
        """The "reveal as you go" veil, like the game's map: a PNG (the game's region-bitmap grid,
        20 world units per pixel) whose alpha covers the playable land farther than ~100 units
        from anywhere the save's map fog marks as walked (None without a fog or a map)."""
        with self.lock:
            prog, mtime = self.progress, self.progress_mtime
        fog = (prog or {}).get("fog")
        lf = self.land_file()
        if fog is None or not lf:
            return None
        key = (self.progress_slot, mtime, lf.stat().st_mtime)
        if self.reveal_cache and self.reveal_cache[0] == key:
            return self.reveal_cache[1]
        try:
            out = veil_png(fog, lf)
        except Exception:
            out = None
        self.reveal_cache = (key, out)
        return out

    def play_data(self) -> dict:
        now = time.time()
        if self.play_cache and now - self.play_cache[0] < 30:
            return self.play_cache[1]
        try:
            data = steam.play_info()
        except Exception:
            data = {}
        self.play_cache = (now, data)
        return data

    # -- phone / LAN ---------------------------------------------------------------
    def lan_port(self) -> int:
        return int(self.s.get("port") or 47240) + 1

    def lan_key(self) -> str:
        if not self.s.get("lanKey"):
            self.s.set("lanKey", secrets.token_urlsafe(12))
        return self.s.get("lanKey")

    def community_file(self, rel: str) -> Path:
        """What players sent and we approved: always the website's. Kept here for when there is no connection."""
        f = self.cache_dir() / "community" / rel
        if rel != "content.json" and not re.fullmatch(r"img/[\w-]+\.webp", rel):
            return self.cache_dir() / "community" / "none"
        old = not f.is_file() or (rel == "content.json" and time.time() - self.community_at > 1500)
        if old:
            try:
                raw = site_get("community/" + rel, 8_000_000)
                if raw is not None and (rel != "content.json" or json.loads(raw).get("v") == 1):
                    put(f, raw)
                if rel == "content.json":
                    self.community_at = time.time()
            except (OSError, ValueError, AttributeError):
                pass  # offline: the copy from last time
        return f

    community_at = 0.0

    def set_lan(self, on: bool) -> None:
        """A second listener on all interfaces, only while phone access is on (no restart needed)."""
        if on and not self.lan_httpd and self.handler:
            for port in (self.lan_port(), 0):
                try:
                    srv = Server(("0.0.0.0", port), self.handler)
                    break
                except OSError:
                    srv = None
            if srv:
                srv.daemon_threads = True
                self.lan_httpd = srv
                threading.Thread(target=srv.serve_forever, daemon=True, name="http-lan").start()
        elif not on and self.lan_httpd:
            srv, self.lan_httpd = self.lan_httpd, None
            threading.Thread(target=srv.shutdown, daemon=True).start()

    # -- API payloads ------------------------------------------------------------
    def status(self) -> dict:
        self.lan_key()
        sl = self.current_slot()
        return {
            "version": __version__,
            "game": {"dir": str(self.game_dir) if self.game_dir else None, "found": bool(self.game_dir),
                     "unread": bool(self.game_dir) and not self.own_game()},
            "catalog": bool(self.catalog),
            "map": self.map_usable(),
            "mapStale": not self.map_ready(),
            "job": dict(self.job),
            "slot": sl,
            "slots": list_slots(Path(self.s.get("saveDir")) if self.s.get("saveDir") else None),
            "settings": self.s.data,
            "saveError": self.progress_error,
            "savePartial": bool(self.progress and self.progress.get("partial")),
            "loadingSave": bool(sl) and self.progress is None and not self.progress_error,
            "manual": self.manual.data,
            "lan": lan_urls(self.lan_httpd.server_address[1]) if self.lan_httpd else [],
            "update": self.updater.state,
            "portable": bool(portable.home()),
            "platform": PLATFORM,
            "offline": OFFLINE,
            "gameRunning": gentle.game_running(),
            "windowed": self.windowed,
            "liveWasOn": self.s.live_was_on,
            "live": self.live.state if self.live else "unsupported",
            "art": {k: bool(steam.art_file(k)) for k in ("hero", "capsule", "logo")} if self._art_ok() else {},
        }

    def _art_ok(self) -> bool:
        try:
            return steam.steam_root() is not None
        except Exception:
            return False

    def view(self) -> dict:
        with self.lock:
            prog = self.progress
            model = self.model
        st = self.steam_data()
        if not model:
            return {"ready": False, "steam": st}
        manual = bool(self.manual.data.get("enabled"))
        if manual:  # PlayStation / Xbox (or no save): the questionnaire and quick marks
            prog = self.manual.progress(model)
            st = self.manual.steam(st)
        else:
            prog = self.manual.corrected(model.lit_nexuses(prog), model)
        if prog and self.manual.data.get("loveSkip"):
            prog = {**prog, "loveSkip": True}
        prog = model.normalize(prog)
        if not manual and not st["available"] and st["items"]:
            st = self.manual.without_steam(st, model.achievements(prog, st))
        out = {
            "ready": True,
            "slot": self.progress_slot,
            "mtime": self.progress_mtime,
            "overview": model.overview(prog, st),
            "achievements": model.achievements(prog, st),
            "challenges": model.challenges(prog),
            "factions": model.factions(prog),
            "knowledge": model.knowledge_summary(prog),
            "steam": {"available": st["available"], "unlocked": st["unlocked"], "total": st["total"]},
            "manual": manual,
            "closed": (prog or {}).get("closed") or {},
            "play": self.play_data(),
        }
        crew = [] if manual else (prog or {}).get("heroes") or []
        mine = next((h for h in crew if h["id"] == self.s.get("hero")), None)
        lp = self.live_player()
        if mine and not lp:  # in real time it is always the one being played
            prog = {**prog, "player": mine}
        if prog and lp:
            prog = {**prog, "player": {**(prog.get("player") or {}), **lp}}
        if prog:
            out["player"] = prog.get("player")
            out["heroes"] = crew
            out["character"] = prog.get("character")
            out["nearby"] = model.nearby(prog, float(self.s.get("nearbyRadius") or 1500))
            out["quests"] = prog["quests"]
            out["missions"] = prog["missions"]
            out["missionPos"] = prog["missionPos"]
            out["learned"] = prog["knowledge"]
            out["owned"] = [] if manual else model.owned(prog)
            out["trust"] = {} if manual else model.trust(prog)
            out["discovered"] = prog["discovered"]
            out["nexusFound"] = prog.get("nexusFound") or []
            out["tracked"] = model.tracked(prog)
            out["pointsDone"] = self.manual.points_done() if manual else self.manual.points_over(model.points_done(prog), model)
            if not manual and prog.get("fog") is not None and self.land_file():
                out["fog"] = f"{self.progress_slot}:{self.progress_mtime}"
        return out


def control(body: dict) -> dict:
    """What a device asks this PC's window to show: a page of the app and where the map is."""
    out = {}
    h, v = body.get("hash"), body.get("view")
    if isinstance(h, str) and re.fullmatch(r"#/[\w/%.,-]{0,200}", h):
        out["hash"] = h
    if isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) and math.isfinite(x) and abs(x) < 60000 for x in v):
        out["view"] = v
    return out


REMOTE_SETTINGS = {"mapLayers": dict, "pins": list, "hero": (str, type(None)), "livePosition": bool, "theme": str, "palette": str, "trackedOpen": bool}


def remote_settings(body: dict) -> dict:
    return {k: v for k, v in body.items() if k in REMOTE_SETTINGS and isinstance(v, REMOTE_SETTINGS[k]) and len(json.dumps(v)) < 100_000}


def lan_urls(port: int) -> list[str]:
    urls = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127.") and f"http://{ip}:{port}/" not in urls:
                urls.append(f"http://{ip}:{port}/")
    except OSError:
        pass
    return urls


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128  # with the usual 5, a busy PC had the window's first files refused: a black screen


def make_handler(state: State):
    class Handler(BaseHTTPRequestHandler):
        server_version = "PywelCodex"
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):  # quiet
            pass

        # -- helpers -----------------------------------------------------------
        def _send(self, code: int, body: bytes, ctype: str, cache: int | None = None) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            if cache is None and self.path.startswith("/map/"):
                cache = 86400
            self.send_header("Cache-Control", f"max-age={cache}" if cache else "no-cache")
            if OFFLINE:  # nothing from outside, whatever a page asks for
                self.send_header("Content-Security-Policy", "default-src 'self' 'unsafe-inline' data: blob:")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, data, code: int = 200) -> None:
            self._send(code, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")

        def _file(self, path: Path, cache: int | None = None) -> None:
            if not path.is_file():
                self._send(404, b"not found", "text/plain")
                return
            ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
                ctype += "; charset=utf-8"
            self._send(200, path.read_bytes(), ctype, cache)

        def _local(self) -> bool:
            host = self.client_address[0]
            return host.startswith("127.") or host == "::1"

        def _status(self) -> dict:
            st = state.status()
            if not self._local():  # the key goes in the QR code, never to whoever asks
                st["settings"] = {k: v for k, v in st["settings"].items() if k != "lanKey"}
            return st

        def _key(self, k) -> bool:
            return hmac.compare_digest(str(k or "").encode(), state.lan_key().encode())

        def _allowed(self) -> bool:
            host = self.client_address[0]
            return host.startswith("127.") or host == "::1" or bool(state.s.get("lan"))

        # -- routes --------------------------------------------------------------
        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            if not self._allowed():
                self._send(403, b"forbidden", "text/plain")
                return
            url = urlparse(self.path)
            p = url.path
            if not self._local():
                state.other_at = time.monotonic()
            try:
                if p == "/api/status":
                    return self._json(self._status())
                if p == "/api/save.save":  # a copy of the save for another device of the player's: only with the key
                    sl = state.current_slot()
                    if not self._key(parse_qs(url.query).get("key", [""])[0]) or not sl:
                        return self._send(403, b"forbidden", "text/plain")
                    return self._send(200, gentle.read_shared(sl["path"]), "application/octet-stream", 0)
                if p.startswith("/community/"):
                    return self._file(state.community_file(p[len("/community/"):]), cache=0)
                if p == "/api/gameruns":  # this PC only
                    if not self._local():
                        return self._send(403, b"forbidden", "text/plain")
                    runs = state.gamewatch.runs()
                    return self._json({"runs": [{k: v for k, v in r.items() if k != "tail"} for r in runs], **game_report(runs)})
                if p == "/api/view":
                    return self._json(state.view())
                if p == "/api/catalog":
                    if state.catalog_raw is None:
                        return self._json({"error": "not-ready"}, 503)
                    return self._send(200, state.catalog_raw, "application/json; charset=utf-8")
                if p == "/api/names":
                    f = state.names_path()
                    if not f.is_file():
                        return self._json({"error": "not-ready"}, 503)
                    return self._file(f)
                if p == "/api/guides":
                    loc = parse_qs(url.query).get("locale", [state.s.get("locale")])[0]
                    f = GUIDES / f"{loc}.json"
                    if not f.is_file():  # other languages read the English text
                        f = GUIDES / ("pt-BR.json" if str(loc).startswith("pt") else "en.json")
                    return self._file(f)
                if p == "/api/events":
                    return self._events()
                if p.startswith("/api/art/"):
                    f = steam.art_file(p.rsplit("/", 1)[-1])
                    if not f:
                        return self._send(404, b"no art", "text/plain")
                    return self._file(f, cache=86400)
                if p == "/api/fog.png":
                    png = state.fog_png()
                    if png is None:
                        return self._send(404, b"no fog", "text/plain")
                    return self._send(200, png, "image/png")
                if p == "/api/update":
                    return self._json(state.updater.state)
                for pre in ("itemicons", "images"):
                    if p.startswith(f"/{pre}/"):
                        rel = p[len(pre) + 2:]
                        if ".." in rel or "/" in rel or "\\" in rel:
                            return self._send(400, b"bad path", "text/plain")
                        f = state.cache_dir() / (images_mod.CACHE if pre == "images" else pre) / rel
                        state.site_file(f"{pre}/{rel}", f)
                        if pre == "images" and not f.is_file():  # still being written: the old small one, not kept by the browser
                            return self._file(state.cache_dir() / pre / rel, cache=0)
                        return self._file(f, cache=86400)
                if p.startswith("/map/"):
                    rel = p[len("/map/"):]
                    if ".." in rel:
                        return self._send(400, b"bad path", "text/plain")
                    f = state.map_dir() / rel
                    if not f.is_file() and state.map_from_site():
                        state.site_file("map/" + rel, f)
                        if not f.is_file() and rel.endswith(".jpg") and "/" in rel:
                            sea = rel.split("/", 1)[0] + "/empty.jpg"
                            state.site_file("map/" + sea, state.map_dir() / sea)
                    if not f.is_file() and rel.endswith(".jpg") and "/" in rel:
                        f = state.map_dir() / rel.split("/", 1)[0] / "empty.jpg"  # open sea tiles are not stored
                    return self._file(f)
                rel = p.lstrip("/") or "index.html"
                if ".." in rel:
                    return self._send(400, b"bad path", "text/plain")
                f = WEB / rel
                if not f.is_file():
                    f = WEB / "index.html"
                return self._file(f)
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as e:
                traceback.print_exc()
                try:
                    self._json({"error": str(e)}, 500)
                except OSError:
                    pass

        def do_POST(self):
            host = self.client_address[0]
            origin = self.headers.get("Origin")
            hname = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            p = urlparse(self.path).path
            local = host.startswith("127.") or host == "::1"
            if local:
                # only this app's own pages may change things: refuse other sites (CSRF) and rebinding hosts
                ok = (not origin or urlparse(origin).hostname in ("127.0.0.1", "localhost")) and hname in ("127.0.0.1", "localhost", "[::1]")
            else:
                # a phone on the local network may mark progress, from this app's own page only:
                # the Host must be one of this PC's addresses and the Origin that same address
                mine = {urlparse(u).hostname for u in (lan_urls(state.lan_httpd.server_address[1]) if state.lan_httpd else [])}
                ok = bool(origin) and hname in mine and urlparse(origin).hostname == hname and (
                    p == "/api/manual" or (p in ("/api/control", "/api/settings") and bool(state.s.get("lanControl")) and self._key(self.headers.get("X-Pywel-Key"))))
            if not ok:
                self.close_connection = True  # what it sent is not read
                self._send(403, b"forbidden", "text/plain")
                return
            n = int(self.headers.get("Content-Length") or 0)
            if p == "/api/savefile/upload":
                raw = self.rfile.read(n) if 0 < n <= savefile.LIMIT else b""
                try:
                    slot = savefile.take(raw)
                except ValueError as e:
                    self.close_connection = not raw  # a file too big was not read to its end
                    return self._json({"ok": False, "error": str(e)})
                state._on_console(savefile.BOX, [slot], True)
                return self._json({"ok": True, "status": state.status()})
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                return self._json({"error": "bad json"}, 400)
            if p == "/api/manual":
                state.manual.update(body)
                state.emit("progress", {"manual": True})
                return self._json(self._status())
            if p == "/api/control":
                state.emit("control", control(body))
                return self._json({"ok": True})
            if p == "/api/settings" and not local:  # a device that controls this PC: what is on screen, nothing else
                for k, v in remote_settings(body).items():
                    state.s.set(k, v)
                state.emit("settings", {})
                return self._json(self._status())
            if p == "/api/savefile/fetch":
                try:
                    slot = savefile.take(savefile.fetch(str(body.get("url") or "")))
                except (OSError, ValueError):
                    return self._json({"ok": False})
                state._on_console(savefile.BOX, [slot], True)
                return self._json({"ok": True, "status": state.status()})
            if p == "/api/settings":
                old_loc = state.s.get("locale")
                for k, v in body.items():
                    if k in state.s.data:
                        state.s.set(k, v)
                if body.get("locale") and body["locale"] != old_loc:
                    state.load_catalog() or state.load_catalog(stale=True)  # the old language stays on screen meanwhile
                    state.ensure_data()
                # a save folder or a save picked by hand is what the player wants to see: with the questionnaire
                # still on, the save was found and everything stayed at 0%
                if (body.get("saveDir") or body.get("slot")) and state.current_slot():
                    state.use_save()
                if "saveDir" in body:
                    state.refresh_progress(force=True)
                    state.emit("progress", {})
                if body.get("lanControl") is False:
                    state.s.set("lanKey", None)  # every device out there loses it
                if "lan" in body:
                    state.set_lan(bool(body["lan"]))
                if "slot" in body:
                    state.refresh_progress(force=True)
                    state.emit("progress", {})
                return self._json(state.status())
            if OFFLINE and p in ("/api/xbox", "/api/ps5"):
                return self._json({"error": "offline"}, 404)
            if p == "/api/xbox":  # this PC only: the sign-in code never goes to a phone
                act = body.get("action")
                if act in ("start", "sync", "cancel", "forget"):
                    getattr(state.xbox, act)()
                return self._json(state.xbox.view())
            if p == "/api/ps5":
                act = body.get("action")
                if act == "start" and ps5_supported():
                    state.ps5.start(str(body.get("host") or "") or None)
                elif act == "pick":
                    state.ps5.pick(str(body.get("user")))
                elif act in ("cancel", "forget"):
                    getattr(state.ps5, act)()
                return self._json({**state.ps5.view(), "supported": ps5_supported()})
            if p == "/api/savefile":  # while its window is open: was it downloaded?
                slot = savefile.look(float(body.get("since") or time.time()))
                if slot:
                    state._on_console(savefile.BOX, [slot], True)
                return self._json({"ok": bool(slot), **({"status": state.status()} if slot else {})})
            if p == "/api/update/check":
                return self._json(state.updater.check())
            if p == "/api/update/install":
                if body.get("auto") and gentle.game_running():  # it can wait: the game comes first
                    return self._json({"ok": False, "error": "game"})
                return self._json(state.updater.install(state.on_quit))
            if p == "/api/quit":
                threading.Timer(0.3, state.on_quit).start()
                return self._json({"ok": True})
            if p == "/api/show":
                if state.on_show:
                    threading.Thread(target=state.on_show, daemon=True).start()
                return self._json({"ok": True})
            if p == "/api/rebuild":
                now = bool(body.get("now"))  # "read them now", with the game open
                state.build_now = now and state.job["running"]
                state.ensure_data(force=not now)
                return self._json(state.status())
            if p == "/api/refresh":
                state.refresh_progress(force=True)
                state.steam_cache = None
                state.emit("progress", {})
                return self._json({"ok": True})
            return self._json({"error": "unknown"}, 404)

        def _events(self):
            q: queue.Queue = queue.Queue(maxsize=100)
            state.listeners.append(q)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            try:
                self.wfile.write(b"event: hello\ndata: {}\n\n")
                self.wfile.flush()
                while True:
                    try:
                        msg = q.get(timeout=15)
                    except queue.Empty:
                        msg = b": ping\n\n"
                    self.wfile.write(msg)
                    self.wfile.flush()
            except OSError:
                pass
            finally:
                if q in state.listeners:
                    state.listeners.remove(q)

    return Handler


def start(settings: Settings) -> tuple[ThreadingHTTPServer, State]:
    state = State(settings)
    state.resolve_game()
    state.drop_empty_answers()
    state.load_catalog() or state.load_catalog(stale=True)  # an older one is shown while the new one is made
    # the save is read by the watch thread (about a second): the window opens at once and fills in
    host = "127.0.0.1"
    port = int(settings.get("port") or 0)
    state.handler = make_handler(state)
    try:
        httpd = Server((host, port), state.handler)
    except OSError:
        httpd = Server((host, 0), state.handler)
    httpd.daemon_threads = True
    settings.data["port"] = httpd.server_address[1]
    try:
        settings.save()
    except OSError:
        pass
    threading.Thread(target=httpd.serve_forever, daemon=True, name="http").start()
    threading.Thread(target=state.watch, daemon=True, name="watch").start()
    if state.live:
        seed = lambda: ((state.progress or {}).get("player") or {}).get("yaw")
        threading.Thread(target=state.live.run, args=(seed,), daemon=True, name="live").start()
    state.ensure_data()
    if not OFFLINE:
        state.xbox.sync(asked=False)  # signed in to the Xbox cloud: the newest save comes by itself
    if settings.get("lan"):
        state.set_lan(True)
    state.updater.check_async()
    return httpd, state
