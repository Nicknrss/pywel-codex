"""Map icons from the game's own UI atlases (`ui/texture/cd_icon_map_*.dds`).

The atlases come with XML sprite sheets (`ui/xml/texture/<atlas>.xml`, one
`<Texture Name=... GetRect="x,y,w,h"/>` per sprite). Each map category of the
tracker uses the sprite the game shows for the same thing; the sprites are cut
out on the user's machine and saved next to the map tiles, never shipped.
"""

from __future__ import annotations

import io
import json
import re
from pathlib import Path

from PIL import Image

from .gamefs.archive import GameFS

# category -> (sprite, sprite when done or None)
CATEGORY_SPRITES = {
    "tracked": ("cd_Icon_map_quest_abyss_trace_stiky_stroke", None),
    "active": ("cd_Icon_map_quest_trace_stiky_Stroke", None),
    "quests": ("cd_icon_map_sign_exclamation", None),
    "hidden_place": ("cd_Icon_map_standstone", None),
    "ancient_ruins": ("cd_Icon_map_gimmick_stonegate_00", None),
    "sanctum": ("cd_Icon_map_placeofprayer", None),
    "maze": ("cd_Icon_map_gimmick_abyss_mark", None),
    "constellation": ("cd_Icon_map_gimmick_tesla_coil_operator", None),
    "abyss_ruins": ("cd_Icon_map_artifact_01", None),
    "sealed_artifact": ("cd_Icon_map_artifact_sealed_00", None),
    "treasure": ("cd_Icon_worldmap_treasurebox_00", "cd_Icon_worldmap_treasurebox_open_00"),
    "abyss_treasure": ("cd_icon_worldmap_abyss_box_00", "cd_icon_worldmap_abyss_box_open_00"),
    "camp_treasure": ("cd_Icon_map_treasurebox", "cd_Icon_map_treasurebox_open_00"),
    "gates": ("cd_Icon_map_abyssgate", None),
    "visione": ("cd_icon_worldmap_visione_memory_chip", None),
    "bell": ("cd_Icon_map_bell_00", None),
    "cave_pt": ("cd_Icon_map_gimmick_ATAG_tunnel", None),
    "mine": ("cd_Icon_map_gimmick_minesilver_00", None),
    "wanted": ("cd_Icon_map_wanted_NHM_00", None),
    "island": ("cd_icon_worldmap_ship_anchor", None),
    "abyss_island": ("cd_icon_map_abyss_arrow_01", None),
    "castle": ("cd_Icon_map_capital_symbol", None),
    "city": ("cd_Icon_map_dominion_symbol", None),
    "village": ("cd_Icon_map_subinner_warehouse", None),
    "port": ("cd_icon_map_ship", None),
    "camp": ("cd_Icon_map_gimmick_campfire_00", None),
    "tower": ("cd_Icon_map_gimmick_attach_battletower_00", None),
    "outpost": ("cd_icon_map_flag", None),
    "trade": ("cd_icon_map_trade", None),
    "farm": ("cd_icon_map_plant_cultivation", None),
    "ruins": ("cd_Icon_map_gimmick_pillar_00", None),
    "cave": ("cd_Icon_map_ATAG_tunnel_00", None),
    "place": ("cd_icon_map_target_add_point", None),
}

_RECT = re.compile(r'Name="([^"]+)"\s+Filename="([^"]+)"[^>]*?GetRect="(\d+),(\d+),(\d+),(\d+)"')


def _sheets(fs: GameFS) -> dict[str, tuple[str, tuple[int, int, int, int]]]:
    """sprite name (lower case) -> (atlas path, rect) for every map atlas."""
    out = {}
    g = fs.group("0012")
    for e in g.dirs.get("ui/xml/texture", []):
        if not (e.name.startswith("cd_icon_map") or e.name.startswith("cd_icon_worldmap")):
            continue
        try:
            text = fs.read(e).decode("utf-8-sig", "replace")
        except Exception:
            continue
        for m in _RECT.finditer(text):
            name, path = m.group(1), m.group(2)
            out.setdefault(name.lower(), (path.lower(), tuple(int(v) for v in m.groups()[2:])))
    return out


def extract(fs: GameFS, out_dir: Path, size: int = 64) -> dict:
    """Save one PNG per category (and `<cat>_done.png` where the game has an opened variant).
    Returns {category: {"done": bool}}."""
    out_dir.mkdir(parents=True, exist_ok=True)
    sheets = _sheets(fs)
    atlases: dict[str, Image.Image | None] = {}

    def atlas(path: str):
        if path not in atlases:
            e = fs.find(path, ["0012"])
            im = None
            if e:
                try:
                    im = Image.open(io.BytesIO(fs.read(e)))
                    im.load()
                    im = im.convert("RGBA")
                except Exception:
                    im = None
            atlases[path] = im
        return atlases[path]

    def cut(name: str):
        hit = sheets.get(name.lower())
        if not hit:
            return None
        im = atlas(hit[0])
        if im is None:
            return None
        x, y, w, h = hit[1]
        sp = im.crop((x, y, x + w, y + h))
        bb = sp.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
        if bb:
            sp = sp.crop(bb)
        # square canvas, longest side = size
        s = size / max(sp.size)
        sp = sp.resize((max(1, round(sp.width * s)), max(1, round(sp.height * s))), Image.LANCZOS)
        sq = Image.new("RGBA", (size, size))
        sq.paste(sp, ((size - sp.width) // 2, (size - sp.height) // 2))
        return sq

    meta = {}
    for cat, (name, done) in CATEGORY_SPRITES.items():
        im = cut(name)
        if im is None:
            continue
        im.save(out_dir / f"{cat}.png", optimize=True)
        info = {"done": False}
        if done:
            dim = cut(done)
            if dim is not None:
                dim.save(out_dir / f"{cat}_done.png", optimize=True)
                info["done"] = True
        meta[cat] = info
    (out_dir / "icons.json").write_text(json.dumps(meta), "utf-8")
    return meta
