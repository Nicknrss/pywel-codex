"""Unit tests that run without the game; integration tests skip when it is absent."""

import os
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
