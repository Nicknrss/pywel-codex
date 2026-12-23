"""Render the world map from the game's own map layers.

The in-game world map is drawn at runtime from signed-distance-field tiles
(`ui/texture/image/worldmap/cd_worldmap_<layer>_sdf_51200x51200_<x>_<y>.dds`,
25 x 25 tiles of 2048 texture units), topographic contour tiles, paper / sea /
cloud patterns and region bitmaps. We composite the same ingredients into tile
pyramids, so the tracker's map looks like the game's: parchment, contour lines,
ink coastlines, dashed sea, fog over the land you can never reach, and the
game's own region borders. A second pyramid draws the Abyss (the sky realm
above Pywel) on its hexagonal grid, the way the game does.

The web map's grid: 51,200 world units, top-left corner at world x = -26,368,
z = +15,808; +x is east and +z is north. The game's textures draw the world
enlarged 1.67x (see SEA_S): every layer is sampled back into world space.

Region bitmap (`worldmapfog/bitmap_region.dds`, 3488 x 3488, uint16 ids, one
pixel = 10 world units, top-left at x = -23,579, z = +16,410; fitted against
the 560 places whose region is known): each id is a `regioninfo` row's field
at byte 19.
"""

from __future__ import annotations

import io
import json
import shutil
import os
import struct
import threading
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from .gamefs.archive import GameFS

GRID_UNITS = 51200
TILES = 25
TILE_UNITS = GRID_UNITS // TILES  # 2048
ORIGIN_X = -26368.0  # world x at the grid's left edge
ORIGIN_Z = 15808.0   # world z at the grid's top edge
UPP = 8              # world units per pixel of the whole-world rasters (zoom 5)
FULL = GRID_UNITS // UPP  # 6400 px
LO_ZOOM = 5          # the zoom whose pixel is UPP units
HI_UPP = 2           # world units per pixel at the deepest zoom
MAX_ZOOM = 7
TILE_PX = 256
SRC_PX = 512         # the game's SDF tiles: 512 px per 2,048 units (4 units per pixel)
MAP_VERSION = 8
WORKERS = max(1, min(8, (os.cpu_count() or 2) - 1))  # chunks rendered at once
STYLES = ("game", "relief", "abyss")
ABYSS_Y = 1500.0     # points above this height are in the Abyss (the sky realm)

D = "ui/texture/image/worldmap/"
FOG = "ui/texture/image/worldmapfog/"
CORE = 32768                                # contour + height textures cover the centre 32,768 units
CORE_OFF = (GRID_UNITS - CORE) // 2 // UPP  # 1152 px
BMP_W = 3488
BMP_UPP = 10.0
BMP_X0 = -23579.0
BMP_Z0 = 16410.0

# Every world-map texture (land, roads, mountains, height, the Abyss) is drawn enlarged: a world
# point (x, z) lies in the textures at world * SEA_S + SEA_B. Fitted on the game's own data (the
# Great Ocean's island regions against the islands in the texture) and checked on the mainland
# against the game's own map screen (water overlap 95%). The fixed point is near (-8990, -3335),
# so the error of drawing the textures unscaled grows with distance from Hernand-Demeniss.
# The map is drawn in world space, like the game's: every layer is sampled back from the texture.
SEA_S = (1.6715157, 1.6707586)
# the last terms: fitted on the game's own map screen, zoomed in on Pailune with the live player position
# (roads and the river against the arrow; residual about 2 units)
SEA_B = (ORIGIN_X * (1 - SEA_S[0]) + 32 * -364.65606 + 40.0 * SEA_S[0],
         ORIGIN_Z * (1 - SEA_S[1]) - 32 * -401.24493 - 92.0 + 5.0 * SEA_S[1])
SEA_REGION = 4     # low byte of the bitmap value: the Great Ocean (region 9's bitmap id)


def _sea_sector(bmp: np.ndarray) -> np.ndarray:
    return (bmp >= 256) & ((bmp & 0xFF) == SEA_REGION)


def sea_to_map(x, z):
    return x * SEA_S[0] + SEA_B[0], z * SEA_S[1] + SEA_B[1]


def sea_to_world(x, z):
    return (x - SEA_B[0]) / SEA_S[0], (z - SEA_B[1]) / SEA_S[1]


def projection() -> dict:
    """Parameters the web map needs: pixel(z0) = world * scale + offset."""
    s = 1.0 / (HI_UPP * 2 ** MAX_ZOOM)
    return {
        "a": s, "b": -ORIGIN_X * s,
        "c": -s, "d": ORIGIN_Z * s,
        "maxZoom": MAX_ZOOM, "tile": TILE_PX,
        "size": GRID_UNITS / HI_UPP / 2 ** MAX_ZOOM,
        "bounds": [[ORIGIN_Z - GRID_UNITS, ORIGIN_X], [ORIGIN_Z, ORIGIN_X + GRID_UNITS]],
        "version": MAP_VERSION,
        "abyssY": ABYSS_Y,
    }


# ---------------------------------------------------------------- textures

def _r8_mip(d: bytes, px: int) -> np.ndarray:
    h, w = struct.unpack_from("<II", d, 12)
    mips = max(1, struct.unpack_from("<I", d, 28)[0])
    off = 128
    lvl = 0
    while (w >> lvl) > px and lvl + 1 < mips:
        off += max(1, w >> lvl) * max(1, h >> lvl)
        lvl += 1
    W, H = max(1, w >> lvl), max(1, h >> lvl)
    a = np.frombuffer(d, np.uint8, W * H, off).reshape(H, W)
    if W != px:
        a = np.asarray(Image.fromarray(a).resize((px, px), Image.BILINEAR))
    return a


def _layer(fs: GameFS, name: str, tile_px: int) -> np.ndarray:
    out = np.zeros((TILES * tile_px, TILES * tile_px), np.uint8)

    def one(x, y):
        e = fs.find(f"{D}cd_worldmap_{name}_sdf_51200x51200_{x}_{y}.dds", ["0012"])
        if e:
            out[y * tile_px:(y + 1) * tile_px, x * tile_px:(x + 1) * tile_px] = _r8_mip(fs.read(e, max_px=tile_px), tile_px)
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        list(ex.map(lambda xy: one(*xy), [(x, y) for x in range(TILES) for y in range(TILES)]))
    return out


def _core_tiles(fs: GameFS, pattern: str, n: int = 16) -> np.ndarray | None:
    """A 16 x 16 tiled texture over the centre 32,768 units, placed on the full grid."""
    tp = CORE // UPP // n  # 256
    out = np.zeros((FULL, FULL), np.uint8)
    found = []

    def one(x, y):
        e = fs.find(D + pattern.format(x=x, y=y), ["0012"])
        if e:
            found.append(1)
            y0, x0 = CORE_OFF + y * tp, CORE_OFF + x * tp
            out[y0:y0 + tp, x0:x0 + tp] = _r8_mip(fs.read(e, max_px=tp), tp)
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        list(ex.map(lambda xy: one(*xy), [(x, y) for x in range(n) for y in range(n)]))
    return out if found else None


def _pattern(fs: GameFS, path: str, repeat_px: int, gray: bool = True) -> np.ndarray | None:
    """A seamless pattern texture tiled over the whole grid (one repeat = repeat_px)."""
    e = fs.find(path, ["0012"])
    if not e:
        return None
    try:
        im = Image.open(io.BytesIO(fs.read(e)))
        im.load()
    except Exception:
        return None
    im = im.convert("L" if gray else "RGB").resize((repeat_px, repeat_px), Image.LANCZOS)
    a = np.asarray(im)
    reps = FULL // repeat_px + 1
    a = np.tile(a, (reps, reps) if gray else (reps, reps, 1))
    return np.ascontiguousarray(a[:FULL, :FULL])


def _smooth(v: np.ndarray, lo: float, hi: float) -> np.ndarray:
    return np.clip((v.astype(np.float32) - lo) / (hi - lo), 0, 1)


def _hillshade(h: np.ndarray, k: float = 0.11) -> np.ndarray:
    """Multi-directional hillshade (0..1)."""
    gy, gx = np.gradient(h)
    out = np.zeros_like(h)
    for az, w in ((315, 0.5), (270, 0.2), (0, 0.15), (225, 0.15)):
        a = np.radians(az)
        out += w * (np.cos(a) * -gx + np.sin(a) * gy)
    return np.clip(0.55 + out * k, 0, 1)


def _ramp(v: np.ndarray, stops) -> np.ndarray:
    out = np.zeros(v.shape + (3,), np.float32)
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        m = (v >= p0) & (v <= p1)
        t = ((v[m] - p0) / max(p1 - p0, 1e-6))[:, None]
        out[m] = np.array(c0, np.float32) * (1 - t) + np.array(c1, np.float32) * t
    return out


RELIEF_STOPS = [(0.0, (92, 128, 74)), (0.18, (128, 150, 86)), (0.38, (176, 160, 104)),
                (0.6, (150, 112, 78)), (0.8, (128, 110, 100)), (1.0, (236, 234, 228))]


# ---------------------------------------------------------------- regions

def _bitmap(fs: GameFS, name: str, dtype) -> np.ndarray | None:
    e = fs.find(f"{FOG}{name}.dds", ["0012"])
    if not e:
        return None
    d = fs.read(e)
    if struct.unpack_from("<I", d, 16)[0] != BMP_W:
        return None
    return np.frombuffer(d, dtype, BMP_W * BMP_W, 128).reshape(BMP_W, BMP_W)


def _bitmap_ids(fs: GameFS) -> dict[int, int]:
    """bitmap id -> regioninfo key (field at byte 19 of each row)."""
    from .gamefs.tables import Tables
    out = {}
    try:
        for r in Tables(fs).rows("regioninfo"):
            if len(r.data) > 21:
                out.setdefault(struct.unpack_from("<H", r.data, 19)[0], r.key)
    except Exception:
        return {}
    return out


def _resample_bitmap(bmp: np.ndarray, px: int, sea_in_texture: bool = False):
    """The region bitmap resampled (nearest) onto the full grid at `px` pixels, plus its coverage.
    With sea_in_texture, the Great Ocean sector is placed where the land texture draws it."""
    step = GRID_UNITS / px
    wx = ORIGIN_X + (np.arange(px) + 0.5) * step
    wz = ORIGIN_Z - (np.arange(px) + 0.5) * step
    if sea_in_texture:
        wx, wz = sea_to_world(wx, wz)
    return _resample_at(bmp, wx, wz)


def _resample_at(bmp: np.ndarray, wx: np.ndarray, wz: np.ndarray):
    """Nearest bitmap values at the world columns `wx` and rows `wz`."""
    px = len(wx)
    bi = np.floor((wx - BMP_X0) / BMP_UPP).astype(np.int64)
    bj = np.floor((BMP_Z0 - wz) / BMP_UPP).astype(np.int64)
    okx = (bi >= 0) & (bi < BMP_W)
    okz = (bj >= 0) & (bj < BMP_W)
    out = np.zeros((len(wz), px), bmp.dtype)
    out[np.ix_(np.nonzero(okz)[0], np.nonzero(okx)[0])] = bmp[np.ix_(bj[okz], bi[okx])]
    inside = np.zeros((len(wz), px), bool)
    inside[np.ix_(okz, okx)] = True
    return out, inside


class _Regions:
    """The game's region tree applied to its region bitmap."""

    def __init__(self, fs: GameFS, catalog: dict | None):
        self.ok = False
        self.regs = {int(k): v for k, v in ((catalog or {}).get("regions") or {}).items()}
        self.bmp = _bitmap(fs, "bitmap_region", np.uint16)
        ids = _bitmap_ids(fs) if self.bmp is not None else {}
        if not self.regs or self.bmp is None or not ids:
            return
        n = int(self.bmp.max()) + 1
        self.key = np.zeros(n, np.int64)
        for b, k in ids.items():
            if b < n and k in self.regs:
                self.key[b] = k
        sea = ids.get(SEA_REGION)
        if sea in self.regs:  # the sea's sub-areas are (area << 8) | 4: all of them are the Great Ocean
            v = np.arange(n)
            self.key[_sea_sector(v) & (self.key == 0)] = sea
        self.ok = True

    def ancestor(self, rk, level: int):
        seen = 0
        while rk in self.regs and self.regs[rk]["level"] > level and seen < 12:
            rk = self.regs[rk]["parent"]
            seen += 1
        return rk if rk in self.regs and self.regs[rk]["level"] == level else None

    def level_lut(self, level: int) -> np.ndarray:
        """bitmap id -> ancestor key at `level` (0 when none)."""
        lut = np.zeros(len(self.key), np.int64)
        for i, k in enumerate(self.key):
            if k:
                lut[i] = self.ancestor(int(k), level) or 0
        return lut

    def offlimits_lut(self) -> np.ndarray:
        """bitmap id -> True where the game marks the land as out of bounds."""
        bad = {k for k, v in self.regs.items() if "noneplay" in (v.get("name") or "").lower()}
        lut = np.zeros(len(self.key), bool)
        for i, k in enumerate(self.key):
            rk, seen = int(k), 0
            while rk and seen < 12:
                if rk in bad:
                    lut[i] = True
                    break
                rk = self.regs.get(rk, {}).get("parent", 0)
                seen += 1
        return lut


def _playable(R: _Regions) -> np.ndarray:
    """Soft mask (FULL x FULL, 0..1): 1 where the player can go, 0 on out-of-bounds land."""
    px = FULL // 2  # 16 units per pixel: a crisp edge, like the game's
    if R.ok:
        ids, inside = _resample_bitmap(R.bmp, px)
        good = inside & (ids > 0) & ~R.offlimits_lut()[ids]
    else:
        good = np.ones((px, px), bool)
    m = Image.fromarray((good * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    return np.asarray(m.resize((FULL, FULL), Image.BILINEAR), np.float32) / 255.0


REG_PX = 1600  # region raster for hover lookup: 32 world units per pixel
BORDER_PX = 5120  # borders are traced at 10 world units per pixel


def _label_point(mask: np.ndarray):
    """The point deepest inside a region (pole of inaccessibility), by repeated erosion."""
    ys, xs = np.nonzero(mask)
    if not len(xs):
        return None
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    cur = np.pad(mask[y0:y1, x0:x1], 1)
    last = cur
    for _ in range(300):
        nxt = np.asarray(Image.fromarray((cur * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3))) > 0
        if not nxt.any():
            break
        last = cur = nxt
    yy, xx = np.nonzero(last)
    cx, cy = xx.mean(), yy.mean()
    i = int(np.argmin((xx - cx) ** 2 + (yy - cy) ** 2))
    return int(xx[i]) - 1 + x0, int(yy[i]) - 1 + y0, int(len(xs))



def _rdp(pts: np.ndarray, eps: float) -> np.ndarray:
    """Ramer-Douglas-Peucker simplification of a polyline (N x 2)."""
    if len(pts) < 3:
        return pts
    keep = np.zeros(len(pts), bool)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        a, b = pts[i], pts[j]
        ab = b - a
        n = float(np.hypot(*ab))
        seg = pts[i + 1:j] - a
        d = np.abs(ab[0] * seg[:, 1] - ab[1] * seg[:, 0]) / n if n > 1e-9 else np.hypot(seg[:, 0], seg[:, 1])
        k = int(np.argmax(d))
        if d[k] > eps:
            keep[i + 1 + k] = True
            stack += [(i, i + 1 + k), (i + 1 + k, j)]
    return pts[keep]


def _chaikin(pts: np.ndarray, n: int = 2, closed: bool = False) -> np.ndarray:
    for _ in range(n):
        if len(pts) < 3:
            break
        p = np.vstack([pts, pts[:1]]) if closed else pts
        q = 0.75 * p[:-1] + 0.25 * p[1:]
        r = 0.25 * p[:-1] + 0.75 * p[1:]
        mid = np.empty((2 * len(q), 2))
        mid[0::2], mid[1::2] = q, r
        pts = mid if closed else np.vstack([p[:1], mid, p[-1:]])
    return pts


def _border_lines(classes, px: int) -> list:
    """Borders between labelled areas as smooth world-space polylines: [[class, [x, z, x, z, ...]], ...].
    Each pixel edge gets the strongest class it separates; edges are chained, simplified and smoothed."""
    W = px
    vc = np.zeros((px, px - 1), np.int8)
    hc = np.zeros((px - 1, px), np.int8)
    for cls, a in classes:
        v = (a[:, 1:] != a[:, :-1]) & (a[:, 1:] > 0) & (a[:, :-1] > 0)
        h = (a[1:, :] != a[:-1, :]) & (a[1:, :] > 0) & (a[:-1, :] > 0)
        vc[v] = np.maximum(vc[v], cls)
        hc[h] = np.maximum(hc[h], cls)
    step = GRID_UNITS / px
    out = []
    for cls in sorted({c for c, _ in classes}):
        # an edge between columns c and c+1 of row r runs from vertex (r, c+1) to (r+1, c+1);
        # one between rows r and r+1 of column c runs from (r+1, c) to (r+1, c+1)
        r, c = np.nonzero(vc == cls)
        A = r * (W + 1) + c + 1
        B = (r + 1) * (W + 1) + c + 1
        r2, c2 = np.nonzero(hc == cls)
        A = np.concatenate([A, (r2 + 1) * (W + 1) + c2]).tolist()
        B = np.concatenate([B, (r2 + 1) * (W + 1) + c2 + 1]).tolist()
        adj: dict[int, list[int]] = {}
        for x, y in zip(A, B):
            adj.setdefault(x, []).append(y)
            adj.setdefault(y, []).append(x)
        used = set()

        def walk(v0, v1):
            path = [v0, v1]
            used.add((min(v0, v1), max(v0, v1)))
            prev, cur = v0, v1
            while len(adj[cur]) == 2 and cur != v0:
                nxt = adj[cur][0] if adj[cur][0] != prev else adj[cur][1]
                e = (min(cur, nxt), max(cur, nxt))
                if e in used:
                    break
                used.add(e)
                path.append(nxt)
                prev, cur = cur, nxt
            return path

        paths = []
        for v, ns in adj.items():
            if len(ns) != 2:
                for n in ns:
                    if (min(v, n), max(v, n)) not in used:
                        paths.append(walk(v, n))
        for v, ns in adj.items():
            for n in ns:
                if (min(v, n), max(v, n)) not in used:
                    paths.append(walk(v, n))
        eps = 1.6 if cls == 1 else 0.7  # territories come from a coarser raster
        for path in paths:
            if len(path) < 3 and cls == 1:
                continue
            pts = np.array([(v % (W + 1), v // (W + 1)) for v in path], np.float64)
            closed = path[0] == path[-1] and len(path) > 3
            if len(pts) > 2:
                pts = np.vstack([pts[:1], (pts[1:] + pts[:-1]) / 2, pts[-1:]]) if not closed else (pts[1:] + pts[:-1]) / 2
            pts = _chaikin(_rdp(pts, eps), 2, closed)
            if closed:
                pts = np.vstack([pts, pts[:1]])
            wx = ORIGIN_X + pts[:, 0] * step
            wz = ORIGIN_Z - pts[:, 1] * step
            flat = np.empty(2 * len(pts))
            flat[0::2], flat[1::2] = wx, wz
            out.append([cls, [int(round(v)) for v in flat]])
    return out

def _regions(R: _Regions, catalog: dict | None, land: np.ndarray, out_dir: Path) -> dict:
    """Region raster, borders and label anchors from the game's own region bitmap.

    Kingdoms (level 4) and states (level 5) come straight from the bitmap. The
    bitmap leaves most of each state as one block, so territories (level 6) are
    split inside their state from the places that belong to them.
    """
    if not R.ok or not catalog:
        return {}
    regs = R.regs
    step = GRID_UNITS / REG_PX
    ids, inside = _resample_bitmap(R.bmp, REG_PX)
    lv4 = R.level_lut(4)[ids]
    lv5 = R.level_lut(5)[ids]
    bad = R.offlimits_lut()[ids]
    small_land = np.asarray(Image.fromarray(land).resize((REG_PX, REG_PX), Image.BILINEAR)) > 118
    ok = small_land & inside & ~bad & (lv4 > 0)
    state = np.where(lv5 > 0, lv5, lv4)

    # territories: the nearest place of the same state
    seeds = []
    for n in catalog.get("nodes", []):
        rk = n.get("region")
        if rk in regs:
            t6 = R.ancestor(rk, 6)
            st = R.ancestor(rk, 5) or R.ancestor(rk, 4)
            if t6 and st and regs[t6].get("title"):
                seeds.append((n["pos"][0], n["pos"][2], t6, st))
    grid6 = np.zeros((REG_PX, REG_PX), np.int64)
    if seeds:
        ys, xs = np.nonzero(ok)
        wx = ORIGIN_X + (xs + 0.5) * step
        wz = ORIGIN_Z - (ys + 0.5) * step
        st = state[ys, xs]
        sx = np.array([s[0] for s in seeds], np.float32)
        sz = np.array([s[1] for s in seeds], np.float32)
        s6 = np.array([s[2] for s in seeds])
        s5 = np.array([s[3] for s in seeds])
        best = np.full(len(xs), 1e18)
        arg = np.full(len(xs), -1)
        for i0 in range(0, len(seeds), 48):
            dx = wx[:, None] - sx[None, i0:i0 + 48]
            dz = wz[:, None] - sz[None, i0:i0 + 48]
            d2 = (dx * dx + dz * dz).astype(np.float64)
            d2[st[:, None] != s5[None, i0:i0 + 48]] = 1e18  # never cross a state border
            j = d2.argmin(axis=1)
            v = d2[np.arange(len(xs)), j]
            m = v < best
            best[m] = v[m]
            arg[m] = j[m] + i0
        has = (arg >= 0) & (best < 7000.0 ** 2)
        grid6[ys[has], xs[has]] = s6[arg[has]]
    fine = np.where(grid6 > 0, grid6, np.where(ok, state, 0))
    keys = sorted(set(np.unique(fine).tolist()) - {0})
    index = {k: i + 1 for i, k in enumerate(keys)}
    grid = np.zeros((REG_PX, REG_PX), np.uint16)
    if keys:
        lut_keys = np.array(keys, np.int64)
        pos = np.clip(np.searchsorted(lut_keys, fine), 0, len(keys) - 1)
        grid = np.where(fine > 0, pos + 1, 0).astype(np.uint16)
    rgb = np.zeros((REG_PX, REG_PX, 3), np.uint8)
    rgb[..., 0] = grid & 0xFF
    rgb[..., 1] = grid >> 8
    Image.fromarray(rgb, "RGB").save(out_dir / "regions.png", optimize=True)
    # the game's own region bitmap (the save's map fog uses its grid): the reveal-as-you-go veil
    # (land only: the game's map never veils the sea)
    bw = BMP_X0 + (np.arange(R.bmp.shape[1]) + 0.5) * BMP_UPP
    bz = BMP_Z0 - (np.arange(R.bmp.shape[0]) + 0.5) * BMP_UPP
    ci = np.clip(((bw - ORIGIN_X) / UPP).astype(np.int64), 0, land.shape[1] - 1)
    ri = np.clip(((ORIGIN_Z - bz) / UPP).astype(np.int64), 0, land.shape[0] - 1)
    on_land = land[np.ix_(ri, ci)] > 118
    leaf = np.where(R.offlimits_lut()[R.bmp] | ~on_land, 0, R.bmp).astype(np.uint16)
    lrgb = np.zeros(leaf.shape + (3,), np.uint8)
    lrgb[..., 0] = leaf & 0xFF
    lrgb[..., 1] = leaf >> 8
    Image.fromarray(lrgb, "RGB").save(out_dir / "leaf.png", optimize=True)

    def world(px_, py_):
        return [round(ORIGIN_X + (px_ + 0.5) * step, 1), round(ORIGIN_Z - (py_ + 0.5) * step, 1)]

    def chain(rk):
        out = []
        while rk in regs and regs[rk]["level"] >= 4 and len(out) < 6:
            if regs[rk]["title"] and (not out or out[-1] != regs[rk]["title"]):
                out.append(regs[rk]["title"])
            rk = regs[rk]["parent"]
        return out

    subs = []
    for k, i in index.items():
        lp = _label_point(grid == i)
        if not lp or not regs[k].get("title"):
            continue
        subs.append({"i": i, "key": k, "title": regs[k]["title"], "chain": chain(k), "at": world(lp[0], lp[1]),
                     "size": lp[2], "level": regs[k]["level"], "kingdom": R.ancestor(k, 4), "territory": R.ancestor(k, 5)})
    big = []
    for lvl, lab in ((4, lv4), (5, lv5)):
        for g in sorted(set(np.unique(lab[ok]).tolist()) - {0}):
            t = regs.get(g, {}).get("title")
            if not t:
                continue
            lp = _label_point(ok & (lab == g))
            if lp and lp[2] > 400:
                big.append({"key": g, "level": lvl, "title": t, "at": world(lp[0], lp[1]), "size": lp[2]})
    k4 = {b["title"] for b in big if b["level"] == 4}
    big = [b for b in big if b["level"] == 4 or b["title"] not in k4]  # "Hernand" in "Hernand": one label
    subs = [s for s in subs if s["level"] >= 6]  # states are labelled by `big`

    # borders as lines (drawn by the app, crisp at any zoom), traced on a 10-unit raster:
    # kingdoms strong, states medium, territories faint, and the areas of the sea
    bp = BORDER_PX
    ids_b, inside_b = _resample_bitmap(R.bmp, bp)
    land_b = np.asarray(Image.fromarray(land).resize((bp, bp), Image.BILINEAR)) > 128
    ok_b = land_b & inside_b & ~R.offlimits_lut()[ids_b] & (R.level_lut(4)[ids_b] > 0)
    lv4_b = R.level_lut(4)[ids_b]
    lv5_b = R.level_lut(5)[ids_b]
    state_b = np.where(lv5_b > 0, lv5_b, lv4_b)
    grid_b = np.asarray(Image.fromarray(grid.astype(np.int32)).resize((bp, bp), Image.NEAREST))
    terr_b = np.where(grid_b > 0, grid_b.astype(np.int64) + (1 << 40), state_b)  # never equal to a region key
    sea_b = np.where(_sea_sector(ids_b) & ~land_b, ids_b, 0)
    lines = _border_lines([(1, np.where(ok_b, terr_b, 0)), (2, np.where(ok_b, state_b, 0)),
                           (3, np.where(ok_b, lv4_b, 0)), (2, sea_b)], bp)
    (out_dir / "borders.json").write_text(json.dumps({"lines": lines}, separators=(",", ":")), "utf-8")
    return {"px": REG_PX, "subs": subs, "big": big}


# ---------------------------------------------------------------- the game's place titles

TITLE_DIR = "ui/texture/image/worldmapregiontitle/"
TITLE_SCALE = 4 * 1.32  # world units per pixel of a title's GetRect (fitted on the game's map screen)
TITLE_INK = (58, 82, 87)       # dark slate on land
TITLE_INK_SEA = (214, 222, 222)  # pale on the open sea (EAST SEA, SOUTH SEA)


def _titles(fs: GameFS, out_dir: Path, log=print) -> list:
    """The names the game paints on its world map (PAILUNE, HERNAND, EAST SEA, ...): its own
    signed-distance-field images, placed where its `uimaptextureinfo` table puts them."""
    import re
    from .gamefs.archive import checksum
    from .gamefs.tables import Tables
    tex = {}
    ui = [g for g in ("0012",) if g in fs.group_names()]  # the UI's group (reading every index costs ~15 s)
    for g in ui:
        for e in fs.group(g).dirs.get("ui/xml/texture", ()):
            if not e.name.endswith(".xml") or "regiontitle" not in e.name:
                continue
            x = fs.read(e).decode("utf-8", "replace")
            for m in re.finditer(r'<Texture\s+Name="([^"]+)"\s+Filename="([^"]+)"[^>]*?GetRect="([^"]+)"', x):
                tex.setdefault(checksum(m.group(1).encode()), (m.group(1), m.group(2), m.group(3)))
    files = {e.name.lower(): e for g in ui for e in fs.group(g).dirs.get(TITLE_DIR.rstrip("/"), ())}
    if not tex or not files:
        return []
    od = out_dir / "titles"
    shutil.rmtree(od, ignore_errors=True)
    od.mkdir(parents=True, exist_ok=True)
    out, seen = [], set()
    for r in Tables(fs).rows("uimaptextureinfo"):
        d = r.data
        if len(d) < 147:
            continue
        t = tex.get(struct.unpack_from("<I", d, 51)[0])
        if not t or t[0] in seen:
            continue
        x, _, z = struct.unpack_from("<3f", d, 135)
        if not (np.isfinite(x) and np.isfinite(z)) or abs(x) > 60000 or abs(z) > 60000:
            continue
        e = files.get(t[1].replace("\\", "/").rsplit("/", 1)[-1].lower())
        if not e:
            continue
        b = fs.read(e)
        h, w = struct.unpack_from("<II", b, 12)
        if struct.unpack_from("<I", b, 88)[0] != 8 or len(b) < 128 + w * h:
            continue  # only the plain 8-bit distance fields the map uses
        try:
            rw, rh = [float(v) for v in t[2].split(",")[2:4]]
        except ValueError:
            rw, rh = w / 4, h / 4
        seen.add(t[0])
        sdf = Image.fromarray(np.frombuffer(b, np.uint8, w * h, 128).reshape(h, w))
        sdf = np.asarray(sdf.resize((w * 2, h * 2), Image.BILINEAR), np.float32)
        a = _u8(_smooth(sdf, 121.5, 126.5))
        ys, xs = np.nonzero(a > 8)
        if not len(xs):
            continue
        rgba = np.zeros(a.shape + (4,), np.uint8)
        rgba[..., :3] = TITLE_INK_SEA if re.search(r"sea_sdf$", t[0].lower()) else TITLE_INK
        rgba[..., 3] = a
        i = len(out)
        Image.fromarray(rgba, "RGBA").save(od / f"{i}.png", optimize=True)
        m = re.search(r"regiontitle_(\d+)_", t[0])
        num = int(m.group(1)) if m else 0
        low = t[0].lower()
        # 1: kingdoms, domains and seas (seen zoomed out); 2: the land's features; 3: the Abyss
        tier = 3 if "abyss" in r.name.lower() else 1 if (0 < num < 10000 or "sea" in low or "trench" in low) else 2
        out.append({"i": i, "at": [round(x, 1), round(z, 1)], "w": round(rw * TITLE_SCALE, 1),
                    "h": round(rh * TITLE_SCALE, 1), "tier": tier, "name": r.name})
    log(f"Mapa: {len(out)} nomes do jogo")
    return out


# ---------------------------------------------------------------- the Great Ocean

def _to_world(a: np.ndarray) -> np.ndarray:
    """A whole-grid texture raster (FULL x FULL) resampled into world space."""
    # world pixel (u, v) shows texture pixel (sx * u + cu, sy * v + cv)
    cu = (SEA_S[0] * ORIGIN_X + SEA_B[0] - ORIGIN_X) / UPP
    cv = (ORIGIN_Z - SEA_S[1] * ORIGIN_Z - SEA_B[1]) / UPP
    f = a.dtype == np.float32
    im = Image.fromarray(a if f else a.astype(np.uint8), "F" if f else "L")
    out = im.transform((FULL, FULL), Image.AFFINE, (SEA_S[0], 0, cu, 0, SEA_S[1], cv), resample=Image.BILINEAR)
    return np.asarray(out, np.float32 if f else np.uint8).copy()


# ---------------------------------------------------------------- tiles


class _Src:
    """The game's SDF tiles of one layer at their native 4 units per pixel, read on demand."""

    def __init__(self, fs: GameFS, name: str, cap: int = 96):
        self.fs, self.name, self.cap = fs, name, cap
        self.cache: OrderedDict = OrderedDict()
        self.lock = threading.Lock()

    def tile(self, x: int, y: int):
        """A SRC_PX x SRC_PX uint8 array, a constant (a flat tile) or None (no tile)."""
        if not (0 <= x < TILES and 0 <= y < TILES):
            return None
        k = (x, y)
        with self.lock:
            if k in self.cache:
                self.cache.move_to_end(k)
                return self.cache[k]
        t = None
        e = self.fs.find(f"{D}cd_worldmap_{self.name}_sdf_51200x51200_{x}_{y}.dds", ["0012"])
        if e:
            d = self.fs.read(e)
            w = struct.unpack_from("<I", d, 16)[0]
            if w >= SRC_PX:
                t = _r8_mip(d, SRC_PX)
            else:
                a = np.frombuffer(d, np.uint8, w * w, 128)
                t = float(a[0]) if a.min() == a.max() else _r8_mip(d, SRC_PX)
        with self.lock:
            self.cache[k] = t
            while len(self.cache) > self.cap:
                self.cache.popitem(last=False)
        return t

    def sample(self, box, out: int) -> np.ndarray:
        """The layer over `box` (native pixels, floats: l, t, r, b) resampled to out x out (float32)."""
        l, t, r, b = box
        x0, x1 = int(np.floor(l)) - 2, int(np.ceil(r)) + 2
        y0, y1 = int(np.floor(t)) - 2, int(np.ceil(b)) + 2
        tx0, tx1 = x0 // SRC_PX, (x1 - 1) // SRC_PX
        ty0, ty1 = y0 // SRC_PX, (y1 - 1) // SRC_PX
        mos = np.zeros(((ty1 - ty0 + 1) * SRC_PX, (tx1 - tx0 + 1) * SRC_PX), np.float32)
        for ty in range(ty0, ty1 + 1):
            for tx in range(tx0, tx1 + 1):
                v = self.tile(tx, ty)
                if v is None:
                    continue
                ys, xs = (ty - ty0) * SRC_PX, (tx - tx0) * SRC_PX
                mos[ys:ys + SRC_PX, xs:xs + SRC_PX] = v
        ox, oy = tx0 * SRC_PX, ty0 * SRC_PX
        im = Image.fromarray(mos, "F").resize((out, out), Image.BILINEAR, box=(l - ox, t - oy, r - ox, b - oy))
        return np.array(im, np.float32)


def _lr(a: np.ndarray, cx: int, cy: int, out: int) -> np.ndarray:
    """A whole-world uint8 raster (FULL x FULL) over chunk (cx, cy), resampled to out x out (0..1)."""
    n = FULL // TILES  # 256
    x0, y0 = cx * n, cy * n
    l, t = max(x0 - 2, 0), max(y0 - 2, 0)
    crop = a[t:min(y0 + n + 2, FULL), l:min(x0 + n + 2, FULL)]
    im = Image.fromarray(crop.astype(np.float32), "F")
    return np.asarray(im.resize((out, out), Image.BILINEAR, box=(x0 - l, y0 - t, x0 - l + n, y0 - t + n)), np.float32) / 255.0


def _u8(a: np.ndarray) -> np.ndarray:
    return np.clip(a * 255.0 + 0.5, 0, 255).astype(np.uint8)


def _save_tiles(img: np.ndarray, z: int, tx0: int, ty0: int, out_dir: Path, empty) -> None:
    n = img.shape[0] // TILE_PX
    zd = out_dir / str(z)
    zd.mkdir(parents=True, exist_ok=True)
    for j in range(n):
        for i in range(n):
            t = img[j * TILE_PX:(j + 1) * TILE_PX, i * TILE_PX:(i + 1) * TILE_PX]
            if empty is not None and np.abs(t.astype(np.int16) - empty).max() <= 3:
                continue  # the server answers missing tiles with the style's empty tile
            Image.fromarray(t, "RGB").save(zd / f"{tx0 + i}_{ty0 + j}.jpg", quality=88, optimize=True)


def _pyramid(img: np.ndarray, top: int, out_dir: Path, empty) -> None:
    """Tiles for zoom `top` (img's own size) and every zoom below it."""
    full = Image.fromarray(img, "RGB")
    for z in range(top, -1, -1):
        size = img.shape[0] // 2 ** (top - z)
        im = full if z == top else full.resize((size, size), Image.LANCZOS)
        a = np.asarray(im)
        pad = -size % TILE_PX
        if pad:
            a = np.pad(a, ((0, pad), (0, pad), (0, 0)), mode="edge")
        _save_tiles(a, z, 0, 0, out_dir, empty if z > 0 else None)


def _f(a):
    return a.astype(np.float32)


# colours measured on the game's own world map
G_LAND = np.array([204, 203, 199], np.float32)      # playable land
G_WATER = np.array([63, 105, 119], np.float32)      # playable sea, lakes and rivers
G_OFF_LAND = np.array([173, 174, 169], np.float32)  # land out of bounds
G_OFF_WATER = np.array([147, 156, 155], np.float32)  # water out of bounds
G_DETAIL = np.array([150, 150, 144], np.float32)    # mountains
G_ROAD = np.array([170, 150, 122], np.float32)      # the thin tan roads
G_TOWN = np.array([160, 160, 153], np.float32)      # the grey blocks of towns and cities
G_STREET = np.array([206, 204, 196], np.float32)    # streets inside them


def _game(landa, shade, roads, mnt, play, grain, town):
    """The game's world map: flat pale land, a deep teal sea, grey beyond the playable world,
    tan roads and grey towns."""
    L = landa[..., None]
    p = play[..., None]
    sh = shade[..., None]
    land = G_LAND * (0.955 + 0.07 * sh)
    m = (mnt * 0.10)[..., None]
    land = land * (1 - m) + G_DETAIL * m
    t = (town * play)[..., None]
    land = land * (1 - 0.85 * t) + G_TOWN * (0.85 * t)
    r = (roads * 0.6)[..., None]
    land = land * (1 - r) + (G_ROAD * (1 - t) + G_STREET * t) * r
    off_land = G_OFF_LAND * (0.975 + 0.04 * sh)
    ground = land * p + off_land * (1 - p)
    water = G_WATER * p + G_OFF_WATER * (1 - p)
    return (water * (1 - L) + ground * L) * grain[..., None]


def _relief(landa, elev, shade, coast_ink, roads, cont, play):
    L = landa[..., None]
    ground = _ramp(elev, RELIEF_STOPS) * (0.45 + 0.85 * shade[..., None])
    ci = (cont * 0.22)[..., None]
    ground = ground * (1 - ci) + np.array([60, 48, 36], np.float32) * ci
    r = (roads * 0.75)[..., None]
    ground = ground * (1 - r) + np.array([96, 62, 40], np.float32) * r
    grey = ground.mean(axis=2, keepdims=True)
    p = play[..., None]
    ground = ground * p + (grey * 0.55 + 30) * (1 - p)
    img = np.array([30, 52, 64], np.float32) * (1 - L) + ground * L
    ink = (coast_ink * 0.6)[..., None]
    return img * (1 - ink) + np.array([16, 22, 26], np.float32) * ink


A_PAPER = np.array([175, 176, 172], np.float32)
A_WATER = np.array([141, 152, 155], np.float32)
A_LAND = np.array([196, 199, 198], np.float32)
A_SEA = np.array([160, 172, 178], np.float32)
A_HEX = np.array([226, 232, 235], np.float32)
A_ROAD = np.array([240, 244, 246], np.float32)


def _abyss(landa, shade, field, clear, hexa, road, road_edge, cloud, grain):
    """The Abyss map: Pywel in grey paper below; over it a pale mist of hex cells, cleared where the
    Abyss is (the hex texture leaves those cells out), with the Abyss paths drawn on top."""
    L = landa[..., None]
    F = field[..., None]
    C = clear[..., None]
    sh = shade[..., None]
    below = A_WATER * (1 - L) + A_PAPER * (0.98 + 0.03 * sh) * L
    lit = A_SEA * (1 - L) + A_LAND * (0.97 + 0.05 * sh) * L
    img = below * (1 - F) + lit * F
    h = (hexa / 255.0)[..., None]
    cl = cloud[..., None]
    mist = F * (1 - C) * (0.30 + 0.25 * cl)  # unexplored cells: milky
    img = img * (1 - mist * h) + np.array([236, 240, 242], np.float32) * mist * h
    rim = F * (1 - C) * np.exp(-((h - 0.45) / 0.18) ** 2) * 0.35  # the cell outlines
    img = img * (1 - rim) + A_HEX * rim
    glow = F * (1 - F) * 4 * 0.35 * (0.6 + 0.4 * cl)  # the misty rim of the field
    img = img * (1 - glow) + np.array([240, 243, 244], np.float32) * glow
    edge = (road_edge * 0.35)[..., None]
    img = img * (1 - edge) + np.array([118, 126, 130], np.float32) * edge
    r = (road * 0.9)[..., None]
    return (img * (1 - r) + A_ROAD * r) * grain[..., None]


def _towns(road: np.ndarray) -> np.ndarray:
    """Where the streets are dense (towns and cities, which the game draws as grey blocks): 0..1."""
    lines = Image.fromarray(_u8(_smooth(road, 118, 130)))
    den = np.asarray(lines.filter(ImageFilter.BoxBlur(4)), np.float32) / 255.0
    m = Image.fromarray(_u8(_smooth(den, 0.26, 0.40))).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
    return np.asarray(m, np.float32) / 255.0


def _abyss_field(hexa: np.ndarray, play: np.ndarray, landa: np.ndarray):
    """`clear`: where the hex texture leaves its cells out (the Abyss itself); `field`: the misty
    area around it and over the playable world, where the cells are drawn."""
    n = FULL // 8
    small = np.asarray(Image.fromarray(hexa).resize((n, n), Image.BOX), np.float32)
    nohex = small < 40  # the gaps between cells are thin: only real holes average this dark
    rows = np.nonzero((small > 40).mean(axis=1) > 0.02)[0]  # the texture stops short of the bottom
    if len(rows):
        nohex[rows.max() + 1:] = False
    clear = Image.fromarray(nohex.astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(1.2))
    pl = np.asarray(Image.fromarray((play * landa * 255).astype(np.uint8)).resize((n, n), Image.BILINEAR)) > 128
    f = Image.fromarray(((nohex | pl) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(14))
    up = lambda im: np.asarray(im.resize((FULL, FULL), Image.BILINEAR), np.float32) / 255.0
    return np.clip(up(f) * 1.6, 0, 1), up(clear)


class _Ctx:
    """Everything the chunks need: the game's layers and the whole-world rasters."""
    pass


def _chunk(cx: int, cy: int, out: int, C: _Ctx) -> dict:
    """One 2,048-unit square of the world (one SDF tile) in every style, out x out pixels."""
    box = (cx * SRC_PX, cy * SRC_PX, (cx + 1) * SRC_PX, (cy + 1) * SRC_PX)
    # the textures draw the world enlarged: read each layer where it draws this chunk
    cu = (SEA_S[0] * ORIGIN_X + SEA_B[0] - ORIGIN_X) / (TILE_UNITS / SRC_PX)
    cv = (ORIGIN_Z - SEA_S[1] * ORIGIN_Z - SEA_B[1]) / (TILE_UNITS / SRC_PX)
    wbox = (box[0] * SEA_S[0] + cu, box[1] * SEA_S[1] + cv, box[2] * SEA_S[0] + cu, box[3] * SEA_S[1] + cv)

    def layer(src):
        return src.sample(wbox, out)

    upp = TILE_UNITS / out
    hw = max(1.4, 3.2 * upp / 4)  # SDF levels per output pixel: a 1-2 pixel edge at any zoom
    land = layer(C.src["land"])
    landa = _smooth(land, 128 - hw, 128 + hw)
    # thin lines like the game's: trails peak near 132 in their SDF, wagon roads near 143
    roads = np.maximum(_smooth(layer(C.src["road"]), 126 - hw, 126 + hw) * 0.8,
                       _smooth(layer(C.src["road_wagon"]), 134 - hw, 134 + hw))
    mnt = _smooth(layer(C.src["mountain"]), 70, 118)
    shade = _lr(C.shade, cx, cy, out)
    play = _lr(C.play, cx, cy, out)
    if out > FULL // TILES:
        play = _smooth(play, 0.4, 0.6)  # a crisp edge, smooth at any zoom
    roads *= play
    grain = 0.975 + 0.05 * _lr(C.grain, cx, cy, out) / C.grain_mean - 0.05
    res = {"game": _game(landa, shade, roads, mnt, play, grain, _lr(C.town, cx, cy, out))}
    coast = np.exp(-((land - 128.0) / (0.8 * hw)) ** 2)
    res["relief"] = _relief(landa, _lr(C.elev, cx, cy, out), shade, coast, roads, _lr(C.cont, cx, cy, out), play)
    hexa = layer(C.src["abyss_hex"])
    ar = layer(C.src["abyss_road"])
    road = _smooth(ar, 125 - 1.2 * hw, 125 + 1.2 * hw)
    edge = np.clip(_smooth(ar, 100 - 1.2 * hw, 100 + 1.2 * hw) - road, 0, 1)
    res["abyss"] = _abyss(landa, shade, _lr(C.field, cx, cy, out), _lr(C.clear, cx, cy, out), hexa, road, edge,
                          _lr(C.cloud, cx, cy, out), grain)
    return {k: np.clip(v, 0, 255).astype(np.uint8) for k, v in res.items()}


def render(game_dir: Path, out_dir: Path, log=print, progress=None, catalog: dict | None = None) -> dict:
    fs = GameFS(game_dir)
    tp = FULL // TILES  # 256 px per SDF tile in the whole-world rasters
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "map.json").unlink(missing_ok=True)
    for old in ("base", "icons") + STYLES:
        shutil.rmtree(out_dir / old, ignore_errors=True)
    for old in ("borders.png", "sea.jpg", "leaf.png"):
        (out_dir / old).unlink(missing_ok=True)

    def step(p):
        if progress:
            progress(p)

    log("Mapa: ícones do jogo…")
    try:
        from .icons import extract as extract_icons
        extract_icons(fs, out_dir / "icons")
    except Exception as e:  # the map still works with the app's own badges
        log(f"Mapa: ícones indisponíveis ({e})")

    log("Mapa: lendo camadas do jogo…")
    land = _layer(fs, "land", tp)
    step(0.04)
    contour = _core_tiles(fs, "cd_worldmap_blur_height_{x}_{y}.dds")
    height = np.zeros((FULL, FULL), np.float32)
    e = fs.find(D + "cd_worldmap_blur_height.dds", ["0012"])
    if e:
        n = CORE // UPP  # 4096
        hm = _r8_mip(fs.read(e, max_px=n), n).astype(np.float32)
        r = np.minimum(np.arange(n), np.arange(n)[::-1]).astype(np.float32)
        taper = np.clip(r / 160.0, 0, 1)
        hm *= taper[:, None] * taper[None, :]
        height[CORE_OFF:CORE_OFF + n, CORE_OFF:CORE_OFF + n] = hm
        del hm
    C = _Ctx()
    paper = _pattern(fs, "ui/texture/cd_worldmap_paper_pattern.dds", 1024, gray=True)
    C.grain = paper if paper is not None else np.full((FULL, FULL), 200, np.uint8)
    C.grain_mean = max(float(C.grain.mean()) / 255.0, 1e-3)
    cloud = _pattern(fs, "ui/texture/cd_worldmap_cloud_pattern.dds", 1536)
    C.cloud = cloud if cloud is not None else np.full((FULL, FULL), 230, np.uint8)
    del paper, cloud
    step(0.08)

    log("Mapa: regiões do jogo…")
    R = _Regions(fs, catalog)
    play = _playable(R)
    land = _to_world(land)
    height = _to_world(height)
    if contour is not None:
        contour = _to_world(contour)
    landa = _smooth(land, 118, 138)
    hl = height[landa > 0.5]
    top = float(np.percentile(hl, 99.5)) if hl.size else 255.0
    del hl
    C.elev = _u8(np.clip(height / max(top, 1.0), 0, 1))
    C.shade = _u8(_hillshade(height))
    del height
    C.cont = _u8(_smooth(contour, 120, 210)) if contour is not None else np.zeros((FULL, FULL), np.uint8)
    del contour
    C.play = _u8(play)
    hexa = _to_world(_layer(fs, "abyss_hex", tp))
    field, clear = _abyss_field(hexa, play, landa)
    C.field, C.clear = _u8(field), _u8(clear)
    del hexa, field, clear
    C.bmp = R.bmp
    C.town = _u8(_towns(_to_world(_layer(fs, "road", tp))))
    C.src = {n: _Src(fs, n) for n in ("land", "mountain", "road", "road_wagon", "abyss_hex", "abyss_road")}
    step(0.14)

    # the playable world (plus a margin) gets the full resolution; beyond it, zoom 5 is enough
    small = np.asarray(Image.fromarray((play * 255).astype(np.uint8)).resize((800, 800), Image.BILINEAR)) > 100
    ys, xs = np.nonzero(small)
    limits = None
    hi = np.zeros((TILES, TILES), bool)
    if len(xs):
        u = GRID_UNITS / 800
        m = 6
        x0, x1 = max(xs.min() - m, 0), min(xs.max() + 1 + m, 800)
        y0, y1 = max(ys.min() - m, 0), min(ys.max() + 1 + m, 800)
        limits = [[ORIGIN_Z - y1 * u, ORIGIN_X + x0 * u], [ORIGIN_Z - y0 * u, ORIGIN_X + x1 * u]]
        k = 800 // TILES  # 32 small pixels per chunk
        hi[max(y0 // k - 1, 0):min(y1 // k + 2, TILES), max(x0 // k - 1, 0):min(x1 // k + 2, TILES)] = True
    del play, landa

    # the colour of open water far from everything: the tile the server sends where none is stored
    corner = _chunk(0, 0, tp, C)
    empty = {s: corner[s][4:12, 4:12].reshape(-1, 3).mean(axis=0).round().astype(np.int16) for s in STYLES}
    for s in STYLES:
        (out_dir / s).mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (TILE_PX, TILE_PX), tuple(int(v) for v in empty[s])).save(out_dir / s / "empty.jpg", quality=92)

    log("Mapa: desenhando em alta resolução…")
    z4 = {s: np.zeros((FULL // 2, FULL // 2, 3), np.uint8) for s in STYLES}
    q = tp // 2
    total, done = TILES * TILES, [0]
    lock = threading.Lock()

    def one(cx, cy):
        if hi[cy, cx]:
            img = _chunk(cx, cy, SRC_PX * 2, C)  # 2 units per pixel: zoom 7
            for s in STYLES:
                a = img[s]
                _save_tiles(a, MAX_ZOOM, cx * 4, cy * 4, out_dir / s, empty[s])
                a6 = np.asarray(Image.fromarray(a).resize((SRC_PX, SRC_PX), Image.LANCZOS))
                _save_tiles(a6, MAX_ZOOM - 1, cx * 2, cy * 2, out_dir / s, empty[s])
                a5 = np.asarray(Image.fromarray(a6).resize((tp, tp), Image.LANCZOS))
                _save_tiles(a5, LO_ZOOM, cx, cy, out_dir / s, empty[s])
                z4[s][cy * q:(cy + 1) * q, cx * q:(cx + 1) * q] = np.asarray(Image.fromarray(a5).resize((q, q), Image.LANCZOS))
        else:
            img = _chunk(cx, cy, tp, C)
            for s in STYLES:
                _save_tiles(img[s], LO_ZOOM, cx, cy, out_dir / s, empty[s])
                z4[s][cy * q:(cy + 1) * q, cx * q:(cx + 1) * q] = np.asarray(Image.fromarray(img[s]).resize((q, q), Image.LANCZOS))
        with lock:
            done[0] += 1
            step(0.14 + 0.78 * done[0] / total)

    # numpy and PIL release the GIL on big arrays: chunks render side by side (about 150 MB each)
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        for f in [ex.submit(one, cx, cy) for cy in range(TILES) for cx in range(TILES)]:
            f.result()
    for s in STYLES:
        _pyramid(z4[s], LO_ZOOM - 1, out_dir / s, empty[s])
    Image.fromarray(z4["game"]).resize((1600, 1600), Image.LANCZOS).save(out_dir / "overview.jpg", quality=85)
    del z4, C

    log("Mapa: fronteiras e nomes das regiões…")
    regions = _regions(R, catalog, land, out_dir)
    step(0.99)

    meta = projection()
    if limits:
        meta["limits"] = limits
    meta["styles"] = list(STYLES)
    meta["regions"] = regions
    try:
        meta["titles"] = _titles(fs, out_dir, log)
    except Exception as e:  # the app's own labels stay
        log(f"Mapa: nomes do jogo indisponíveis ({e})")
    meta["icons"] = (out_dir / "icons" / "icons.json").is_file()
    if (out_dir / "leaf.png").is_file():  # the save's map fog lies on this grid: [x0, z0, x1, z1]
        meta["fogFrame"] = [BMP_X0, BMP_Z0, BMP_X0 + BMP_W * BMP_UPP, BMP_Z0 - BMP_W * BMP_UPP]
    (out_dir / "map.json").write_text(json.dumps(meta, ensure_ascii=False), "utf-8")
    log("Mapa pronto")
    return meta
