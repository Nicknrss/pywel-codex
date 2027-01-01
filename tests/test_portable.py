"""The portable edition, and what came with it in 3.7.1."""
import sys
import zipfile
from pathlib import Path

import pytest

from pywel_codex import portable


def _program(d: Path, text: str, mark=True) -> Path:
    (d / "_internal" / "web").mkdir(parents=True)
    (d / "ps5").mkdir()
    for f in ("PywelCodex.exe", "_internal/web/a.js", f"_internal/{text}.dll", "ps5/PywelPS5.exe"):
        (d / f).write_text(text)
    if mark:
        (d / "portable.txt").write_text(text)
    return d


@pytest.fixture
def as_portable(tmp_path, monkeypatch):
    d = _program(tmp_path / "app", "old")
    monkeypatch.setattr(portable.os, "name", "nt")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(d / "PywelCodex.exe"))
    portable.home.cache_clear(), portable.data.cache_clear()
    yield d.resolve()
    portable.home.cache_clear(), portable.data.cache_clear()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows")
def test_everything_stays_in_the_folder(as_portable, monkeypatch):
    from pywel_codex import updater, winsetup
    from pywel_codex.settings import Settings, app_dir
    assert app_dir() == as_portable / "data"
    s = Settings()
    assert s.get("port") == portable.PORT and s.path.parent == as_portable / "data"
    assert updater.fixed_asset() == "PywelCodex-Portable.zip"
    assert updater.asset_name_matches("PywelCodex-Portable.zip") and not updater.asset_name_matches("PywelCodex-Setup.exe")
    assert winsetup.uninstall(True) == 1  # would take the installed app's shortcuts with it
    (as_portable / "portable.txt").unlink()
    portable.home.cache_clear(), portable.data.cache_clear()
    assert portable.home() is None and portable.data() is None
    assert updater.asset_name_matches("PywelCodex-Setup.exe") and not updater.asset_name_matches("PywelCodex-Portable.zip")


def test_an_update_takes_the_old_ones_place(tmp_path):
    old = _program(tmp_path / "app", "old")
    (old / "data").mkdir()
    (old / "data" / "settings.json").write_text("mine")
    (old / "my notes.txt").write_text("mine")
    z = tmp_path / "new.zip"
    src = _program(tmp_path / "src" / "PywelCodex", "new")
    with zipfile.ZipFile(z, "w") as a:
        for f in src.rglob("*"):
            a.write(f, f.relative_to(src.parent))
    new = portable.stage(z, old / "data")
    portable.replace(new, old)
    assert all((old / f).read_text() == "new" for f in ("PywelCodex.exe", "_internal/web/a.js", "ps5/PywelPS5.exe", "portable.txt"))
    assert not (old / "_internal" / "old.dll").exists() and not list(old.glob("*.old"))
    assert (old / "data" / "settings.json").read_text() == (old / "my notes.txt").read_text() == "mine"


def test_a_failed_update_leaves_the_old_version(tmp_path, monkeypatch):
    old, new = _program(tmp_path / "app", "old"), _program(tmp_path / "new", "new")
    copy = portable.shutil.copytree

    def full(a, b, *x, **k):
        if Path(a).name == "ps5":
            raise OSError("disk full")
        return copy(a, b, *x, **k)
    monkeypatch.setattr(portable.shutil, "copytree", full)
    with pytest.raises(OSError):
        portable.replace(new, old, 1)
    assert all((old / f).read_text() == "old" for f in ("PywelCodex.exe", "_internal/web/a.js", "_internal/old.dll", "ps5/PywelPS5.exe"))
    assert not (old / "_internal" / "new.dll").exists() and not list(old.glob("*.old"))
    (tmp_path / "update-failed").write_text("9.9.9\nwhy")
    assert portable.failed("v9.9.9", tmp_path) and not portable.failed("v9.9.10", tmp_path)


def test_an_incomplete_package_is_refused(tmp_path):
    z = tmp_path / "x.zip"
    with zipfile.ZipFile(z, "w") as a:
        a.writestr("PywelCodex/PywelCodex.exe", "x")
    with pytest.raises(OSError):
        portable.stage(z, tmp_path)


def test_real_time_position_goes_off_after_a_crash():
    from pywel_codex.server import State

    class Cfg(dict):
        def set(self, k, v):
            self[k] = v
    for state, live, off in (("crash", 900, True), ("crash", 0, False), ("sudden", 900, False)):
        st, told = State.__new__(State), []
        st.s, st.emit = Cfg(livePosition=True), lambda n, r: told.append((n, bool(r.get("liveOff"))))
        st._on_game_end({"state": state, "live": live})
        assert st.s["livePosition"] is not off and told == [("gameclosed", off)]


def test_the_expansions_chests_come_last(monkeypatch):
    from pywel_codex.data import points
    at = {"treasureboxhernand": [[1, 0, 1]], "treasurebox_ocean_01": [[2, 0, 2]], "zz_cave": [[3, 0, 3]], "a_cave": [[4, 0, 4]]}
    monkeypatch.setattr(points, "_scan_one", lambda n, e: (n, at[n]))
    monkeypatch.setattr(points, "GameFS", None)
    got = points._chest_points(None, {n: None for n in at}, lambda *_: None)["treasure"]
    assert [p["src"] for p in got] == ["a_cave", "zz_cave", "treasurebox_ocean_01"]


def test_real_time_lets_go_of_a_game_it_cannot_read(monkeypatch):
    import time
    from pywel_codex import live
    for at, lost in ((None, 77), ((10.0, 20.0, 30.0), None)):  # nothing there; a place that makes sense, only far from the save
        r = live.LiveReader({}, lambda p: None)
        r.h, r.pid, r.offset = 1, 77, 5
        monkeypatch.setattr(r, "calibrate", lambda *a: False)
        monkeypatch.setattr(r, "_xyz", lambda off: at)
        for i in range(5):
            r.saw_save({"x": 5000.0, "y": 0, "z": 0}, time.time() + i / 100)
        assert r._lost == lost and r._searches == live.SEARCHES
