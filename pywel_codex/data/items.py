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

from .sources import rewards
from .whereabouts import FOUND_AT, WHERE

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
    "ItemGroup_SubCategory_Equip_Vehicle_Wagon": ("mount", "wagon"),
    "ItemGroup_SubCategory_Equip_Vehicle_Ship": ("mount", "ship"),
    "ItemGroup_SubCategory_Vehicle_Special": ("mount", "atag"),
    "ItemGroup_SubCategory_Equip_Pet_Armor": ("mount", "petgear"),
}
# What a home is made of: the placeable collectibles, by the game's own groups. An item sits in
# several (Candle, Light, Deco); the first kind here that has it wins. The dye bottles are left
# out, they belong with the dyes.
HOME = [
    ("structure", r"HousingV2|Collection_(Tent|Tower)|Furniture_Pavilion"),
    ("petbed", r"Collection_Pet|Furniture_(CatTower|CatWheel|Petcushion)"),
    ("bed", r"(Collection|Furniture)_Bed"),
    ("seat", r"(Collection|Furniture)_Chair"),
    ("table", r"Collection_Table"),
    ("storage", r"Collection_(Closet|Deco_Storage|Func_Storage|Chest|WeaponBox)|Furniture(_Storage|_Closet|_Storage_Deco)?"),
    ("carpet", r"(Collection|Furniture)_carpet"),
    ("picture", r"Collection_Picture"),
    ("plant", r"Collection_(FlowerPot|FlowerHanger|Garden)|Furniture_FlowerHanger"),
    ("light", r"Collection_(Light|Candle|Lamp|streetlamp|firepot|Wall_Lamp)|Furniture_(streetlamp|firepot)"),
    ("ware", r"Collection_(Bottle|Cup|Ceramic|Bowl)"),
    ("craft", r"Collection_(Cook|Management|Training)|Furniture_(Cook|Crafttool|Tool|Management)"),
    ("outdoor", r"Collection_OutdoorDeco|Furniture_(well|fountain|sotdae)|Collection_Outdoor"),
    ("decor", r"Collection"),
]
_HOME_OUT = re.compile(r"^ItemGroup_Collection_(DyeWater(_Tier\d+)?|Quest_Reward(_Document)?|Other|Chest_Tier1)$", re.I)
# goods a camp makes to sell and yard animals' boxes: placeable, but not decoration
_NOT_HOME = re.compile(r"_product_index|^Item_AbyssArtifact|^Item_FireFly", re.I)
# "Mount Registered" is also set on wagons in traffic, enemy ships and cannons. A mount the player can
# keep is one of these: a steed or vehicle made for the player, or a wild animal of the journal.
_MOUNT = re.compile(r"^Riding_(Horse_|Wagon_TwoHorseFourWheel_Player_|Player_|Big_Player_(Small_)?ship_"
                    r"(Graymane|Demeniss|Delesyia|Hernand|PanokSeon)|ghost_Big_Ship|Wyvern_|Dragon_|(Bear|Wolf|Deer|Camel|Cucubird|"
                    r"Warthog|AlpineIbex|CarmaBirdsaurus|Iguana)_\d|WarMachine_Unique_1$|Machine_CarmaBirdsaurus_|Underwater_Atag)"
                    r"|^Riding_Big_Monster_ship_02$|^Animal_Marni_GolemHorse|^Animal_(White|Black|RedHare)_Horse_Wild_\d", re.I)
_MOUNT_WILD = re.compile(r"^Animal_(?!Baby|Female|Abyss|visione).*_Wild_\d+$", re.I)
# mounts are characters, not items: their keys are moved out of the item keys' way
MOUNT_KEY = 2_000_000_000
NS_CHAR_NAME = 0x30
NS_CHAR_KIND = 0x31
NS_ADVICE = 0x195  # a tutorial card: its title, then its text
NS_CHAR_REGISTERED = 0x32  # what the game says when one joins you: "Mount Registered", "Pet Registered"…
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


def mounts(T, smap: dict, emap: dict, clean, knowledge: dict) -> list[dict]:
    """Every mount a player can register: the characters the game answers "Mount Registered" for.
    Breeds come in many coats under one name, so a name is one entry holding all its characters."""
    by_title: dict[str, dict] = {}
    kn = {}
    for k, v in knowledge.items():
        if v.get("title"):
            kn.setdefault(v["title"], (k, v))
    for r in T.rows("characterinfo"):
        if (emap.get((r.key << 32) | NS_CHAR_REGISTERED) or "").strip() != "Mount Registered":
            continue
        title = clean(smap.get((r.key << 32) | NS_CHAR_NAME, ""))
        eng = clean(emap.get((r.key << 32) | NS_CHAR_NAME, "")) or title  # one entry per breed in every language
        n = r.name
        if not title or not (_MOUNT.match(n) or (_MOUNT_WILD.match(n) and (title in kn or eng in by_title))):
            continue
        kind = (emap.get((r.key << 32) | NS_CHAR_KIND) or "").strip()
        slot = ("ship" if re.search(r"ship|boat", n, re.I) else "wagon" if "Wagon" in n
                else "horse" if kind == "Animal_Horse" and not re.search("Golem|Camel|Ibex", n)
                else "machine" if re.search(r"ATAG|Atag|Machine|WarMachine|Golem|Balloon|Plane|IronwingREN|marni", n)
                else "beast")
        it = by_title.get(eng)
        if it is None:
            it = by_title[eng] = {"key": MOUNT_KEY + r.key, "name": n, "title": title, "desc": "", "cat": "steed",
                                    "slot": slot, "grade": 0, "chars": []}
            if title in kn:
                it["know"], v = kn[title]
                it["desc"] = v.get("desc") or ""
        it["chars"].append(r.key)
        it["_names"] = it.get("_names", []) + [n]
    return list(by_title.values())


# a helmet that comes with its pack, and pictures the game's files lack (kept on the website, see server.site_file)
_SAME_PIC = {"Oongka_Rocket_Helm": "prefab_cd_phm_00_bag_0057",
             "Item_ship_cannon_0009_TurtleShip": "prefab_gimmick_turtleship_head_0001",
             "Item_ship_cannon_0010_TurtleShip": "prefab_gimmick_turtleship_head_0002",
             "item_bigship_bowdeco_0002": "prefab_gimmick_ship_bowdeco_0002",  # the medium one of the same design
             "Mine_BackPack_II": "prefab_cd_phm_00_bag_0021",
             # bare hands: described as plain leather gloves, shown as nothing
             "Item_Fist_Kliff": "kliff_south_leather_gloves", "Item_Fist_Damian": "prefab_cd_phw_01_hand_0009",
             "Item_Fist_Oongka": "oongka_leather_gloves_ii"}
WEB_ICONS = {"Legendary_Abyss_OneHandCannon": "web_sior_blaster"}


def _part_pics(name: str) -> list[str]:
    """The pictures a part of a wagon or ship can have: the model that is put on the vehicle."""
    n = name.lower()
    b = re.sub(r"^item_", "", n)
    w = re.sub(r"^wagon_base_(?=seat|lantern)", "docking_wagon_", b)
    w = re.sub(r"^wagon_base_(?=\d)", "docking_wagon_trunk_", w)
    w = re.sub(r"^wagon_wheel", "docking_wagon_wheel_f", w)
    return ([f"itemicon_{_SAME_PIC[name]}"] if name in _SAME_PIC else []) + [
        f"itemicon_{n}", f"itemicon_prefab_gimmick_{w}", f"itemicon_prefab_gimmick_{b.replace('decor', 'deco')}", n]


def _piece(prefab: str) -> str:
    """What a model shows, whoever wears it: cat or dog, man or creature, left or right."""
    s = re.sub(r"_[a-z]$", "", prefab)
    s = re.sub(r"^cd_ph[mw]_(m0001_)", r"cd_\1", s)
    return re.sub(r"_(cat|greatdane|husky|bulldog)_(hel|ub)_\d+_", r"_pet_\2_", s)


CH_KNOW, CH_COMPANY = 109, 229  # in a character's row: its journal entry, and the kind of companion it can become
GUEST_WORKER = 73                # mercenaryinfo "Mercenary_GuestWorker": what the game calls an Honorary Greymane


_POST = re.compile(rb"funcnpc_interaction.{0,80}?([A-Z][A-Za-z0-9_]{5,60})", re.S)


def _posts(T, chars: set[int]) -> dict[int, set[str]]:
    """The shop routines each character runs, by name (Shop_Dem_HayroofFarm): they say where it stands."""
    rx = re.compile(b"|".join(re.escape(struct.pack("<I", k)) for k in chars), re.S)
    out = defaultdict(set)
    for r in T.rows("stageinfo"):
        if not r.name.startswith("Shop_"):
            continue
        n = Counter(struct.unpack("<I", m.group())[0] for m in rx.finditer(r.data))
        for k, c in n.items():
            if c > 1:  # named as the actor and as the one to talk to
                out[k].add(r.name)
                m = _POST.search(r.data)
                if m:
                    out[k].add(m.group(1).decode())
    return out


_SMALL = {"the", "of", "a", "an", "at", "in", "st", "fishing"}


def _tokens(s: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", re.sub(r"['’]s\b", "", s.lower())) if w not in _SMALL]


def place_in(text: str, places: dict) -> tuple[int, bool] | None:
    """The map place an English description names ("A fisherman at the Nas River fishing dock."), and
    whether it only says the town. `places`: {tokens of the place's English title: node key}."""
    from .sources import TOWN_NODES
    first, whole = text.split(".")[0], _tokens(text)
    said = _tokens(first)
    if {"demeniss", "port"} <= set(said):
        return places.get(TOWN_NODES["DemPort"], 0) and (places[TOWN_NODES["DemPort"]], False)

    def run(name, ws):
        return any(tuple(ws[i:i + len(name)]) == name for i in range(len(ws) - len(name) + 1))
    names = [k for k in places if isinstance(k, tuple)]
    hit = [k for k in names if run(k, said) or (len(k) > 1 and set(k) <= set(said))]
    if not hit:  # "Horseshoe Perch" for Horseshoe Lake Perch
        m = re.search(r"\b(?:at|of|in) (.+)$", first)
        tail = _tokens(m.group(1)) if m else []
        if len(tail) == 2:
            hit = [k for k in names if len(k) <= 3 and all(any(w.startswith(x) for w in k) for x in tail)]
            hit = hit if len(hit) == 1 else []
    if hit:
        return places[max(hit, key=lambda k: (len(k), sum(map(len, k))))], False
    for ws in (said, whole):
        for town, code in (("hernand", "Her"), ("demeniss", "Dem"), ("delesyia", "Del"), ("calphade", "Cal")):
            if town in ws and TOWN_NODES[code] in places:
                return places[TOWN_NODES[code]], True
        hit = [k for k in names if run(k, whole)]
        if hit:
            return places[max(hit, key=lambda k: (len(k), sum(map(len, k))))], False
    return None


# a comrade's work skills: rows Skill_<family>_<I…III>, listed one after the other in the character's row
_SKILL = re.compile(r"^Skill_([A-Za-z]+)_(I{1,3})$")
_SKILL_NAME = {"Refining": "Exploring"}  # the journal calls this family by another name


def work_skills(T, title) -> tuple[dict[int, tuple[str, int]], dict[str, str]]:
    """({skill row: (family, rank 1-3)}, {family: the game's name for it}) of the camp's work skills."""
    rows, names = {}, {}
    for r in T.rows("skill"):
        m = _SKILL.match(r.name)
        if not m:
            continue
        fam = m.group(1)
        if fam not in names:
            names[fam] = title("Knowledge_" + _SKILL_NAME.get(fam, fam))
        if names[fam] and title("Knowledge_" + r.name):  # fighting moves are named alike, but have no such entry
            rows[r.key] = (fam, len(m.group(2)))
    return rows, {f: names[f] for f in {f for f, _ in rows.values()}}


def skills_of(d: bytes, rows: dict[int, tuple[str, int]]) -> list[list]:
    """[[family, rank]] of a character's row, best first: the longest `u32 count, count x skill` list in it."""
    best: list[int] = []
    for o in range(0, len(d) - 7):
        n = struct.unpack_from("<I", d, o)[0]
        if len(best) < n <= 24 and o + 4 + 4 * n <= len(d):
            ks = struct.unpack_from(f"<{n}I", d, o + 4)
            if any(k in rows for k in ks) and all(1000 < k < 1_000_000 for k in ks) and len(set(ks)) == n:
                best = list(ks)
    out: dict[str, int] = {}
    for k in best:
        if k in rows:
            fam, rank = rows[k]
            out[fam] = max(out.get(fam, 0), rank)
    return [[f, r] for f, r in sorted(out.items(), key=lambda x: (-x[1], x[0]))]


def honorary(T, smap: dict, clean, knowledge: dict, nodes=(), quests=None, title_en=None, desc_en=None, missions=None, title=None) -> dict | None:
    """Everyone the game's data lets join the camp as an Honorary Greymane, with the game's own words about it.
    The three people the patch notes name (Uriel, Grano, Varke) and Matthias are all of this kind."""
    if not any(r.key == GUEST_WORKER and r.name == "Mercenary_GuestWorker" for r in T.rows("mercenaryinfo")):
        return None  # a game version from before the festivals, or with other row numbers
    people = []
    skill_rows, skill_names = work_skills(T, title) if title else ({}, {})
    for r in T.rows("characterinfo"):
        if len(r.data) <= CH_COMPANY or r.data[CH_COMPANY] != GUEST_WORKER:
            continue
        title = clean(smap.get((r.key << 32) | NS_CHAR_NAME, ""))
        if not title:
            continue
        p = {"key": MOUNT_KEY + r.key, "char": r.key, "name": r.name, "title": title}
        k = struct.unpack_from("<I", r.data, CH_KNOW)[0]
        if k in knowledge:
            p["know"] = k
        sk = skills_of(r.data, skill_rows)
        if sk:
            p["skills"] = sk
        people.append(p)
    # where they are: a map place their own name, journal entry or shop is named after
    place = {}
    for n in nodes:
        s = re.sub(r"^Node_[A-Za-z]+_", "", n["name"]).lower()
        if len(s) >= 6 and n.get("title") and n.get("pos"):
            place.setdefault(s, n["key"])
    # …or, first, the place their journal entry spells out; at last, the quest their own name comes from
    places = {}
    for n in nodes:
        ts = tuple(_tokens(title_en("Knowledge_" + n["name"]))) if title_en and n.get("pos") else ()
        if ts and ts not in places:
            places[ts] = n["key"]
        elif ts:
            places[ts] = None  # several places share the name
        places[n["name"]] = n["key"]
    places = {k: v for k, v in places.items() if v is not None}
    posts = _posts(T, {p["char"] for p in people}) if people else {}
    for p in people:
        kn = knowledge.get(p.get("know")) or {}
        said = place_in(desc_en(kn["name"]), places) if kn and desc_en else None
        # spawn tables hold no townspeople: the places guessed from them were other rows with the same number
        kn.pop("at", None)
        if said and not said[1]:
            p["at"] = kn["at"] = [said[0]]
            continue
        for nm in sorted({p["name"], kn.get("name") or ""} | posts.get(p["char"], set())):
            ts = nm.lower().split("_")
            hit = next((place[q] for w in range(len(ts), 0, -1) for i in range(len(ts) - w + 1)
                        if (q := "_".join(ts[i:i + w])) in place), None)
            if hit:
                p["at"] = [hit]
                if kn:
                    kn["at"] = [hit]
                break
        if p.get("at"):
            continue
        if said:
            p["at"], p["near"] = [said[0]], 1
            kn["at"] = [said[0]]
            continue
        if p["name"] in WHERE:
            continue
        for w in p["name"].split("_")[2:]:
            qs = [q for q in (quests or {}).values() if len(w) >= 7 and w.lower() in q["name"].lower() and q.get("title") and not q.get("meta")]
            if 0 < len(qs) <= 2:
                p["quest"] = qs[0]["key"]
                break
    # what players found, for those the files leave without a place or only with a town
    spot = {n["name"]: n for n in nodes}
    by_name = {x["name"]: (kind, x["key"]) for kind, d in (("quest", quests), ("mission", missions)) for x in (d or {}).values()}
    for p in people:
        w = WHERE.get(p["name"])
        if not w:
            continue
        node, xz, seen, sure = w
        n = spot.get(node) or next((n for n in nodes if n["key"] == (p.get("at") or [0])[0]), None)
        if not n and xz:
            n = min((n for n in nodes if n.get("pos") and n.get("title")),
                    key=lambda n: (n["pos"][0] - xz[0]) ** 2 + (n["pos"][2] - xz[1]) ** 2, default=None)
        if n:
            p["at"] = [n["key"]]
            p.pop("near", None)
            if sure:
                p["near"] = sure
            if xz and n.get("pos"):
                p["pos"] = [xz[0], n["pos"][1], xz[1]]
        if seen in by_name:
            kind, key = by_name[seen]  # quests and missions number themselves apart: the same key can be both
            p[kind] = key
    advice = {r.name: r.key for r in T.rows("gameadviceinfo")}

    def words(name: str, ns: int) -> str:
        return clean(smap.get((advice.get(name, 0) << 32) | ns, ""))
    if not people:
        return None
    return {"title": words("Advice_Hire_Matthias", NS_ADVICE), "text": words("Advice_Festival_Guide", NS_ADVICE + 1), "people": people,
            "skills": {f: skill_names[f] for f in sorted({f for p in people for f, _ in p.get("skills") or []})}}


# Dropsets whose own name says how the player gets them (most others are only numbered).
_VIA = [(re.compile(rx), code) for rx, code in (
    (r"^Purchase_Reward_Pre_Order", "preorder"), (r"^Purchase_Reward_PS5", "ps5"), (r"^Purchase_Reward_Deluxe", "deluxe"),
    (r"^Purchase_Reward_Ultimate", "ultimate"), (r"^Purchase_Reward_DLC", "dlc"), (r"^(Bilibili_)?Drops_", "stream"),
    (r"_FavoriteItem_Reward", "gift"), (r"^DropSet_Operation_", "dispatch"), (r"^DropSet_Chest(Item|_)", "chest"),
    (r"^DropSet_Character_Elite_", "elite"), (r"^DropSet_Shovel_DigGround", "dig"),
    (r"^DropSet_(Cabinet|(PrimaryBedroom|Kitchen|Livingroom|Closet)_)", "homes"),
)]
# In shop stock and dropsets an entry holds its item's key twice, 50 bytes apart: 01 <key> … ff ff <key>
_ENTRY = re.compile(rb"\x01(?=(....).{44}\xff\xff\1)", re.S)


def _held_items(d: bytes) -> list[int]:
    return [struct.unpack("<I", m.group(1))[0] for m in _ENTRY.finditer(d)]


def origins(T, keys, nodes: list) -> tuple[dict, dict]:
    """({item: [[shop type, place key | "camp" | "home" | 0]]}, {item: [other ways, as codes]})."""
    from .sources import TOWN_NODES
    at = {n["name"]: n["key"] for n in nodes}
    shop, via = defaultdict(list), defaultdict(list)
    for r in T.rows("storeinfo"):
        p = r.name.split("_")
        if p[0] != "Store" or len(p) < 2:
            continue
        rest = [x for x in p[2:] if not x.isdigit()] or [p[1]]
        typ = {"Relic": "Relic", "Pinball": "Exchange", "ExchangeShop": "Exchange", "Shipitem": "Ship"}.get(rest[0], rest[-1])
        numbered = len(p) > 2 and p[2].isdigit()  # "Dem_17_Owner" is one of many small sellers of a region, not in its capital
        place = {"Camp": "camp", "Housing": "home"}.get(p[1]) or (0 if numbered else at.get(TOWN_NODES.get(p[1], ""), 0))
        for k in _held_items(r.data):
            if k in keys and [typ, place] not in shop[k]:
                shop[k].append([typ, place])
    for r in T.rows("dropsetinfo"):
        code = next((c for rx, c in _VIA if rx.search(r.name)), None)
        for k in _held_items(r.data) if code else ():
            if k in keys and code not in via[k]:
                via[k].append(code)
    return shop, via


def extract(T, smap: dict, clean, missions: dict, knowledge: dict, log=lambda *_: None, emap: dict | None = None, nodes=()) -> dict:
    from .extract import _key_list  # local: avoid an import cycle

    st_rows = T.rows("statusinfo")
    stats = {r.key: r.name for r in st_rows}
    stat_set = set(stats)
    noise = {k for k, v in stats.items() if v in ("Social",)}
    rows = {r.key: r for r in T.rows("iteminfo")}
    keys = set(rows)

    cat_of, type_of, home = {}, {}, defaultdict(set)
    home_rx = [(slot, re.compile(rf"^ItemGroup_({rx})(_Tier\d+|_\w+_Tier\d+)?$", re.I)) for slot, rx in HOME[:-1]] + [("decor", re.compile(r"^ItemGroup_Collection(_|$)", re.I))]
    not_home = set()
    for g in T.rows("itemgroupinfo"):
        if _HOME_OUT.match(g.name):
            not_home.update(_key_list(g.data, keys, 0))
        else:
            for slot, rx in home_rx:
                if rx.match(g.name):
                    home[slot].update(_key_list(g.data, keys, 0))
                    break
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

    for slot, _ in HOME:
        for k in sorted(home[slot] - not_home):
            if _NOT_HOME.search(rows[k].name):
                continue
            cat_of.setdefault(k, ("home", slot))

    # who can hold it: each hero's equip slots list the equip types it takes (Equip_Kliff…);
    # an item names its equip type at a fixed place in its row
    who_of = {}
    try:
        et_name = {r.key: r.name for r in T.rows("equiptypeinfo")}
        heroes = {"Equip_Kliff": "kliff", "Equip_Damiane": "damian", "Equip_Oongka": "oongka"}
        takes = {}
        for r in T.rows("equipslotinfo"):
            if r.name in heroes:
                dd = r.data
                takes[heroes[r.name]] = {et_name[v] for v in (struct.unpack_from("<I", dd, o)[0] for o in range(len(dd) - 3)) if v in et_name}
        if len(takes) == 3:
            for k, r in rows.items():
                if len(r.data) >= 85:
                    et = et_name.get(struct.unpack_from("<I", r.data, 81)[0])
                    if et:
                        who_of[k] = sorted(h for h, ts in takes.items() if et in ts)
    except Exception as e:
        log(f"Quem equipa: indisponível ({e})")

    know_by_name = {v["name"]: k for k, v in knowledge.items()}
    node_of = {n["name"]: n["key"] for n in nodes}
    # rewards: dropsets that hand out an item
    rx = re.compile(r"^Item\((\w+),")
    key_of = {r.name: k for k, r in rows.items()}
    drop_item = {}
    for r in T.rows("dropsetinfo"):
        mm = rx.match(r.name)
        if mm:
            k = int(mm.group(1)) if mm.group(1).isdigit() else key_of.get(mm.group(1))
            held = [k]
        elif r.name.startswith("DropSet_"):  # a bundle, or a pick of several
            held = _held_items(r.data)
        else:
            continue
        held = [k for k in held if k in cat_of]
        if held:
            drop_item[r.key] = held
    src = defaultdict(list)
    for r in T.rows("missioninfo"):
        if r.key not in missions:
            continue
        for it in dict.fromkeys(k for v in rewards(r.data) for k in drop_item.get(v, ())):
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
        if cat == "home":
            pass  # furniture has no stats
        elif cat != "abyss":
            it["lv"] = _levels(d, stat_set, noise)
            it["sockets"] = _sockets(d)
        else:  # a rune's own stats: its first value block (attack +1, defence +3…)
            vb = next((b for b in _stat_blocks(d, stat_set) if b[1] == "v"), None)
            st_ = [[k, round(v / 1000, 3)] for k, v in (vb[2] if vb else []) if v]
            if st_:
                it["lv"] = [st_]
        if k in type_of:
            it["type"] = type_of[k]
        # test rows and summoned (skill-made) weapons are not something a player can own
        if r.name.startswith(("Test_", "Dev_", "QA_")) or it.get("type") == "Summon":
            continue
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
        if r.name in FOUND_AT and FOUND_AT[r.name] in node_of:
            it["at"] = [node_of[FOUND_AT[r.name]]]
        if src.get(k):
            it["src"] = src[k][:6]
        # a hero's own pieces carry the hero's name; otherwise the equip type says who can hold it
        if "DamianOnly" in r.name or r.name.startswith("Damian_"):
            it["who"] = ["damian"]
        elif r.name.startswith("Kliff_"):
            it["who"] = ["kliff"]
        elif r.name.startswith("Oongka_"):
            it["who"] = ["oongka"]
        elif cat not in ("abyss", "home") and 0 < len(who_of.get(k) or []) < 3:
            it["who"] = who_of[k]
        items.append(it)

    try:
        shop, via = origins(T, {i["key"] for i in items}, nodes)
        for i in items:
            if shop.get(i["key"]):
                i["shop"] = shop[i["key"]]
            if via.get(i["key"]):
                i["via"] = via[i["key"]]
    except Exception as e:
        log(f"Lojas dos itens: indisponível ({e})")

    try:
        items += mounts(T, smap, emap or smap, clean, knowledge)
    except Exception as e:
        log(f"Montarias: indisponível ({e})")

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


def _norm(name: str) -> str:
    """A picture's, item's or object's name without the prefixes that tell those three apart."""
    s = re.sub(r"^itemicon_(prefab_)?", "", name.lower())
    return re.sub(r"^(cd_)?(gimmick_)?(cd_)?", "", re.sub(r"^item_", "", s))


# Furniture whose picture is filed under a name of its own (checked by eye against the item's description).
_HOME_PIC = {
    "legendary_animal_giant_bull": "prefab_lamp_side_legendanimal_0001",
    "background_lamp_01": "prefab_cd_lamp_stand_candlestick_08_fx00", "background_lamp_04": "prefab_cd_lamp_stand_candlestick_10",
    "background_lamp_08": "prefab_cd_lamp_candle_01_fx00", "background_lamp_09": "prefab_cd_lamp_candle_02_fx00",
    "background_lamp_15": "prefab_cd_lamp_stand_candle_01_fx00", "background_lamp_16": "prefab_cd_lamp_stand_candle_02_fx00",
    "background_lamp_17": "prefab_cd_lamp_stand_candle_03_fx00", "background_lamp_18": "prefab_cd_lamp_stand_candle_04_fx00",
    "background_lamp_19": "prefab_cd_lamp_stand_candle_05_fx00", "background_lamp_21": "prefab_cd_lamp_stand_candle_07_fx00",
    "background_lamp_27": "prefab_cd_lamp_stand_candlestick_06_fx00", "background_lamp_28": "prefab_cd_lamp_stand_candlestick_07_fx00",
    "item_lamp_dungeon_firepot_01_on": "prefab_gimmick_dungeon_firepot_01_on",
    "item_lamp_dungeon_firepot_01_on_index0001": "prefab_gimmick_dungeon_firepot_01_on_index0001",
    "item_lamp_dungeon_firepot_01_desert_on": "prefab_gimmick_dungeon_firepot_01_desert_on",
    "item_troll_academy_torchlight_01_on": "prefab_gimmick_lamp_troll_academy_torchlight_01_on",
    "item_troll_academy_torchlight_01_on_housing_index0001": "prefab_gimmick_lamp_troll_academy_torchlight_01_on_housing_index0001",
    "item_troll_academy_torchlight_01_on_housing_index0002": "prefab_gimmick_lamp_troll_academy_torchlight_01_on_housing_index0002",
    "item_switch_firebellows_01": "prefab_gimmick_switch_bellows_0001",
    "item_switch_firebellows_01_index0001": "prefab_gimmick_switch_bellows_0001_index0001",
    "item_background_breakable_wood_56": "prefab_gimmick_breakable_tool_lift_01_p20",
    "item_background_breakable_wood_56_index0001": "prefab_gimmick_breakable_tool_lift_01_p20_index0001",
    # the basin and the fish on top are the two models of this fountain; no other item uses the picture
    "item_fountain_statue_01": "gimmick_item_fountain_statue_02",
    "item_farm_fan_propeller_01_combi": "prefab_gimmick_tool_fan_01_combi", "item_farm_fan_propeller_02_combi": "prefab_gimmick_tool_fan_02_combi",
    "item_farm_fan_propeller_03_combi": "prefab_gimmick_tool_fan_03_combi",
    "item_megastructure_carousel_01_housing": "prefab_gimmick_carousel_0001_housing",
    "background_breakable_02": "prefab_gimmick_breakable_in_dpf_map_01", "background_breakable_wood_14": "prefab_gimmick_breakable_in_dpf_map_02",
    "background_map_03": "prefab_gimmick_breakable_in_dpf_map_03",
    "item_background_breakable_metal_01": "prefab_gimmick_breakable_in_dpf_armor_01",
    "item_background_breakable_metal_02": "prefab_gimmick_breakable_in_dpf_armor_01a",
    "item_gimmick_tool_saw_0001": "prefab_cd_t0000_saw_0001", "item_gimmick_tool_saw_0001_lv1": "prefab_cd_t0000_saw_0001",
    "item_collection_prop_automata_0001": "gimmick_tool_automata_cymbals_decoration_0001",
    "item_collection_prop_automata_0002": "gimmick_tool_automata_jester_decoration_0001",
    "item_collection_prop_automata_0003": "gimmick_tool_automata_jester_decoration_0002",
    "item_collection_prop_automata_0004": "gimmick_tool_automata_hammer_decoration_0001",
}
_PIC_FILLER = {"itemicon", "prefab", "gimmick", "item", "ex", "dpf", "dff", "cd", "in", "housing", "background", "tool", "prop"}


def _pic_words(name: str) -> frozenset:
    """The words that tell one piece of furniture from another, whatever their order ("01" and "0001" are one number)."""
    p = name.lower().split("_")
    return frozenset(str(int(w)) if w.isdigit() else w for i, w in enumerate(p) if w not in _PIC_FILLER or (w == "in" and i == len(p) - 1))


def icon_names(fs, T, items: list[dict], log=lambda *_: None, img_index: dict | None = None) -> dict:
    """Set item["icon"] (a texture stem) where the game has a picture; returns {stem: entry}."""
    from ..gamefs.archive import checksum
    entries = {}
    for gname in fs.group_names():  # base game and DLC packs (DLC items keep their icons in the pack)
        try:
            for e in fs.group(gname).dirs.get(_ICON_DIR, []):
                if e.name.lower().endswith(".dds") and "t9999_empty" not in e.name.lower():  # that one is a blank square
                    entries[e.name[:-4].lower()] = e
        except Exception:
            continue
    if not entries:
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
    portraits, more, by_norm, by_words, objects = {}, {}, {}, {}, None
    for gname in fs.group_names():
        for d in ("ui/texture/image/horseimage", "ui/texture/image/ridingimage"):
            try:
                for e in fs.group(gname).dirs.get(d, []):
                    portraits[re.sub(r"^cd_(mercenary_portrait|portrait_wagon)_", "", e.name[:-4].lower())] = (e.name[:-4].lower(), e)
            except Exception:
                continue
    # rides, sea animals and ships: their portrait, or the picture of the ship as an item
    for stem, e in list(entries.items()):
        if stem.startswith(("itemicon_riding_", "itemicon_animal_")):
            more[stem.removeprefix("itemicon_")] = (stem, e)
    for gname in fs.group_names():
        for d in ("ui/texture/image/portraitimage", "ui/texture/image/petthumbnail"):
            try:
                for e in fs.group(gname).dirs.get(d, []):
                    s = e.name[:-4].lower()
                    more.setdefault(re.sub(r"^cd_(mercenary_portrait|portraitimage)_(domestic_animal_)?", "", s), (s, e))
            except Exception:
                continue
    kin = {}
    for k in sorted(more):
        kin.setdefault(re.sub(r"_\d+$", "", k), more[k])
    for stem in sorted(entries):
        by_norm.setdefault(_norm(stem), stem)
        by_words.setdefault(_pic_words(stem), stem)
    prefab = {}
    for gname in fs.group_names():
        try:
            for dd, es in fs.group(gname).dirs.items():
                if dd.startswith("character/bin__/prefab"):
                    for e in es:
                        if e.name.endswith(".prefab"):
                            n = e.name[:-7].lower()
                            prefab.setdefault(checksum(n.encode()), n)
        except Exception:
            continue
    rows = {r.key: r for r in T.rows("iteminfo")}
    used, n = {}, 0
    twins: dict = {}
    for stem in sorted(entries):
        if stem.startswith("itemicon_prefab_cd_"):
            k = _piece(stem.removeprefix("itemicon_prefab_"))
            twins.setdefault(k, stem)
            if "_m0001_" in k:  # the armour of someone with a name: its number does not matter
                twins.setdefault(re.sub(r"_\d+$", "", k), stem)
    recipe_keys = sorted(k for k in (img_index or {}) if k.startswith("cd_knowledgeimage_knowledge_recipe_"))
    recipe_pre: dict = {}
    for it in items:
        if it.get("cat") == "steed":  # the portrait the stable shows, when there is one
            names = [x.lower() for x in it.pop("_names", [])]
            hit = (next((portraits[x] for x in names if x in portraits), None) or next((more[x] for x in names if x in more), None)
                   or next((kin[y] for x in names if (y := re.sub(r"(_unique)?(_index\d+|_\d+)+$", "", x)) in kin), None))
            if hit:
                it["icon"], used[hit[0]] = hit
                n += 1
            continue
        if it.get("cat") == "home":  # furniture pictures carry the item's own name
            def exact(x):
                return by_norm.get(_norm(x)) or by_norm.get(_norm(x).replace("_housing", ""))

            def loose(x):
                w = _pic_words(x)
                return by_words.get(w) or by_words.get(w - {"on"}) or by_words.get(w | {"on"}) or by_words.get(w - {"kwe"})
            r = rows.get(it["key"])
            names = [it["name"]]
            if r is not None and len(r.data) > 101:  # the object it puts in the world, and the model that object's row names
                if objects is None:
                    objects = {g.key: g for g in T.rows("gimmickinfo")}
                g = objects.get(struct.unpack_from("<I", r.data, 97)[0])
                m = g and re.search(rb"([A-Za-z0-9_]+)\.prefab", g.data)
                if m:
                    model = m.group(1).decode().lower()
                    index = re.search(r"_index\d+$", it["name"].lower())
                    if index and not model.endswith(index.group()):
                        names.append(model + index.group())
                    names.append(model)
                if g:
                    names.append(g.name)
            stem = "itemicon_" + _HOME_PIC.get(it["name"].lower(), "")
            if stem not in entries:
                stem = next((x for f in (exact, loose) for x in map(f, names) if x), None)
            if stem:
                it["icon"], used[stem] = stem, entries[stem]
                n += 1
            continue  # (a hash found by chance deeper in the row would show some other piece)
        r = rows.get(it["key"])
        if r is None:
            continue
        if it.get("slot") in ("wagon", "ship") or it["name"] in _SAME_PIC:  # parts: the row only names a blank picture
            stem = next((s for s in _part_pics(it["name"]) if s in entries), None)
            if stem:
                it["icon"], used[stem] = stem, entries[stem]
                n += 1
                continue
            stem = f"cd_knowledgeimage_knowledge_recipe_{it['name'].lower()}"
            if stem in (img_index or {}):
                it["icon"], used[stem] = stem, img_index[stem]
                n += 1
                continue
        i = r.data.find(_ICON_MARK)
        h = struct.unpack_from("<I", r.data, i + 16)[0] if 0 <= i and i + 20 <= len(r.data) else None
        stem = by_hash.get(h)
        if not stem and h in prefab:
            parts = prefab[h].split("_")
            while len(parts) > 2 and not stem:
                stem = "itemicon_prefab_" + "_".join(parts)
                stem = stem if stem in entries else None
                parts = parts[:-1]
        if not stem:  # the picture's hash further in the row (equipment prefab), skipping the type icon at 81
            d = r.data
            for o in range(0, len(d) - 3):
                if o == 81:
                    continue
                v = struct.unpack_from("<I", d, o)[0]
                if v in by_hash:
                    stem = by_hash[v]
                    break
                if v in prefab:
                    parts = prefab[v].split("_")
                    while len(parts) > 2 and not stem:
                        cand = "itemicon_prefab_" + "_".join(parts)
                        stem = cand if cand in entries else None
                        parts = parts[:-1]
                    if stem:
                        break
        if stem:
            it["icon"] = stem
            used[stem] = entries[stem]
            n += 1
            continue
        # no inventory icon: the picture of its recipe / journal entry (abyss gear, some outfits)
        if img_index:
            nm = r.name.lower()
            base = re.sub(r"_lv\d+$", "", nm)
            for c in (f"cd_knowledgeimage_knowledge_recipe_{nm}", f"cd_knowledgeimage_knowledge_recipe_{base}_lv1",
                      f"cd_knowledgeimage_knowledge_recipe_{base}", f"cd_knowledgeimage_{nm}", f"cd_knowledgeimage_knowledge_{nm}"):
                if c in img_index:
                    it["icon"] = c
                    used[c] = img_index[c]
                    n += 1
                    break
            else:  # a sibling of the same family (…_Special, other levels)
                fam = re.sub(r"_(lv\d+|special|[ivx]+)$", "", nm)
                pre = f"cd_knowledgeimage_knowledge_recipe_{fam}"
                c = recipe_pre.get(pre)
                if c is None:
                    c = recipe_pre[pre] = next((k for k in recipe_keys if k.startswith(pre)), "")
                if c:
                    it["icon"] = c
                    used[c] = img_index[c]
                    n += 1
        if not it.get("icon") and it.get("cat") == "abyss" and "itemicon_abyssgear_socket_normal_001" in entries:
            it["icon"] = "itemicon_abyssgear_socket_normal_001"  # the gem every abyss gear is shown as
            used[it["icon"]] = entries[it["icon"]]
            n += 1
        if not it.get("icon"):  # the same piece under a slightly different name, or made for another pet
            stem = ""
            for o in range(0, len(r.data) - 3):
                p = prefab.get(struct.unpack_from("<I", r.data, o)[0])
                if o != 81 and p and not p.startswith("cd_t0"):
                    stem = twins.get(_piece(p)) or twins.get(re.sub(r"_\d+$", "", _piece(p))) or ""
                    if stem:
                        break
            if stem in entries:
                it["icon"], used[stem] = stem, entries[stem]
                n += 1
            elif it["name"] in WEB_ICONS:
                it["icon"] = WEB_ICONS[it["name"]]
                n += 1
        if not it.get("icon") and len(r.data) > 85:  # last resort: the game's icon for its kind (backpack…)
            v = struct.unpack_from("<I", r.data, 81)[0]
            if v in by_hash:
                it["icon"] = by_hash[v]
                used[by_hash[v]] = entries[by_hash[v]]
                n += 1
    # siblings: "…_Cloak_II" looks like "…_Cloak", a helm like the rest of its set
    fam = {}
    for it in items:
        if it.get("icon"):
            nm = it.get("name", "").lower()
            fam.setdefault(re.sub(r"_([ivx]+|\d+)$", "", nm), it["icon"])
    for it in items:
        if it.get("icon"):
            continue
        nm = it.get("name", "").lower()
        ic = fam.get(re.sub(r"_([ivx]+|\d+)$", "", nm))
        if ic:
            it["icon"] = ic
            n += 1
    # the picture under the item's own name, then the game's sign for its kind
    kind = {"petgear": "pet_armor", "riding": "horse_armor", "backpack": "backpack", "tool": "tool", "range": "weapon_range",
            **{s: f"armor_player_{s}" for s in ("helm", "armor", "cloak", "gloves", "boots")}}
    for it in items:
        if it.get("icon") or it.get("cat") in ("steed", "home"):
            continue
        nm = it.get("name", "").lower().replace("pet_attackable", "pet_brave")  # the same amulet, under its older name
        beast = re.match(r"(alpineibex|bear|wolf|deer|warthog|camel|iguana)_", nm)
        own = [f"itemicon_cd_{nm}", f"itemicon_{nm}"] + ([k for k in sorted(entries) if k.startswith("itemicon_prefab_cd_r") and beast.group(1) in k] if beast else [])
        ic = next((s for s in own + [f"itemicon_itemgroup_equip_{kind.get(it.get('slot'), '-')}"] if s in entries), None)
        if ic:
            it["icon"], used[ic] = ic, entries[ic]
            n += 1
    log(f"Ícones: {n} de {len(items)} itens")
    return used


def write_icons(fs, used: dict, out_dir, size: int = 144) -> int:
    """Save each picture as a small WebP (only the missing ones; all of them again when the size changes)."""
    import io
    from pathlib import Path
    from PIL import Image
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    mark = out_dir / "size.txt"
    same = mark.is_file() and mark.read_text("utf-8") == str(size)
    done = 0
    for stem, e in used.items():
        f = out_dir / f"{stem}.webp"
        if same and f.is_file():
            continue
        try:
            im = Image.open(io.BytesIO(fs.read(e))).convert("RGBA")
            im.thumbnail((size, size), Image.LANCZOS)
            im.save(f, "WEBP", quality=84, method=2)
            done += 1
        except Exception:
            continue
    mark.write_text(str(size), "utf-8")
    return done
