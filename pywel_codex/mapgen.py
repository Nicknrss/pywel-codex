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
MAP_VERSION = 4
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


def _resample_bitmap(bmp: np.ndarray, px: int):
    """The region bitmap resampled (nearest) onto the full grid at `px` pixels, plus its coverage."""
    step = GRID_UNITS / px
    wx = ORIGIN_X + (np.arange(px) + 0.5) * step
    wz = ORIGIN_Z - (np.arange(px) + 0.5) * step
    bi = np.floor((wx - BMP_X0) / BMP_UPP).astype(np.int64)
    bj = np.floor((BMP_Z0 - wz) / BMP_UPP).astype(np.int64)
    okx = (bi >= 0) & (bi < BMP_W)
    okz = (bj >= 0) & (bj < BMP_W)
    out = np.zeros((px, px), bmp.dtype)
    out[np.ix_(np.nonzero(okz)[0], np.nonzero(okx)[0])] = bmp[np.ix_(bj[okz], bi[okx])]
    inside = np.zeros((px, px), bool)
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


def _outside_ok(px: int) -> np.ndarray:
    """Beyond the region bitmap: the open ocean and its islands (east and south) are playable,
    the mainland strip west of it is not."""
    step = GRID_UNITS / px
    wx = ORIGIN_X + (np.arange(px) + 0.5) * step
    wz = ORIGIN_Z - (np.arange(px) + 0.5) * step
    return (wx[None, :] > BMP_X0 + BMP_W * BMP_UPP) | (wz[:, None] < BMP_Z0 - BMP_W * BMP_UPP)


def _playable(R: _Regions) -> np.ndarray:
    """Soft mask (FULL x FULL, 0..1): 1 where the player can go, 0 on out-of-bounds land."""
    px = FULL // 4  # 32 units per pixel is plenty for a soft fog edge
    if R.ok:
        ids, inside = _resample_bitmap(R.bmp, px)
        good = np.where(inside, ~R.offlimits_lut()[ids], _outside_ok(px))
    else:
        good = np.ones((px, px), bool)
    m = Image.fromarray((good * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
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

    def soft(m, r, w=1):
        im = Image.fromarray((m * 255).astype(np.uint8))
        if w > 1:
            im = im.filter(ImageFilter.MaxFilter(w))
        return np.asarray(im.filter(ImageFilter.GaussianBlur(r)), np.float32)

    alpha = np.maximum(np.maximum(soft(e6, 0.7) * 0.5, soft(e5, 0.8) * 0.9), soft(e4, 0.9, 3) * 1.0)
    rgba = np.zeros(alpha.shape + (4,), np.uint8)
    rgba[..., :3] = (96, 32, 24)
    rgba[..., 3] = alpha.clip(0, 235).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(out_dir / "borders.png", optimize=True)
    return {"px": REG_PX, "subs": subs, "big": big}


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


def _game(landa, elev, shade, coast_ink, ripple, roads, mnt, cont, play, paper, seapat, cloud):
    """The game's chart: parchment land with contours, a washed sea with its wave pattern, ink coasts."""
    pap = _f(paper).mean(axis=2, keepdims=True) / 255.0
    grain = 0.62 + 0.38 * pap / max(float(pap.mean()), 1e-3)
    L = landa[..., None]
    e3 = elev[..., None]
    sh = shade[..., None]
    low = np.array([206, 186, 142], np.float32)
    high = np.array([234, 222, 190], np.float32)
    ground = (low * (1 - e3) + high * e3) * grain * (0.74 + 0.48 * sh)
    m = (mnt * 0.16)[..., None]
    ground = ground * (1 - m) + np.array([150, 120, 88], np.float32) * m
    if cont is not None:
        ci = (cont * (0.28 + 0.27 * elev))[..., None]
        ground = ground * (1 - ci) + np.array([128, 94, 62], np.float32) * ci
    r = (roads * 0.5)[..., None]
    ground = ground * (1 - r) + np.array([128, 82, 52], np.float32) * r
    wave = 1 - _f(seapat)[..., None] / 255.0
    sea = np.array([148, 164, 158], np.float32) * grain
    sea = sea * (1 - 0.34 * wave) + np.array([94, 114, 114], np.float32) * 0.34 * wave
    rp = ripple[..., None]
    sea = sea * (1 - 0.35 * rp) + np.array([86, 102, 100], np.float32) * 0.35 * rp
    img = sea * (1 - L) + ground * L
    ink = (coast_ink * 0.85)[..., None]
    img = img * (1 - ink) + np.array([70, 52, 38], np.float32) * ink
    fog = ((1 - play) * landa)[..., None]
    cl = _f(cloud)[..., None] / 255.0
    fogc = np.array([206, 202, 192], np.float32) * (0.8 + 0.2 * cl)
    return img * (1 - 0.8 * fog) + fogc * 0.8 * fog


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


def _abyss(landa, coast_ink, hexa, aroad, cloud):
    """The Abyss: hex tiles floating over a dark void, its paths glowing, Pywel faint far below."""
    h = _f(hexa) / 255.0
    cell = np.clip((h - 0.35) / 0.4, 0, 1)[..., None]
    rim = np.exp(-((h - 0.30) / 0.07) ** 2)[..., None]
    cl = _f(cloud)[..., None] / 255.0
    void = np.array([14, 12, 30], np.float32) * (0.85 + 0.3 * cl)
    tile = np.array([46, 38, 92], np.float32) * (0.85 + 0.25 * cl)
    img = void * (1 - cell) + tile * cell
    img = img * (1 - 0.6 * rim) + np.array([126, 104, 220], np.float32) * 0.6 * rim
    img = img + (landa[..., None] * 10 + coast_ink[..., None] * 40) * np.array([0.6, 0.6, 1.0], np.float32)
    r = _smooth(aroad, 90, 140)[..., None]
    glow = _smooth(aroad, 40, 140)[..., None]
    img = img + np.array([40, 110, 130], np.float32) * 0.5 * glow
    return img * (1 - r) + np.array([150, 236, 240], np.float32) * r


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
    seapat = _pattern(fs, "ui/texture/cd_worldmap_sea_pattern.dds", 640)
    cloud = _pattern(fs, "ui/texture/cd_worldmap_cloud_pattern.dds", 1536)
    if paper is None:
        paper = np.full((FULL, FULL, 3), (222, 206, 170), np.uint8)
    if seapat is None:
        seapat = np.full((FULL, FULL), 255, np.uint8)
    if cloud is None:
        cloud = np.full((FULL, FULL), 230, np.uint8)
    step(0.12)

    log("Mapa: regiões do jogo…")
    R = _Regions(fs, catalog)
    play = _playable(R)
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
    ripple = 0.55 * np.exp(-((lf - 104.0) / 3.2) ** 2) + 0.35 * np.exp(-((lf - 84.0) / 3.2) ** 2)
    del lf
    roads = np.maximum(_smooth(road, 108, 124) * 0.8, _smooth(wagon, 104, 122)) * play
    del road, wagon
    mnt = _smooth(mountain, 70, 118)
    del mountain
    cont = _smooth(contour, 120, 210) if contour is not None else None
    del contour
    step(0.24)

    log("Mapa: estilo do jogo…")
    img = _compose(_game, landa, elev, shade, coast_ink, ripple, roads, mnt, cont, play, paper, seapat, cloud)
    _tiles(img, out_dir / "game", progress, 0.26, 0.52)
    Image.fromarray(img).resize((1600, 1600), Image.LANCZOS).save(out_dir / "overview.jpg", quality=85)
    del img, paper, seapat, ripple

    log("Mapa: estilo relevo…")
    img = _compose(_relief, landa, elev, shade, coast_ink, roads, cont, play)
    _tiles(img, out_dir / "relief", progress, 0.52, 0.74)
    del img, elev, shade, roads, cont, mnt

    log("Mapa: Abismo…")
    hexa = _layer(fs, "abyss_hex", tp)
    aroad = _layer(fs, "abyss_road", tp)
    img = _compose(_abyss, landa, coast_ink, hexa, aroad, cloud)
    _tiles(img, out_dir / "abyss", progress, 0.74, 0.94)
    del img, hexa, aroad, cloud, coast_ink

    Image.new("RGB", (TILE_PX, TILE_PX), (148, 164, 158)).save(out_dir / "sea.jpg", quality=90)
    log("Mapa: fronteiras e nomes das regiões…")
    regions = _regions(R, catalog, land, out_dir)
    step(0.99)

    meta = projection()
    # zoom/pan limit: the playable land (plus a margin), never the empty ocean edge
    small = np.asarray(Image.fromarray((landa * play * 255).astype(np.uint8)).resize((800, 800), Image.BILINEAR)) > 100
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
