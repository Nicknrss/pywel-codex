"""Turn a parsed save into the player's progress: what is done, what is open."""

from __future__ import annotations

import math
import os
from pathlib import Path

from .reader import SaveBody, SaveError, load

DONE = 5  # QuestStateType value the game writes for completed quests/missions/stages


SAVE_REL = Path("Pearl Abyss") / "CD" / "save"


def save_root() -> Path:
    """Where the game keeps its saves: %LOCALAPPDATA% on Windows, the Proton prefix on Linux."""
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData/Local")
        return Path(base) / SAVE_REL
    for p in proton_save_roots():
        if p.is_dir():
            return p
    return Path.home() / ".local/share/Steam/steamapps/compatdata/3321460/pfx/drive_c/users/steamuser/AppData/Local" / SAVE_REL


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


def list_slots(root: Path | None = None) -> list[dict]:
    """Every slot folder with a save.save, newest first."""
    root = root or save_root()
    out = []
    if not root.is_dir():
        return out
    for user in root.iterdir():
        if not user.is_dir():
            continue
        for slot in user.iterdir():
            sp = slot / "save.save"
            if slot.is_dir() and sp.is_file():
                info = {"id": f"{user.name}/{slot.name}", "user": user.name, "slot": slot.name,
                        "path": str(sp), "mtime": sp.stat().st_mtime, "size": sp.stat().st_size,
                        "auto": slot.name.startswith("slot1") and len(slot.name) > 5}
                info.update(_lobby(slot / "lobby.save"))
                out.append(info)
    out.sort(key=lambda s: s["mtime"], reverse=True)
    return out


_LOBBY: dict[str, tuple[float, dict]] = {}


def _lobby(lp: Path) -> dict:
    """Slot summary from lobby.save, cached by modification time."""
    try:
        mt = lp.stat().st_mtime
    except OSError:
        return {}
    hit = _LOBBY.get(str(lp))
    if hit and hit[0] == mt:
        return hit[1]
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


def extract(body: SaveBody) -> dict:
    """Pull every progress signal the tracker uses out of a save body."""
    res: dict = {"ok": True}

    tr = body.first("TransformSaveData") or {}
    fields = tr.get("_fieldSaveDataList") or []
    cur = next((f for f in fields if f.get("_fieldInfoKey") == tr.get("_lastfieldInfoKey")), fields[0] if fields else None)
    if cur and cur.get("_position"):
        x, y, z = cur["_position"]
        res["player"] = {"x": x, "y": y, "z": z, "yaw": _yaw(cur.get("_rotation")), "field": cur.get("_fieldInfoKey")}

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

    merc = body.first("MercenaryClanSaveData") or {}
    res["mercenaries"] = [m.get("_characterKey") for m in merc.get("_mercenaryDataList", []) if isinstance(m, dict)]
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


def read_progress(path: str | Path) -> dict:
    return extract(load(path))
