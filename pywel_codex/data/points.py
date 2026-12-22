"""Map points (collectibles, puzzles, caves, …) read from the game's level files.

Each object the game places in the world is stored with two transforms back to back:
its world transform (scale3, quat4, pos3: 40 bytes) and a "tiled" copy whose position is
relative to a 1000-unit tile, followed by the tile index as two int16. That pair is a
reliable signature, so we can recover positions without decoding the whole reflection
format. Many content types live in their own level file (one per puzzle, cave, ruin…),
which gives us the category for free.
"""

from __future__ import annotations

import re
import struct

import numpy as np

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


def _centroid(pts):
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
    ("abyss_ruins", r"^abyssruins_(cd|del|dem|her|kwe)_\d+$", "one", ["AbyssRuins_Field", "AbyssRuins_Field_DLC01"]),
    ("hidden_place", r"^challenge_standstone_adventure_\d+$", "one", ["Adventure_StandStone", "Adventure_StandStone_DLC01"]),
    ("ancient_ruins", r"^puzzle_[a-z]+_\d+_standstone$", "one", ["Puzzle_StandStone", "Puzzle_StandStone_DLC01"]),
    ("maze", r"^puzzle_maze_\d+$", "one", []),
    ("constellation", r"^anamorphic_\d+_phase\d+_\d+$", "one", ["Anamorphic_Constellation"]),
    ("sanctum", r"^shadowtemple_\d+_phase01_00$", "one", []),
    ("bell", r"^mission_pororinvillage_bell_all_[a-z]+$", "one", ["Quest_Bell", "Quest_Bell_OnTime", "Quest_Bell_Flag", "Quest_Bell_Crank", "Quest_Bell_Combi"]),
    ("cave", r"^(cd_waterfall_cave_\d+|cd_cave_(her|del|dem|desert|kwe)_\d+|\d+_[a-z]+_([a-z]+_)?cave_?\d+|cd_middle_train_cave_\d+)$", "one", []),
    ("visione", r"^(abyss_marni_visione_(field|gate)_\d+|visione_chip)$", "each", ["Visione_Chip", "Visione_Chip_Sector", "Visione_Chip_Boss"]),
    ("wanted", r"^wanted_criminal_\d+_gimmick$", "one", []),
    ("mine", r"^\d+_[a-z]+_(dungeon_|neutralzone_)?mine_\d+$", "one", []),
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


def _chest_points(fs: GameFS, entries: dict, log=print) -> dict:
    out = {c: [] for c, _ in CHEST_CATS}
    for name in sorted(entries):
        if name.startswith("treasurebox"):
            continue  # read by the "treasure" category
        try:
            d = fs.read(entries[name])
        except Exception:
            continue
        if CHEST_SIG not in d:
            continue
        for p in chests(d):
            cid = next(c for c, test in CHEST_CATS if test(name, p))
            out[cid].append({"pos": [round(p[0], 1), round(p[1], 1), round(p[2], 1)], "src": name})
    return out


def extract(fs: GameFS, log=print) -> dict:
    g = fs.group("0015")
    entries = {e.name[:-len(".palevel")]: e for e in g.dirs.get(LEVEL_DIR, []) if e.name.endswith(".palevel")}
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
                    pts.append({"pos": c, "src": name})
            else:
                for q in _dedupe(p):
                    pts.append({"pos": [round(q[0], 1), round(q[1], 1), round(q[2], 1)], "src": name})
        # one marker per spot (several files can describe the same place)
        uniq = []
        for p in pts:
            if all((p["pos"][0] - q["pos"][0]) ** 2 + (p["pos"][2] - q["pos"][2]) ** 2 > 25 for q in uniq):
                uniq.append(p)
        out[cid] = uniq
        log(f"Pontos: {cid} {len(uniq)}")
    # chests outside the kingdom chest files: caves, dungeons, camps and the Abyss
    for cid, pts in _chest_points(fs, entries, log).items():
        have = out.setdefault(cid, [])
        n0 = len(have)
        for p in pts:
            if all((p["pos"][0] - q["pos"][0]) ** 2 + (p["pos"][2] - q["pos"][2]) ** 2 > 25 for q in have):
                have.append(p)
        log(f"Pontos: baús {cid} +{len(have) - n0}")
    return out


def gimmick_types() -> dict[str, list[str]]:
    return {**{cid: types for cid, _p, _m, types in CATEGORIES}, **GIMMICK_EXTRA}
