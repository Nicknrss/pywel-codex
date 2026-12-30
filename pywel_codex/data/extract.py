"""Build the tracker's catalog from the player's own game install.

Nothing extracted here is shipped with Pywel Codex: the catalog is produced on
the user's machine, cached under the app data folder and rebuilt when the
game is patched. Row-layout knowledge (offsets below) was reverse-engineered
for this project and is checked by tests against the live install.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import struct
import time
from collections import defaultdict
from pathlib import Path

from ..gamefs.archive import GameFS, checksum
from ..gamefs.tables import GAME_LANG, Strings, Tables
from . import points as points_mod
from . import steploc as steploc_mod
from . import images as images_mod
from . import sources as sources_mod
from . import items as items_mod

# place kind from the node's internal name (first match wins)
NODE_KINDS = [
    ("castle", ("Castle", "Fort", "Fortress", "Citadel", "Palace", "Keep")),
    ("city", ("Town", "City", "Capital")),
    ("village", ("Village", "Hamlet", "Settlement")),
    ("camp", ("Camp", "Hideout", "Base", "Nest")),
    ("tower", ("Tower", "Watchtower", "Beacon", "Watch", "Spire")),
    ("ruins", ("Ruins", "Ruin", "Tomb", "Temple", "Sanctum", "Altar", "Shrine", "Chapel")),
    ("cave", ("Cave", "Cavern", "Hollow", "Mine", "Quarry", "Sinkhole")),
    ("farm", ("Farm", "Ranch", "Manor", "Orchard", "Vineyard", "Cabin", "House")),
    ("port", ("Port", "Dock", "Harbor", "Harbour", "Shipyard", "Shipwreck", "Fishing")),
    ("outpost", ("Outpost", "Post", "Gate", "Station", "Bridge", "Checkpoint")),
    ("trade", ("Market", "Trade", "Shop", "Inn", "Tavern", "Workshop", "Factory", "Forge", "Smith")),
]


# what the game's own (English) description calls a place, first sentence: "The city that serves
# as the capital…", "A fortress in the capital of…". It wins over the internal name, which for
# the big settlements is just the place's name (Node_Kwe_Pailune).
_DESC_KIND = re.compile(r"^(?:A|An|The)\s+(?:[\w'\u2019-]+\s+){0,3}?(city|capital|village|fortress|fort|citadel|stronghold)\b", re.I)
_DESC_KINDS = {"city": "city", "capital": "city", "village": "village",
               "fortress": "castle", "fort": "castle", "citadel": "castle", "stronghold": "castle"}


def node_kind(name: str, desc: str = "") -> str:
    by_name = _name_kind(name)
    m = _DESC_KIND.match(desc or "")
    if m and by_name not in ("castle", "ruins"):
        k = _DESC_KINDS[m.group(1).lower()]
        if k == "castle" and "bandit" in desc.lower()[:120]:
            return "camp"
        return k
    if by_name == "city" and "ruin" in name.lower():
        return "ruins"
    return by_name


def _name_kind(name: str) -> str:
    words = re.findall(r"[A-Z][a-z]+", name.split("_", 2)[-1] if name.count("_") >= 2 else name)
    for kind, keys in NODE_KINDS:
        if any(w in keys for w in words):
            return kind
    return "place"

CATALOG_VERSION = 27
# additions older apps can ignore: the website's data keeps the version above, so apps that take the
# guide from there go on working; an app that has the game reads it again when this changes
CATALOG_REV = 12
# the story DLC: one chapter for each of the three heroes
ENDLESS_MISSIONS = {"Mission_GreymaneCamp_Contents_RescueRefugees"}
DLC_STORY = ("Quest_MapmakerStory_Kliff", "Quest_PoliticianStory_Damian", "Quest_EngineerStory_Oongka")
SENTINEL = 0xEAC5E173
META_PREFIXES = ("Quest_Node_", "Shop_", "Func_", "ReBlockading_", "Contents_MiniGame_", "Contents_Bounty", "Quest_Faction_")

# PALOC namespaces: text id = (jenkins(internal name) << 32) | namespace
NS_QUEST = 0x100
NS_MISSION = 0x101
NS_STAGE_DESC = 0x102
NS_KNOW_TITLE = 0x490
NS_KNOW_DESC = 0x491
NS_KNOW_TITLE2 = 0x49D
NS_KNOW_DESC2 = 0x49E
NS_GROUP_TITLE = 0x92
NS_GROUP_DESC = 0x93

_TOKEN = re.compile(r"\{StaticInfo:[^#}]*#([^}]*)\}|\{[^}]*\}")


def clean(text: str) -> str:
    """Resolve the game's inline tokens to plain text."""
    if not text:
        return ""
    text = _TOKEN.sub(lambda m: m.group(1) or "", text)
    text = text.replace("<br/>", "\n").replace("<br>", "\n")
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def _f3(d: bytes, off: int):
    if off + 12 > len(d):
        return None
    if struct.unpack_from("<I", d, off)[0] == SENTINEL:
        return None
    x, y, z = struct.unpack_from("<3f", d, off)
    if not all(map(math.isfinite, (x, y, z))):
        return None
    if abs(x) > 40000 or abs(z) > 40000 or abs(y) > 10000 or (abs(x) < 1 and abs(z) < 1):
        return None
    return [round(x, 1), round(y, 1), round(z, 1)]


def _key_list(d: bytes, keys: set[int], min_off: int = 0):
    """Longest run `u32 count, count x u32` whose values are all in ``keys``."""
    best = None
    for o in range(min_off, len(d) - 8):
        n = struct.unpack_from("<I", d, o)[0]
        if 1 <= n <= 5000 and o + 4 + 4 * n <= len(d):
            vals = struct.unpack_from(f"<{n}I", d, o + 4)
            if all(v in keys for v in vals) and (best is None or n > len(best)):
                best = list(vals)
    return best or []


def fingerprint(game_dir: Path) -> str:
    """Which game version (and which reader) a catalog comes from; no pack is opened for it."""
    h = hashlib.sha1()
    for name in ("meta/0.papgt", "0008/0.pamt", "0012/0.pamt", "0015/0.pamt"):
        p = Path(game_dir) / name
        if p.is_file():
            st = p.stat()
            h.update(f"{name}:{st.st_size}:{int(st.st_mtime)}".encode())
    h.update(f"{CATALOG_VERSION}.{CATALOG_REV}".encode())
    return h.hexdigest()[:16]


class Extractor:
    scan_cache = None
    def __init__(self, game_dir: str | Path, locale: str = "pt-BR", log=print):
        self.game_dir = Path(game_dir)
        self.locale = locale
        self.log = log
        self.fs = GameFS(self.game_dir)
        self.tables = Tables(self.fs)

    def fingerprint(self) -> str:
        return fingerprint(self.game_dir)

    # -- build ---------------------------------------------------------------
    def build(self) -> dict:
        t0 = time.time()
        lang = GAME_LANG.get(self.locale, "eng")
        self.log(f"Lendo textos do jogo ({lang})…")
        S = Strings(self.fs, lang)
        if not S.map and lang != "eng":
            S = Strings(self.fs, "eng")
        smap = S.map
        # place kinds are read from the English descriptions, whatever the UI language
        emap = smap if lang == "eng" else (Strings(self.fs, "eng").map or smap)

        def txt(name: str, ns: int) -> str:
            return clean(smap.get((checksum(name.encode()) << 32) | ns, ""))

        T = self.tables
        self.log("Lendo tabelas de missões…")
        q_rows = T.rows("questinfo")
        m_rows = T.rows("missioninfo")
        s_rows = T.rows("stageinfo")
        g_rows = T.rows("questgroupinfo")

        chapters = []
        for r in g_rows:
            chapters.append({"key": r.key, "name": r.name, "title": txt(r.name, NS_QUEST) or txt(r.name, NS_MISSION)})

        fac_rows = {}
        f_rows = T.rows("faction")
        for r in f_rows:
            kn = "Knowledge_" + r.name
            ft = txt(kn, NS_KNOW_TITLE) or txt(kn, NS_KNOW_TITLE2)
            if not ft:  # Faction_SamoraIsland_Ocean: its journal entry drops the sea's name
                alt = re.sub(r"_(Ocean|Hernand|Demeniss|Delesyia|Pailune|Crimson)$", "", kn)
                if alt != kn and (txt(alt, NS_KNOW_TITLE) or txt(alt, NS_KNOW_TITLE2)):
                    kn, ft = alt, txt(alt, NS_KNOW_TITLE) or txt(alt, NS_KNOW_TITLE2)
            fac_rows[r.key] = {"key": r.key, "name": r.name, "title": ft,
                               "desc": txt(kn, NS_KNOW_DESC) or txt(kn, NS_KNOW_DESC2),
                               "quests": []}

        quests = {}
        for r in q_rows:
            grp = struct.unpack_from("<H", r.data, 23)[0] if len(r.data) > 25 else 0
            fac = struct.unpack_from("<I", r.data, 29)[0] if len(r.data) > 33 else 0
            quests[r.key] = {
                "key": r.key, "name": r.name, "title": txt(r.name, NS_QUEST),
                "subtitle": txt(r.name, NS_MISSION), "desc": txt(r.name, NS_STAGE_DESC),
                "group": grp, "faction": fac if fac in fac_rows else None, "missions": [],
            }

        missions = {}
        order = 0
        for r in m_rows:
            qk = struct.unpack_from("<I", r.data, 41)[0] if len(r.data) > 45 else 0
            pos = None
            missions[r.key] = {
                "key": r.key, "name": r.name, "title": txt(r.name, NS_MISSION),
                "desc": txt(r.name, NS_STAGE_DESC), "quest": qk, "order": order,
                "parent": None, "steps": [], "pos": pos,
            }
            order += 1
        by_name = {m["name"]: k for k, m in missions.items()}
        for k, m in missions.items():
            base = re.sub(r"_\d+$", "", m["name"])
            if base != m["name"] and base in by_name:
                m["parent"] = by_name[base]
                missions[by_name[base]]["steps"].append(k)
            elif m["quest"] in quests:
                quests[m["quest"]]["missions"].append(k)

        self.log("Lendo objetivos e posições…")
        # "Get the sealed abyss artifact" steps name the artifact item (a condition ItemKey(...));
        # the artifact is a placed object, so the step gets that exact spot.
        try:
            art_items = {r.key: r.name for r in T.rows("iteminfo") if r.name.startswith("Sealed_Abyss_Artifact")}
            art_pos = points_mod.placed_items(self.fs, r"^challenge_sealed_artifact_", set(art_items))
            by_item = {n: art_pos[k] for k, n in art_items.items() if k in art_pos}
            cond_item = {}
            for r in T.rows("conditioninfo"):
                mm = re.match(r"ItemKey\((Sealed_Abyss_Artifact_\w+)\)", r.name)
                if mm and mm.group(1) in by_item:
                    cond_item[r.key] = mm.group(1)
            n_art = 0
            for r in m_rows:
                if r.key not in missions or not r.name.startswith("Challenge_SealedArtifact_"):
                    continue  # (abyss ruins name the artifact as their reward, not as a place)
                d = r.data
                for o in range(0, len(d) - 3):
                    v = struct.unpack_from("<I", d, o)[0]
                    if v in cond_item:
                        ap = [round(c, 1) for c in by_item[cond_item[v]]]
                        missions[r.key]["pos"] = ap
                        par = missions[r.key]["parent"]
                        if par in missions:  # the challenge entry points at its artifact, not at the region
                            missions[par]["pos"] = ap
                        n_art += 1
                        break
            self.log(f"Artefatos selados: {len(by_item)} no mapa, {n_art} etapas localizadas")
        except Exception as e:  # never block the catalog on this
            self.log(f"Artefatos selados: {e}")
        # missions the game never closes (refugees keep coming): shown as endless, not counted
        for m in missions.values():
            if m["name"] in ENDLESS_MISSIONS:
                m["endless"] = True
        # a mission without its own position inherits its first located step
        for m in missions.values():
            if not m["pos"]:
                for s in m["steps"]:
                    if missions[s]["pos"]:
                        m["pos"] = missions[s]["pos"]
                        break

        self.log("Lendo conhecimento (diário)…")
        k_rows = T.rows("knowledgeinfo")
        kg_rows = T.rows("knowledgegroupinfo")
        knowledge = {}
        for r in k_rows:
            title = txt(r.name, NS_KNOW_TITLE) or txt(r.name, NS_KNOW_TITLE2)
            desc = txt(r.name, NS_KNOW_DESC) or txt(r.name, NS_KNOW_DESC2)
            knowledge[r.key] = {"key": r.key, "name": r.name, "title": title, "desc": desc, "group": None}
        kkeys = set(knowledge)
        groups = {}
        for r in kg_rows:
            parent = struct.unpack_from("<I", r.data, 21)[0] if len(r.data) > 25 else 0
            items = _key_list(r.data, kkeys, 40)
            groups[r.key] = {
                "key": r.key, "name": r.name,
                "title": clean(smap.get((r.key << 32) | NS_GROUP_TITLE, "")),
                "desc": clean(smap.get((r.key << 32) | NS_GROUP_DESC, "")),
                "parent": parent, "items": items, "children": [],
            }
            for kk in items:
                if knowledge[kk]["group"] is None:
                    knowledge[kk]["group"] = r.key
        for g in groups.values():
            if g["parent"] in groups and g["parent"] != g["key"]:
                groups[g["parent"]]["children"].append(g["key"])

        self.log("Lendo locais do mapa…")
        know_by_name = {v["name"]: k for k, v in knowledge.items()}
        for q in quests.values():
            if q["faction"]:
                fac_rows[q["faction"]]["quests"].append(q["key"])
        nodes = []
        for r in T.rows("factionnode"):
            p = None
            for off in (64, 52, 417):
                p = _f3(r.data, off)
                if p:
                    break
            title = txt("Knowledge_" + r.name, NS_KNOW_TITLE)
            kn = know_by_name.get("Knowledge_" + r.name) if title else None
            if p:
                nodes.append({"key": r.key, "name": r.name, "title": title, "pos": p, "knowledge": kn, "kind": node_kind(r.name, emap.get((checksum(("Knowledge_" + r.name).encode()) << 32) | NS_KNOW_DESC, "")),
                              "area": r.name.split("_")[1] if r.name.count("_") >= 2 else ""})

        self.log("Lendo origens (recompensas, personagens, lojas)…")
        sources_mod.faction_meta(fac_rows, f_rows)
        sources_mod.faction_tabs(fac_rows, f_rows, quests, knowledge, T.dlc_new.get("knowledgeinfo", set()))
        sources_mod.knowledge_sources(T, knowledge, missions, nodes, log=self.log)
        sources_mod.dye_colors(T, knowledge, log=self.log)
        # where each step happens, from its objectives (stage, level, journal entry, minigame venue, node)
        try:
            items_by_name = {r.name: (r.key, txt(r.name, 0x70)) for r in T.rows("iteminfo")}
            steploc_mod.resolve(self.fs, T, missions, quests, nodes, knowledge, items_by_name, s_rows,
                                lambda name: clean(emap.get((checksum(name.encode()) << 32) | NS_MISSION, "")),
                                lambda name: clean(emap.get((checksum(("Knowledge_" + name).encode()) << 32) | NS_KNOW_TITLE, "")), log=self.log)
            for m in missions.values():
                if not m["pos"]:
                    for st in m["steps"]:
                        if missions[st]["pos"]:
                            m["pos"] = missions[st]["pos"]
                            break
        except Exception as e:  # never block the catalog on hints
            self.log(f"Locais das etapas indisponíveis: {e}")
        try:  # what must be done first
            steploc_mod.prerequisites(T, quests, missions, log=self.log)
        except Exception as e:
            self.log(f"Pré-requisitos indisponíveis: {e}")
        try:  # where the mini-games are played
            steploc_mod.minigame_where(quests, missions, nodes, log=self.log)
        except Exception as e:
            self.log(f"Locais dos minijogos indisponíveis: {e}")
        shops = sources_mod.shops(T, nodes)
        self.log("Lendo itens e equipamentos…")
        try:
            itemdb = items_mod.extract(T, smap, clean, missions, knowledge, log=self.log, emap=emap, nodes=nodes)
            try:
                self.img_index = images_mod.index(self.fs)
            except Exception:
                self.img_index = {}
            self.item_icons = items_mod.icon_names(self.fs, T, itemdb["items"], log=self.log, img_index=self.img_index)
        except Exception as e:  # never block the catalog on the item database
            self.log(f"Itens indisponíveis: {e}")
            itemdb = {"items": [], "itemSets": {}, "stats": {}}

        gates = []
        for r in T.rows("gimmickgateinfo"):
            p = _f3(r.data, 9)
            if p:
                gates.append({"key": r.key, "name": r.name, "pos": p})

        # where each quest happens: its own objective markers, else the map node it is named after
        node_by_name = {n["name"]: n for n in nodes}

        self.log("Lendo regiões…")
        regions = {}
        rx_sid = re.compile(rb"([\x05-\x14])\x00\x00\x00(\d{5,20})")
        for r in T.rows("regioninfo"):
            d = r.data
            if len(d) < 20:
                continue
            m = rx_sid.search(d[:96])
            sid = int(m.group(2)) if m and len(m.group(2)) == m.group(1)[0] else None
            regions[r.key] = {"key": r.key, "name": r.name, "level": d[11], "parent": struct.unpack_from("<H", d, 17)[0],
                              "title": clean(smap.get(sid, "")) if sid else ""}
        reg_by_name = {v["name"].lower(): k for k, v in regions.items()}
        for n in nodes:
            rk = reg_by_name.get(("Region_" + n["name"]).lower())
            n["region"] = rk

        self.log("Lendo pontos do mapa…")
        try:
            pts = points_mod.extract(self.fs, log=lambda *_: None, cache=self.scan_cache)
        except Exception as e:  # never block the catalog on map extras
            self.log(f"Pontos indisponíveis: {e}")
            pts = {}
        # wanted posters: each criminal where its route runs (the 3 level gimmicks were a small subset)
        try:
            wl = points_mod.wanted(self.fs, s_rows, missions)
            if wl:
                pts["wanted"] = wl
                for p in wl:  # the notice names a kingdom, not where its criminal is
                    m = missions[p["mission"]]
                    if m.get("posFrom") in ("name", "cond", "step", None):
                        m["pos"], m["posFrom"] = list(p["pos"]), "point"
                        m.get("loc", {}).pop("at", None)
        except Exception as e:
            self.log(f"Procurados indisponíveis: {e}")
        # tie puzzle/challenge points to their challenge mission: real name + done state
        mis_by_name = {m["name"].lower(): m for m in missions.values()}

        def link(src: str, cid: str):
            if cid == "hidden_place":
                return mis_by_name.get(src)
            if cid == "ancient_ruins":
                mm = re.match(r"puzzle_([a-z_]+)_(\d+)_standstone", src)
                return mm and mis_by_name.get(f"challenge_standstone_puzzle_{mm.group(1)}_{mm.group(2)}")
            if cid == "sanctum":
                mm = re.match(r"(shadowtemple_\d+)", src)
                return mm and mis_by_name.get(mm.group(1))
            if cid == "maze":
                mm = re.match(r"puzzle_maze_(\d+)", src)
                return mm and next((m for n, m in mis_by_name.items() if n.startswith(f"maze_{mm.group(1)}")), None)
            # an Abyss nexus level file is named like its challenge part: abyssruins_her_0007 is
            # Challenge_AbyssRuins_Her_0007 (checked against saves: every finished part has its file)
            if cid == "abyss_ruins":
                mm = re.match(r"abyssruins_([a-z]+)_(\d+)(_dlc\d+)?$", src)
                if mm:
                    base = f"challenge_abyssruins_{mm.group(1)}_{mm.group(2)}"
                    return mis_by_name.get(base + (mm.group(3) or "")) or mis_by_name.get(base)
            if cid == "abyss_island":
                mm = re.match(r"abyssisland_(\d+)_phase", src)
                return mm and mis_by_name.get(f"challenge_abyssruins_abyssisland_{mm.group(1)}")
            if cid == "bell":  # the level of each bell is named like the mission that rings it
                return mis_by_name.get(src.replace("scholastoneinstitute", "scholastone"))
            if cid == "constellation":  # the observation spot is the challenge part's own stage
                return next((m for m in missions.values() if m["name"].startswith("Challenge_Anamorphic_") and not m.get("parent")
                             and m.get("pos") and abs(m["pos"][0] - p["pos"][0]) < 30 and abs(m["pos"][2] - p["pos"][2]) < 30), None)
            return None

        for cid, lst in pts.items():
            for p in lst:
                m = link(p["src"], cid)
                if m:
                    p["mission"] = m["key"]
                    p["quest"] = m["quest"]
                    if m["title"]:
                        p["title"] = m["title"]
                    # the placed object is the exact spot (not when the level has its own local frame)
                    if cid in ("abyss_ruins", "abyss_island", "constellation", "bell") and not (abs(p["pos"][0]) < 1500 and abs(p["pos"][2]) < 1500):
                        m["pos"] = list(p["pos"])
                        m["posFrom"] = "point"
                        if cid == "bell":  # its name starts with the village of the quest, not where the bell is
                            m.get("loc", {}).pop("at", None)
                    elif not (abs(p["pos"][0]) < 1500 and abs(p["pos"][2]) < 1500) and (not m["pos"] or m.get("posFrom") == "name"):
                        m["pos"], m["posFrom"] = list(p["pos"]), "point"  # a puzzle or hidden place: where it stands
                        m.get("loc", {}).pop("at", None)
        # islands of the Abyss that older versions left out and no challenge names: parts of the story or never used
        if pts.get("abyss_island"):
            pts["abyss_island"] = [p for p in pts["abyss_island"] if p.get("mission") or not p.get("late")]
        for lst in pts.values():
            for p in lst:
                p.pop("late", None)
        # Abyss nexus parts with no nexus anywhere in the world are spare rows of the game's table
        # (no save has ever finished one): kept, but marked so they don't count
        nx_q = next((q for q in quests.values() if q["name"] == "Challenge_Abyssruins"), None)
        if nx_q and pts.get("abyss_ruins"):
            placed = {p["mission"] for c in ("abyss_ruins", "abyss_island") for p in pts.get(c, []) if p.get("mission")}
            spare = 0
            for mk in nx_q["missions"]:
                m = missions.get(mk)
                if m and mk not in placed and not re.search(r"_(Housing|HyperSpace|BossRush)", m["name"]):  # camp / interior nexuses: real, no map spot
                    m["spare"] = True
                    m["pos"] = None
                    spare += 1
            self.log(f"Nexos do Abismo: {len(placed)} no mundo, {spare} vagas sem nexo")

        # interior levels use local coordinates: put them at the entrance place of the same name, or drop them
        node_by_title = {}
        for n in nodes:
            if n.get("title"):
                node_by_title.setdefault(n["title"], n["pos"])
        for cid in list(pts):
            keep = []
            for p in pts[cid]:
                local = abs(p["pos"][0]) < 1500 and abs(p["pos"][2]) < 1500
                if local or cid == "sanctum":
                    np_ = node_by_title.get(p.get("title"))
                    if np_:
                        p["pos"] = list(np_)
                        local = False
                if not local:
                    keep.append(p)
            pts[cid] = keep

        # name the expansion's islands after their regions
        pending_islands = []
        for p in pts.get("island", []):
            m = re.match(r"construction_([a-z]+)island", p["src"])
            if m:
                want = m.group(1) + "island"
                rk = next((k for k, v in regions.items() if want in v["name"].lower().replace("_", "")), None)
                if rk and regions[rk]["title"]:
                    p["title"] = regions[rk]["title"]
                    continue
                pending_islands.append((p, m.group(1)))
        if pending_islands:
            # island names: find "<Name> Island" in the English text, show it in the user's language
            emap = smap if lang == "eng" else Strings(self.fs, "eng").map
            by_token = {}
            for tid, txt_ in emap.items():
                if (tid & 0xFFFF) in (0x490, 0x890) and txt_.endswith(" Island"):
                    by_token.setdefault(txt_[:-7].lower().replace(" ", "").replace("-", ""), tid)
            for p, token in pending_islands:
                tid = by_token.get(token)
                if tid:
                    p["title"] = clean(smap.get(tid, "")) or clean(emap[tid])
        for q in quests.values():
            pos = None
            for mk in q["missions"]:
                m = missions.get(mk)
                if not m:
                    continue
                pos = m["pos"] or next((missions[s]["pos"] for s in m["steps"] if s in missions and missions[s]["pos"]), None)
                if pos:
                    break
            if not pos and q["name"].startswith("Quest_Node_"):
                parts = q["name"][len("Quest_"):].split("_")
                for n in range(len(parts), 2, -1):
                    nd = node_by_name.get("_".join(parts[:n]))
                    if nd:
                        pos = nd["pos"]
                        q["node"] = nd["key"]
                        break
            q["pos"] = pos
            # state holders the game keeps per place/shop/system: no objectives, never "done"
            q["meta"] = not q["missions"] and q["name"].startswith(META_PREFIXES)
            # the game's own bookkeeping quests (Func_GameplayVariable: "test" flags for the ship chests)
            # and placeholders titled "???": not quests a player does
            if q["name"].startswith(("Func_", "Quest_Epilogue_Abyss")) or (q.get("title") or "").strip() in ("???", ".", "?"):
                q["meta"] = True
            if q["name"] in DLC_STORY:
                q["dlc"] = True
            elif q["key"] in T.dlc_new.get("questinfo", ()):
                q["dlcPack"] = True  # added by the installed DLC (Charting the Unknown)

        cat = {
            "version": CATALOG_VERSION,
            "rev": CATALOG_REV,
            "fingerprint": self.fingerprint(),
            "locale": self.locale,
            "built": int(time.time()),
            "chapters": chapters,
            "quests": quests,
            "missions": missions,
            "knowledge": knowledge,
            "knowledgeGroups": groups,
            "nodes": nodes,
            "gates": gates,
            "factions": [f for f in fac_rows.values() if f["quests"]],
            "regions": regions,
            "gimmickTypes": {r.key: r.name for r in T.rows("levelgimmicksceneobjectinfo")},
            "points": pts,
            "pointTypes": points_mod.gimmick_types(),
            "shops": shops,
            **itemdb,
        }
        try:
            cat["honorary"] = items_mod.honorary(
                T, smap, clean, knowledge, nodes, quests,
                lambda name: clean(emap.get((checksum(name.encode()) << 32) | NS_KNOW_TITLE, "")),
                lambda name: clean(emap.get((checksum(name.encode()) << 32) | NS_KNOW_DESC, "") or emap.get((checksum(name.encode()) << 32) | NS_KNOW_DESC2, "")), missions,
                lambda name: txt(name, NS_KNOW_TITLE))
        except Exception as e:
            self.log(f"Jubas Cinzentas Honorários indisponíveis: {e}")
        try:  # the game's pictures for cards (factions, tabs, quests, challenges, journal)
            self.img_index = getattr(self, "img_index", None) or images_mod.index(self.fs)
            self.images_used = images_mod.assign(self.img_index, cat)
            self.log(f"Imagens: {len(self.images_used)}")
        except Exception as e:
            self.log(f"Imagens indisponíveis: {e}")
        self.log(f"Catálogo pronto em {time.time() - t0:.1f}s")
        return cat


def build_catalog(game_dir: Path, locale: str, out: Path, log=print) -> dict:
    ex = Extractor(game_dir, locale, log)
    out.parent.mkdir(parents=True, exist_ok=True)
    ex.scan_cache = out.parent / "levelscan.json"  # chests per level file: only changed files are read again
    cat = ex.build()
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(cat, ensure_ascii=False, separators=(",", ":")), "utf-8")
    tmp.replace(out)
    try:  # item pictures, shared by every language
        items_mod.write_icons(ex.fs, getattr(ex, "item_icons", {}) or {}, out.parent / "itemicons")
    except Exception as e:
        log(f"Ícones dos itens indisponíveis: {e}")
    try:  # card pictures, shared by every language
        if getattr(ex, "images_used", None):
            images_mod.write(ex.fs, ex.img_index, ex.images_used, out.parent / images_mod.CACHE)
    except Exception as e:
        log(f"Imagens indisponíveis: {e}")
    return cat
