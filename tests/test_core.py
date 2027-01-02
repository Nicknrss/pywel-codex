"""Unit tests that run without the game; integration tests skip when it is absent."""

import json
import os
import re
import sys
from pathlib import Path

import pytest

from pywel_codex import mapgen, steam
from pywel_codex.compute import Model
from pywel_codex.gamefs import lz4
from pywel_codex.gamefs.archive import checksum
from pywel_codex.save.progress import DONE, list_slots, read_progress


def test_lz4_literals_and_overlap():
    # token: 3 literals "abc", match offset 3 length 4+5=9 -> "abc" repeated
    block = bytes([0x35]) + b"abc" + (3).to_bytes(2, "little")
    assert lz4.decompress(block, 12) == b"abcabcabcabc"


def test_lz4_rejects_bad_offset():
    with pytest.raises(lz4.LZ4Error):
        lz4.decompress(bytes([0x10]) + b"a" + (9).to_bytes(2, "little"), 10)


def test_checksum_stable():
    assert checksum(b"Quest_Silver_Armor_Boss_Celester") == checksum(b"Quest_Silver_Armor_Boss_Celester")
    assert checksum(b"a") != checksum(b"b")


def test_projection_roundtrip():
    p = mapgen.projection()
    # world -> zoom-0 pixel -> world
    x, z = -9674.6, 212.6
    px, py = x * p["a"] + p["b"], z * p["c"] + p["d"]
    assert 0 < px < p["size"] and 0 < py < p["size"]
    assert abs((px - p["b"]) / p["a"] - x) < 1e-6
    assert abs((py - p["d"]) / p["c"] - z) < 1e-6


def _catalog():
    return {
        "chapters": [{"key": 1001, "name": "Chapter_1", "title": "Capítulo 1"}],
        "quests": {
            "1": {"key": 1, "name": "Quest_A", "title": "A", "subtitle": "", "desc": "", "group": 1001, "faction": 7, "missions": [10, 11], "pos": [0, 0, 0]},
            "2": {"key": 2, "name": "Challenge_Maze", "title": "Labirinto", "subtitle": "", "desc": "", "group": 6002, "faction": None, "missions": [20], "pos": None},
            "3": {"key": 3, "name": "Quest_Node_X", "title": "X", "subtitle": "", "desc": "", "group": 0, "faction": 7, "missions": [], "pos": None, "meta": True},
        },
        "missions": {
            "10": {"key": 10, "title": "m1", "quest": 1, "parent": None, "steps": []},
            "11": {"key": 11, "title": "m2", "quest": 1, "parent": None, "steps": []},
            "20": {"key": 20, "title": "maze1", "quest": 2, "parent": None, "steps": []},
        },
        "knowledge": {"100": {"key": 100, "title": "K", "group": 50}},
        "knowledgeGroups": {"50": {"key": 50, "title": "G", "desc": "", "parent": 0, "items": [100], "children": [51]},
                            "51": {"key": 51, "title": "G2", "desc": "", "parent": 50, "items": [], "children": []}},
        "nodes": [{"key": 9, "title": "Vila", "pos": [10, 0, 10], "knowledge": 100}],
        "gates": [],
        "factions": [{"key": 7, "title": "Família", "desc": "", "quests": [1, 3]}],
    }


def test_model_progress():
    m = Model(_catalog())
    prog = {"quests": {1: 2}, "missions": {10: DONE}, "knowledge": [100], "missionPos": {11: [5, 0, 5]},
            "player": {"x": 0, "y": 0, "z": 0}}
    assert m.quest_progress(prog, 1) == (1, 2)
    assert m.chapter_progress(prog, "Chapter_1") == (0, 1)
    f = m.factions(prog)
    assert f[0]["total"] == 1  # meta quest excluded
    steam_data = {"items": [{"id": "MazeHunter", "name": "x", "unlocked": False}]}
    a = m.achievements(prog, steam_data)
    assert a[0]["progress"] == [0, 1]
    nb = m.nearby(prog, 100)
    assert nb["nodes"][0]["known"] is True
    assert nb["missions"][0]["title"] == "m2"
    ov = m.overview(prog, steam_data)
    assert 0 <= ov["percent"] <= 100


def test_steam_icon_url():
    assert steam._icon_url(3321460, "abc.jpg").endswith("/apps/3321460/abc.jpg")
    assert steam._icon_url(1, "") == ""


@pytest.mark.skipif(not list_slots(), reason="no Crimson Desert saves on this machine")
def test_real_save_reads():
    p = read_progress(list_slots()[0]["path"])
    assert p["player"] and isinstance(p["quests"], dict) and p["knowledge"]


def test_tracked_mission():
    m = Model(_catalog())
    assert m.tracked(None) is None
    tr = m.tracked({"tracked": 11, "missionPos": {11: [5, 0, 5]}, "quests": {}, "missions": {}})
    assert tr and tr["quest"] == 1


def test_updater_version_compare():
    from pywel_codex.updater import _ver, asset_name_matches
    assert _ver("v0.2.0") > _ver("0.1.9")
    assert _ver("0.10.0") > _ver("0.9.3")
    if os.name == "nt":
        assert asset_name_matches("PywelCodex-Setup-0.2.0.exe")
        assert not asset_name_matches("PywelCodex-0.2.0-linux-x86_64.tar.gz")
    elif sys.platform == "darwin":
        from pywel_codex.updater import MAC_ASSET
        assert asset_name_matches(MAC_ASSET) and not asset_name_matches("PywelCodex-linux-x86_64.tar.gz")
    else:
        assert asset_name_matches("PywelCodex-0.2.0-linux-x86_64.tar.gz")


def test_save_root_platform():
    from pywel_codex.save.progress import save_root
    r = save_root()
    assert r.parts[-2:] == ("CD", "save")


def test_frontend_parses():
    """The web bundle stays syntactically valid (needs node; skipped otherwise)."""
    import shutil, subprocess
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    web = Path(__file__).resolve().parent.parent / "pywel_codex" / "web"
    for f in ("core.js", "mapview.js", "pages.js", "app.js", "i18n.js"):
        subprocess.run([node, "--check", str(web / f)], check=True)


def test_region_bitmap_resample_and_label():
    import numpy as np
    bmp = np.zeros((mapgen.BMP_W, mapgen.BMP_W), np.uint16)
    bmp[1000:2000, 1000:2000] = 7
    ids, inside = mapgen._resample_bitmap(bmp, 800)
    assert inside.any() and not inside.all()  # the bitmap covers part of the 51,200-unit grid
    assert (ids == 7).sum() > 0
    # world position of the block centre lands inside it
    ys, xs = np.nonzero(ids == 7)
    step = mapgen.GRID_UNITS / 800
    wx = mapgen.ORIGIN_X + (xs.mean() + 0.5) * step
    wz = mapgen.ORIGIN_Z - (ys.mean() + 0.5) * step
    assert abs(wx - (mapgen.BMP_X0 + 1500 * mapgen.BMP_UPP)) < 2 * step
    assert abs(wz - (mapgen.BMP_Z0 - 1500 * mapgen.BMP_UPP)) < 2 * step
    m = np.zeros((60, 60), bool)
    m[10:50, 5:25] = True
    x, y, n = mapgen._label_point(m)
    assert m[y, x] and n == 800 and 10 <= x <= 20


def test_projection_has_abyss_height():
    assert mapgen.projection()["abyssY"] > 1000


def test_manual_progress(tmp_path):
    from pywel_codex.manual import Manual
    cat = _catalog()
    cat["chapters"] += [{"key": 1002, "name": "Chapter_2", "title": ""}]
    model = Model(cat)
    m = Manual(tmp_path / "manual.json")
    assert m.progress(model)["quests"] == {}
    m.update({"enabled": True, "chapter": "Chapter_2", "factions": [], "challenges": [2]})
    prog = m.progress(model)
    assert prog["quests"].get(1) == DONE and prog["missions"].get(10) == DONE  # chapter 1 is before chapter 2
    assert prog["quests"].get(2) == DONE  # the maze challenge
    m.update({"quests": {"1": False}})
    assert 1 not in m.progress(model)["quests"]
    m.update({"quests": {"1": None}})  # clearing a quick mark restores the answer
    assert m.progress(model)["quests"].get(1) == DONE
    assert Manual(tmp_path / "manual.json").data["enabled"] is True  # persisted
    st = m.steam({"items": [{"id": "A", "unlocked": True, "time": 5}, {"id": "B", "unlocked": False}]})
    assert st["unlocked"] == 0
    m.update({"achievements": ["B"]})
    assert [i["unlocked"] for i in m.steam({"items": [{"id": "A"}, {"id": "B"}]})["items"]] == [False, True]


def test_great_ocean_sector_and_world_warp():
    import numpy as np
    from pywel_codex import mapgen as M
    x, z = -3000.0, -9000.0
    assert np.allclose(M.sea_to_world(*M.sea_to_map(x, z)), (x, z))
    v = np.array([0, 4, 13, 260, 23044, 13060 + 1], np.uint16)  # only (area << 8) | 4 is the sea
    assert M._sea_sector(v).tolist() == [False, False, False, True, True, False]
    # the textures draw every world point enlarged: a texture pixel where the texture draws a
    # point is found, after the warp, at the point's real (world) place, on the mainland too
    for x, z in ((-3000.0, -9000.0), (-9860.0, 200.0), (-5000.0, 3600.0)):
        a = np.zeros((M.FULL, M.FULL), np.uint8)
        tu = int((M.sea_to_map(x, z)[0] - M.ORIGIN_X) / M.UPP)
        tv = int((M.ORIGIN_Z - M.sea_to_map(x, z)[1]) / M.UPP)
        a[tv - 3:tv + 4, tu - 3:tu + 4] = 255
        out = M._to_world(a)
        wu, wv = int((x - M.ORIGIN_X) / M.UPP), int((M.ORIGIN_Z - z) / M.UPP)
        assert out[wv, wu] > 100
        if abs(tu - wu) + abs(tv - wv) > 20:
            assert out[tv, tu] == 0


def test_chest_records():
    import struct
    from pywel_codex.data.points import CHEST_OFF, CHEST_SIG, chests
    pos = (-9180.5, 1835.25, -4423.0)
    tile = (-10, -5)
    tiled = (pos[0] - tile[0] * 1000, pos[1], pos[2] - tile[1] * 1000)
    rec = struct.pack("<20f", 1, 1, 1, 0, 0, 0, 1, *pos, 0, 0, 0, 0, 0, 0, 0, *tiled) + struct.pack("<hh", *tile)
    blob = b"\0" * 40 + rec + b"\0" * (CHEST_OFF - len(rec)) + CHEST_SIG + b"\0" * 8
    got = chests(blob)
    assert len(got) == 1 and all(abs(a - b) < 1e-2 for a, b in zip(got[0], pos))
    # local (prefab) coordinates near the origin are skipped
    near = struct.pack("<20f", 1, 1, 1, 0, 0, 0, 1, 10, 0, 20, 0, 0, 0, 0, 0, 0, 0, 10, 0, 20) + struct.pack("<hh", 0, 0)
    assert chests(near + b"\0" * (CHEST_OFF - len(near)) + CHEST_SIG) == []


def test_border_lines_trace_a_square():
    import numpy as np
    a = np.full((40, 40), 3, np.int64)  # only borders between two labelled areas count (not coasts)
    a[10:30, 10:30] = 7
    lines = mapgen._border_lines([(2, a)], 40)
    assert lines and all(cls == 2 for cls, _ in lines)
    pts = [v for _, f in lines for v in f]
    xs, zs = pts[0::2], pts[1::2]
    step = mapgen.GRID_UNITS / 40
    assert mapgen.ORIGIN_X + 9 * step < min(xs) and max(xs) < mapgen.ORIGIN_X + 31 * step
    assert mapgen.ORIGIN_Z - 31 * step < min(zs) and max(zs) < mapgen.ORIGIN_Z - 9 * step


def test_fog_decodes_low_bit_first():
    import numpy as np
    from pywel_codex.save.progress import FOG_W, fog_grid

    class Body:
        def __init__(self, d): self.d = d
        def first(self, name): return self.d.get(name)

    n = FOG_W * FOG_W // 8
    fog = {"FogSaveData": {"_fogRLESaveData": {"_codeList": [0, 1, 0], "_lengthList": [5, 1, n - 6]}}}
    g = fog_grid(Body(fog))
    assert g.shape == (FOG_W, FOG_W) and g.sum() == 1 and g[0, 40]
    assert fog_grid(Body({})) is None


def test_versions_order_betas_before_finals():
    from pywel_codex.updater import _ver
    assert _ver("v0.5.0") < _ver("v1.0.0-beta") < _ver("v1.0.0-beta.2") < _ver("v1.0.0") < _ver("v1.0.1")
    assert _ver("1.0.0-beta") == _ver("v1.0.0-beta")


def test_live_position_plausibility():
    from pywel_codex.live import _plausible
    assert _plausible((-9536.9, 651.8, 572.0))
    assert not _plausible(None)
    assert not _plausible((0.0, 0.0, 0.0))
    assert not _plausible((float("nan"), 1.0, 1.0))
    assert not _plausible((969156.0, 0.0, 0.0))


def test_updater_falls_back_to_release_page(monkeypatch):
    from pywel_codex import updater as U

    def boom(*a, **k):
        raise OSError("HTTP 403 rate limit exceeded")
    monkeypatch.setattr(U, "_get", boom)
    monkeypatch.setattr(U, "latest_from_page", lambda: ("v99.0.0", U.PAGE))
    st = U.Updater().check()
    assert st["available"] and st["latest"] == "99.0.0" and st["hasAsset"] and not st["error"]


def test_faction_kingdoms_and_shops():
    from types import SimpleNamespace as R
    from pywel_codex.data import sources

    def row(key, name, order):
        return R(key=key, name=name, data=bytes(4) + bytes([order]) + bytes(40))
    rows = [row(1, "Faction_Graymane", 1), row(2, "Faction_Celeste_Hernand", 2), row(3, "Faction_Serkis", 3),
            row(4, "Faction_Hernand_Daily", 31), row(5, "Faction_Thorel_Demeniss", 35), row(6, "Faction_Wells", 42),
            row(7, "Faction_Empty_Misc", 129)]
    fac = {r.key: {"key": r.key, "name": r.name} for r in rows}
    sources.faction_meta(fac, rows)
    assert [fac[k]["kingdom"] for k in range(1, 8)] == ["graymane", "hernand", "hernand", "hernand", "demeniss", "demeniss", "other"]
    assert fac[4]["kind"] == "daily" and fac[3]["kind"] == "house"

    class T:
        def rows(self, name):
            assert name == "storeinfo"
            return [R(key=1, name="Store_Her_Tavern"), R(key=2, name="Store_Cal_Tavern"), R(key=3, name="Store_Her_Stable"),
                    R(key=4, name="Store_Her_Owner_1"), R(key=5, name="Store_Nowhere_Tavern")]
    nodes = [{"key": 10, "name": "Node_Her_HernandCastle"}, {"key": 11, "name": "Node_Cal_CalphadeCastle"}]
    got = [(s["type"], s["node"]) for s in sources.shops(T(), nodes)]
    assert got == [("Tavern", 10), ("Tavern", 11), ("Stable", 10)]


def test_step_marks_and_save_corrections(tmp_path):
    from pywel_codex.manual import Manual
    model = Model(_catalog())
    m = Manual(tmp_path / "manual.json")
    m.update({"enabled": True, "missions": {"10": True}})
    prog = m.progress(model)
    assert prog["missions"].get(10) == DONE and 11 not in prog["missions"] and 1 not in prog["quests"]
    # PC: the save says quest 1 is done; the player corrects one of its steps to "not done"
    save = {"quests": {1: DONE}, "missions": {10: DONE, 11: DONE}}
    m2 = Manual(tmp_path / "pc.json")
    assert m2.corrected(save, model) is save  # nothing corrected: the save as it is
    m2.update({"overM": {"11": False}})
    fixed = m2.corrected(save, model)
    assert 11 not in fixed["missions"] and 1 not in fixed["quests"] and fixed["missions"][10] == DONE
    assert save["quests"] == {1: DONE}  # the save's own data is never changed
    m2.update({"overM": {"11": None}, "overQ": {"2": True}})
    fixed = m2.corrected(save, model)
    assert fixed["quests"].get(1) == DONE and fixed["quests"].get(2) == DONE and fixed["missions"].get(20) == DONE


def test_dye_colors_read_bgra():
    import struct
    from pywel_codex.data.sources import dye_colors

    class Row:
        def __init__(self, data):
            self.data = data

    class T:
        def rows(self, name):
            rec = bytes([0x10, 0x20, 0xf0, 0xff]) + b"\x01\x01\x03\x24\x00" + struct.pack("<I", 1001287)
            return [Row(b"\x00" * 17 + rec * 3)]

    kn = {1001287: {"name": "Knowledge_Her_DyeColor_1"}}
    dye_colors(T(), kn)
    assert kn[1001287]["color"] == "#f02010" and kn[1001287]["sw"] == ["#f02010"]


def test_minigame_where_links_tracks_and_teachers():
    from pywel_codex.data import steploc
    quests = {1: {"name": "Contents_MiniGame_Race", "missions": [10]},
              2: {"name": "Quest_Node_X_HorseRace_Normal", "missions": [20]},
              3: {"name": "Quest_Other", "missions": [30]}}
    missions = {10: {"name": "Minigame_HorseRace", "steps": []},
                20: {"name": "Mission_X_HorseRace_Start", "quest": 2, "pos": [1, 2, 3]},
                30: {"name": "Mission_Unrelated", "quest": 3, "pos": [4, 5, 6]}}
    nodes = [{"key": 7, "name": "Node_Dem_GoldenHoofHorseRace", "pos": [0, 0, 0]},
             {"key": 8, "name": "Node_Elsewhere", "pos": [9, 9, 9]}]
    steploc.minigame_where(quests, missions, nodes)
    assert quests[1]["where"] == [{"node": 7}, {"mission": 20}]
    assert "where" not in quests[3]


def test_old_default_theme_moves_to_the_new_one_once(tmp_path):
    import json
    from pywel_codex.settings import Settings
    f = tmp_path / "settings.json"
    f.write_text(json.dumps({"palette": "graphite"}), "utf-8")
    s = Settings(f)
    assert s.get("palette") == "stone"
    s.set("palette", "graphite")  # chosen on purpose afterwards: kept
    assert Settings(f).get("palette") == "graphite"
    f.write_text(json.dumps({"palette": "ocean"}), "utf-8")
    assert Settings(f).get("palette") == "ocean"


def test_owned_marks_and_dated_achievements(tmp_path):
    from pywel_codex.manual import Manual
    m = Manual(tmp_path / "manual.json")
    m.update({"own": {"5": True, "6": False}, "achievements": ["a"]})
    first = m.data["achAt"]["a"]
    assert first > 0
    m.update({"own": {"5": None}, "achievements": ["a", "b"]})
    assert m.data["own"] == {"6": 0}
    assert m.data["achAt"]["a"] == first and m.data["achAt"]["b"] >= first
    st = m.steam({"items": [{"id": "a"}, {"id": "c"}]})
    assert [i["time"] for i in st["items"]] == [first, 0]


def test_owned_covers_items_and_registered_mounts():
    from types import SimpleNamespace
    from pywel_codex.compute import Model
    me = SimpleNamespace(people=[], catalog_items=[{"key": 1}, {"key": 2}, {"key": 9, "chars": [70, 71]}, {"key": 10, "chars": [80]}])
    assert Model.owned(me, {"held": [2], "mercenaries": [71]}) == [2, 9]
    assert Model.owned(me, None) == []


def test_shop_stock_and_furniture_names():
    """Shop entries hold the key twice, 50 bytes apart; furniture names match whatever the word order."""
    import struct

    from pywel_codex.data import items as I

    key = struct.pack("<I", 1004517)
    entry = b"\x01" + key + bytes(44) + b"\xff\xff" + key
    assert I._held_items(bytes(20) + entry + b"\x01" + key + bytes(60)) == [1004517]
    assert I._pic_words("troll_lamp_streetlamp_01_on") == I._pic_words("itemicon_prefab_gimmick_lamp_streetlamp_0001_troll_on")
    assert I._pic_words("Item_cattower_0003") != I._pic_words("itemicon_gimmick_item_cattower_0003_in")


def _wgs(root, files):
    """A made-up Xbox app storage folder: {container: {file: bytes}}."""
    import struct
    import uuid

    s = lambda t: struct.pack("<I", len(t)) + t.encode("utf-16-le")
    user = root / "Vendor.CrimsonDesert_abc" / "SystemAppData" / "wgs" / "000900000AAAAAAA_0000000000000000000000000BBBBBBB"
    user.mkdir(parents=True)
    idx = struct.pack("<II", 14, len(files)) + s("") + s("Vendor.CrimsonDesert_abc!Game") + bytes(12) + s("id") + bytes(8)
    for name, inner in files.items():
        g = uuid.uuid4()
        box = user / g.hex.upper()
        box.mkdir()
        c = struct.pack("<II", 4, len(inner))
        for fname, data in inner.items():
            f = uuid.uuid4()
            (box / f.hex.upper()).write_bytes(data)
            c += fname.encode("utf-16-le").ljust(128, b"\0") + f.bytes_le * 2
        (box / "container.3").write_bytes(c)
        idx += s(name) + s(name) + s('"0x1"') + b"\x03" + bytes(4) + g.bytes_le + bytes(24)
    (user / "containers.index").write_bytes(idx)
    return user


def test_saves_of_the_xbox_app(tmp_path):
    from pywel_codex import stores
    from pywel_codex.save.progress import list_slots

    user = _wgs(tmp_path, {"slot2": {"save.save": b"SAVE" + bytes(300), "lobby.save": b"SAVE" + bytes(20)},
                           "options": {"input": b"other"}})
    assert stores.wgs_users(tmp_path) == [user]
    for root in (user, user.parent):  # the account's folder, or the one around it
        slots = list_slots(root)
        assert [(s["slot"], s["store"], s["size"]) for s in slots] == [("slot2", "xbox", 304)]


def test_xbox_app_folder_typed_in_any_way(tmp_path, monkeypatch):
    from pywel_codex.save.progress import list_slots

    big = b"SAVE" + bytes(20_000)
    user = _wgs(tmp_path / "Packages", {"slot2": {"save.save": big, "lobby.save": b"SAVE" + bytes(300)}})
    box = next(d for d in user.iterdir() if d.is_dir())
    blob = next(f for f in box.iterdir() if f.stat().st_size > 9000)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    typed = [user, user.parent, user.parent.parent, user.parent.parent.parent, tmp_path, box, blob, user / "containers.index"]
    if os.name == "nt":
        typed += ["%LOCALAPPDATA%\\Packages", f'"{user}"']
    for root in typed:
        assert [(s["slot"], s["path"]) for s in list_slots(root) if s.get("store") == "xbox"] == [("slot2", str(blob))], root
    for index in (b"", b"\x63" * 40, b"\x0e\0\0\0\x01\0\0\0" + bytes(60)):  # not written the way we know: still found
        (user / "containers.index").write_bytes(index)
        got = [s for s in list_slots(user) if s.get("store") == "xbox"]
        assert [s["path"] for s in got] == [str(blob)]


@pytest.mark.skipif(os.name != "nt", reason="the Xbox app is on Windows")
def test_every_store_folder_is_looked_at(tmp_path, monkeypatch):
    from pywel_codex.save.progress import list_slots

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    store = tmp_path / "Packages" / "PearlAbyss.CrimsonDesert_x" / "LocalCache" / "Local"
    where = [tmp_path / "Pearl Abyss" / d for d in ("CD", "CD_Epic", "CD_GamePass")] + [store / "Pearl Abyss" / "CD"]
    for i, d in enumerate(where):
        f = d / "save" / ("same" if i < 2 else f"u{i}") / "slot100" / "save.save"
        f.parent.mkdir(parents=True)
        f.write_bytes(b"SAVE" + bytes(200))
    want = {str(d) for d in where}
    for root in (None, tmp_path / "nothing here"):  # a wrong folder does not hide what is found by itself
        got = [s for s in list_slots(root) if "-cloud/" not in s["id"]]
        assert {str(Path(s["path"]).parents[3]) for s in got} == want and len({s["id"] for s in got}) == 4
    for root in (where[2], where[2] / "save", where[2] / "save" / "u2" / "slot100" / "save.save"):
        assert [s["user"] for s in list_slots(root) if "-cloud/" not in s["id"]] == ["u2"], root


def test_save_folder_chosen_by_hand(tmp_path):
    from pywel_codex.save.progress import list_slots

    d = tmp_path / "anywhere" / "a1b2c3epic" / "slot0"
    d.mkdir(parents=True)
    (d / "save.save").write_bytes(b"SAVE" + bytes(200))
    for root in (d, d.parent, d.parent.parent):
        assert [s["id"] for s in list_slots(root)] == ["a1b2c3epic/slot0"]


def test_game_folders_of_the_other_stores(tmp_path, monkeypatch):
    import json

    from pywel_codex import stores

    epic = tmp_path / "Games" / "CrimsonDesert"
    xbox = tmp_path / "drive" / "Lib" / "Crimson Desert" / "Content"
    for g in (epic, xbox):
        (g / "meta").mkdir(parents=True)
        (g / "meta" / "0.papgt").write_bytes(b"x")
    man = tmp_path / "Epic" / "EpicGamesLauncher" / "Data" / "Manifests"
    man.mkdir(parents=True)
    (man / "a.item").write_text(json.dumps({"DisplayName": "Crimson Desert", "InstallLocation": str(epic)}))
    (man / "b.item").write_text(json.dumps({"DisplayName": "Another", "InstallLocation": str(tmp_path)}))
    monkeypatch.setenv("ProgramData", str(tmp_path))
    assert stores.epic_dirs() == [epic]
    (tmp_path / "drive" / ".GamingRoot").write_bytes(b"RGBX\x01\0\0\0" + "Lib\0".encode("utf-16-le"))
    assert stores.xbox_dirs([tmp_path / "drive"]) == [xbox.parent]
    assert stores.valid(xbox.parent) == xbox and stores.valid(epic) == epic and stores.valid(tmp_path) is None


def _ui_strings(path):
    """key -> text of one language file (web/lang/<loc>.js)"""
    out = {}
    for m in re.finditer(r'^  (\w+): (".*"),?\s*$', path.read_text("utf-8"), re.M):
        assert m[1] not in out, (path.name, m[1])
        out[m[1]] = json.loads(m[2])
    return out


def test_every_language_has_every_text():
    """The buttons of the 13 extra languages: same keys and same {placeholders} as English, and a guide file each."""
    from pywel_codex.settings import SUPPORTED_LOCALES
    web = Path(__file__).parent.parent / "pywel_codex" / "web"
    guides = web.parent / "guides"
    src = (web / "i18n.js").read_text("utf-8")
    en = src[src.index("\n  en: {"):src.index("window.LOCALES")]
    keys = set(re.findall(r"(?:^|, |\{ ?)\s*(\w+): ['\"`]", en, re.M))
    holes = lambda s: sorted(re.findall(r"\{(\w+)\}", s))
    langs = {l: _ui_strings(web / "lang" / f"{l}.js") for l in SUPPORTED_LOCALES if l not in ("pt-BR", "en")}
    ref = langs["de"]
    assert len(langs) == 13 and len(ref) > 750
    assert not keys - set(ref), sorted(keys - set(ref))[:10]
    eng = json.loads((guides / "en.json").read_text("utf-8"))
    for loc, d in langs.items():
        assert set(d) == set(ref), loc
        assert all(v.strip() or k == "miss_or" for k, v in d.items()), loc
        assert not [k for k in d if holes(d[k]) != holes(ref[k])], loc
        g = json.loads((guides / f"{loc}.json").read_text("utf-8"))
        assert set(g["achievements"]) == set(eng["achievements"]) and len(g["roadmap"]) == len(eng["roadmap"]), loc


def test_installer_speaks_every_language():
    from pywel_codex.settings import SUPPORTED_LOCALES, match_locale
    from pywel_codex.setup_texts import _T, KEYS, LANGS, text
    assert set(LANGS) == set(_T) == set(SUPPORTED_LOCALES)
    for loc, row in _T.items():
        assert len(row) == len(KEYS) and all(row), loc
        assert "boom" in text(loc, "fail", e="boom"), loc
        assert all("{" not in text(loc, k) for k in KEYS if k != "fail"), loc
    assert [match_locale(x) for x in ("en-US", "de-AT", "pt-PT", "zh-Hant-HK", "zh-CN", "es-MX", "nl-NL")] == \
        ["en", "de", "pt-BR", "zh-TW", "zh-CN", "es-MX", "en"]


def test_honorary_greymanes_recruited_and_trust():
    from pywel_codex.compute import Model
    m = Model.__new__(Model)
    m.catalog_items, m.people = [], [{"key": 2_000_000_050, "char": 50}, {"key": 2_000_000_051, "char": 51}]
    prog = {"mercenaries": [50, 7], "trust": {50: 100, 51: 5, 7: 100}}
    assert m.owned(prog) == [2_000_000_050]
    assert m.trust(prog) == {50: 100, 51: 5}


def test_manual_journal_marks(tmp_path):
    from pywel_codex.manual import Manual
    m = Manual(tmp_path / "manual.json")
    m.update({"know": {"5": 1, "3": 1}})
    m.update({"know": {"5": 0, "9": 1}})
    assert Manual(tmp_path / "manual.json").data["know"] == [3, 9]


def test_card_pictures_keep_the_games_size(tmp_path):
    import io
    from PIL import Image
    from pywel_codex.data import images
    b = io.BytesIO()
    Image.new("RGB", (512, 512), (200, 120, 40)).save(b, "PNG")

    class Fs:
        def read(self, entry):
            return b.getvalue()
    empty = {"quests": {}, "missions": {}, "knowledge": {}, "knowledgeGroups": {}}
    used = images.used_in({**empty, "quests": {1: {"img": "a"}, 2: {}}, "factions": [{"img": "b", "tabs": [{"img": "c"}]}]})
    assert used == {"a", "b", "c"} and not images.complete(tmp_path, used)
    assert images.write(Fs(), {"a": 1, "b": 2, "c": 3}, used, tmp_path) == 3
    assert Image.open(tmp_path / "a.webp").size == (512, 512)
    assert images.complete(tmp_path, used) and not images.complete(tmp_path, used | {"d"})
    assert images.write(Fs(), {"a": 1, "b": 2, "c": 3}, used, tmp_path) == 0


def test_place_named_in_a_journal_entry():
    from pywel_codex.data.items import place_in
    P = {("nas", "river", "dock"): 1, ("vellua",): 2, ("cathedral", "demeniss"): 3, ("church", "west", "demeniss"): 4, ("horseshoe", "lake", "perch"): 5,
         "Node_Dem_DemenissCastle": 9, "Node_Dem_GrayRockShipyard": 8}
    assert place_in("A fisherman at the Nas River fishing dock. He left Vellua.", P) == (1, False)
    assert place_in("The Contribution assessor of the Demeniss Cathedral.", P) == (3, False)
    assert place_in("A priest at the Church of West Demeniss.", P) == (4, False)
    assert place_in("A fisherman at Horseshoe Perch.", P) == (5, False)
    assert place_in("A barber in Demeniss.", P) == (9, True)  # only the town
    assert place_in("A ship manager of Demeniss Port.", P) == (8, False)
    assert place_in("Vera's daughter. Born and raised in Vellua.", P) == (2, False)
    assert place_in("A drunkard.", P) is None


def test_people_and_pieces_all_have_a_picture():
    from pywel_codex.data import images
    from pywel_codex.data.items import _piece
    from pywel_codex.data.whereabouts import WHERE
    cat = {"quests": {}, "missions": {}, "knowledge": {}, "knowledgeGroups": {}, "factions": [],
           "honorary": {"people": [{"key": 1, "char": 1, "name": "NHM_Unique_Whitman", "title": "Whitman"}]}}
    used = images.assign({"cd_knowledgeimage_nhm_unique_whitman": None}, cat)
    assert used == images.used_in(cat) == {"cd_knowledgeimage_nhm_unique_whitman"}  # a portrait under the character's own name
    assert _piece("cd_m0002_00_greatdane_ub_00_0015") == _piece("cd_m0002_00_cat_ub_10_0015") != _piece("cd_m0002_00_cat_ub_00_0016")
    assert _piece("cd_phm_00_cloak_00_0342_s") == _piece("cd_phm_00_cloak_00_0342_t")
    assert _piece("cd_m0001_00_samuel_cloak_0001_v") == _piece("cd_phm_m0001_00_samuel_cloak_0001_v")
    assert all(len(w) == 4 and (w[0] or w[1]) and w[3] in (0, 1, 2, 3) for w in WHERE.values())


def test_parts_of_wagons_and_ships_find_their_picture():
    from pywel_codex.data.items import _part_pics
    assert "itemicon_prefab_gimmick_docking_wagon_seat_0003" in _part_pics("Item_Wagon_Base_Seat_0003")
    assert "itemicon_prefab_gimmick_docking_wagon_trunk_0002" in _part_pics("Item_wagon_base_0002")
    assert "itemicon_prefab_gimmick_docking_wagon_wheel_f_0004" in _part_pics("Item_wagon_wheel_0004")
    assert "itemicon_prefab_gimmick_bigship_sterndeco_0007" in _part_pics("item_bigship_sterndecor_0007")
    assert _part_pics("item_bigship_bowdeco_0002")[0] == "itemicon_prefab_gimmick_ship_bowdeco_0002"


def test_a_busy_start_refuses_no_request():
    import socket
    from http.server import BaseHTTPRequestHandler
    from pywel_codex.server import Server
    srv = Server(("127.0.0.1", 0), BaseHTTPRequestHandler)  # listening, nobody answering yet
    try:
        socks = [socket.create_connection(srv.server_address, timeout=5) for _ in range(24)]
        for s in socks:
            s.close()
    finally:
        srv.server_close()


def test_overlay_reopens_where_it_was_left():
    from pywel_codex.window import OVERLAY_MIN, overlay_box
    one, two = [(0, 0, 1920, 1080)], [(0, 0, 1920, 1080), (-1280, 0, 1280, 720)]
    assert overlay_box({}, one) == overlay_box(None, []) == {"width": 320, "height": 460}
    left = {"w": 240, "h": 200, "x": -1200, "y": 50}
    assert overlay_box(left, two) == {"width": 240, "height": 200, "x": -1200, "y": 50}
    assert overlay_box(left, one) == {"width": 240, "height": 200}  # that monitor is gone: centred
    tiny = overlay_box({"w": 5, "h": 9000, "x": "?"}, one)
    assert tiny == {"width": OVERLAY_MIN[0], "height": 1080}


def test_the_overlay_pinned_over_the_game():
    """3.7.3: what it may look like, and the size to remember stays the one the window had with its frame."""
    from pywel_codex import glass
    from pywel_codex.window import Api
    assert [glass.opacity(v) for v in (0.6, 0, 5, None)] == [0.6, 0.3, 1.0, 0.92]
    api = Api("http://x/", {})
    assert api.overlay_glass() is None  # no overlay open
    api._was = (1, 2)
    api._keep(w=500, h=500)
    assert not api._box and api._timer is None
    assert not [n for n in vars(api) if not n.startswith("_") and n not in ("url", "settings")]  # the page is given every public name


def test_bells_are_where_they_ring():
    """Each bell's mission is named after the quest's village: its place is the bell, not the village."""
    import os
    f = Path(os.environ.get("PYWEL_TEST_CATALOG") or "none")
    if not f.is_file():
        pytest.skip("no catalog built here")
    c = json.loads(f.read_text("utf-8"))
    bells = c["points"]["bell"]
    assert len(bells) == 8 and all(b.get("mission") for b in bells)
    assert len({b["mission"] for b in bells}) == 8
    for b in bells:
        m = c["missions"][str(b["mission"])]
        assert m["pos"] == b["pos"] and m["posFrom"] == "point" and "at" not in m.get("loc", {})


def test_a_reward_is_not_any_number_that_looks_like_one():
    """Conditions and dropsets count from the same start: only the reward field of a mission row counts."""
    import struct
    from pywel_codex.data.sources import rewards
    empty = bytes.fromhex("73e1c5ea")
    row = struct.pack("<I", 1007509) + empty + b"\0" * 9 + struct.pack("<I", 1007510) + b"\0" * 8 + empty + b"\0" * 4
    assert rewards(row) == []
    assert rewards(row + struct.pack("<I", 1013408) + b"\0" * 8 + empty * 2 + b"\xff" * 4 + b"\0" * 12) == [1013408]


def test_a_stage_is_where_its_sequence_puts_things():
    import struct
    from pywel_codex.data.steploc import seq_place
    at = lambda *p: b"\1\2\3" + struct.pack("<3f", *p)
    d = at(-7124, 455, -5703) + at(14.3, -0.4, -44.5) + at(-7130, 450, -5710) + at(-11851, 691, -1269)
    x, y, z = seq_place(d)
    assert abs(x + 7127) < 5 and abs(z + 5706) < 5  # the busiest spot, not the lone one nor the interior's own numbers
    assert seq_place(b"\0" * 64) is None


def test_steps_are_where_the_game_marks_them():
    import os
    from pywel_codex.data.markers import MARKERS
    assert len(MARKERS) > 500 and all(-20000 < x < 8000 and -20000 < z < 8000 for x, _, z in MARKERS.values())
    f = Path(os.environ.get("PYWEL_TEST_CATALOG") or "none")
    if not f.is_file():
        pytest.skip("no catalog built here")
    c = json.loads(f.read_text("utf-8"))
    nodes = {n["name"]: n for n in c["nodes"]}
    near = lambda a, b, r: (a[0] - b[0]) ** 2 + (a[2] - b[2]) ** 2 < r * r
    snake = next(q for q in c["quests"].values() if q["name"] == "Quest_Node_Del_SnakeTemple_Boss_Block")
    assert near(snake["pos"], nodes["Node_Del_SnakeTemple"]["pos"], 300)
    items = {i["name"]: i for i in c["items"]}
    lumen = items["Beam_OneHandSword"]
    assert lumen["at"] == [nodes["Node_MayaRuins_0008"]["key"]] and not lumen.get("src")
    got = [c["missions"][str(k)]["name"] for k in items["Legendary_Dragon_OneHandSword"]["src"]]
    assert got and all("SnakeTemple" in n for n in got)
