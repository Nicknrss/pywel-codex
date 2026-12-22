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
MAP_VERSION = 2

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


def render(game_dir: Path, out_dir: Path, log=print, progress=None) -> dict:
    fs = GameFS(game_dir)
    tp = FULL // TILES  # 256 px per SDF tile
    log("Mapa: lendo camadas do jogo…")
    land = _layer(fs, "land", tp)
    if progress: progress(0.15)
    mountain = _layer(fs, "mountain", tp)
    if progress: progress(0.25)
    road = _layer(fs, "road", tp)
    if progress: progress(0.35)
    wagon = _layer(fs, "road_wagon", tp)
    if progress: progress(0.4)

    log("Mapa: relevo…")
    height = np.zeros((FULL, FULL), np.float32)
    e = fs.find(D + "cd_worldmap_blur_height.dds", ["0012"])
    if e:
        hm = _r8_mip(fs.read(e), 4096).astype(np.float32)  # 32768 units -> 8 u/px
        o = (GRID_UNITS - 32768) // 2 // UPP
        height[o:o + 4096, o:o + 4096] = hm
    if progress: progress(0.5)

    log("Mapa: compondo…")
    landa = _smooth(land, 118, 138)[..., None]
    gy, gx = np.gradient(height)
    shade = np.clip(0.5 + (-gx - gy) * 0.09, 0, 1)[..., None]
    elev = np.clip(height / 150.0, 0, 1)[..., None]

    water_deep = np.array([22, 32, 40], np.float32)
    water_shallow = np.array([40, 60, 70], np.float32)
    coast = _smooth(land, 60, 128)[..., None]
    water = water_deep * (1 - coast) + water_shallow * coast

    low = np.array([150, 140, 112], np.float32)
    high = np.array([196, 186, 160], np.float32)
    ground = low * (1 - elev) + high * elev
    ground = ground * (0.62 + 0.7 * shade)
    mnt = _smooth(mountain, 70, 118)[..., None]
    ground = ground * (1 - 0.35 * mnt) + np.array([96, 84, 66], np.float32) * 0.35 * mnt

    img = water * (1 - landa) + ground * landa
    # coast outline
    edge = (np.abs(land.astype(np.int16) - 128) < 6)[..., None]
    img = np.where(edge, img * 0.55, img)
    roads = np.maximum(_smooth(road, 96, 118), _smooth(wagon, 96, 118) * 0.7)[..., None]
    img = img * (1 - 0.8 * roads) + np.array([92, 60, 40], np.float32) * 0.8 * roads
    img = np.clip(img, 0, 255).astype(np.uint8)
    if progress: progress(0.7)

    log("Mapa: gerando blocos…")
    out_dir.mkdir(parents=True, exist_ok=True)
    full = Image.fromarray(img, "RGB")
    total = sum((FULL // 2 ** (MAX_ZOOM - z) + TILE_PX - 1) // TILE_PX for z in range(MAX_ZOOM + 1))
    done = 0
    for z in range(MAX_ZOOM, -1, -1):
        size = FULL // 2 ** (MAX_ZOOM - z)
        im = full if size == FULL else full.resize((size, size), Image.LANCZOS)
        n = (size + TILE_PX - 1) // TILE_PX
        zd = out_dir / str(z)
        zd.mkdir(exist_ok=True)
        for tx in range(n):
            for ty in range(n):
                t = im.crop((tx * TILE_PX, ty * TILE_PX, (tx + 1) * TILE_PX, (ty + 1) * TILE_PX))
                t.save(zd / f"{tx}_{ty}.jpg", quality=86, optimize=True)
            done += 1
            if progress:
                progress(0.7 + 0.3 * done / max(1, total))
    meta = projection()
    (out_dir / "map.json").write_text(json.dumps(meta), "utf-8")
    full.resize((1600, 1600), Image.LANCZOS).save(out_dir / "overview.jpg", quality=85)
    log("Mapa pronto")
    return meta
