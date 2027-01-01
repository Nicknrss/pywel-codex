"""Map points (collectibles, puzzles, caves, …) read from the game's level files.

Each object the game places in the world is stored with two transforms back to back:
its world transform (scale3, quat4, pos3: 40 bytes) and a "tiled" copy whose position is
relative to a 1000-unit tile, followed by the tile index as two int16. That pair is a
reliable signature, so we can recover positions without decoding the whole reflection
format. Many content types live in their own level file (one per puzzle, cave, ruin…),
which gives us the category for free.
"""

from __future__ import annotations

import json
import math
import re
import struct
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from .. import gentle
from ..gamefs.archive import GameFS

LEVEL_DIR = "leveldata/bin__/rootlevel"


def positions(d: bytes) -> list[tuple[float, float, float]]:
    """World positions of every placed object in a level file."""
    out = []
    n_all = len(d)
    for o in range(4):
        n = (n_all - o) // 4
        if n < 22:
            continue
        f = np.frombuffer(d, np.float32, n, o)
        with np.errstate(invalid="ignore", over="ignore"):
            k = np.nonzero((f[:-21] > 0.001) & (f[:-21] < 1000))[0]
            wx, wy, wz = f[k + 7], f[k + 8], f[k + 9]
            dx, dy, dz = wx - f[k + 17], wy - f[k + 18], wz - f[k + 19]
            ok = ((np.abs(dy) < 1e-3) & (np.abs(np.round(dx / 1000) * 1000 - dx) < 0.05)
                  & (np.abs(np.round(dz / 1000) * 1000 - dz) < 0.05)
                  & (np.abs(wx) < 60000) & (np.abs(wz) < 60000) & (np.abs(wx) + np.abs(wz) > 50)
                  & (np.abs(wy) < 20000))
        for kk in k[ok]:
            off = o + int(kk) * 4 + 80
            if off + 4 > n_all:
                continue
            tx, tz = struct.unpack_from("<hh", d, off)
            if abs(tx * 1000 - float(dx[kk == k][0] if False else f[kk + 7] - f[kk + 17])) < 0.1 and \
               abs(tz * 1000 - float(f[kk + 9] - f[kk + 19])) < 0.1:
                out.append((float(f[kk + 7]), float(f[kk + 8]), float(f[kk + 9])))
    return out


def _dedupe(pts, dist=6.0):
    out = []
    for p in pts:
        if all((p[0] - q[0]) ** 2 + (p[2] - q[2]) ** 2 > dist * dist for q in out):
            out.append(p)
    return out


def near_zero(pts) -> bool:
    m = np.median(np.array(pts), axis=0)
    return abs(m[0]) < 1500 and abs(m[2]) < 1500


def _centroid(pts):
    # some files also hold objects placed around zero, relative to the place: no place of the game is there (#28)
    pts = [p for p in pts if abs(p[0]) >= 300 or abs(p[2]) >= 300]
    if not pts:
        return None
    # the densest cluster's centre (puzzle files may include a far-away trigger or two)
    a = np.array(pts)
    med = np.median(a, axis=0)
    near = a[np.hypot(a[:, 0] - med[0], a[:, 2] - med[2]) < 300]
    c = (near if len(near) else a).mean(axis=0)
    return [round(float(c[0]), 1), round(float(c[1]), 1), round(float(c[2]), 1)]


# id, regex over level names, mode ("one" point per file / "each" object), gimmick types used
# to match the save's discovered list for done-state
CATEGORIES = [
    ("sealed_artifact", r"^challenge_sealed_artifact_(del|dem|dessert|her|kwe)$", "each", ["Challenge_Sealed_Artifact", "Challenge_Sealed_Artifact_DLC01"]),
    ("treasure", r"^treasurebox(crimsondesert|delesyia|demeniss|hernand|kweiden)$", "each", ["TreasureBox", "TreasureBox_Sector"]),
    ("abyss_ruins", r"^abyssruins_(cd|del|dem|her|kwe|ocean)_\d+(_dlc\d+)?$", "one", ["AbyssRuins_Field", "AbyssRuins_Field_DLC01"]),
    ("hidden_place", r"^challenge_standstone_adventure_\d+$", "one", ["Adventure_StandStone", "Adventure_StandStone_DLC01"]),
    ("ancient_ruins", r"^puzzle_[a-z]+(_[a-z]+)?_\d+_standstone$", "one", ["Puzzle_StandStone", "Puzzle_StandStone_DLC01"]),
    ("maze", r"^puzzle_maze_\d+$", "one", []),
    ("constellation", r"^anamorphic_\d+_phase\d+_\d+$", "one", ["Anamorphic_Constellation"]),
    ("sanctum", r"^shadowtemple_\d+_phase01_00$", "one", []),
    ("bell", r"^mission_pororinvillage_bell_all_[a-z]+$", "one", ["Quest_Bell", "Quest_Bell_OnTime", "Quest_Bell_Flag", "Quest_Bell_Crank", "Quest_Bell_Combi"]),
    ("cave", r"^(cd_waterfall_cave_\d+|cd_cave_(her|del|dem|desert|kwe)_\d+|\d+_[a-z]+_([a-z]+_)?cave_?\d+|cd_middle_train_cave_\d+)$", "one", []),
    ("visione", r"^(abyss_marni_visione_(field|gate)_\d+|visione_chip)$", "each", ["Visione_Chip", "Visione_Chip_Sector", "Visione_Chip_Boss"]),
    ("wanted", r"^wanted_criminal_\d+_gimmick$", "one", []),
    ("mine", r"^\d+_[a-z]+_(dungeon_|neutralzone_)?mine_\d+$", "one", []),
    # gold and silver veins: a level file each, named like the type the save lists once the vein is found
    ("vein", r"^vein_minerals_[a-z]+_(gold|silver)_levelindex_\d+$", "one", []),
    ("island", r"^construction_([a-z]+)island_working_\d+_tosidewalk$", "one", []),
    # not shown as markers: everything the expansion places, so its sea and islands count as playable
    ("_dlc_area", r"^.*dlc.*$", "each", []),
    ("abyss_island", r"^abyssisland_\d+_phase\d+_\d+$", "one", ["AbyssRuins_AbyssIsland"]),
]
# chest categories filled by _chest_points (for the save's discovered list)
GIMMICK_EXTRA = {"abyss_treasure": ["TreasureBox", "TreasureBox_Sector"], "camp_treasure": ["TreasureBox", "TreasureBox_Sector"]}


# A treasure chest's object record holds this field hash; its world transform starts 132 bytes
# before it (scale3, quat4, pos3 and the tiled copy, then the tile index). Found in every chest
# the game places: the kingdom chest files, caves, camps and the Abyss.
CHEST_SIG = bytes.fromhex("60a9fc6dac01")
CHEST_OFF = 132


def chests(d: bytes) -> list[tuple[float, float, float]]:
    out = []
    i = d.find(CHEST_SIG)
    while i >= 0:
        t = i - CHEST_OFF
        if t >= 0 and t + 84 <= len(d):
            f = struct.unpack_from("<20f", d, t)
            tx, tz = struct.unpack_from("<hh", d, t + 80)
            if (abs(f[7] - f[17] - tx * 1000) < 0.1 and abs(f[9] - f[19] - tz * 1000) < 0.1
                    and abs(f[8] - f[18]) < 1e-3 and abs(f[7]) + abs(f[9]) > 500):
                out.append((f[7], f[8], f[9]))
        i = d.find(CHEST_SIG, i + 1)
    return out


# chests by where they are: the Abyss, the camps' reward chests ("reminiscence"), everything else
CHEST_CATS = (("abyss_treasure", lambda n, p: p[1] >= 1500.0),
              ("camp_treasure", lambda n, p: n.startswith("reminiscence")),
              ("treasure", lambda n, p: True))


_WFS = None


def _scan_init(root: str) -> None:
    global _WFS
    gentle.end_with_parent()
    gentle.lower_priority()
    _WFS = GameFS(root)


def _scan_one(name: str, e) -> tuple[str, list]:
    """Chests in one level file (runs in a worker process: decoding is the slow part)."""
    try:
        d = _WFS.read(e)
    except Exception:
        return name, []
    if CHEST_SIG not in d:
        return name, []
    return name, [[round(p[0], 1), round(p[1], 1), round(p[2], 1)] for p in chests(d)]


def _sig(e) -> str:
    return f"{e.group}:{e.chunk_id}:{e.offset}:{e.csize}:{e.usize}"


def _chest_points(fs: GameFS, entries: dict, log=print, cache: Path | None = None) -> dict:
    """Chests in every level file. Thousands of files must be decompressed, so the result per
    file is cached (keyed by where the file sits in the archive: a game update only re-reads
    what changed) and the rest is decoded on every core."""
    old = {}
    if cache:
        try:
            old = json.loads(Path(cache).read_text("utf-8"))
        except Exception:
            old = {}
    # the kingdoms' own files are the "treasure" category; the expansion's (treasurebox_ocean_01…) have chests of their own.
    # Those come last: marks made by hand are kept by the point's number in the list
    kingdoms = re.compile(next(pat for cid, pat, *_ in CATEGORIES if cid == "treasure"))
    names = sorted((n for n in entries if not kingdoms.match(n)), key=lambda n: (n.startswith("treasurebox"), n))
    found: dict[str, list] = {}
    todo = []
    for n in names:
        hit = old.get(n)
        if hit and hit[0] == _sig(entries[n]):
            found[n] = hit[1]
        else:
            todo.append(n)
    if todo:
        done = False
        workers = gentle.workers(8, 0.3)
        if len(todo) > 50 and workers > 1:
            try:
                with ProcessPoolExecutor(workers, initializer=_scan_init, initargs=(str(fs.root),)) as ex:
                    try:
                        for n, pts in ex.map(_scan_one, todo, [entries[n] for n in todo], chunksize=32):
                            gentle.checkpoint()
                            found[n] = pts
                    except BaseException:
                        ex.shutdown(wait=False, cancel_futures=True)
                        raise
                done = True
            except Exception as e:
                log(f"Leitura paralela indisponível ({e}); lendo em sequência")
        if not done:
            global _WFS
            _WFS = fs
            for n in todo:
                found[n] = _scan_one(n, entries[n])[1]
        if cache:
            try:
                tmp = Path(cache).with_suffix(".tmp")
                tmp.write_text(json.dumps({n: [_sig(entries[n]), found[n]] for n in names}, separators=(",", ":")), "utf-8")
                tmp.replace(cache)
            except OSError:
                pass
    out = {c: [] for c, _ in CHEST_CATS}
    for name in names:
        for p in found.get(name, ()):
            cid = next(c for c, test in CHEST_CATS if test(name, p))
            out[cid].append({"pos": list(p), "src": name})
    return out


def extract(fs: GameFS, log=print, cache: Path | None = None) -> dict:
    # the base level pack, then each installed DLC's copy of it (a DLC file replaces the base one)
    entries = {}
    for gname in ["0015"] + [n for n in fs.group_names() if n.startswith("dlc/") and n.endswith("/0015")]:
        try:
            g = fs.group(gname)
        except Exception:
            continue
        entries.update({e.name[:-len(".palevel")]: e for e in g.dirs.get(LEVEL_DIR, []) if e.name.endswith(".palevel")})
    out = {}
    for cid, pat, mode, _types in CATEGORIES:
        rx = re.compile(pat)
        pts = []
        seen_island = set()
        for name in sorted(entries):
            m = rx.match(name)
            if not m:
                continue
            if cid == "island":
                isl = m.group(1)
                if isl in seen_island:
                    continue
                seen_island.add(isl)
            try:
                p = positions(fs.read(entries[name]))
            except Exception:
                continue
            if not p:
                continue
            if mode == "one":
                c = _centroid(p)
                if c:
                    pts.append({"pos": c, "src": name, **({"late": 1} if cid in ("cave", "abyss_island") and near_zero(p) else {})})
            else:
                for q in _dedupe(p):
                    pts.append({"pos": [round(q[0], 1), round(q[1], 1), round(q[2], 1)], "src": name})
        # places older versions left out go to the end: marks made by hand are kept by their number in the list
        pts.sort(key=lambda p: p.get("late", 0))
        # one marker per spot (several files can describe the same place)
        uniq = []
        for p in pts:
            if all((p["pos"][0] - q["pos"][0]) ** 2 + (p["pos"][2] - q["pos"][2]) ** 2 > 25 for q in uniq):
                uniq.append(p)
        out[cid] = uniq
        log(f"Pontos: {cid} {len(uniq)}")
    # chests outside the kingdom chest files: caves, dungeons, camps and the Abyss
    for cid, pts in _chest_points(fs, entries, log, cache).items():
        have = out.setdefault(cid, [])
        n0 = len(have)
        for p in pts:
            if all((p["pos"][0] - q["pos"][0]) ** 2 + (p["pos"][2] - q["pos"][2]) ** 2 > 25 for q in have):
                have.append(p)
        log(f"Pontos: baús {cid} +{len(have) - n0}")
    return out


def gimmick_types() -> dict[str, list[str]]:
    return {**{cid: types for cid, _p, _m, types in CATEGORIES}, **GIMMICK_EXTRA}


# ---- wanted criminals -------------------------------------------------------------------
# Every wanted poster is a mission ("Cartaz de Procurado - <name>") with a stage of the same
# name; the stage names the sequence the criminal follows ("cd_seq_contents_wanted_criminal_N"),
# and that sequence's path file holds the criminal's route in world coordinates.
WANTED_SEQ_DIR = "sequencer/pathbinary__/stageseq/contents/wanted/"
_RX_WANTED_SEQ = re.compile(rb"cd_seq_contents_wanted_[a-z0-9_]+")


def _world(p) -> bool:
    return all(map(math.isfinite, p)) and 300 < abs(p[0]) < 30000 and 50 < p[1] < 3000 and 30 < abs(p[2]) < 30000


def seq_path(d: bytes) -> list[tuple[float, float, float]]:
    """The points of a sequence path file: `u32 count` at 33 then count xyz floats; files laid
    out otherwise fall back to the longest run of world-looking xyz triples."""
    if len(d) >= 37:
        n = struct.unpack_from("<I", d, 33)[0]
        if 0 < n <= (len(d) - 37) // 12:
            pts = [struct.unpack_from("<3f", d, 37 + 12 * i) for i in range(n)]
            if all(_world(p) for p in pts):
                return pts
    best: list = []
    for start in range(0, min(len(d) - 12, 4096)):
        run = []
        o = start
        while o + 12 <= len(d):
            p = struct.unpack_from("<3f", d, o)
            if not _world(p):
                break
            run.append(p)
            o += 12
        if len(run) > len(best):
            best = run
    return best if len(best) >= 2 else []


def wanted(fs: GameFS, stage_rows, missions: dict) -> list[dict]:
    """One point per wanted poster: where its criminal roams, tied to the poster's mission."""
    by_name = {m["name"]: m for m in missions.values()}
    out = []
    for r in stage_rows:
        if "Wanted_Criminal" not in r.name and "_Wanted_Normal_" not in r.name:
            continue
        m = by_name.get("Mission_" + r.name) or next(
            (v for k, v in by_name.items() if k.startswith("Mission_" + r.name) and not v.get("parent")), None)
        sq = _RX_WANTED_SEQ.search(r.data)
        if not m or not sq:
            continue
        try:
            pts = seq_path(fs.read_path(WANTED_SEQ_DIR + sq.group().decode() + ".paschedulepath"))
        except Exception:
            pts = []
        if not pts:
            continue
        a = np.array(pts)
        c = np.median(a, axis=0)
        out.append({"pos": [round(float(c[0]), 1), round(float(c[1]), 1), round(float(c[2]), 1)],
                    "mission": m["key"], "quest": m["quest"], "title": m["title"], "src": sq.group().decode()})
    return out


def placed_items(fs: GameFS, level_re: str, item_keys: set[int]) -> dict[int, tuple[float, float, float]]:
    """item key -> world position for objects that carry an item (sealed abyss artifacts…).
    In these level files each object's transform is followed by its components, so an item
    key belongs to the closest transform before it."""
    out: dict[int, tuple[float, float, float]] = {}
    rx = re.compile(level_re)
    for gname in fs.group_names():
        try:
            g = fs.group(gname)
        except Exception:
            continue
        for dd, es in g.dirs.items():
            if not dd.startswith(LEVEL_DIR):
                continue
            for e in es:
                if not rx.match(e.name.rsplit(".", 1)[0]):
                    continue
                try:
                    d = fs.read(e)
                except Exception:
                    continue
                tf = sorted((d.find(struct.pack("<fff", *p)), p) for p in positions(d))
                tf = [x for x in tf if x[0] >= 0]
                if not tf:
                    continue
                for align in range(4):
                    a = np.frombuffer(d[align: align + (len(d) - align) // 4 * 4], np.uint32)
                    for i in np.nonzero(np.isin(a, list(item_keys)))[0]:
                        off = align + int(i) * 4
                        prev = [p for o, p in tf if o < off]
                        if prev and int(a[i]) not in out:
                            out[int(a[i])] = prev[-1]
    return out
