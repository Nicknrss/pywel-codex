"""The game's own pictures for cards: factions, the Greymane tabs, quests, challenges and the
journal. They live in ui/texture/image/* as DDS files named after the thing they show
(cd_knowledgeimage_<knowledge>, cd_questimage_<quest or mission>, cd_challengeimage_<challenge>).
Only the pictures a card uses are converted (small WebP files in the cache)."""

from __future__ import annotations

import re

IMG_DIR = "ui/texture/image/"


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
        if stem:
            k["img"] = stem  # written only when a card uses it (see below)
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


def write(fs, idx: dict, used: set, out_dir, width: int = 300) -> int:
    """Save each used picture as a WebP no wider than `width` (only the missing ones)."""
    import io
    from pathlib import Path
    from PIL import Image
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    done = 0
    for stem in sorted(used):
        f = out_dir / f"{stem}.webp"
        if f.is_file() or stem not in idx:
            continue
        try:
            im = Image.open(io.BytesIO(fs.read(idx[stem])))
            im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
            if im.width > width:
                im = im.resize((width, max(1, round(im.height * width / im.width))), Image.LANCZOS)
            im.save(f, "WEBP", quality=70, method=6)
            done += 1
        except Exception:
            continue
    return done
