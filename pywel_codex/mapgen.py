"""Render the world map from the game's own map layers.

The in-game world map is drawn at runtime from signed-distance-field tiles
(`ui/texture/image/worldmap/cd_worldmap_<layer>_sdf_51200x51200_<x>_<y>.dds`,
25 x 25 tiles of 2048 world units), topographic contour tiles, paper / sea /
cloud patterns and region bitmaps. We composite the same ingredients into tile
pyramids, so the tracker's map looks like the game's: parchment, contour lines,
ink coastlines, dashed sea, fog over the land you can never reach, and the
game's own region borders. A second pyramid draws the Abyss (the sky realm
above Pywel) on its hexagonal grid, the way the game does.

World -> map projection (fitted against 1,100 location coordinates; error is a
few world units): the 51,200-unit grid's top-left corner sits at world
x = -26,368, z = +15,808; +x is east and +z is north.

Region bitmap (`worldmapfog/bitmap_region.dds`, 3488 x 3488, uint16 ids, one
pixel = 10 world units, top-left at x = -23,579, z = +16,410; fitted against
the 560 places whose region is known): each id is a `regioninfo` row's field
at byte 19.
"""

from __future__ import annotations

import io
import json
import shutil
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from .gamefs.archive import GameFS

GRID_UNITS = 51200
TILES = 25
TILE_UNITS = GRID_UNITS // TILES  # 2048
ORIGIN_X = -26368.0  # world x at the grid's left edge
ORIGIN_Z = 15808.0   # world z at the grid's top edge
UPP = 8              # world units per pixel at the deepest zoom
FULL = GRID_UNITS // UPP  # 6400 px
MAX_ZOOM = 5
TILE_PX = 256
MAP_VERSION = 5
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

# The land texture stores the Great Ocean (the DLC sea) enlarged: a world point inside that sector
# of the region bitmap is drawn in the texture at world * SEA_S + SEA_B. Fitted on the game's own
# data (the centres of the sea's island regions against the islands in the texture, and the DLC
# points against those islands); the enlarged sector's coast then meets the mainland coast.
# The map is drawn in world space, like the game's: the sea is sampled back from the texture.
SEA_S = (1.6715157, 1.6707586)
SEA_B = (ORIGIN_X * (1 - SEA_S[0]) + 32 * -364.65606, ORIGIN_Z * (1 - SEA_S[1]) - 32 * -401.24493)
SEA_REGION = 4     # low byte of the bitmap value: the Great Ocean (region 9's bitmap id)


def _sea_sector(bmp: np.ndarray) -> np.ndarray:
    return (bmp >= 256) & ((bmp & 0xFF) == SEA_REGION)


def sea_to_map(x, z):
    return x * SEA_S[0] + SEA_B[0], z * SEA_S[1] + SEA_B[1]


def sea_to_world(x, z):
    return (x - SEA_B[0]) / SEA_S[0], (z - SEA_B[1]) / SEA_S[1]


def projection() -> dict:
    """Parameters the web map needs: pixel(z0) = world * scale + offset."""
    s = 1.0 / (UPP * 2 ** MAX_ZOOM)
    return {
        "a": s, "b": -ORIGIN_X * s,
        "c": -s, "d": ORIGIN_Z * s,
        "maxZoom": MAX_ZOOM, "tile": TILE_PX,
        "size": FULL / 2 ** MAX_ZOOM,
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
    for x in range(TILES):
        for y in range(TILES):
            e = fs.find(f"{D}cd_worldmap_{name}_sdf_51200x51200_{x}_{y}.dds", ["0012"])
            if not e:
                continue
            out[y * tile_px:(y + 1) * tile_px, x * tile_px:(x + 1) * tile_px] = _r8_mip(fs.read(e), tile_px)
    return out


def _core_tiles(fs: GameFS, pattern: str, n: int = 16) -> np.ndarray | None:
    """A 16 x 16 tiled texture over the centre 32,768 units, placed on the full grid."""
    tp = CORE // UPP // n  # 256
    out = np.zeros((FULL, FULL), np.uint8)
    found = False
    for x in range(n):
        for y in range(n):
            e = fs.find(D + pattern.format(x=x, y=y), ["0012"])
            if not e:
                continue
            found = True
            y0, x0 = CORE_OFF + y * tp, CORE_OFF + x * tp
            out[y0:y0 + tp, x0:x0 + tp] = _r8_mip(fs.read(e), tp)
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

    # borders at 2x the raster: kingdoms strong, states medium, territories faint
    up = 2
    size = (REG_PX * up, REG_PX * up)

    def edges(a):
        a = np.asarray(Image.fromarray(a.astype(np.int32)).resize(size, Image.NEAREST))
        e = np.zeros(a.shape, bool)
        # only between two regions: a coast or a lake shore is not a border
        e[:, 1:] |= (a[:, 1:] != a[:, :-1]) & (a[:, 1:] > 0) & (a[:, :-1] > 0)
        e[1:, :] |= (a[1:, :] != a[:-1, :]) & (a[1:, :] > 0) & (a[:-1, :] > 0)
        return e

    e6 = edges(np.where(ok, grid, 0))
    e5 = edges(np.where(ok, state, 0))
    e4 = edges(np.where(ok, lv4, 0))
    sea_ids = np.where(_sea_sector(ids), ids, 0)
    es = edges(np.where(small_land, 0, sea_ids))  # the sea's areas, outlined like the game does

    def soft(m, r, w=1):
        im = Image.fromarray((m * 255).astype(np.uint8))
        if w > 1:
            im = im.filter(ImageFilter.MaxFilter(w))
        return np.asarray(im.filter(ImageFilter.GaussianBlur(r)), np.float32)

    alpha = np.maximum(np.maximum(soft(e6, 0.7) * 0.45, soft(e5, 0.8) * 0.8), soft(e4, 0.9, 3) * 1.0)
    alpha = np.maximum(alpha, soft(es, 0.8) * 0.9)
    rgba = np.zeros(alpha.shape + (4,), np.uint8)
    rgba[..., :3] = (156, 138, 104)  # the game's thin tan borders
    rgba[..., 3] = alpha.clip(0, 235).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(out_dir / "borders.png", optimize=True)
    return {"px": REG_PX, "subs": subs, "big": big}


# ---------------------------------------------------------------- the Great Ocean

def _sea_masks(R: _Regions):
    """At full size: W, the sector where it really is (the map draws it there), and E, where the
    land texture draws it enlarged (whatever the texture holds there is replaced)."""
    if R.bmp is None:
        return None, None
    px = FULL // 2
    w, _ = _resample_bitmap(R.bmp, px)
    e, _ = _resample_bitmap(R.bmp, px, sea_in_texture=True)

    def up(m):
        return np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize((FULL, FULL), Image.NEAREST)) > 0
    return up(_sea_sector(w)), up(_sea_sector(e))


def _sea_fix(a: np.ndarray, W, E, fill: int = 0) -> np.ndarray:
    """A texture layer with its enlarged sea moved back to world scale."""
    if W is None:
        return a
    # full-size pixel (u, v) of the world shows texture pixel (sx * u + cu, sy * v + cv)
    cu = (SEA_S[0] * ORIGIN_X + SEA_B[0] - ORIGIN_X) / UPP
    cv = (ORIGIN_Z - SEA_S[1] * ORIGIN_Z - SEA_B[1]) / UPP
    warped = np.asarray(Image.fromarray(a).transform((FULL, FULL), Image.AFFINE,
                                                     (SEA_S[0], 0, cu, 0, SEA_S[1], cv),
                                                     resample=Image.BILINEAR))
    return np.where(W, warped, np.where(E, np.uint8(fill), a))


# ---------------------------------------------------------------- tiles

def _tiles(img: np.ndarray, out_dir: Path, progress=None, p0=0.0, p1=1.0) -> None:
    full = Image.fromarray(img, "RGB")
    total = sum((FULL // 2 ** (MAX_ZOOM - z) + TILE_PX - 1) // TILE_PX for z in range(MAX_ZOOM + 1))
    done = 0
    for z in range(MAX_ZOOM, -1, -1):
        size = FULL // 2 ** (MAX_ZOOM - z)
        im = full if size == FULL else full.resize((size, size), Image.LANCZOS)
        n = (size + TILE_PX - 1) // TILE_PX
        zd = out_dir / str(z)
        zd.mkdir(parents=True, exist_ok=True)
        for tx in range(n):
            for ty in range(n):
                t = im.crop((tx * TILE_PX, ty * TILE_PX, (tx + 1) * TILE_PX, (ty + 1) * TILE_PX))
                t.save(zd / f"{tx}_{ty}.jpg", quality=86, optimize=True)
            done += 1
            if progress:
                progress(p0 + (p1 - p0) * done / max(1, total))


STRIP = 640  # compose in horizontal strips to keep memory low


def _compose(fn, *arrays) -> np.ndarray:
    out = np.zeros((FULL, FULL, 3), np.uint8)
    for y0 in range(0, FULL, STRIP):
        sl = slice(y0, y0 + STRIP)
        out[sl] = np.clip(fn(*(a[sl] if a is not None else None for a in arrays)), 0, 255).astype(np.uint8)
    return out


def _f(a):
    return a.astype(np.float32)


# colours measured on the game's own world map
G_LAND = np.array([204, 203, 199], np.float32)      # playable land
G_WATER = np.array([63, 105, 119], np.float32)      # playable sea, lakes and rivers
G_OFF_LAND = np.array([173, 174, 169], np.float32)  # land out of bounds
G_OFF_WATER = np.array([147, 156, 155], np.float32)  # water out of bounds
G_DETAIL = np.array([150, 150, 144], np.float32)    # mountains, roads


def _game(landa, shade, roads, mnt, play, paper):
    """The game's world map: flat pale land, a deep teal sea, grey beyond the playable world."""
    grain = _f(paper).mean(axis=2, keepdims=True)
    grain = 0.975 + 0.05 * grain / max(float(grain.mean()), 1e-3) - 0.05
    L = landa[..., None]
    p = play[..., None]
    sh = shade[..., None]
    land = G_LAND * (0.955 + 0.07 * sh)
    m = (mnt * 0.10)[..., None]
    land = land * (1 - m) + G_DETAIL * m
    r = (roads * 0.22)[..., None]
    land = land * (1 - r) + G_DETAIL * r
    off_land = G_OFF_LAND * (0.975 + 0.04 * sh)
    ground = land * p + off_land * (1 - p)
    water = G_WATER * p + G_OFF_WATER * (1 - p)
    return (water * (1 - L) + ground * L) * grain


def _relief(landa, elev, shade, coast_ink, roads, cont, play):
    L = landa[..., None]
    ground = _ramp(elev, RELIEF_STOPS) * (0.45 + 0.85 * shade[..., None])
    if cont is not None:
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


def _abyss(landa, shade, field, clear, hexa, aroad, cloud, paper):
    """The Abyss map: Pywel in grey paper below; over it a pale mist of hex cells, cleared where the
    Abyss is (the hex texture leaves those cells out), with the Abyss paths drawn on top."""
    grain = _f(paper).mean(axis=2, keepdims=True)
    grain = 0.975 + 0.05 * grain / max(float(grain.mean()), 1e-3) - 0.05
    L = landa[..., None]
    F = field[..., None]
    C = clear[..., None]
    sh = shade[..., None]
    below = A_WATER * (1 - L) + A_PAPER * (0.98 + 0.03 * sh) * L
    lit = A_SEA * (1 - L) + A_LAND * (0.97 + 0.05 * sh) * L
    img = below * (1 - F) + lit * F
    h = _f(hexa)[..., None] / 255.0
    cl = _f(cloud)[..., None] / 255.0
    mist = F * (1 - C) * (0.30 + 0.25 * cl)  # unexplored cells: milky
    img = img * (1 - mist * h) + np.array([236, 240, 242], np.float32) * mist * h
    rim = F * (1 - C) * np.exp(-((h - 0.45) / 0.18) ** 2) * 0.35  # the cell outlines
    img = img * (1 - rim) + A_HEX * rim
    glow = F * (1 - F) * 4 * 0.35 * (0.6 + 0.4 * cl)  # the misty rim of the field
    img = img * (1 - glow) + np.array([240, 243, 244], np.float32) * glow
    r = (_smooth(aroad, 110, 140) * 0.9)[..., None]
    edge = np.clip((_smooth(aroad, 88, 112) - _smooth(aroad, 110, 140)) * 0.35, 0, 1)[..., None]
    img = img * (1 - edge) + np.array([118, 126, 130], np.float32) * edge
    return (img * (1 - r) + A_ROAD * r) * grain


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


def render(game_dir: Path, out_dir: Path, log=print, progress=None, catalog: dict | None = None) -> dict:
    fs = GameFS(game_dir)
    tp = FULL // TILES  # 256 px per SDF tile
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "map.json").unlink(missing_ok=True)
    for old in ("base",) + STYLES:
        shutil.rmtree(out_dir / old, ignore_errors=True)

    def step(p):
        if progress:
            progress(p)

    log("Mapa: lendo camadas do jogo…")
    land = _layer(fs, "land", tp)
    mountain = _layer(fs, "mountain", tp)
    road = _layer(fs, "road", tp)
    wagon = _layer(fs, "road_wagon", tp)
    step(0.06)
    contour = _core_tiles(fs, "cd_worldmap_blur_height_{x}_{y}.dds")
    height = np.zeros((FULL, FULL), np.float32)
    e = fs.find(D + "cd_worldmap_blur_height.dds", ["0012"])
    if e:
        n = CORE // UPP  # 4096
        hm = _r8_mip(fs.read(e), n).astype(np.float32)
        r = np.minimum(np.arange(n), np.arange(n)[::-1]).astype(np.float32)
        taper = np.clip(r / 160.0, 0, 1)
        hm *= taper[:, None] * taper[None, :]
        height[CORE_OFF:CORE_OFF + n, CORE_OFF:CORE_OFF + n] = hm
        del hm
    paper = _pattern(fs, "ui/texture/cd_worldmap_paper_pattern.dds", 1024, gray=False)
    cloud = _pattern(fs, "ui/texture/cd_worldmap_cloud_pattern.dds", 1536)
    if paper is None:
        paper = np.full((FULL, FULL, 3), (222, 206, 170), np.uint8)
    if cloud is None:
        cloud = np.full((FULL, FULL), 230, np.uint8)
    step(0.12)

    log("Mapa: regiões do jogo…")
    R = _Regions(fs, catalog)
    play = _playable(R)
    W, E = _sea_masks(R)
    land = _sea_fix(land, W, E)
    mountain = _sea_fix(mountain, W, E)
    road = _sea_fix(road, W, E)
    wagon = _sea_fix(wagon, W, E)
    del W, E
    step(0.18)

    landa = _smooth(land, 118, 138)
    hl = height[landa > 0.5]
    top = float(np.percentile(hl, 99.5)) if hl.size else 255.0
    del hl
    elev = np.clip(height / max(top, 1.0), 0, 1)
    shade = _hillshade(height)
    del height
    lf = land.astype(np.float32)
    coast_ink = np.exp(-((lf - 128.0) / 5.0) ** 2)
    del lf
    roads = np.maximum(_smooth(road, 108, 124) * 0.8, _smooth(wagon, 104, 122)) * play
    del road, wagon
    mnt = _smooth(mountain, 70, 118)
    del mountain
    cont = _smooth(contour, 120, 210) if contour is not None else None
    del contour
    step(0.24)

    log("Mapa: estilo do jogo…")
    img = _compose(_game, landa, shade, roads, mnt, play, paper)
    _tiles(img, out_dir / "game", progress, 0.26, 0.52)
    Image.fromarray(img).resize((1600, 1600), Image.LANCZOS).save(out_dir / "overview.jpg", quality=85)
    del img

    log("Mapa: estilo relevo…")
    img = _compose(_relief, landa, elev, shade, coast_ink, roads, cont, play)
    _tiles(img, out_dir / "relief", progress, 0.52, 0.74)
    shade2 = shade
    del img, elev, roads, cont, mnt

    log("Mapa: Abismo…")
    hexa = _layer(fs, "abyss_hex", tp)
    aroad = _layer(fs, "abyss_road", tp)
    field, clear = _abyss_field(hexa, play, landa)
    img = _compose(_abyss, landa, shade2, field, clear, hexa, aroad, cloud, paper)
    _tiles(img, out_dir / "abyss", progress, 0.74, 0.94)
    del img, hexa, aroad, cloud, coast_ink, field, clear, shade2, paper

    Image.new("RGB", (TILE_PX, TILE_PX), tuple(int(v) for v in G_OFF_WATER)).save(out_dir / "sea.jpg", quality=90)
    log("Mapa: fronteiras e nomes das regiões…")
    regions = _regions(R, catalog, land, out_dir)
    step(0.99)

    meta = projection()
    # zoom/pan limit: the playable land (plus a margin), never the empty ocean edge
    small = np.asarray(Image.fromarray((play * 255).astype(np.uint8)).resize((800, 800), Image.BILINEAR)) > 100
    ys, xs = np.nonzero(small)
    if len(xs):
        u = GRID_UNITS / 800
        m = 6
        x0, x1 = max(xs.min() - m, 0), min(xs.max() + 1 + m, 800)
        y0, y1 = max(ys.min() - m, 0), min(ys.max() + 1 + m, 800)
        meta["limits"] = [[ORIGIN_Z - y1 * u, ORIGIN_X + x0 * u], [ORIGIN_Z - y0 * u, ORIGIN_X + x1 * u]]
    meta["styles"] = list(STYLES)
    meta["regions"] = regions
    (out_dir / "map.json").write_text(json.dumps(meta, ensure_ascii=False), "utf-8")
    log("Mapa pronto")
    return meta
