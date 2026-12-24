"""The game's own pictures for cards: factions, the Greymane tabs, quests, challenges and the
journal. They live in ui/texture/image/* as DDS files named after the thing they show
(cd_knowledgeimage_<knowledge>, cd_questimage_<quest or mission>, cd_challengeimage_<challenge>).
Only the pictures a card uses are converted (small WebP files in the cache)."""

from __future__ import annotations

import re

IMG_DIR = "ui/texture/image/"
CACHE = "images512"  # the folder in the cache; the first versions kept 300 px pictures in "images"
WIDTH = 512  # the game's own size
_DONE = ".complete"


def index(fs) -> dict:
    """stem (lower case, no extension) -> archive entry; DLC packs come last and win."""
    out = {}
    for gname in fs.group_names():
        try:
            g = fs.group(gname)
        except Exception:
            continue
        for dd, es in g.dirs.items():
            if not dd.startswith(IMG_DIR) or "worldmap" in dd:
                continue
            for e in es:
                if e.name.endswith(".dds"):
                    out[e.name[:-4].lower()] = e
    return out


def _first(idx: dict, *cands) -> str | None:
    for c in cands:
        if c and c.lower() in idx:
            return c.lower()
    return None


_CH_KINDS = ("abyss", "standstone", "treasuremap", "minigame", "ocean", "legend", "mastery", "skill", "battle", "puzzle", "beacon", "collection", "journey", "adventure")
_KINGDOM_SIT = {"hernand": "hernand", "demeniss": "demeniss", "delesyia": "delesyia", "pailune": "pailune", "crimson": "crimson_desert"}


def assign(idx: dict, cat: dict) -> set:
    """Add "img" to factions, faction tabs, quests, missions, knowledge and knowledge groups.
    Returns the stems used."""
    used = set()
    people = (cat.get("honorary") or {}).get("people") or []
    cards = {p.get("know") for p in (cat.get("honorary") or {}).get("people") or []}  # entries shown with their own picture
    cards |= {i.get("know") for i in cat.get("items") or [] if i.get("cat") == "steed" and not i.get("icon")}

    def put(obj, stem):
        if stem:
            obj["img"] = stem
            used.add(stem)

    quests, missions = cat["quests"], cat["missions"]
    for m in missions.values():
        n = m["name"].lower()
        put(m, _first(idx, f"cd_questimage_{n}", f"cd_challengeimage_{n}"))
    for q in quests.values():
        n = q["name"].lower()
        stem = _first(idx, f"cd_questimage_{n}", f"cd_challengeimage_{n}", f"cd_challengeimage__{n}")
        if not stem:
            stem = next((missions[m]["img"] for m in q["missions"] if m in missions and missions[m].get("img")), None)
        if not stem and q["name"].startswith(("Challenge_", "Contents_")):  # the game's picture for its kind of challenge
            nm = q["name"].lower()
            kind = next((c for c in _CH_KINDS if c in nm), None)
            stem = _first(idx, f"cd_challengeimage_category_{kind}") if kind else None
        put(q, stem)
    for k in cat["knowledge"].values():
        if k.get("group") is None:
            continue
        n = k["name"].lower()
        stem = _first(idx, f"cd_knowledgeimage_{n}", f"cd_knowledgeimage_{n.replace('knowledge_', '', 1)}")
        if not stem and k["key"] in cards:
            stem = _first(idx, "cd_knowledgeimage_" + n.replace("knowledge_", "knowledge_animal_", 1), f"cd_knowledgeimage_{n.removesuffix('_riding')}",
                          f"cd_knowledgeimage_{n.replace('_golemhorse', '_horse')}")
        if stem:
            k["img"] = stem  # written only when a card uses it (see below)
            if k["key"] in cards:
                used.add(stem)
    for p in people:  # those without a journal picture have a portrait under their own name
        if not cat["knowledge"].get(p.get("know"), {}).get("img"):
            put(p, _first(idx, f"cd_knowledgeimage_{p['name']}"))
    # journal categories: the picture of their first entry that has one
    groups = cat["knowledgeGroups"]
    for g in groups.values():
        for kk in g.get("items", [])[:200]:
            kn = cat["knowledge"].get(kk)
            if kn and kn.get("img"):
                put(g, kn["img"])
                break
    for g in groups.values():
        if not g.get("img"):
            for c in g.get("children", []):
                if groups.get(c, {}).get("img"):
                    put(g, groups[c]["img"])
                    break
    for k in cat["knowledge"].values():
        k.pop("img", None) if k.get("img") not in used else None

    # factions: their journal picture, by name; kingdom "situation" pictures for the kingdom-wide boards
    for f in cat["factions"]:
        base = re.sub(r"^Faction_", "", f.get("name", "")).lower()
        parts = base.split("_")
        cands = [f"cd_knowledgeimage_knowledge_faction_{base}", f"cd_knowledgeimage_faction_{base}"]
        for n in range(len(parts) - 1, 0, -1):
            sub = "_".join(parts[:n])
            cands += [f"cd_knowledgeimage_knowledge_faction_{sub}", f"cd_knowledgeimage_faction_{sub}", f"cd_knowledgeimage_faction_mansion_{sub}"]
        if parts[-1] in ("request", "daily", "situation"):
            kd = _KINGDOM_SIT.get(f.get("kingdom", ""), "")
            cands += [f"cd_knowledgeimage_knowledge_faction_{kd}_situation"]
        stem = _first(idx, *cands)
        if not stem:  # a picture of one of its quests
            stem = next((quests[q]["img"] for q in f.get("quests", []) if q in quests and quests[q].get("img")), None)
        put(f, stem)
        for i, tb in enumerate(f.get("tabs") or []):
            st = _first(idx, f"cd_questimage_knowledge_faction_uicard_{parts[0]}_{i + 1}", f"cd_knowledgeimage_knowledge_faction_uicard_{parts[0]}_{i + 1}")
            if not st:
                st = next((quests[q]["img"] for q in tb["quests"] if q in quests and quests[q].get("img")), None)
            put(tb, st or f.get("img"))
    return used


def used_in(cat: dict) -> set:
    """The stems a catalog's cards show."""
    rows = [*cat["quests"].values(), *cat["missions"].values(), *cat["knowledge"].values(), *cat["knowledgeGroups"].values(), *cat["factions"]]
    rows += (cat.get("honorary") or {}).get("people") or []
    rows += [tb for f in cat["factions"] for tb in f.get("tabs") or []]
    return {r["img"] for r in rows if r.get("img")}


def complete(out_dir, used: set) -> bool:
    """Whether the pictures were all written; new ones of a game update ask for another round."""
    try:
        return (out_dir / _DONE).read_text("utf-8") == str(len(used))
    except OSError:
        return False


def write(fs, idx: dict, used: set, out_dir, width: int = WIDTH) -> int:
    """Save each used picture as a WebP no wider than `width` (only the missing ones)."""
    import io
    from .. import gentle
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path
    from PIL import Image
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    def one(stem, raw):
        try:
            im = Image.open(io.BytesIO(raw))
            im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
            if im.width > width:
                im = im.resize((width, max(1, round(im.height * width / im.width))), Image.LANCZOS)
            f = out_dir / f"{stem}.webp"
            tmp = f.with_suffix(".tmp")
            im.save(tmp, "WEBP", quality=80, method=4)
            tmp.replace(f)
            return 1
        except Exception:
            return 0

    todo = [s for s in sorted(used) if s in idx and not (out_dir / f"{s}.webp").is_file()]
    done = 0
    with ThreadPoolExecutor(gentle.workers(4, 0.1)) as pool:
        for i in range(0, len(todo), 64):  # the archives are read one at a time, the encoding is shared
            jobs = []
            for stem in todo[i:i + 64]:
                try:
                    jobs.append(pool.submit(one, stem, fs.read(idx[stem])))
                except Exception:
                    continue
            done += sum(j.result() for j in jobs)
    (out_dir / _DONE).write_text(str(len(used)), "utf-8")
    return done
