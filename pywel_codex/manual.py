"""Manual progress, for players the tracker cannot read a save for (PlayStation, Xbox, or a PC
without the save): a short questionnaire (story chapter, factions, challenges, achievements)
plus quick marks anywhere in the app. It produces the same progress shape the save reader
does, so every page works the same way."""

from __future__ import annotations

import json
import math
import threading
import time
from pathlib import Path

from .compute import MAIN_CHAPTERS, Model
from .save.progress import DONE

EMPTY = {
    "enabled": False,      # use manual progress instead of the save
    "asked": False,        # the questionnaire was shown (answered or skipped)
    "platform": None,      # ps5 | xbox | pc
    "chapter": None,       # name of the chapter the player is on ("done" = story finished)
    "factions": [],        # faction keys whose quests are all done
    "challenges": [],      # challenge quest keys fully done
    "quests": {},          # quest key -> 1 done / 0 not done (quick marks override the answers)
    "missions": {},        # mission / step key -> 1 done / 0 not done
    "overQ": {},           # PC with a save: quest corrections the player confirmed over the save
    "overM": {},           # PC with a save: mission / step corrections
    "overP": {},           # PC with a save: map points marked by hand, category -> {"x,z": 1 done / 0 not done}
    "points": {},          # map category -> point indexes done
    "achievements": [],    # achievement ids unlocked
    "achAt": {},           # achievement id -> when it was marked (for "latest achievements")
    "know": [],            # journal entries already learned
    "own": {},             # item key -> 1 owned / 0 not (over what the save shows)
    "loveSkip": False,     # married to one witch: the other three love stories do not count as missing
    "updated": 0,
}


def apply_marks(model: Model, quests: dict, missions: dict, qmarks: dict, mmarks: dict) -> None:
    """Quest and step marks: done marks the step (and its own steps), not done clears it and its quest."""
    def steps_of(mk):
        return (model.missions.get(mk) or {}).get("steps") or []
    for qk, on in qmarks.items():
        q = model.quests.get(int(qk))
        if not q:
            continue
        if on:
            quests[q["key"]] = DONE
        else:
            quests.pop(q["key"], None)
        for mk in q["missions"]:
            for k in [mk, *steps_of(mk)]:
                if on:
                    missions[k] = DONE
                else:
                    missions.pop(k, None)
    for mk, on in mmarks.items():
        m = model.missions.get(int(mk))
        if not m:
            continue
        for k in [m["key"], *steps_of(m["key"])]:
            if on:
                missions[k] = DONE
            else:
                missions.pop(k, None)
        if not on:
            quests.pop(m["quest"], None)
            if m.get("parent"):
                missions.pop(m["parent"], None)


class Manual:
    def has_marks(self) -> bool:
        """Whether the player answered or marked anything."""
        return any(self.data.get(k) for k in EMPTY if k not in ("enabled", "asked", "platform", "loveSkip", "updated"))

    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.Lock()
        self.data = json.loads(json.dumps(EMPTY))
        if path.is_file():
            try:
                saved = json.loads(path.read_text("utf-8"))
                if isinstance(saved, dict):
                    self.data.update({k: v for k, v in saved.items() if k in EMPTY})
            except (OSError, ValueError):
                pass

    def update(self, patch: dict) -> dict:
        """Merge a patch. `quests` / `points` merge key by key; lists and flags replace."""
        with self._lock:
            for k, v in (patch or {}).items():
                if k not in EMPTY or k == "updated":
                    continue
                if k in ("quests", "missions", "overQ", "overM", "own") and isinstance(v, dict):
                    q = dict(self.data.get(k) or {})
                    for qk, on in v.items():
                        if on is None:
                            q.pop(str(qk), None)
                        else:
                            q[str(qk)] = 1 if on else 0
                    self.data[k] = q
                elif k == "overP" and isinstance(v, dict):
                    p = {c: dict(x) for c, x in (self.data.get("overP") or {}).items()}
                    for cid, spots in v.items():
                        p.setdefault(str(cid), {}).update({str(at): 1 if on else 0 for at, on in (spots or {}).items()})
                    self.data["overP"] = p
                elif k == "points" and isinstance(v, dict):
                    p = dict(self.data.get("points") or {})
                    for cid, idx in v.items():
                        p[str(cid)] = sorted({int(i) for i in idx or []})
                    self.data["points"] = p
                elif k == "know" and isinstance(v, dict):  # journal entries, one by one
                    ks = {int(x) for x in self.data.get("know") or []}
                    for kk, on in v.items():
                        (ks.add if on else ks.discard)(int(kk))
                    self.data["know"] = sorted(ks)
                elif k in ("factions", "challenges", "know"):
                    self.data[k] = sorted({int(x) for x in v or []})
                elif k == "achievements":
                    old = set(self.data.get(k) or [])
                    self.data[k] = sorted({str(x) for x in v or []})
                    at = dict(self.data.get("achAt") or {})
                    self.data["achAt"] = {a: at.get(a) or (0 if a in old else time.time()) for a in self.data[k]}
                elif k in ("enabled", "asked", "loveSkip"):
                    self.data[k] = bool(v)
                elif k in ("platform", "chapter"):
                    self.data[k] = str(v) if v else None
            self.data["updated"] = time.time()
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), "utf-8")
            tmp.replace(self.path)
            return dict(self.data)

    # -- progress ------------------------------------------------------------
    def progress(self, model: Model) -> dict:
        """A save-shaped progress dict built from the answers and quick marks."""
        d = self.data
        done: set[int] = set()
        # story: every chapter before the current one (all of them when the story is finished)
        ch = d.get("chapter")
        if ch:
            for name in MAIN_CHAPTERS:
                if name == ch:
                    break
                g = model.group_by_name.get(name)
                done.update(model.chapter_quests.get(g, []))
        for f in model.cat.get("factions", []):
            if f["key"] in set(d.get("factions") or []):
                done.update(f["quests"])
        done.update(int(x) for x in d.get("challenges") or [])
        for qk, on in (d.get("quests") or {}).items():
            (done.add if on else done.discard)(int(qk))
        quests, missions = {}, {}
        for qk in done:
            q = model.quests.get(qk)
            if not q:
                continue
            quests[qk] = DONE
            for mk in q["missions"]:
                missions[mk] = DONE
                for sk in (model.missions.get(mk) or {}).get("steps") or []:
                    missions[sk] = DONE
        apply_marks(model, quests, missions, {}, d.get("missions") or {})
        return {"manual": True, "quests": quests, "missions": missions, "missionPos": {}, "knowledge": [int(k) for k in d.get("know") or [] if int(k) in model.knowledge],
                "discovered": [], "tracked": None, "player": None, "character": None,
                "stagesDone": 0, "minigames": {}, "pins": [], "items": [], "mercenaries": []}

    def corrected(self, prog: dict | None, model: Model) -> dict | None:
        """The save's progress with the corrections the player confirmed (PC)."""
        oq, om = self.data.get("overQ") or {}, self.data.get("overM") or {}
        if not prog or not (oq or om):
            return prog
        quests, missions = dict(prog["quests"]), dict(prog["missions"])
        apply_marks(model, quests, missions, oq, om)
        return {**prog, "quests": quests, "missions": missions}

    def points_over(self, done: dict, model: Model) -> dict:
        """The points the save shows as done, with the ones the player marked by hand (PC). The ones marked before
        the save took over stay too: the save says nothing about points that belong to no quest."""
        out = dict(done)
        for cid, idx in (self.data.get("points") or {}).items():
            pts = (model.cat.get("points") or {}).get(cid) or []
            mine = {i for i in idx if i < len(pts) and not pts[i].get("mission")}
            if mine:
                out[cid] = sorted(mine | set(out.get(cid) or []))
        for cid, spots in (self.data.get("overP") or {}).items():
            on = set(out.get(cid) or [])
            for i, p in enumerate((model.cat.get("points") or {}).get(cid) or []):
                v = spots.get(f"{math.floor(p['pos'][0] + 0.5)},{math.floor(p['pos'][2] + 0.5)}")  # rounds as the page does
                if v is not None:
                    (on.add if v else on.discard)(i)
            out[cid] = sorted(on)
        return out

    def points_done(self) -> dict:
        return {k: list(v) for k, v in (self.data.get("points") or {}).items() if v}

    def without_steam(self, st: dict, measured: list[dict]) -> dict:
        """Achievements of a PC with no Steam (Epic, Xbox app): what the save shows as complete counts as
        unlocked, the rest is marked by hand."""
        full = {a["id"] for a in measured if a["progress"] and a["progress"][0] >= a["progress"][1]}
        st = self.steam(st)
        items = [{**a, "unlocked": a["unlocked"] or a["id"] in full, "fromSave": a["id"] in full} for a in st["items"]]
        return {**st, "items": items, "unlocked": sum(i["unlocked"] for i in items), "manual": False}

    def steam(self, st: dict) -> dict:
        """Achievements with the manual marks applied (console players have no Steam record)."""
        on = set(self.data.get("achievements") or [])
        at = self.data.get("achAt") or {}
        items = [{**a, "unlocked": a["id"] in on, "time": at.get(a["id"]) or 0} for a in st.get("items", [])]
        return {**st, "items": items, "unlocked": sum(i["unlocked"] for i in items), "manual": True}
