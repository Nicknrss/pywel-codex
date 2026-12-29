"""Turn a parsed save into the player's progress: what is done, what is open."""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

from .reader import SaveBody, SaveError, load, settled

DONE = 5  # QuestStateType value the game writes for completed quests/missions/stages


SAVE_REL = Path("Pearl Abyss") / "CD" / "save"


def save_root() -> Path:
    """Where the game keeps its saves: %LOCALAPPDATA% on Windows, the Proton prefix on Linux."""
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData/Local")
        return Path(base) / SAVE_REL
    if sys.platform == "darwin":
        rs = save_roots()
        return next((r for r in rs if r.is_dir()), rs[0])
    for p in proton_save_roots():
        if p.is_dir():
            return p
    return Path.home() / ".local/share/Steam/steamapps/compatdata/3321460/pfx/drive_c/users/steamuser/AppData/Local" / SAVE_REL


def save_roots() -> list[Path]:
    """Every folder the game may keep saves in: on a Mac, Steam's and the App Store's copy use different ones."""
    if sys.platform == "darwin":
        home = Path.home() / "Library"
        rel = Path("Application Support") / SAVE_REL
        return [home / rel, home / "Containers" / "com.pearlabyss.CrimsonDesert" / "Data" / "Library" / rel]
    if os.name == "nt":
        from .. import stores
        return stores.save_dirs(save_root())
    return [save_root()]


def proton_save_roots() -> list[Path]:
    from ..steam import APP_IDS, library_folders, steam_root
    out = []
    root = steam_root()
    for lib in library_folders(root) if root else []:
        for app in APP_IDS:
            users = lib / "steamapps" / "compatdata" / str(app) / "pfx" / "drive_c" / "users"
            if users.is_dir():
                for u in users.iterdir():
                    out.append(u / "AppData" / "Local" / SAVE_REL)
    return out


def _folders(d: Path) -> list[Path]:
    try:
        return [x for x in d.iterdir() if x.is_dir()]
    except OSError:
        return []


def _chosen(root: Path) -> tuple[list[Path], list[Path]]:
    """What is in the folder the player typed: (storages of the Xbox app, slot folders). Any folder will do, from
    the slot itself (or the file in it) to one far above."""
    from .. import stores
    root = Path(os.path.expandvars(str(root).strip().strip('"'))).expanduser()
    try:
        if root.is_file():
            root = root.parent
        for d in (root, root.parent):  # the storage, or one of the folders with a random name inside it
            if (d / "containers.index").is_file():
                return [d], []
        if (root / "save.save").is_file():
            root = root.parent.parent
        elif any(root.glob("slot*/save.save")):
            root = root.parent
        boxes = [i.parent for i in root.glob("*/containers.index")]
        slots = [sp.parent for sp in root.glob("*/*/save.save")]
    except OSError:
        return [], []
    return (boxes, slots) if boxes or slots else stores.search(root)


def list_slots(root: Path | None = None) -> list[dict]:
    """Every save slot, newest first: the folders of Steam and Epic, and the Xbox app's storage. With `root`, those
    of the folder chosen by hand; if it holds none, the usual places are still looked at."""
    from .. import stores
    out = _slots(*_chosen(root)) if root else []
    if not out:
        out = _slots(stores.wgs_users(), [slot for r in save_roots() for user in _folders(r) for slot in _folders(user)])
    from ..xbox import cloud_dir
    for box, sp in [(b, p) for b in ("xbox", "ps5", "file") for p in cloud_dir(b).glob("*/save.save")]:  # downloaded from a console
        try:
            st, slot = sp.stat(), sp.parent.name
        except OSError:
            continue
        out.append({"id": f"{box}-cloud/{slot}", "user": f"{box}-cloud", "slot": slot, "store": f"{box}-cloud", "path": str(sp),
                    "mtime": st.st_mtime, "size": st.st_size, "auto": slot.startswith("slot1") and len(slot) > 5,
                    **_lobby(sp.parent / "lobby.save")})
    out.sort(key=lambda s: s["mtime"], reverse=True)
    return out


def _slots(boxes: list[Path], folders: list[Path]) -> list[dict]:
    from .. import stores
    out, seen = [], set()
    for box in boxes:
        for s in stores.wgs_slots(box):
            info = {"id": f"xbox-{box.name[:16]}/{s['slot']}", "user": box.name, "slot": s["slot"], "store": "xbox",
                    "path": str(s["save"]), "mtime": s["stat"].st_mtime, "size": s["stat"].st_size,
                    "auto": s["slot"].startswith("slot1") and len(s["slot"]) > 5}
            if s["lobby"]:
                info.update(_lobby(s["lobby"]))
            out.append(info)
    for slot in folders:
        sp, user = slot / "save.save", slot.parent
        try:
            st = sp.stat()
        except OSError:  # the game makes the file anew each time it saves: gone for a moment
            continue
        if st.st_size:
            sid = f"{user.name}/{slot.name}"
            if sid in seen:  # the same account in the folders of two stores
                sid = f"{user.parent.parent.name}-{sid}"
            seen.add(sid)
            info = {"id": sid, "user": user.name, "slot": slot.name,
                    "path": str(sp), "mtime": st.st_mtime, "size": st.st_size,
                    "auto": slot.name.startswith("slot1") and len(slot.name) > 5}
            info.update(_lobby(slot / "lobby.save"))
            out.append(info)
    return out


_LOBBY: dict[str, tuple[float, dict]] = {}


def _lobby(lp: Path) -> dict:
    """Slot summary from lobby.save, cached by modification time."""
    try:
        mt = lp.stat().st_mtime
    except OSError:
        return {}
    hit = _LOBBY.get(str(lp))
    if hit and (hit[0] == mt or not settled(lp)):
        return hit[1]
    if not settled(lp):
        return {}
    out = {}
    try:
        sd = load(lp).first("LobbySaveData") or {}
        s = sd.get("_slotSaveData") or {}
        if isinstance(s, dict):
            out = {"level": s.get("_level"), "mainQuest": s.get("_slotDisplayNameMainQuestKey"),
                   "mission": s.get("_slotDisplayNameMissionKey"), "character": s.get("_characterKey"),
                   "customName": s.get("_customDisplayName") or ""}
    except (SaveError, OSError, ValueError, KeyError):
        pass
    _LOBBY[str(lp)] = (mt, out)
    return out


def _yaw(q) -> float:
    if not q or len(q) != 4:
        return 0.0
    x, y, z, w = q
    return math.degrees(math.atan2(2 * (w * y + x * z), 1 - 2 * (y * y + z * z)))


HEROES = {1: "kliff", 4: "damian", 6: "oongka"}  # character keys of the three who can be played


def heroes(kliff: dict | None, clan: dict) -> list[dict]:
    """Where each playable character stands. The save's own transform is Kliff's, whoever is being played;
    the others are in the clan's list, with the place they stand in."""
    out = [{**kliff, "id": "kliff"}] if kliff else []
    for m in clan.get("_mercenaryDataList") or []:
        hero, pos = HEROES.get((m or {}).get("_characterKey")), (m or {}).get("_spawnPosition")
        if hero and hero != "kliff" and isinstance(pos, list) and len(pos) == 3 and any(pos):
            out.append({"x": pos[0], "y": pos[1], "z": pos[2], "yaw": math.degrees(m.get("_spawnYaw") or 0.0),
                        "field": m.get("_spawnFieldInfoKey"), "id": hero})
    return out


# object and state of a lit nexus. In 12 saves: on every finished one, on none of the others
NEXUS_LIT = (1003226, 353047760)
# a sealed artifact already taken: in 12 saves, there exactly when the challenge's "get the artifact" step is done
ARTIFACT_TAKEN = (1004255, 2255254665)
# the lid of each kind of chest: kept once the chest is opened. In 12 saves, on every chest the game lists as found, and on
# none of those left closed on the Abyss islands already finished. web/savefile.js has the same list
LIDS = frozenset({
    1000426, 1000427, 1000428, 1000429, 1001821, 1001822, 1001895, 1001947, 1001970, 1001987, 1005282,
    1008984, 1010165, 1012374, 1012487, 1013338, 1013708, 1014017, 16050001, 16050005, 16050006, 16050007,
    16050035, 16070008, 16070009, 16070010, 16070011, 16070012, 16070013, 16070014, 16070015, 16070016,
    16070017, 16070018, 16070019, 16070021, 16070022, 16070024, 16070025, 16070026, 16070028, 16070029,
    16070031, 16070035, 16070036, 16070037, 16070038, 16070039, 16070040, 16070041, 16070042, 16070043
})
LID_OPEN = 2255254665
# gold and silver bars lying in the world: kept once taken, in the same state as the lids
BARS = frozenset({1000712, 1010321, 1010322, 1010323, 1010324, 1010325})


def extract(body: SaveBody) -> dict:
    """Pull every progress signal the tracker uses out of a save body."""
    res: dict = {"ok": True}

    tr = body.first("TransformSaveData") or {}
    fields = tr.get("_fieldSaveDataList") or []
    cur = next((f for f in fields if f.get("_fieldInfoKey") == tr.get("_lastfieldInfoKey")), fields[0] if fields else None)
    if cur and cur.get("_position"):
        x, y, z = cur["_position"]
        res["player"] = {"x": x, "y": y, "z": z, "yaw": _yaw(cur.get("_rotation")), "field": cur.get("_fieldInfoKey")}

    clan = body.first("MercenaryClanSaveData") or {}
    res["heroes"] = heroes(res.get("player"), clan)
    playing = HEROES.get(clan.get("_lastFocusCharacterKey"))
    if res["heroes"]:  # no place known for the one being played: Kliff's, as before
        res["player"] = next((h for h in res["heroes"] if h["id"] == playing), res["heroes"][0])

    cs = body.first("CharacterStatusSaveData") or {}
    res["character"] = {"key": cs.get("_characterKey"), "level": cs.get("_level"),
                        "hp": cs.get("_currentHp"), "skillPoints": cs.get("_remainSkillPoint")}

    q = body.first("QuestSaveData") or {}
    res["quests"] = {x["_questKey"]: x.get("_state", 0) for x in q.get("_questStateList", []) if "_questKey" in x}
    res["missions"] = {x["_key"]: x.get("_state", 0) for x in q.get("_missionStateList", []) if "_key" in x}
    res["missionPos"] = {x["_key"]: x["_uiPosition"] for x in q.get("_missionStateList", [])
                         if x.get("_uiPosition") and x.get("_state") != DONE}
    res["stagesDone"] = sum(1 for x in q.get("_stageStateData", []) if x.get("_state") == DONE)
    res["tracked"] = q.get("_savedTraceMissionKey")
    res["lastMainQuest"] = q.get("_lastCompletedMainQuestKey")

    k = body.first("KnowledgeSaveData") or {}
    res["knowledge"] = [x["_key"] for x in k.get("_list", []) if "_key" in x]

    d = body.first("DiscoveredLevelGimmickSceneObjectSaveData") or {}
    disc = []
    for x in d.get("_discoveredLevelGimmickSceneObjectSaveDataList", []):
        disc.append({"type": x.get("_levelGimmickSceneObjectInfoKey"), "uuid": x.get("_sceneObjectUuid"),
                     "pos": x.get("_fogPivotPosition"), "done": bool(x.get("_isCompleted")),
                     "found": bool(x.get("_isDiscoverd"))})
    res["discovered"] = disc
    res["found"] = [d["uuid"][:24] for d in disc if isinstance(d["uuid"], str)]  # by id: which ones, see nexus_ids.py

    # the Abyss nexuses that are lit: the save keeps the object of each one, in its lit state
    # and the sealed artifacts taken, in the same list
    objs = [((x.get("_gimmickInfoKey"), x.get("_initStateNameHash")), t[-3:]) for o in body.all("FieldSaveData")
            for x in o.get("_fieldGimmickSaveDataList") or [] if isinstance(x, dict) and len(t := x.get("_originSpawnTransform") or []) == 10]
    res["lit"] = [[x, z] for k, (x, _, z) in objs if k == NEXUS_LIT]
    res["taken"] = [[x, z] for k, (x, _, z) in objs if k == ARTIFACT_TAKEN]
    res["opened"] = [list(at) for k, at in objs if k[0] in LIDS and k[1] == LID_OPEN]
    res["bars"] = [list(at) for k, at in objs if k[0] in BARS and k[1] == LID_OPEN]

    res["fog"] = fog_grid(body)

    misc = body.first("ContentsMiscSaveData") or {}
    res["minigames"] = {x.get("_key"): x.get("_record") for x in misc.get("_miniGameRecords", []) if isinstance(x, dict)}

    pins = []
    for o in body.objects:
        for key in ("_pinMarkerIconSaveDataList", "_pinMarkerList"):
            for p in o.get(key, []) or []:
                if isinstance(p, dict) and p.get("_iconPosition"):
                    pins.append(p["_iconPosition"])
    res["pins"] = pins

    inv = body.first("InventorySaveData") or {}
    items = {}
    for bag in inv.get("_inventorylist", []):
        for it in bag.get("_itemList", []) or []:
            if isinstance(it, dict) and it.get("_itemKey"):
                items[it["_itemKey"]] = items.get(it["_itemKey"], 0) + int(it.get("_stackCount", 1) or 1)
    res["items"] = items
    eq = body.first("EquipmentSaveData") or {}
    res["equipped"] = [e["_item"]["_itemKey"] for e in eq.get("_list", []) or []
                       if isinstance(e, dict) and isinstance(e.get("_item"), dict) and e["_item"].get("_itemKey")]

    # everything the player holds: bags, storage, what each hero and mount wears, runes in sockets
    held: set[int] = set()

    def walk(o):
        if isinstance(o, dict):
            if o.get("_itemKey") and ("_itemNo" in o or "_currentEndurance" in o):
                held.add(int(o["_itemKey"]))
            for v in o.values():
                if isinstance(v, (dict, list)):
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                if isinstance(v, (dict, list)):
                    walk(v)

    for tn in ("InventorySaveData", "EquipmentSaveData", "MercenaryClanSaveData"):
        for o in body.all(tn):
            walk(o)
    res["held"] = sorted(held | set(items) | set(res["equipped"]))

    merc = body.first("MercenaryClanSaveData") or {}
    res["mercenaries"] = [m.get("_characterKey") for m in merc.get("_mercenaryDataList", []) if isinstance(m, dict)]

    # Trust with each person, 0 to 100
    fr = body.first("FriendlySaveData") or {}
    res["trust"] = {x["_characterKey"]: int((x.get("_levelData") or {}).get("_exp") or 0)
                    for x in fr.get("_friendlyDataList") or [] if isinstance(x, dict) and x.get("_characterKey")}
    return res


FOG_W = 3488  # the map fog: one bit per 10 world units, on the grid of the game's region bitmap


def fog_grid(body: SaveBody):
    """Where the player has been, from the save's map fog (a run-length coded bitmap, 8 cells a
    byte, low bit first): a FOG_W x FOG_W bool array, or None."""
    import numpy as np
    f = (body.first("FogSaveData") or {}).get("_fogRLESaveData") or {}
    codes, lens = f.get("_codeList"), f.get("_lengthList")
    if not codes or not lens or len(codes) != len(lens):
        return None
    try:
        by = np.repeat(np.asarray(codes, np.uint8), np.asarray(lens, np.int64))
        bits = np.unpackbits(by, bitorder="little")
        if bits.size < FOG_W * FOG_W:
            return None
        return bits[:FOG_W * FOG_W].reshape(FOG_W, FOG_W).astype(bool)
    except Exception:
        return None


NEEDED = {"QuestSaveData", "KnowledgeSaveData", "DiscoveredLevelGimmickSceneObjectSaveData", "InventorySaveData", "EquipmentSaveData",
          "MercenaryClanSaveData"}  # what the progress is made of


def read_progress(path: str | Path) -> dict:
    body = load(path)
    res = extract(body)
    if not res["quests"] and not res["missions"]:  # never a silent 0%
        raise SaveError("no quests were found in it")
    res["partial"] = sorted(body.partial & NEEDED)
    return res
