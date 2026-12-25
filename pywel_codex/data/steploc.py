"""Where each quest step happens, from the step's own objective conditions.

Most steps have no position of their own in the game tables. Their objectives, though, are
condition expressions ("StageKey(X)", "LevelName(Y)", "KnowledgeKey(Knowledge_Z)",
"MiniGameKey(HorseRace)", "QuestGaugeKey(QuestGauge_Node)", "RegionKey(Region_Node)"…) and
those name things that do have a place: a stage with a position, a level file full of placed
objects, a journal entry tied to map places, a minigame venue, a map node. A step row keeps its
objective condition keys after its header; the condition table shares its key range with
missions, so only expressions that point at something placeable are taken.
"""

from __future__ import annotations

import re
import struct

import numpy as np

from .. import gentle
from . import points as points_mod
from .markers import MARKERS
from .whereabouts import ANIMALS, WHERE

_RX = {
    "stage": re.compile(r"(?:StageKey|CompleteStage)\((\w+)\)"),
    "level": re.compile(r"LevelName\((\w+)\)"),
    "know": re.compile(r"(?:KnowledgeKey|CheckKnowledge)\((\w+)\)"),
    "mini": re.compile(r"MiniGameKey\((\w+)\)"),
    "gauge": re.compile(r"QuestGauge(?:Key|Percent)\(QuestGauge_(?:Reoccupation_|Reconstruction_)?(?:Node_)?(\w+?)\)"),
    "region": re.compile(r"(?:RegionKey|IsInRegion)\((?:Region_)?(?:Node_)?(\w+?)\)"),
    "char": re.compile(r"(?:Check)?CharacterKey\((\w+)\)"),
    "item": re.compile(r"ItemKey\((\w+)\)"),
}


def _conds(d: bytes, cond: dict) -> list[str]:
    """Condition expressions a mission row refers to (after its header and sub-step list)."""
    if len(d) < 57:
        return []
    n = struct.unpack_from("<I", d, 53)[0]
    start = 57 + 4 * n if n < 64 else 57
    out = []
    for o in range(start, len(d) - 3):
        v = struct.unpack_from("<I", d, o)[0]
        c = cond.get(v)
        if c and c not in out:
            out.append(c)
    return out


# ---- where a stage is played ----
# A quest's stage row says which quest it belongs to (u32, 42 bytes before the row's end) and which
# sequence plays it ("cd_seq_quest_…"); that sequence's file holds the world position of all it places.
# (The u32 at byte 80 is not a mission key: only the spawns of animals and passers-by match one, by chance.)
STAGE_QUEST = -42
SEQ_DIR = "sequencer/binary__/stageseq/"
PATH_DIR = "sequencer/pathbinary__/stageseq/"  # the route someone (or a ship) follows, for sequences that place nothing
_RX_SEQ = re.compile(rb"cd_seq_[A-Za-z0-9_]+")
_RX_CROWD = re.compile(r"(?:levelsequencerspawn|cd_seq)_", re.I)


def seq_place(d: bytes) -> list[float] | None:
    """The middle of the busiest spot (120 m around) among the world positions in a sequence file."""
    found = []
    for a in range(4):
        n = (len(d) - a) // 4
        if n < 3:
            continue
        f = np.frombuffer(d, "<f4", n, a)
        with np.errstate(invalid="ignore", over="ignore"):
            x, y, z = f[:-2], f[1:-1], f[2:]
            # the world lies west of -2000 (the sea of the expansion goes on east, all of it south of -2400); interiors count from 0
            ok = ((x < -2000) | ((x < 8000) & (z < -2400))) & (x > -20000) & (y > 20) & (y < 3500) & (z > -20000) & (z < 8000) & (np.abs(z) > 1)
        found.append(np.stack([x[ok], y[ok], z[ok]], axis=1))
    if not found:
        return None
    p = np.concatenate(found).astype(float)
    if not len(p):
        return None
    if len(p) > 400:
        p = p[::len(p) // 400 + 1]
    near = np.hypot(p[:, None, 0] - p[None, :, 0], p[:, None, 2] - p[None, :, 2]) < 120
    return [round(float(c), 1) for c in p[near[near.sum(1).argmax()]].mean(axis=0)]


def stage_places(fs, stage_rows, names: set[str]) -> dict[str, tuple[int, list[float]]]:
    """{stage: (its quest, where it is played)} for the stages asked for."""
    seqs: dict[str, list] = {}
    for r in stage_rows:
        if r.name not in names or _RX_CROWD.match(r.name) or len(r.data) < 60:
            continue
        m = _RX_SEQ.search(r.data)
        if m:
            q = struct.unpack_from("<I", r.data, len(r.data) + STAGE_QUEST)[0]
            seqs.setdefault(m.group().decode().lower(), []).append((r.name, q))
    out, routes = {}, {}
    for gname in fs.group_names():
        try:
            g = fs.group(gname)
        except Exception:
            continue
        for dd, es in g.dirs.items():
            if not dd.startswith((SEQ_DIR, PATH_DIR)):
                continue
            for e in es:
                stem, _, ext = e.name.lower().rpartition(".")
                if ext not in ("paseq", "paschedulepath") or stem not in seqs:
                    continue
                gentle.checkpoint()
                try:
                    d = fs.read(e)
                    if ext == "paschedulepath":
                        way = points_mod.seq_path(d)
                        p = [round(float(c), 1) for c in np.median(np.array(way), axis=0)] if way else None
                    else:
                        p = seq_place(d)
                except (OSError, ValueError, KeyError, struct.error):
                    continue
                if p:
                    (out if ext == "paseq" else routes).update({nm: (q, p) for nm, q in seqs[stem]})
    return {**routes, **out}


_SERIES = re.compile(r"_(?:CitizenStory|MerchantStory|Daily|FinaleStory|FriendStory|Research|Wanted)$")


def _stem(name: str) -> str:
    return name.removeprefix("Mission_")


def resolve(fs, T, missions: dict, quests: dict, nodes: list, knowledge: dict, items_by_name: dict, stage_rows, title_en=None, node_en=None, log=lambda *_: None) -> None:
    cond = {r.key: r.name for r in T.rows("conditioninfo")}
    rows = {r.key: r for r in T.rows("missioninfo")}
    node_by_key = {n["key"]: n for n in nodes}
    node_low = {}
    for n in nodes:
        base = re.sub(r"^Node_(?:[A-Z][a-z]+_)?", "", n["name"]).lower()
        node_low.setdefault(base, n)
        node_low.setdefault(n["name"].lower(), n)
    know_by_name = {k["name"]: k for k in knowledge.values()}
    char_know = {}
    for k in knowledge.values():  # Knowledge_Unique_Stefan_Lanford / Knowledge_Dwayne -> a person
        tail = k["name"].split("_")[-1].lower()
        if tail and k.get("title"):
            char_know.setdefault(tail, k)

    # level files named by a step: read only those, once
    want_levels = set()
    parsed = {}
    for mk, m in missions.items():
        r = rows.get(mk)
        if r is None:
            continue
        cs = _conds(r.data, cond)
        parsed[mk] = cs
        for c in cs:
            for lv in _RX["level"].findall(c):
                want_levels.add(lv.lower())
    named = {s for cs in parsed.values() for c in cs for s in _RX["stage"].findall(c)}
    named |= {r.name for r in stage_rows if r.name.startswith("Minigame_")}
    # a mission's own stages are named like it: Mission_X -> X, X_Start, X_Battle…
    stems = {_stem(m["name"]) for m in missions.values() if not m.get("parent")}
    own_stage: dict[tuple, list] = {}
    for r in stage_rows:
        if _RX_CROWD.match(r.name) or len(r.data) < 60:
            continue
        parts = r.name.split("_")
        for n in range(len(parts), 1, -1):
            if (stem := "_".join(parts[:n])) in stems:
                q = struct.unpack_from("<I", r.data, len(r.data) + STAGE_QUEST)[0]
                own_stage.setdefault((stem, q), []).append((len(parts) - n, r.name))
                named.add(r.name)
                break
    stages = stage_places(fs, stage_rows, named)
    stage_pos = {n: p for n, (_, p) in stages.items()}
    level_pos = {}
    if want_levels:
        for gname in fs.group_names():
            try:
                g = fs.group(gname)
            except Exception:
                continue
            for dd, es in g.dirs.items():
                if not dd.startswith(points_mod.LEVEL_DIR):
                    continue
                for e in es:
                    stem = e.name.rsplit(".", 1)[0].lower()
                    if stem in want_levels and stem not in level_pos:
                        try:
                            pts = points_mod.positions(fs.read(e))
                        except Exception:
                            continue
                        c = points_mod._centroid(pts) if pts else None
                        if c and not (abs(c[0]) < 1500 and abs(c[2]) < 1500):  # an interior with its own coordinates
                            level_pos[stem] = c

    def node_for(token: str):
        t = token.lower()
        if t in node_low:
            return node_low[t]
        for k, n in node_low.items():
            if len(t) >= 6 and (k.endswith(t) or t.endswith(k)) and len(k) >= 6:
                return n
        return None

    def toks(name: str) -> set:
        parts = re.sub(r"^(?:Mission|Quest|Challenge)_", "", name).split("_")
        return {p.lower() for p in parts if len(p) >= 4 and not p.isdigit()} - {"normal", "block", "start", "complete", "mission", "phase00", "node"}

    def near(pos, ref, r=2500.0):
        return ref is not None and (pos[0] - ref[0]) ** 2 + (pos[2] - ref[2]) ** 2 <= r * r

    got = 0
    for mk, m in missions.items():
        cs = parsed.get(mk) or []
        if not cs:
            continue
        loc: dict = {}
        how = "cond"
        text = " ".join(cs)
        q = quests.get(m["quest"]) or {}
        par = missions.get(m["parent"]) if m.get("parent") else None
        ref = (par or {}).get("pos") or q.get("pos")
        mine = toks(m["name"]) | toks(q.get("name", ""))

        def trusted(label: str, pos) -> bool:
            # a condition key can be a coincidence: keep it when it names this quest's things or lies near it
            return bool(toks(label) & mine) or near(pos, ref)

        for nm in _RX["stage"].findall(text):
            if nm in stages and stages[nm][0] == m["quest"]:  # a stage of another quest is a coincidence
                loc["pos"], how = stage_pos[nm], "stage"
                break
        if "pos" not in loc:
            for lv in _RX["level"].findall(text):
                if lv.lower() in level_pos and trusted(lv, level_pos[lv.lower()]):
                    loc["pos"] = level_pos[lv.lower()]
                    break
        for mg in _RX["mini"].findall(text):
            venues = [p for n, p in stage_pos.items() if n.startswith(f"Minigame_{mg}_") and not n.endswith("_Schedule")]
            vnodes = [n for n in nodes if mg.lower() in n["name"].lower()]
            if venues or vnodes:
                loc["mini"] = mg
                loc["venues"] = [list(p) for p in venues[:6]] + [list(n["pos"]) for n in vnodes[:4] if n.get("pos")]
                loc["at"] = [n["key"] for n in vnodes[:4]]
                loc.setdefault("pos", loc["venues"][0])
            break
        for kn in _RX["know"].findall(text):
            k = know_by_name.get(kn)
            if not k:
                continue
            if k.get("title"):
                loc.setdefault("know", k["key"])
            ats = [a for a in (k.get("at") or []) if a in node_by_key and node_by_key[a].get("pos")]
            if ats and (ref is None or any(near(node_by_key[a]["pos"], ref, 4000) for a in ats) or toks(kn) & mine):
                ats.sort(key=lambda a: 0 if ref is None else (node_by_key[a]["pos"][0] - ref[0]) ** 2 + (node_by_key[a]["pos"][2] - ref[2]) ** 2)
                loc.setdefault("at", ats[:4])
                loc.setdefault("pos", node_by_key[ats[0]]["pos"])
            break
        for ch in _RX["char"].findall(text):
            mm = re.match(r"N\w{2}_Unique_([A-Za-z]+)", ch)
            k = mm and char_know.get(mm.group(1).lower())
            if k:
                loc.setdefault("who", k["key"])
                ats = [a for a in (k.get("at") or []) if a in node_by_key and node_by_key[a].get("pos")]
                if ats and "pos" not in loc:
                    loc["pos"] = node_by_key[ats[0]]["pos"]
                    loc.setdefault("at", ats[:4])
                break
        for it in _RX["item"].findall(text):
            if it in items_by_name and items_by_name[it][1]:
                loc.setdefault("item", items_by_name[it][0])
                loc.setdefault("itemName", items_by_name[it][1])
                break
        if "pos" not in loc:
            for rx in (_RX["gauge"], _RX["region"]):
                for tok in rx.findall(text):
                    n = node_for(tok)
                    if n and n.get("pos") and trusted(tok, n["pos"]):
                        loc["pos"] = n["pos"]
                        loc.setdefault("at", [n["key"]])
                        break
                if "pos" in loc:
                    break
        if how == "cond" and "_Wanted_" in m["name"]:  # its notice hangs on many boards; the criminal has a route of its own
            loc.pop("pos", None)
            loc.pop("at", None)
        if loc:
            m["loc"] = loc
            if not m.get("pos") and loc.get("pos"):
                m["pos"] = list(loc["pos"])
                m["posFrom"] = how
                got += 1
    # a step whose own words name one place of the map ("Defeat the enemies around Bellanor Beacon") is there
    if title_en and node_en:
        words: dict[str, list] = {}
        for n in nodes:
            t = node_en(n["name"]) if n.get("pos") else ""
            if len(t) >= 6:
                words.setdefault(t, []).append(n)
        only = {t: ns[0] for t, ns in words.items() if len(ns) == 1}
        rx = re.compile(r"\b(" + "|".join(sorted(map(re.escape, only), key=len, reverse=True)) + r")\b") if only else None
        for m in missions.values():
            if not rx or m.get("posFrom") == "stage" or (m.get("pos") and m.get("posFrom") != "cond"):
                continue
            t = title_en(m["name"])
            said = {t} & set(only) if not m.get("parent") else set(rx.findall(t))
            if len(said) == 1:
                n = only[said.pop()]
                m["pos"], m["posFrom"] = list(n["pos"]), "text"
                m.setdefault("loc", {})["at"] = [n["key"]]
    # what the game itself marked on the map, where its files say nothing or something else
    for m in missions.values():
        if m["name"] in MARKERS:
            m["pos"], m["posFrom"] = list(MARKERS[m["name"]]), "marker"
            m.get("loc", {}).pop("at", None)
    # a mission is where its first placed step is, rather than at a place its conditions or name mention
    for m in missions.values():
        if m.get("posFrom") in ("stage", "marker", "text") or (m.get("pos") and m.get("posFrom") != "cond"):
            continue
        st = [missions[s] for s in m.get("steps") or () if s in missions]
        for sure in (("stage", "marker"), ("text",), ("cond",)):
            s = next((s for s in st if s.get("pos") and s.get("posFrom") in sure), None)
            if s:
                break
        if s:
            m["pos"], m["posFrom"] = list(s["pos"]), "step"
            m.get("loc", {}).pop("at", None)
        elif not m.get("parent"):
            nm = next((n for _, n in sorted(own_stage.get((_stem(m["name"]), m["quest"]), [])) if n in stage_pos), None)
            if nm:
                m["pos"], m["posFrom"] = list(stage_pos[nm]), "stage"
                m.get("loc", {}).pop("at", None)
    # "Linda's Request": where Linda stands, found by hand (the spots checked against the game's markers were exact)
    stands = {}
    for name, (_, xz, _, sure) in WHERE.items():
        if xz and not sure:
            stands.setdefault(re.sub(r"_\d+$", "", name.split("_Unique_")[-1]).lower(), xz)
    by_place = {n["name"]: n for n in nodes if n.get("pos")}
    for m in missions.values():
        if m.get("pos") or m.get("parent"):
            continue
        q = (quests.get(m["quest"]) or {}).get("name", "")
        xz = stands.get(m["name"].rsplit("_", 1)[-1].lower()) if _SERIES.search(q) else None
        if xz:
            m["pos"], m["posFrom"] = [xz[0], 0, xz[1]], "person"
            for s in (m.get("steps") or [])[:1]:
                if s in missions and not missions[s].get("pos"):
                    missions[s]["pos"], missions[s]["posFrom"] = list(m["pos"]), "person"
        elif ANIMALS.get(m["name"]) in by_place:
            m["pos"], m["posFrom"] = list(by_place[ANIMALS[m["name"]]]["pos"]), "near"
    # still nothing: the place in the mission's own name (Mission_HernandCastle_StrongSteed -> Hernand Castle)
    by_name = 0
    titled: dict = {}
    for n in nodes:
        if n.get("title") and n.get("pos"):
            titled.setdefault(n["title"], []).append(n)
    for m in missions.values():
        if m.get("pos") or m.get("parent") or not m.get("title"):
            continue
        # titled exactly like one place (the witches' sanctums): there, not at the giver's house its name starts with
        same = titled.get(m["title"], [])
        if len(same) == 1:
            m["pos"] = same[0]["pos"]
            m["posFrom"] = "title"
            m.setdefault("loc", {}).setdefault("at", [same[0]["key"]])
            by_name += 1
            continue
        if _SERIES.search((quests.get(m["quest"]) or {}).get("name", "")):
            continue  # a collection of tales is named after the capital: its parts are anywhere in the kingdom
        parts = re.sub(r"^(?:Mission|Challenge)_", "", m["name"]).split("_")
        if parts and parts[0] in ("Her", "Dem", "Del", "Kwe", "Cri", "Crim", "Node"):
            parts = parts[1:]
        if parts and parts[0] in ("Her", "Dem", "Del", "Kwe", "Cri", "Crim"):
            parts = parts[1:]
        for n in range(min(len(parts), 3), 0, -1):
            nd = node_low.get("_".join(parts[:n]).lower())
            if nd and nd.get("pos"):
                m["pos"] = nd["pos"]
                m["posFrom"] = "name"
                m.setdefault("loc", {}).setdefault("at", [nd["key"]])
                by_name += 1
                break
    # a place its conditions mention, far from where the step turned out to be, is not where to go
    for m in missions.values():
        loc = m.get("loc") or {}
        if m.get("pos") and loc.get("at") and not loc.get("mini"):
            loc["at"] = [a for a in loc["at"] if near(m["pos"], (node_by_key.get(a) or {}).get("pos"), 1500)]
            if not loc["at"]:
                del loc["at"]
    log(f"Locais das etapas: +{got} pelas condições, +{by_name} pelo nome")


_REF = re.compile(r"(!?)Complete(Quest|Mission|SubMission)\((\w+)")


def prerequisites(T, quests: dict, missions: dict, log=lambda *_: None) -> None:
    """What must be done before a quest (q["req"]) or one of its parts (m["req"]): the positive
    CompleteQuest / CompleteMission / CompleteSubMission terms of the conditions its rows point at.
    A row's bytes are scanned for condition keys; values that are the quest's own keys are skipped,
    and only references to *other* quests are kept, so a stray match is very unlikely."""
    import struct
    C = {r.key: r.name for r in T.rows("conditioninfo")}
    Qr = {r.key: r for r in T.rows("questinfo")}
    Mr = {r.key: r for r in T.rows("missioninfo")}
    qn = {r.name: k for k, r in Qr.items()}
    mq = {}
    for qk, q in quests.items():
        for mk in q.get("missions") or []:
            mq[mk] = qk
            for sk in (missions.get(mk) or {}).get("steps") or []:
                mq[sk] = qk
    mn = {r.name: k for k, r in Mr.items()}

    def refs(row, own, qk, head=320):
        out = []
        d = row.data
        for o in range(0, min(len(d), head) - 3):  # the row's own header; later bytes are inner records
            v = struct.unpack_from("<I", d, o)[0]
            if v in own or v not in C:
                continue
            for neg, kind, name in _REF.findall(C[v]):
                if neg:
                    continue
                tq = qn.get(name) if kind == "Quest" else mq.get(mn.get(name))
                if tq and tq != qk and tq in solid and tq not in out:
                    out.append(tq)
        return out

    # a prerequisite is a real quest of its own size (collections of tales and challenges hold hundreds of
    # missions, so a stray byte would hit them too often)
    skip = ("Challenge_", "Contents_", "Schedule_", "Shop_")
    solid = {k for k, q in quests.items() if q.get("title") and not q["name"].startswith(skip)
             and len(q.get("missions") or []) <= 12 and "BackGround" not in q["name"]}
    nq = nm = 0
    for qk, q in quests.items():
        if qk not in solid and not q["name"].startswith("Challenge_"):
            continue
        ms = q.get("missions") or []
        own = {qk, *ms}
        for mk in ms:
            own.update((missions.get(mk) or {}).get("steps") or [])
        req = refs(Qr[qk], own, qk) if qk in Qr else []
        if ms and ms[0] in Mr:
            req += [x for x in refs(Mr[ms[0]], own, qk) if x not in req]
        if req:
            q["req"] = req
            nq += 1
        for mk in ms[1:]:
            if mk in Mr and mk in missions:
                r2 = [x for x in refs(Mr[mk], own, qk) if x not in req]
                if r2:
                    missions[mk]["req"] = r2
                    nm += 1
    log(f"Pré-requisitos: {nq} missões, {nm} etapas")


# where a mini-game can be played or learned, for the game's mini-game entries that carry no place
_MINIGAME_WHERE = (
    (r"Race", r"HorseRace|MiniGame_Race", r"HorseRace|WindmereManor"),
    (r"Armwrest|Handwrest", r"Armwrest|ArmWrestling|Handwrest", None),
    (r"Seotda|RockPaperSci|Card", r"Seotda|RockPaperSci|MiniGame_Card", None),
    (r"PistolShot|ArrowShot", r"PistolShot|ArrowShot", None),
)


def minigame_where(quests: dict, missions: dict, nodes, log=lambda *_: None) -> None:
    """q["where"] = [{"node": k} | {"mission": k}, …]: other places tied to the same mini-game
    (race tracks, the camp where it is taught…), since its own steps rarely carry a position."""
    n = 0
    for qk, q in quests.items():
        if not re.match(r"(Contents_MiniGame_|Challenge_Minigame)", q.get("name", "")):
            continue
        names = q["name"] + " " + " ".join((missions.get(mk) or {}).get("name", "") for mk in q.get("missions") or [])
        for test, mpat, npat in _MINIGAME_WHERE:
            if not re.search(test, names):
                continue
            own = set(q.get("missions") or [])
            out, seen_q = [], set()
            if npat:
                out += [{"node": nd["key"]} for nd in (nodes.values() if isinstance(nodes, dict) else nodes) if nd.get("pos") and re.search(npat, nd.get("name", ""))]
            for mk, m in missions.items():
                if mk in own or not m.get("pos") or not re.search(mpat, m.get("name", "")):
                    continue
                oq = m.get("quest")
                if oq in seen_q or oq == qk:
                    continue
                seen_q.add(oq)
                out.append({"mission": mk})
            if out:
                q["where"] = out[:10]
                n += 1
            break
    log(f"Mini-games com local: {n}")
