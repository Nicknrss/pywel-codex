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
