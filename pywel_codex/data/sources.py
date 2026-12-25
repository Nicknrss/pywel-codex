"""Where things come from: faction kingdoms, knowledge sources and shops.

Everything here is read from the game's own tables:
  * faction rows carry the in-game list order (byte 4); each kingdom's ruling house opens its run,
    so a faction belongs to the last ruling house above it (the game's faction screen order).
  * dropset rows named ``Knowledge(Knowledge_X, n)`` grant knowledge X; the missions that hand
    out such a dropset are where the entry is earned.
  * characters carry their journal entry (u32 at byte 109); the map nodes whose spawn lists hold
    that character are where it lives.
  * shop rows are named ``Store_<Town>_<Type>``; the town code is matched to its map node.
"""

from __future__ import annotations

import re
import struct
from collections import defaultdict

# kingdom id -> the faction that heads its run in the game's faction list
KINGDOM_HEADS = {
    "Faction_Celeste_Hernand": "hernand",
    "Faction_Thorel_Demeniss": "demeniss",
    "Faction_Delesyia": "delesyia",
    "Faction_Pailune": "pailune",
    "Faction_Tashkalp": "crimson",
}
OCEAN_HINTS = ("Ocean", "Pirate", "Island", "Sea")

# town code in shop names -> map node it stands in
TOWN_NODES = {
    "Her": "Node_Her_HernandCastle", "Her2": "Node_Her_HernandCastle", "Cal": "Node_Cal_CalphadeCastle",
    "Kha": "Node_Her_KharonsoVillage", "Kharonso": "Node_Her_KharonsoVillage",
    "Dem": "Node_Dem_DemenissCastle", "DemEast": "Node_Dem_DemenissCastle", "DemWest": "Node_Dem_DemenissCastle",
    "DemCastle": "Node_Dem_DemenissCastle", "DemCathedral": "Node_Dem_DemenissCastle", "DemPort": "Node_Dem_GrayRockShipyard",
    "DemZoo": "Node_Dem_DemenissZoo", "Del": "Node_Del_DelesyiaCastle", "DelIns": "Node_Del_DelesyiaCastle",
    "Pai": "Node_Kwe_Pailune", "Pailun": "Node_Kwe_Pailune", "Kwe": "Node_Kwe_Pailune",
    "Bei": "Node_Kwe_BeighenVillage", "Beihen": "Node_Kwe_BeighenVillage", "Skog": "Node_Kwe_SkoghornVillage",
    "Odeck": "Node_Kwe_OdeckVillage", "Vellua": "Node_Her_VelluaVillage", "Velua": "Node_Her_VelluaVillage",
    "VelluaPort": "Node_Her_VelluaVillage", "Tar": "Node_Dem_TarivVillage", "Tariv": "Node_Dem_TarivVillage",
    "Hal": "Node_Her_HalsiusHospital", "Halsius": "Node_Her_HalsiusHospital", "Senia": "Node_Her_SeniaVillage",
    "Tash": "Node_Crim_Tashkalp", "Tom": "Node_Crim_Tashkalp", "Var": "Node_Crim_Varnia",
    "Star": "Node_Del_StarVillage", "StonewarPort": "Node_Del_StonewardPort", "Burhum": "Node_Crim_BurhumVillage",
    "Muiquun": "Node_Crim_MuiquunVillage", "Isvatu": "Node_Crim_IsvatuFortress", "Salt": "Node_Del_SaltMine",
    "Slum": "Node_Her_Slum", "Anvil": "Node_Her_FortAnvil", "Warspike": "Node_Her_FortWarspike",
    "Karin": "Node_Her_KarinQuarry", "Reven": "Node_Dem_ReventineMonastery", "Crim": "Node_Crimson_Desert_Witch",
}
# shop types worth listing, in display order (the rest are quest/one-off counters)
SHOP_TYPES = ["Tavern", "Stable", "Harness", "General", "Grocery", "Equipment", "Blacksmith", "Leather", "Butcher",
              "Costume", "Dye", "Furniture", "Wagon", "Bank", "Church", "Witch", "BlackMarket", "Fishing", "Ore",
              "ContactOffice", "Contribution", "RoyalSupply"]
_SHOP_ALIAS = {"Dye_00": "Dye", "1_Fishing": "Fishing"}


_EMPTY_STR = 0xEAC5E173  # hash of the empty string: the tab's (unused) second title


def faction_tabs(fac_rows: dict, rows, quests: dict, knowledge: dict, dlc_cards: set) -> None:
    """The tabs the game shows inside a faction (the Greymanes: Scattered Embers, Sunrise Lands,
    Greymane missions and the DLC's Charting the Unknown). A faction row stores them as
    count, then per tab: title knowledge key, empty string hash, quest count, quest keys.
    A faction with tabs lists exactly those quests, as the game does."""
    for r in rows:
        f = fac_rows.get(r.key)
        if f is None:
            continue
        d = r.data
        for o in range(0, min(len(d) - 4, 400)):
            n = struct.unpack_from("<I", d, o)[0]
            if not 1 <= n <= 40:
                continue
            p, tabs = o + 4, []
            for _ in range(n):
                if p + 12 > len(d):
                    break
                tk, mk, cnt = struct.unpack_from("<III", d, p)
                if mk != _EMPTY_STR or cnt > 300 or p + 12 + 4 * cnt > len(d):
                    break
                qs = list(struct.unpack_from(f"<{cnt}I", d, p + 12))
                if any(q not in quests for q in qs):
                    break
                kn = knowledge.get(tk) or {}
                tabs.append({"key": tk, "title": kn.get("title") or "", "desc": kn.get("desc") or "",
                             "quests": qs, "dlc": tk in dlc_cards})
                p += 12 + 4 * cnt
            else:
                if tabs and any(t["quests"] for t in tabs):
                    f["tabs"] = tabs
                    f["quests"] = [q for t in tabs for q in t["quests"]]
                    break


def faction_meta(fac_rows: dict, rows) -> None:
    """Add order, kingdom and kind to each faction (in place)."""
    ordered = sorted((r for r in rows if r.key in fac_rows and len(r.data) > 4), key=lambda r: r.data[4])
    kingdom = None
    for r in ordered:
        f = fac_rows[r.key]
        f["order"] = r.data[4]
        name = r.name
        if name == "Faction_Graymane":
            f["kingdom"] = "graymane"
        elif name in KINGDOM_HEADS:
            kingdom = KINGDOM_HEADS[name]
            f["kingdom"] = kingdom
        elif name.startswith("Faction_Empty") or name == "Faction_Abyss" or r.data[4] >= 128:
            f["kingdom"] = "ocean" if any(h in name for h in OCEAN_HINTS) else "other"
        else:
            f["kingdom"] = "ocean" if any(h in name for h in OCEAN_HINTS) else (kingdom or "other")
        if "Crimson_Desert" in name or name.startswith("Faction_Crim_"):  # listed after the free factions in the game's order
            f["kingdom"] = "crimson"
        f["kind"] = next((k.lower() for k in ("Daily", "Request", "Situation") if name.endswith("_" + k)), "house")
    for k, f in fac_rows.items():
        f.setdefault("order", 999)
        f.setdefault("kingdom", "other")
        f.setdefault("kind", "house")


def _u32s(d: bytes):
    """Every u32 in a row, at every byte alignment."""
    for a in range(4):
        n = (len(d) - a) // 4
        if n > 0:
            yield from struct.unpack_from(f"<{n}I", d, a)


# a reward in a mission row: the dropset's key, two zeros, two empty strings, then -1
_REWARD = re.compile(rb"(....)\0{8}(?:\x73\xe1\xc5\xea){2}\xff{4}", re.S)


def rewards(d: bytes) -> list[int]:
    """The dropsets a mission row hands out. (Any other number in it can look like a dropset's key:
    conditions, stages and missions count from the same start.)"""
    return list(dict.fromkeys(k for m in _REWARD.finditer(d) if (k := struct.unpack("<I", m.group(1))[0])))


def knowledge_sources(T, knowledge: dict, missions: dict, nodes: list, log=lambda *_: None) -> None:
    """Add 'src' (missions that grant it) and 'at' (map nodes where it lives) to knowledge entries."""
    know_by_name = {v["name"]: k for k, v in knowledge.items()}
    rx = re.compile(r"^Knowledge\((Knowledge_\w+)")
    drop_to_know = {}
    for r in T.rows("dropsetinfo"):
        m = rx.match(r.name)
        if m and m.group(1) in know_by_name:
            drop_to_know[r.key] = know_by_name[m.group(1)]
    # rewards: a mission row that names such a dropset (skip its own key at byte 0)
    src = defaultdict(list)
    for r in T.rows("missioninfo"):
        if r.key not in missions:
            continue
        seen = set()
        for v in rewards(r.data):
            k = drop_to_know.get(v)
            if k is not None and k not in seen:
                seen.add(k)
                src[k].append(r.key)
    for k, ms in src.items():
        knowledge[k]["src"] = ms[:6]

    # characters -> journal entry -> the nodes that spawn them
    char_know = {}
    for r in T.rows("characterinfo"):
        if r.key > 100000 and len(r.data) > 113:
            v = struct.unpack_from("<I", r.data, 109)[0]
            if v in knowledge:
                char_know[r.key] = v
    node_keys = {n["key"] for n in nodes}
    at = defaultdict(set)
    for r in T.rows("factionnodespawninfo"):
        if r.key not in node_keys:
            continue
        for v in _u32s(r.data):
            k = char_know.get(v)
            if k is not None:
                at[k].add(r.key)
    for k, ns in at.items():
        knowledge[k]["at"] = sorted(ns)[:12]
    # a place's own journal entry lives where the place is
    for n in nodes:
        if n.get("knowledge") in knowledge:
            knowledge[n["knowledge"]].setdefault("at", [n["key"]])
    log(f"Origens: {len(src)} por missão, {len(at)} por local")


def shops(T, nodes: list) -> list[dict]:
    """Shops the player can visit, by type and town."""
    node_by_name = {n["name"]: n for n in nodes}
    out = []
    seen = set()
    for r in T.rows("storeinfo"):
        p = r.name.split("_")
        if len(p) < 3 or p[0] != "Store":
            continue
        town, typ = p[1], "_".join(p[2:])
        typ = _SHOP_ALIAS.get(typ, typ)
        if typ not in SHOP_TYPES:
            continue
        nd = node_by_name.get(TOWN_NODES.get(town, ""))
        if not nd or (typ, nd["key"]) in seen:
            continue
        seen.add((typ, nd["key"]))
        out.append({"key": r.key, "name": r.name, "type": typ, "node": nd["key"]})
    out.sort(key=lambda s: (SHOP_TYPES.index(s["type"]), s["node"]))
    return out


def dye_colors(T, knowledge: dict, log=lambda *_: None) -> None:
    """The real colour of each dye (k["sw"]: a few hex swatches, dark to light as the game shows them).
    dyecolorgroupinfo lists every shade as BGRA bytes followed by 01 01 03 24 00 and the key of the
    journal entry that unlocks it."""
    import struct
    from collections import defaultdict
    by = defaultdict(list)
    try:
        rows = T.rows("dyecolorgroupinfo")
    except Exception:
        return
    for r in rows:
        d = r.data
        for o in range(9, len(d) - 3):
            if d[o - 5:o - 1] != b"\x01\x01\x03\x24":
                continue
            v = struct.unpack_from("<I", d, o)[0]
            k = knowledge.get(v)
            if k is not None:
                b, g, rr = d[o - 9], d[o - 8], d[o - 7]
                by[v].append(f"#{rr:02x}{g:02x}{b:02x}")
    for v, cs in by.items():
        n = len(cs)
        pick = [cs[0], cs[n // 2], cs[-1]] if n >= 3 else cs
        knowledge[v]["sw"] = list(dict.fromkeys(pick))
        knowledge[v]["color"] = cs[n // 2]
    log(f"Cores das tintas: {len(by)}")
