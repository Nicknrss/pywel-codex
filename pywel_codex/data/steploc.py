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

from . import points as points_mod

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


def resolve(fs, T, missions: dict, quests: dict, nodes: list, knowledge: dict, items_by_name: dict, stage_rows, f3, log=lambda *_: None) -> None:
    cond = {r.key: r.name for r in T.rows("conditioninfo")}
    rows = {r.key: r for r in T.rows("missioninfo")}
    stage_pos = {}
    for r in stage_rows:
        p = f3(r.data, 24) if len(r.data) >= 36 else None
        if p:
            stage_pos[r.name] = p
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
                        if c:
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
        text = " ".join(cs)
        q = quests.get(m["quest"]) or {}
        par = missions.get(m["parent"]) if m.get("parent") else None
        ref = (par or {}).get("pos") or q.get("pos")
        mine = toks(m["name"]) | toks(q.get("name", ""))

        def trusted(label: str, pos) -> bool:
            # a condition key can be a coincidence: keep it when it names this quest's things or lies near it
            return bool(toks(label) & mine) or near(pos, ref)

        for nm in _RX["stage"].findall(text):
            if nm in stage_pos and trusted(nm, stage_pos[nm]):
                loc.setdefault("pos", stage_pos[nm])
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
        if loc:
            m["loc"] = loc
            if not m.get("pos") and loc.get("pos"):
                m["pos"] = list(loc["pos"])
                m["posFrom"] = "cond"
                got += 1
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
