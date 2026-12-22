"""Render the world map from the game's own map layers.

The in-game world map is drawn at runtime from signed-distance-field tiles
(`ui/texture/image/worldmap/cd_worldmap_<layer>_sdf_51200x51200_<x>_<y>.dds`,
25 x 25 tiles of 2048 world units) plus a relief height map. We composite the
same ingredients into a tile pyramid for the tracker's map.

World -> map projection (fitted against 1,100 location coordinates; error is a
few world units): the 51,200-unit grid's top-left corner sits at world
x = -26,368, z = +15,808; +x is east and +z is north.
"""

from __future__ import annotations

import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image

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
MAP_VERSION = 3

D = "ui/texture/image/worldmap/"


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
    }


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


def _layer(fs: GameFS, name: str, tile_px: int, log=None) -> np.ndarray:
    out = np.zeros((TILES * tile_px, TILES * tile_px), np.uint8)
    for x in range(TILES):
        for y in range(TILES):
            e = fs.find(f"{D}cd_worldmap_{name}_sdf_51200x51200_{x}_{y}.dds", ["0012"])
            if not e:
                continue
            out[y * tile_px:(y + 1) * tile_px, x * tile_px:(x + 1) * tile_px] = _r8_mip(fs.read(e), tile_px)
    return out


def _smooth(mask_val: np.ndarray, lo: float, hi: float) -> np.ndarray:
    return np.clip((mask_val.astype(np.float32) - lo) / (hi - lo), 0, 1)


def _hillshade(h: np.ndarray) -> np.ndarray:
    """Multi-directional hillshade (0..1): reads as 3D relief at every zoom."""
    gy, gx = np.gradient(h)
    out = np.zeros_like(h)
    for az, w in ((315, 0.5), (270, 0.2), (0, 0.15), (225, 0.15)):
        a = np.radians(az)
        out += w * (np.cos(a) * -gx + np.sin(a) * gy)
    return np.clip(0.55 + out * 0.11, 0, 1)


def _ramp(v: np.ndarray, stops) -> np.ndarray:
    """Colour ramp over v in 0..1: stops = [(pos, (r,g,b)), …]."""
    out = np.zeros(v.shape + (3,), np.float32)
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        m = (v >= p0) & (v <= p1)
        t = ((v[m] - p0) / max(p1 - p0, 1e-6))[:, None]
        out[m] = np.array(c0, np.float32) * (1 - t) + np.array(c1, np.float32) * t
    return out


RELIEF_STOPS = [(0.0, (92, 128, 74)), (0.18, (128, 150, 86)), (0.38, (176, 160, 104)),
                (0.6, (150, 112, 78)), (0.8, (128, 110, 100)), (1.0, (236, 234, 228))]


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
                if t.getextrema() == ((22, 22), (32, 32), (40, 40)):
                    continue  # open sea: the page paints the background colour
                t.save(zd / f"{tx}_{ty}.jpg", quality=84, optimize=True)
            done += 1
            if progress:
                progress(p0 + (p1 - p0) * done / max(1, total))


REG_PX = 800  # region raster: 64 world units per pixel


def _content_points(catalog: dict | None):
    if not catalog:
        return []
    pts = [n["pos"] for n in catalog.get("nodes", [])]
    pts += [g["pos"] for g in catalog.get("gates", [])]
    for lst in (catalog.get("points") or {}).values():
        pts += [p["pos"] for p in lst]
    return pts


def _playable(catalog: dict | None) -> np.ndarray:
    """Soft mask (FULL x FULL, 0..1) of the area around places, points and gates."""
    pts = _content_points(catalog)
    if not pts:
        return np.ones((FULL, FULL), np.float32)
    from PIL import ImageFilter
    step = GRID_UNITS / REG_PX
    m = Image.new("L", (REG_PX, REG_PX), 0)
    px = m.load()
    for x, _y, z in pts:
        i, j = int((x - ORIGIN_X) / step), int((ORIGIN_Z - z) / step)
        if 0 <= i < REG_PX and 0 <= j < REG_PX:
            px[i, j] = 255
    for _ in range(4):
        m = m.filter(ImageFilter.MaxFilter(9))  # ~1000 units around each point
    m = m.filter(ImageFilter.GaussianBlur(14))
    a = np.asarray(m.resize((FULL, FULL), Image.BILINEAR), np.float32) / 255.0
    return np.clip(a * 2.2, 0, 1)


def _regions(catalog: dict | None, land: np.ndarray, out_dir: Path) -> dict:
    """Region map from the game's region hierarchy, seeded by the places that belong to each region."""
    if not catalog or not catalog.get("regions"):
        return {}
    regions = {int(k): v for k, v in catalog["regions"].items()}

    def ancestor(rk, level):
        seen = 0
        while rk in regions and regions[rk]["level"] > level and seen < 12:
            rk = regions[rk]["parent"]
            seen += 1
        return rk if rk in regions and regions[rk]["level"] == level else None

    seeds = []
    for n in catalog["nodes"]:
        if n.get("region") in regions:
            sub = ancestor(n["region"], 6) or ancestor(n["region"], 5)
            if sub:
                seeds.append((n["pos"][0], n["pos"][2], sub))
    if not seeds:
        return {}
    step = GRID_UNITS / REG_PX
    small = np.asarray(Image.fromarray(land).resize((REG_PX, REG_PX), Image.BILINEAR)) > 120
    ys, xs = np.nonzero(small)
    wx = ORIGIN_X + (xs + 0.5) * step
    wz = ORIGIN_Z - (ys + 0.5) * step
    sx = np.array([s[0] for s in seeds], np.float32)
    sz = np.array([s[1] for s in seeds], np.float32)
    sid = np.array([s[2] for s in seeds])
    best = np.full(len(xs), 1e18, np.float64)
    arg = np.zeros(len(xs), np.int32)
    for i0 in range(0, len(seeds), 64):
        dx = wx[:, None] - sx[None, i0:i0 + 64]
        dz = wz[:, None] - sz[None, i0:i0 + 64]
        d2 = dx * dx + dz * dz
        j = d2.argmin(axis=1)
        v = d2[np.arange(len(xs)), j]
        m = v < best
        best[m] = v[m]
        arg[m] = j[m] + i0
    # too far from any known place (open wilderness at the map's edge): leave unassigned
    far = best > (2200.0 ** 2)
    sub_keys = sorted(set(sid.tolist()))
    index = {k: i + 1 for i, k in enumerate(sub_keys)}
    grid = np.zeros((REG_PX, REG_PX), np.uint16)
    vals = np.array([index[k] for k in sid[arg]], np.uint16)
    vals[far] = 0
    grid[ys, xs] = vals
    # index image for hover lookup (R = low byte, G = high byte)
    rgb = np.zeros((REG_PX, REG_PX, 3), np.uint8)
    rgb[..., 0] = grid & 0xFF
    rgb[..., 1] = grid >> 8
    Image.fromarray(rgb, "RGB").save(out_dir / "regions.png", optimize=True)

    def chain(rk):
        out = []
        while rk in regions and regions[rk]["level"] >= 4 and len(out) < 6:
            if regions[rk]["title"]:
                out.append(regions[rk]["title"])
            rk = regions[rk]["parent"]
        return out

    def label_at(mask):
        yy, xx = np.nonzero(mask)
        if not len(xx):
            return None
        # the pixel closest to the centre of mass that is inside the region
        cx, cy = xx.mean(), yy.mean()
        i = int(np.argmin((xx - cx) ** 2 + (yy - cy) ** 2))
        return [round(ORIGIN_X + (xx[i] + 0.5) * step, 1), round(ORIGIN_Z - (yy[i] + 0.5) * step, 1)]

    subs = []
    for k, i in index.items():
        m = grid == i
        at = label_at(m)
        if at is None:
            continue
        subs.append({"i": i, "key": k, "title": regions[k]["title"], "chain": chain(k), "at": at, "size": int(m.sum()),
                     "kingdom": ancestor(k, 4), "territory": ancestor(k, 5)})
    big = []
    for lvl in (4, 5):
        groups = {}
        for s_ in subs:
            g = s_["kingdom" if lvl == 4 else "territory"]
            if g:
                groups.setdefault(g, []).append(s_["i"])
        for g, ids in groups.items():
            m = np.isin(grid, ids)
            at = label_at(m)
            if at and regions[g]["title"]:
                big.append({"key": g, "level": lvl, "title": regions[g]["title"], "at": at, "size": int(m.sum())})

    # borders between regions (soft lines), drawn on land only
    up = np.asarray(Image.fromarray(grid.astype(np.int32)).resize((REG_PX * 4, REG_PX * 4), Image.NEAREST)).astype(np.int32)
    edge = np.zeros(up.shape, bool)
    edge[:, 1:] |= up[:, 1:] != up[:, :-1]
    edge[1:, :] |= up[1:, :] != up[:-1, :]
    edge &= up > 0
    kmap = {i: (index_k, regions[index_k]["parent"]) for index_k, i in index.items()}
    kingdom_of = np.zeros(len(index) + 1, np.int32)
    for k, i in index.items():
        kingdom_of[i] = ancestor(k, 4) or 0
    kg = kingdom_of[up]
    kedge = np.zeros(up.shape, bool)
    kedge[:, 1:] |= kg[:, 1:] != kg[:, :-1]
    kedge[1:, :] |= kg[1:, :] != kg[:-1, :]
    kedge &= up > 0
    from PIL import ImageFilter
    a = Image.fromarray((edge * 110).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.6))
    b = Image.fromarray((kedge * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(2.2))
    alpha = np.maximum(np.asarray(a, np.float32) * 1.6, np.asarray(b, np.float32) * 1.4).clip(0, 230).astype(np.uint8)
    rgba = np.zeros(alpha.shape + (4,), np.uint8)
    rgba[..., :3] = (60, 36, 22)
    rgba[..., 3] = alpha
    Image.fromarray(rgba, "RGBA").save(out_dir / "borders.png", optimize=True)
    del kmap
    return {"px": REG_PX, "subs": subs, "big": big}


def render(game_dir: Path, out_dir: Path, log=print, progress=None, catalog: dict | None = None) -> dict:
    fs = GameFS(game_dir)
    tp = FULL // TILES  # 256 px per SDF tile
    log("Mapa: lendo camadas do jogo…")
    land = _layer(fs, "land", tp)
    if progress: progress(0.1)
    mountain = _layer(fs, "mountain", tp)
    road = _layer(fs, "road", tp)
    wagon = _layer(fs, "road_wagon", tp)
    if progress: progress(0.2)

    log("Mapa: relevo…")
    height = np.zeros((FULL, FULL), np.float32)
    e = fs.find(D + "cd_worldmap_blur_height.dds", ["0012"])
    if e:
        hm = _r8_mip(fs.read(e), 4096).astype(np.float32)  # 32768 units -> 8 u/px
        r = np.minimum(np.arange(4096), np.arange(4096)[::-1]).astype(np.float32)
        taper = np.clip(r / 160.0, 0, 1)  # fade out at the edge of the relief texture
        hm *= taper[:, None] * taper[None, :]
        o = (GRID_UNITS - 32768) // 2 // UPP
        height[o:o + 4096, o:o + 4096] = hm
    landa = _smooth(land, 118, 138)
    play = _playable(catalog)  # 1 near anything the game puts there, 0 far away
    hl = height[landa > 0.5]
    top = float(np.percentile(hl, 99.5)) if hl.size else 255.0
    elev = np.clip(height / max(top, 1.0), 0, 1)
    shade = _hillshade(height)[..., None]
    landa3 = landa[..., None]
    elev3 = elev[..., None]

    water_deep = np.array([22, 32, 40], np.float32)
    water_shallow = np.array([44, 66, 76], np.float32)
    coast = _smooth(land, 60, 128)[..., None]
    water = water_deep * (1 - coast) + water_shallow * coast
    mnt = _smooth(mountain, 70, 118)[..., None]
    edge = (np.abs(land.astype(np.int16) - 128) < 6)[..., None]
    roads = (np.maximum(_smooth(road, 96, 118), _smooth(wagon, 96, 118) * 0.7) * play)[..., None]
    play3 = play[..., None]
    if progress: progress(0.3)

    def finish(ground):
        # out-of-bounds land: dimmed and desaturated, like the game's restricted areas
        grey = ground.mean(axis=2, keepdims=True)
        ground = ground * play3 + (grey * 0.55 + np.array([30, 30, 30], np.float32)) * (1 - play3)
        img = water * (1 - landa3) + ground * landa3
        img = np.where(edge, img * 0.55, img)
        img = img * (1 - 0.75 * roads) + np.array([96, 62, 40], np.float32) * 0.75 * roads
        return np.clip(img, 0, 255).astype(np.uint8)

    log("Mapa: estilo pergaminho…")
    low = np.array([152, 141, 112], np.float32)
    high = np.array([204, 194, 168], np.float32)
    ground = (low * (1 - elev3) + high * elev3) * (0.55 + 0.75 * shade)
    ground = ground * (1 - 0.3 * mnt) + np.array([100, 86, 66], np.float32) * 0.3 * mnt
    out_dir.mkdir(parents=True, exist_ok=True)
    img = finish(ground)
    _tiles(img, out_dir / "base", progress, 0.3, 0.6)
    Image.fromarray(img).resize((1600, 1600), Image.LANCZOS).save(out_dir / "overview.jpg", quality=85)

    log("Mapa: estilo relevo…")
    ground = _ramp(elev, RELIEF_STOPS) * (0.45 + 0.85 * shade)
    _tiles(finish(ground), out_dir / "relief", progress, 0.6, 0.9)

    Image.new("RGB", (TILE_PX, TILE_PX), (22, 32, 40)).save(out_dir / "sea.jpg", quality=90)
    log("Mapa: regiões…")
    regions = _regions(catalog, land, out_dir)
    if progress: progress(0.97)

    meta = projection()
    # zoom/pan limit: the area that has land (plus a margin), never the empty ocean edge
    ys, xs = np.nonzero(landa > 0.5)
    if len(xs):
        m = 40
        x0, x1 = max(xs.min() - m, 0), min(xs.max() + m, FULL)
        y0, y1 = max(ys.min() - m, 0), min(ys.max() + m, FULL)
        meta["limits"] = [[ORIGIN_Z - y1 * UPP, ORIGIN_X + x0 * UPP], [ORIGIN_Z - y0 * UPP, ORIGIN_X + x1 * UPP]]
    meta["styles"] = ["base", "relief"]
    meta["regions"] = regions
    (out_dir / "map.json").write_text(json.dumps(meta, ensure_ascii=False), "utf-8")
    log("Mapa pronto")
    return meta
