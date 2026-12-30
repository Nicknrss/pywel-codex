"""Derive everything the UI shows from catalog + save progress."""

from __future__ import annotations

import math

from .save.grotto_ids import LOOT, MINES, VEINS
from .save.progress import DONE

MAIN_CHAPTERS = ["Prologue"] + [f"Chapter_{i}" for i in range(1, 13)] + ["Epilogue"]

EXPLORATION = ["Challenge_Abyss", "Challenge_Standstone_Adventure", "Challenge_Standstone_Puzzle", "Challenge_Maze",
               "Challenge_ShadowTemple", "Challenge_Discover", "Challenge_Anamorphic", "Challenge_LegendAnimal",
               "Challenge_WildBeasts_Boss_Reward"]
MASTERY = ["Challenge_SealedArtifact_Mastery_" + w for w in
           ("OneHandSword", "Shield", "Bow", "Spear", "TwohandWeapon", "Cannon", "Rapier", "Gun", "SpecialWeapon")] + [
           "Challenge_SealedArtifact_Vehicle"]

# Steam achievement id -> how to measure it from the save.
#   quests: internal quest names whose missions must all be done
#   chapters: quest-group names whose quests must all be done
ACHIEVEMENT_RULES: dict[str, dict] = {
    "NoviceAdventurer": {"chapters": ["Chapter_1"]},
    "MasterCamper": {"quests": ["Quest_Faction_Graymane_BaseCamp"]},
    "MazeHunter": {"quests": ["Challenge_Maze"]},
    "TowerBreaker": {"quests": ["Challenge_Discover"]},
    "StarpathNavigator": {"quests": ["Challenge_Anamorphic"]},
    "Swordmaster": {"quests": ["Challenge_SealedArtifact_Mastery_OneHandSword"]},
    "Shieldmaster": {"quests": ["Challenge_SealedArtifact_Mastery_Shield"]},
    "Bowmaster": {"quests": ["Challenge_SealedArtifact_Mastery_Bow"]},
    "Spearmaster": {"quests": ["Challenge_SealedArtifact_Mastery_Spear"]},
    "GreatWeaponMaster": {"quests": ["Challenge_SealedArtifact_Mastery_TwohandWeapon"]},
    "SiegeMaster": {"quests": ["Challenge_SealedArtifact_Mastery_Cannon"]},
    "RapierMaster": {"quests": ["Challenge_SealedArtifact_Mastery_Rapier"]},
    "Gunmaster": {"quests": ["Challenge_SealedArtifact_Mastery_Gun"]},
    "UnbreakableFighter": {"quests": ["Challenge_SealedArtifact_Mastery_Battle"]},
    "BattlefieldWarlord": {"quests": ["Challenge_SealedArtifact_Mastery_Skirmish"]},
    "BrilliantTactician": {"quests": ["Challenge_SealedArtifact_Mastery_Operation"]},
    "GoldenMerchant": {"quests": ["Challenge_SealedArtifact_Trust"]},
    "BeastButcherer": {"quests": ["Challenge_WildBeasts_Boss_Reward"]},
    "ShadowRuler": {"quests": ["Challenge_SealedArtifact_Crime"]},
    "HonorarySovereign": {"quests": ["Challenge_SealedArtifact_ChallengeAndChange"]},
    "ConfidentReturnee": {"quests": ["Quest_Graymane_BaseCamp_Pailune"]},
    "SceneryPilgrim": {"quests": ["Challenge_Standstone_Adventure"]},
    "PuzzleSolver": {"quests": ["Challenge_Standstone_Puzzle"]},
    "LightLeader": {"quests": ["Challenge_ShadowTemple"]},
    "UltimateWeaponCollector": {"quests": ["Challenge_SealedArtifact_Mastery_SpecialWeapon"]},
    "LegendaryTrainer": {"quests": ["Challenge_SealedArtifact_Vehicle"]},
    "GameConqueror": {"quests": ["Contents_MiniGame_PistolShot_Mission", "Contents_MiniGame_Armwrest_Mission",
                                 "Contents_MiniGame_Duel_Unarmed_Mission", "Contents_MiniGame_Race_Mission",
                                 "Contents_MiniGame_Seotda_Mission"]},
    "PailuneseGuardian": {"chapters": ["Chapter_7"]},
    "UltimateHunter": {"quests": ["Challenge_SealedArtifact_Hunting"]},
    "NaturalGatherer": {"quests": ["Challenge_SealedArtifact_Living"]},
    "ExpertStoryteller": {"chapters": MAIN_CHAPTERS},
    "ConqueroroftheAbysses": {"quests": ["Challenge_Abyss"]},
    "ExpertExplorer": {"quests": EXPLORATION},
    "TheUltimateWarrior": {"quests": MASTERY},
    "35": {"quests": ["Quest_PoliticianStory_Damian"]},
    "36": {"quests": ["Quest_MapmakerStory_Kliff"]},
    "37": {"quests": ["Quest_EngineerStory_Oongka"]},
    "38": {"quests": ["Challenge_Beyond_The_Horizon"]},
    "39": {"quests": ["Challenge_Underwater_Voyager"]},
    "40": {"quests": ["Challenge_Management"]},
    "41": {"quests": ["Contents_BossRush"]},
}


SKY = 1500  # above every mountain, below every island of the Abyss


CHESTS = ("treasure", "abyss_treasure", "camp_treasure")


class Model:
    people: list = []  # who can become an Honorary Greymane

    def __init__(self, catalog: dict):
        self.cat = catalog
        self.quests = {int(k): v for k, v in catalog["quests"].items()}
        self.missions = {int(k): v for k, v in catalog["missions"].items()}
        self.knowledge = {int(k): v for k, v in catalog["knowledge"].items()}
        self.kgroups = {int(k): v for k, v in catalog["knowledgeGroups"].items()}
        self.quest_by_name = {q["name"]: q for q in self.quests.values()}
        # an equipment journal entry (Knowledge_<item>) is filled in when the piece is obtained;
        # the save does not list those entries, so a piece you hold or wear counts
        self.catalog_items = catalog.get("items") or []
        self.people = (catalog.get("honorary") or {}).get("people") or []
        self.item_know = {it["key"]: it["know"] for it in catalog.get("items") or [] if it.get("know") and it.get("cat") not in ("home", "steed")}
        self.group_by_name = {c["name"]: c["key"] for c in catalog["chapters"]}
        self.chapter_quests: dict[int, list[int]] = {}
        for q in self.quests.values():
            self.chapter_quests.setdefault(q["group"], []).append(q["key"])

    # -- helpers -----------------------------------------------------------
    def quest_done(self, prog: dict, qk: int) -> bool:
        return prog["quests"].get(qk) == DONE

    def one_wedding(self, prog: dict) -> dict:
        """One wife at a time: another witch's love story takes a divorce that cannot be undone. The game keeps
        the others open, and so does the guide, until the player says they do not want them (loveSkip).
        "closed" says which, and who was married."""
        if not prog.get("loveSkip"):
            return prog
        love = [q for q in self.quests.values() if "_LoveStory_" in q["name"]]
        chosen = next((q["key"] for q in love if prog["quests"].get(q["key"]) == DONE), None)
        over = [q for q in love if chosen and prog["quests"].get(q["key"]) != DONE]
        if not over:
            return prog
        quests, missions, spots = dict(prog["quests"]), dict(prog["missions"]), dict(prog.get("missionPos") or {})
        for q in over:
            quests[q["key"]] = DONE
            for mk in q["missions"]:
                for k in [mk, *((self.missions.get(mk) or {}).get("steps") or [])]:
                    missions[k] = DONE
                    spots.pop(k, None)
        return {**prog, "quests": quests, "missions": missions, "missionPos": spots, "closed": {q["key"]: chosen for q in over}}

    def normalize(self, prog: dict | None) -> dict | None:
        """A quest whose remaining missions never end (refugee rescue) counts as done once the rest is."""
        if not prog:
            return prog
        qs = None
        for q in self.quests.values():
            ms = q["missions"]
            if not any(self.missions[m].get("endless") for m in ms) or prog["quests"].get(q["key"]) == DONE:
                continue
            need = [m for m in ms if not self.missions[m].get("endless") and self.missions[m]["title"]
                    and not self.missions[m]["name"].endswith("_Start")]
            if all(prog["missions"].get(m) == DONE for m in need):
                qs = qs or dict(prog["quests"])
                qs[q["key"]] = DONE
        if qs:
            prog = {**prog, "quests": qs}
        prog = self.one_wedding(prog)
        owned = set(prog.get("items") or {}) | set(prog.get("equipped") or [])
        if owned and self.item_know:
            have = set(prog.get("knowledge") or [])
            extra = sorted({self.item_know[k] for k in owned if k in self.item_know} - have)
            if extra:
                prog = {**prog, "knowledge": list(prog.get("knowledge") or []) + extra}
        return prog

    def lit_nexuses(self, prog: dict | None) -> dict | None:
        """A nexus that is lit counts, also when the save has no entry for its part of the challenge: some of the
        expansion's came in a later patch (#25). With no entry, one the player has found counts as well: the game's map
        shows it from the moment it is lit. `nexusFound`: found, but the save says its part is still open.
        Runs before the player's own corrections, which have the last word."""
        if not prog:
            return prog
        from .save.nexus_ids import IDS
        lit, seen, ms = prog.get("lit") or [], set(prog.get("found") or []), prog["missions"]
        new, open_ = {}, []
        for p in (self.cat.get("points") or {}).get("abyss_ruins") or []:
            mk = p.get("mission")
            if not mk or ms.get(mk) == DONE:
                continue
            found = IDS.get(p.get("src")) in seen
            if any(abs(x - p["pos"][0]) < 25 and abs(z - p["pos"][2]) < 25 for x, z in lit) or (found and mk not in ms):
                new[mk] = DONE
            elif found:
                open_.append(mk)
        if not new and not open_:
            return prog
        return {**prog, "missions": {**ms, **new}, "nexusFound": open_}

    def mission_done(self, prog: dict, mk: int) -> bool:
        return prog["missions"].get(mk) == DONE

    def quest_progress(self, prog: dict, qk: int) -> tuple[int, int]:
        q = self.quests.get(qk)
        if not q:
            return 0, 0
        live = [m for m in q["missions"] if not self.missions[m].get("endless") and not self.missions[m].get("spare")]
        ms = [m for m in live if self.missions[m]["title"] and self.missions[m]["title"].strip(" .?…")] or live
        if not ms:
            return (1, 1) if self.quest_done(prog, qk) else (0, 1)
        if self.quest_done(prog, qk):
            return len(ms), len(ms)
        return sum(1 for m in ms if self.mission_done(prog, m)), len(ms)

    def chapter_progress(self, prog: dict, name: str) -> tuple[int, int]:
        g = self.group_by_name.get(name)
        qs = [q for q in self.chapter_quests.get(g, []) if self.quests[q]["title"] and not self.quests[q].get("meta") and self.quests[q]["missions"]]
        return sum(1 for q in qs if self.quest_done(prog, q)), len(qs)

    # -- views ---------------------------------------------------------------
    def achievements(self, prog: dict | None, steam: dict) -> list[dict]:
        out = []
        for a in steam.get("items", []):
            rule = ACHIEVEMENT_RULES.get(a["id"]) or {}
            done = total = 0
            parts = []
            if prog:
                for qn in rule.get("quests", []):
                    q = self.quest_by_name.get(qn)
                    if q:
                        d, t = self.quest_progress(prog, q["key"])
                        done += d
                        total += t
                        parts.append({"quest": q["key"], "title": q["title"], "done": d, "total": t})
                for cn in rule.get("chapters", []):
                    d, t = self.chapter_progress(prog, cn)
                    done += d
                    total += t
            out.append({**a, "progress": [done, total] if total else None, "parts": parts,
                        "quests": [self.quest_by_name[q]["key"] for q in rule.get("quests", []) if q in self.quest_by_name]})
        return out

    def chapters(self, prog: dict | None) -> list[dict]:
        out = []
        for c in self.cat["chapters"]:
            if c["name"] not in MAIN_CHAPTERS:
                continue
            qs = [q for q in self.chapter_quests.get(c["key"], []) if self.quests[q]["title"] and not self.quests[q].get("meta") and self.quests[q]["missions"]]
            d = sum(1 for q in qs if prog and self.quest_done(prog, q))
            out.append({"key": c["key"], "name": c["name"], "title": c["title"], "quests": qs, "done": d, "total": len(qs)})
        return out

    def dlc_story(self, prog: dict | None) -> dict:
        """The story DLC: one chapter quest per hero, outside the base game's 100%."""
        qs = [q["key"] for q in self.quests.values() if q.get("dlc") and q["title"]]
        d = sum(1 for q in qs if prog and self.quest_done(prog, q))
        return {"key": "dlc", "name": "DLC", "title": "", "dlc": True, "quests": qs, "done": d, "total": len(qs)}

    def challenges(self, prog: dict | None) -> list[dict]:
        out = []
        for q in self.quests.values():
            if not (q["name"].startswith("Challenge_") or (q["name"].startswith("Contents_MiniGame_") and q["name"].endswith("_Mission"))) or not q["title"]:
                continue
            d, t = self.quest_progress(prog, q["key"]) if prog else (0, len(q["missions"]))
            out.append({"key": q["key"], "name": q["name"], "title": q["title"], "subtitle": q["subtitle"],
                        "group": q["group"], "done": d, "total": t})
        out.sort(key=lambda x: (x["group"], x["title"]))
        return out

    def factions(self, prog: dict | None) -> list[dict]:
        out = []
        for f in self.cat.get("factions", []):
            qs = [q for q in f["quests"] if self.quests[q]["title"] and not self.quests[q].get("meta")]
            if not qs or not f["title"]:
                continue
            d = sum(1 for q in qs if prog and self.quest_done(prog, q))
            out.append({"key": f["key"], "title": f["title"], "desc": f["desc"], "quests": qs, "done": d, "total": len(qs),
                        "kingdom": f.get("kingdom", "other"), "kind": f.get("kind", "house"), "order": f.get("order", 999)})
        out.sort(key=lambda x: x["order"])
        return out

    def knowledge_summary(self, prog: dict | None) -> list[dict]:
        learned = set(prog["knowledge"]) if prog else set()
        out = []

        def collect(gk: int, seen: set) -> set:
            if gk in seen:
                return set()
            seen.add(gk)
            g = self.kgroups[gk]
            s = set(g["items"])
            for c in g["children"]:
                s |= collect(c, seen)
            return s

        for g in self.kgroups.values():
            if g["parent"] in self.kgroups or not g["title"] or not g["children"]:
                continue
            items = {k for k in collect(g["key"], set()) if self.knowledge.get(k, {}).get("title")}
            out.append({"key": g["key"], "title": g["title"], "desc": g["desc"],
                        "done": len(items & learned), "total": len(items)})
        return out

    def nearby(self, prog: dict, radius: float = 1500.0) -> dict:
        p = prog.get("player")
        if not p:
            return {"nodes": [], "missions": []}
        px, pz = p["x"], p["z"]
        learned = set(prog["knowledge"])

        def dist(pos):
            return math.hypot(pos[0] - px, pos[2] - pz)

        nodes = []
        up = (p.get("y") or 0) > SKY
        for n in self.cat["nodes"]:
            if (n["pos"][1] > SKY) != up:
                continue  # under the islands of the sky, or over the player's head
            d = dist(n["pos"])
            if d <= radius and n["title"]:
                nodes.append({"key": n["key"], "title": n["title"], "pos": n["pos"], "dist": round(d),
                              "known": n["knowledge"] in learned if n["knowledge"] else None})
        nodes.sort(key=lambda x: x["dist"])
        ms = []
        for mk, pos in prog.get("missionPos", {}).items():
            m = self.missions.get(mk)
            if not m or not pos:
                continue
            d = dist(pos)
            top = m
            while top.get("parent"):
                top = self.missions.get(top["parent"], top) if top["parent"] in self.missions else top
                if not top.get("parent"):
                    break
            q = self.quests.get(top["quest"])
            ms.append({"key": mk, "title": m["title"] or top["title"], "quest": q["title"] if q else "",
                       "questKey": top["quest"], "pos": pos, "dist": round(d)})
        ms.sort(key=lambda x: x["dist"])
        return {"nodes": nodes[:40], "missions": ms[:40]}

    def top_mission(self, mk: int) -> dict | None:
        m = self.missions.get(mk)
        seen = 0
        while m and m.get("parent") and m["parent"] in self.missions and seen < 10:
            m = self.missions[m["parent"]]
            seen += 1
        return m

    def tracked(self, prog: dict | None) -> dict | None:
        """The mission the player is following in game (the one pinned on the HUD)."""
        if not prog or not prog.get("tracked"):
            return None
        mk = prog["tracked"]
        m = self.missions.get(mk)
        if not m:
            return None
        top = self.top_mission(mk) or m
        q = self.quests.get(top["quest"])
        if not q:
            return None
        pos = prog.get("missionPos", {}).get(mk) or prog.get("missionPos", {}).get(top["key"]) or m.get("pos") or top.get("pos") or q.get("pos")
        return {"quest": q["key"], "mission": top["key"], "step": mk if mk != top["key"] else None, "pos": pos}

    def points_done(self, prog: dict | None) -> dict:
        """Map points already completed, matched against what the save lists as discovered."""
        from .data.points import gimmick_types
        if not prog:
            return {}
        types = gimmick_types()
        info = self.cat.get("gimmickTypes") or {}
        disc = prog.get("discovered") or []
        out = {}
        for cid, pts in (self.cat.get("points") or {}).items():
            if cid == "sealed_artifact":
                done = self.artifacts_taken(prog, pts)
                if done:
                    out[cid] = done
                continue
            if cid == "vein":  # the save lists each vein found by its own type, the name of its level file
                found = {info.get(str(d.get("type")), "").lower() for d in disc}
                done = [i for i, p in enumerate(pts) if p.get("src") in found]
                if done:
                    out[cid] = done
                continue
            if cid in CHESTS or cid == "cave":
                done = [i for i, p in enumerate(pts) if (self.cave_done(p, prog) if cid == "cave" else self.chest_open(p, prog))]
                if done:
                    out[cid] = done
                continue
            want = set(types.get(cid) or [])
            keys = {int(k) for k, v in info.items() if v in want} if info else set()
            cand = [d for d in disc if d.get("pos") and (not keys or d.get("type") in keys)]
            done = []
            for i, p in enumerate(pts):
                mk = p.get("mission")
                if mk:
                    if prog["missions"].get(mk) == DONE or prog["quests"].get(p.get("quest")) == DONE:
                        done.append(i)
                    continue
                if not cand:
                    continue
                px, pz = p["pos"][0], p["pos"][2]
                for d in cand:
                    if abs(d["pos"][0] - px) < 40 and abs(d["pos"][2] - pz) < 40:
                        if d.get("done") or not want:
                            done.append(i)
                        break
            if done:
                out[cid] = done
        # learned places count as visited
        return out

    @staticmethod
    def chest_open(p: dict, prog: dict) -> bool:
        return any(abs(x - p["pos"][0]) < 2 and abs(z - p["pos"][2]) < 2 and abs(y - p["pos"][1]) < 4 for x, y, z in prog.get("opened") or [])

    def cave_done(self, cave: dict, prog: dict) -> bool:
        """A grotto is finished when its chest is open. Its own, or the ones placed within 50 m of it. Without a
        chest: its ore vein was found, or its gold was taken. The few with none of these are marked by hand."""
        src = cave.get("src")
        if src in VEINS or src in MINES:
            info, ids = self.cat.get("gimmickTypes") or {}, MINES.get(src, ())
            return any(info.get(str(d.get("type")), "") == VEINS.get(src) or (str(d.get("uuid") or "")[:24] in ids and info.get(str(d.get("type")), "").startswith("Mine"))
                       for d in prog.get("discovered") or [])
        if src in LOOT:
            return any(math.dist(at, cave["pos"]) < 40 for at in (prog.get("bars") or []) + (prog.get("opened") or []))
        every = (self.cat.get("points") or {}).get("treasure") or []
        mine = [p for p in every if p.get("src") == cave.get("src")] or [p for p in every if math.dist(p["pos"], cave["pos"]) < 50]
        return bool(mine) and all(self.chest_open(p, prog) for p in mine)

    def artifacts_taken(self, prog: dict, pts: list[dict]) -> list[int]:
        """The sealed artifacts the player has: the object left in the world, or a finished step at that very spot (#25)."""
        spots = list(prog.get("taken") or []) + [[m["pos"][0], m["pos"][2]] for k, st in prog["missions"].items() if st == DONE
                 and (m := self.missions.get(k)) and m.get("pos") and m["name"].startswith("Challenge_SealedArtifact_")]
        return [i for i, p in enumerate(pts) if any(abs(x - p["pos"][0]) < 3 and abs(z - p["pos"][2]) < 3 for x, z in spots)]

    def owned(self, prog: dict | None) -> list[int]:
        """Catalog items the save shows the player holding, the mounts registered and the Honorary Greymanes."""
        if not prog:
            return []
        held, mine = set(prog.get("held") or []), set(prog.get("mercenaries") or [])
        return [i["key"] for i in self.catalog_items if (mine.intersection(i["chars"]) if i.get("chars") else i["key"] in held)] \
            + [p["key"] for p in self.people if p["char"] in mine]

    def trust(self, prog: dict | None) -> dict[int, int]:
        """Trust (0-100) with the people who can become Honorary Greymanes."""
        t = (prog or {}).get("trust") or {}
        return {p["char"]: t[p["char"]] for p in self.people if t.get(p["char"])}

    def overview(self, prog: dict | None, steam: dict) -> dict:
        ach = self.achievements(prog, steam)
        chs = self.chapters(prog)
        main_d = sum(c["done"] for c in chs)
        main_t = sum(c["total"] for c in chs)
        chal = self.challenges(prog)
        know = self.knowledge_summary(prog)
        dlc = self.dlc_story(prog)
        ach_d = sum(1 for a in ach if a["unlocked"])
        parts = [
            (ach_d, len(ach) or 1),
            (main_d, main_t or 1),
            (sum(c["done"] for c in chal), sum(c["total"] for c in chal) or 1),
            (sum(k["done"] for k in know), sum(k["total"] for k in know) or 1),
        ]
        pct = sum(d / t for d, t in parts) / len(parts) * 100
        return {
            "percent": round(pct, 1),
            "achievements": [ach_d, len(ach)],
            "main": [main_d, main_t],
            "dlc": [dlc["done"], dlc["total"]],
            "dlcStory": dlc,
            "challenges": [sum(c["done"] for c in chal), sum(c["total"] for c in chal)],
            "knowledge": [sum(k["done"] for k in know), sum(k["total"] for k in know)],
            "chapters": chs,
            "currentChapter": next((c for c in chs if c["done"] < c["total"]), chs[-1] if chs else None),
        }
