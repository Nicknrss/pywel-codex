"""Equipment and Abyss gear, read from the game's item table.

Layout facts (checked against in-game values, e.g. Aeserion Dagger attack 10 -> 30 at +10,
Blue Scout Armor defence 2 -> 21):
  * name / description strings: (item key << 32) | 0x70 / 0x71
  * byte 53: grade, 1 (common) .. 5 (legendary)
  * enhancement levels: for each level, a block ``count, count * (status key u32, value i64)``
    with values x1000 (attack, defence, hp…), then ``count, count * (status key u32, level u8)``
    for level-type stats (critical rate, move speed…)
  * sockets: after the run of consecutive enhancement-material keys, 8 bytes, then the count
  * categories and weapon types: the item groups (ItemGroup_SubCategory_*, ItemGroup_Equip_Weapon_*)
  * crafting: the journal blueprint ``Knowledge_Recipe_<item name>``; rewards: dropsets named
    ``Item(<key>, …)`` handed out by missions
"""

from __future__ import annotations

import re
import struct
from collections import Counter, defaultdict

NS_ITEM_NAME = 0x70
NS_ITEM_DESC = 0x71
NS_KNOW_TITLE = 0x490  # stat names are the journal entries Knowledge_<status name>

SUBCATS = {
    "ItemGroup_SubCategory_Equip_Weapon_OneHand": ("weapon", "onehand"),
    "ItemGroup_SubCategory_Equip_Weapon_OneHandDagger": ("weapon", "dagger"),
    "ItemGroup_SubCategory_Equip_Weapon_TwoHand": ("weapon", "twohand"),
    "ItemGroup_SubCategory_Equip_Weapon_Range": ("weapon", "range"),
    "ItemGroup_SubCategory_Equip_Weapon_Shield": ("shield", "shield"),
    "ItemGroup_SubCategory_Equip_Armor_Player_Helm": ("armor", "helm"),
    "ItemGroup_SubCategory_Equip_Armor_Player_Armor": ("armor", "body"),
    "ItemGroup_SubCategory_Equip_Armor_Player_Cloak": ("armor", "cloak"),
    "ItemGroup_SubCategory_Equip_Armor_Player_Gloves": ("armor", "gloves"),
    "ItemGroup_SubCategory_Equip_Armor_Player_Boots": ("armor", "boots"),
    "ItemGroup_SubCategory_equip_accessory_Necklace": ("accessory", "necklace"),
    "ItemGroup_SubCategory_Equip_accessory_Earring": ("accessory", "earring"),
    "ItemGroup_SubCategory_equip_accessory_Ring": ("accessory", "ring"),
    "ItemGroup_SubCategory_Equip_Accessory_Glasses": ("accessory", "glasses"),
    "ItemGroup_SubCategory_Equip_Accessory_Mask": ("accessory", "mask"),
    "ItemGroup_SubCategory_Equip_BackPack": ("backpack", "backpack"),
    "ItemGroup_SubCategory_Equip_Riding": ("mount", "riding"),
    "ItemGroup_SubCategory_Equip_Tool": ("tool", "tool"),
    "ItemGroup_SubCategory_AbyssGear": ("abyss", "abyss"),
}
_WEAPON_TYPE = re.compile(r"^ItemGroup_Equip_Weapon_(?:Range_)?([A-Za-z]+)$")
_MATERIAL = re.compile(r"^(PlateArmor|Plate|Plated|Leather|Fabric|Cloth|Chain|Mail|Scale|Fur|Silk)$", re.I)
_SLOT_WORD = re.compile(r"^(Helm|Helmet|Hat|Hood|Armor|Cloak|Cape|Gloves|Glove|Boots|Shoes|Mask|I|II|III|IV|V)$", re.I)


def _f(d: bytes, o: int, fmt: str):
    return struct.unpack_from(fmt, d, o)[0]


def _stat_blocks(d: bytes, stats: set) -> list[tuple[int, str, list]]:
    out, o, n = [], 0, len(d)
    while o < n - 12:
        c = _f(d, o, "<I")
        if 1 <= c <= 8 and o + 4 + c * 12 <= n:
            ks = [_f(d, o + 4 + i * 12, "<I") for i in range(c)]
            if all(k in stats for k in ks):
                vs = [_f(d, o + 8 + i * 12, "<q") for i in range(c)]
                if all(-10 ** 9 < v < 10 ** 9 for v in vs):
                    out.append((o, "v", list(zip(ks, vs))))
                    o += 4 + c * 12
                    continue
            if o + 4 + c * 5 <= n:
                ks = [_f(d, o + 4 + i * 5, "<I") for i in range(c)]
                if all(k in stats for k in ks):
                    out.append((o, "l", [(k, d[o + 8 + i * 5]) for i, k in enumerate(ks)]))
                    o += 4 + c * 5
                    continue
        o += 1
    return out


def _levels(d: bytes, stats: set, noise: set) -> list[list]:
    """Stats at +0 … +N: each level is a value block followed by its level block."""
    bl = [b for b in _stat_blocks(d, stats) if not all(k in noise for k, _ in b[2])]
    vals = [i for i, b in enumerate(bl) if b[1] == "v"]
    if not vals:
        return []
    # the levels sit at a fixed stride; anything off that rhythm is another field
    offs = [bl[i][0] for i in vals]
    if len(offs) > 2:
        stride = Counter(b - a for a, b in zip(offs, offs[1:])).most_common(1)[0][0]
        keep = [vals[0]]
        for i in vals[1:]:
            if bl[i][0] - bl[keep[-1]][0] == stride:
                keep.append(i)
            elif len(keep) > 1:
                break
        vals = keep
    out = []
    for i in vals:
        lv = [[k, round(v / 1000, 3)] for k, v in bl[i][2]]
        if i + 1 < len(bl) and bl[i + 1][1] == "l" and bl[i + 1][0] - bl[i][0] < 40:
            lv += [[k, -v] for k, v in bl[i + 1][2]]  # negative = a level ("Nv."), not an amount
        out.append(lv)
    return out


def _sockets(d: bytes) -> int:
    """Count after the run of consecutive enhancement-material keys."""
    n = len(d)
    for o in range(60, min(n - 20, 900)):
        c = _f(d, o, "<I")
        if 5 <= c <= 40 and o + 4 + c * 4 + 12 <= n:
            ks = [_f(d, o + 4 + i * 4, "<I") for i in range(c)]
            if ks[0] > 100000 and all(b - a == 1 for a, b in zip(ks, ks[1:])):
                s = _f(d, o + 4 + c * 4 + 8, "<I")
                return s if s <= 6 else 0
    return 0


def _set_key(name: str) -> str | None:
    toks = re.sub(r"^Legendary_", "", name).split("_")
    for i, t in enumerate(toks):
        if _MATERIAL.match(t) and i > 0:
            return "_".join(toks[:i])
    while toks and _SLOT_WORD.match(toks[-1]):
        toks.pop()
    return "_".join(toks) if len(toks) >= 1 else None


_LINK = {"de", "da", "do", "das", "dos", "of", "the", "du", "des", "del", "la", "le", "di", "von", "der"}


def _common_words(titles: list[str]) -> str:
    """The words most piece names share (the set's name), e.g. 'Elmo de Placas de Grace' +
    'Botas de Placas de Grace' -> 'Placas de Grace'."""
    ws = [re.sub(r"\s*\(\+\d+\)$", "", t).split() for t in titles if t]
    if not ws:
        return ""
    need = max(2, (len(ws) + 1) // 2)
    best = ""
    for side in ("suf", "pre"):
        cnt = Counter()
        for w in ws:
            seq = w[::-1] if side == "suf" else w
            for n in range(1, len(seq)):
                part = seq[:n][::-1] if side == "suf" else seq[:n]
                cnt[" ".join(part)] += 1
        for phrase, c in cnt.items():
            if c >= need and len(phrase) > len(best):
                best = phrase
    words = best.split()
    while words and words[0].lower() in _LINK:
        words.pop(0)
    while words and words[-1].lower() in _LINK:
        words.pop()
    out = " ".join(words)
    return out if len(out) >= 3 else ws[0] and " ".join(ws[0])


def extract(T, smap: dict, clean, missions: dict, knowledge: dict, log=lambda *_: None) -> dict:
    from .extract import _key_list  # local: avoid an import cycle

    st_rows = T.rows("statusinfo")
    stats = {r.key: r.name for r in st_rows}
    stat_set = set(stats)
    noise = {k for k, v in stats.items() if v in ("Social",)}
    rows = {r.key: r for r in T.rows("iteminfo")}
    keys = set(rows)

    cat_of, type_of = {}, {}
    for g in T.rows("itemgroupinfo"):
        sc = SUBCATS.get(g.name)
        m = _WEAPON_TYPE.match(g.name)
        if not sc and not m:
            continue
        members = _key_list(g.data, keys, 0)
        if sc:
            for k in members:
                cat_of.setdefault(k, sc)
        elif m and m.group(1) not in ("Shield", "OneHand", "TwoHand", "Range"):
            for k in members:
                type_of.setdefault(k, m.group(1))

    know_by_name = {v["name"]: k for k, v in knowledge.items()}
    # rewards: dropsets that hand out an item
    rx = re.compile(r"^Item\((\d+),")
    drop_item = {}
    for r in T.rows("dropsetinfo"):
        mm = rx.match(r.name)
        if mm and int(mm.group(1)) in cat_of:
            drop_item[r.key] = int(mm.group(1))
    src = defaultdict(list)
    for r in T.rows("missioninfo"):
        if r.key not in missions:
            continue
        d = r.data[4:]
        seen = set()
        for a in range(4):
            cnt = (len(d) - a) // 4
            for v in struct.unpack_from(f"<{cnt}I", d, a):
                it = drop_item.get(v)
                if it is not None and it not in seen:
                    seen.add(it)
                    src[it].append(r.key)

    items = []
    for k, (cat, slot) in cat_of.items():
        r = rows[k]
        title = clean(smap.get((k << 32) | NS_ITEM_NAME, ""))
        if not title:
            continue
        d = r.data
        it = {"key": k, "name": r.name, "title": title,
              "desc": clean(smap.get((k << 32) | NS_ITEM_DESC, "")),
              "cat": cat, "slot": slot, "grade": d[53] if len(d) > 53 and d[53] <= 6 else 0}
        if cat != "abyss":
            it["lv"] = _levels(d, stat_set, noise)
            it["sockets"] = _sockets(d)
        else:  # a rune's own stats: its first value block (attack +1, defence +3…)
            vb = next((b for b in _stat_blocks(d, stat_set) if b[1] == "v"), None)
            st_ = [[k, round(v / 1000, 3)] for k, v in (vb[2] if vb else []) if v]
            if st_:
                it["lv"] = [st_]
        if k in type_of:
            it["type"] = type_of[k]
        if cat in ("armor",):
            sk = _set_key(r.name)
            if sk:
                it["set"] = sk
        for rn in ("Knowledge_Recipe_" + r.name, "Knowledge_Recipe_Legendary_" + r.name, "Knowledge_Recipe_" + r.name.replace("Legendary_", "")):
            if rn in know_by_name:
                it["recipe"] = know_by_name[rn]
                break
        kk = know_by_name.get("Knowledge_" + r.name)
        if kk:
            it["know"] = kk
        if src.get(k):
            it["src"] = src[k][:6]
        if "DamianOnly" in r.name or r.name.startswith("Damian_"):
            it["char"] = "damian"
        elif r.name.startswith("Kliff_"):
            it["char"] = "kliff"
        elif r.name.startswith("Oongka_"):
            it["char"] = "oongka"
        items.append(it)

    # sets: armour whose shown names share the same core once the piece word ("Elmo", "Luvas"…)
    # and the material ("de Placas", "de Couro"…) are taken off — what the player reads as a set
    armour = [i for i in items if i["cat"] == "armor"]
    for i in armour:
        i.pop("set", None)
    words = lambda t: re.sub(r"\s*\(\+\d+\)$", "", t).split()
    slot_first, slot_last = defaultdict(Counter), defaultdict(Counter)
    common = Counter()
    for i in armour:
        w = words(i["title"])
        if w:
            slot_first[i["slot"]][w[0].lower()] += 1
            slot_last[i["slot"]][w[-1].lower()] += 1
            common.update({x.lower() for x in w})
    piece = {s: {w for w, c in cs.most_common(6) if c >= 3} for s, cs in slot_first.items()}
    piece_l = {s: {w for w, c in cs.most_common(6) if c >= 3} for s, cs in slot_last.items()}
    frequent = {w for w, c in common.items() if c >= max(12, len(armour) // 25)}

    def core(i):
        w = words(i["title"])
        if w and w[0].lower() in piece.get(i["slot"], ()):
            w = w[1:]
        elif w and w[-1].lower() in piece_l.get(i["slot"], ()):
            w = w[:-1]
        while w and (w[0].lower() in _LINK or w[0].lower() in frequent):
            w = w[1:]
        while w and (w[-1].lower() in _LINK or w[-1].lower() in frequent):
            w = w[:-1]
        return " ".join(w)

    by_set = defaultdict(list)
    for i in armour:
        c = core(i)
        if len(c) >= 3:
            by_set[c.lower()].append((c, i))
    sets = {}
    order = ["helm", "body", "cloak", "gloves", "boots"]
    for ck, pairs in by_set.items():
        its = [i for _, i in pairs]
        if len({i["slot"] for i in its}) < 2:
            continue
        sk = "s" + str(min(i["key"] for i in its))
        for i in its:
            i["set"] = sk
        sets[sk] = {"key": sk, "title": pairs[0][0],
                    "items": [i["key"] for i in sorted(its, key=lambda i: (order.index(i["slot"]), -i.get("grade", 0)))]}
    used = {k for i in items for lv in i.get("lv", []) for k, _ in lv}
    from ..gamefs.archive import checksum
    stat_titles = {k: clean(smap.get((checksum(("Knowledge_" + stats[k]).encode()) << 32) | NS_KNOW_TITLE, "")) or stats[k] for k in used}
    stat_names = {k: stats[k] for k in used}
    log(f"Itens: {len(items)} ({len(sets)} conjuntos)")
    return {"items": items, "itemSets": sets, "stats": {k: {"name": stat_names[k], "title": stat_titles[k]} for k in used}}


# ---------- icons ----------
# An item row stores its 3D model (prefab) as a name hash right after three 1.0 floats and a 1.
# The inventory picture is the UI texture named after that model: itemicon_prefab_<model>.dds
# (some models only have a picture under a shorter variant of their name).
_ICON_MARK = bytes.fromhex("0000803f0000803f0000803f01000000")
_ICON_DIR = "ui/texture/icon"


def icon_names(fs, T, items: list[dict], log=lambda *_: None) -> dict:
    """Set item["icon"] (a texture stem) where the game has a picture; returns {stem: entry}."""
    from ..gamefs.archive import checksum
    try:
        entries = {e.name[:-4].lower(): e for e in fs.group("0012").dirs.get(_ICON_DIR, []) if e.name.lower().endswith(".dds")}
    except Exception:
        return {}
    by_hash = {}
    for stem in entries:
        short = stem
        for pre in ("itemicon_prefab_", "itemicon_", "icon_item_", "icon_"):
            if short.startswith(pre):
                short = short[len(pre):]
                break
        by_hash.setdefault(checksum(short.encode()), stem)
        by_hash.setdefault(checksum(stem.encode()), stem)
    prefab = {}
    try:
        for dd, es in fs.group("0009").dirs.items():
            if dd.startswith("character/bin__/prefab"):
                for e in es:
                    if e.name.endswith(".prefab"):
                        n = e.name[:-7].lower()
                        prefab.setdefault(checksum(n.encode()), n)
    except Exception:
        pass
    rows = {r.key: r for r in T.rows("iteminfo")}
    used, n = {}, 0
    for it in items:
        r = rows.get(it["key"])
        if r is None:
            continue
        i = r.data.find(_ICON_MARK)
        if i < 0 or i + 20 > len(r.data):
            continue
        h = struct.unpack_from("<I", r.data, i + 16)[0]
        stem = by_hash.get(h)
        if not stem and h in prefab:
            parts = prefab[h].split("_")
            while len(parts) > 2 and not stem:
                stem = "itemicon_prefab_" + "_".join(parts)
                stem = stem if stem in entries else None
                parts = parts[:-1]
        if stem:
            it["icon"] = stem
            used[stem] = entries[stem]
            n += 1
    log(f"Ícones: {n} de {len(items)} itens")
    return used


def write_icons(fs, used: dict, out_dir, size: int = 80) -> int:
    """Save each picture as a small WebP (only the missing ones)."""
    import io
    from pathlib import Path
    from PIL import Image
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    done = 0
    for stem, e in used.items():
        f = out_dir / f"{stem}.webp"
        if f.is_file():
            continue
        try:
            im = Image.open(io.BytesIO(fs.read(e))).convert("RGBA")
            im.thumbnail((size, size), Image.LANCZOS)
            im.save(f, "WEBP", quality=88, method=4)
            done += 1
        except Exception:
            continue
    return done
