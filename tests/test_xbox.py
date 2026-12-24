"""Saves from the Xbox cloud, and the app without the game on the PC. Nothing here goes to the network."""

import gzip
import json
import time
from pathlib import Path
from urllib.parse import unquote

import pytest

from pywel_codex import server, settings, xbox
from pywel_codex.data.extract import CATALOG_VERSION
from pywel_codex.mapgen import MAP_VERSION
from pywel_codex.save.progress import list_slots

SCID = "22222222-2222-2222-2222-222222222222"
XUID = "2533270000000000"


class FakeXbox:
    """Microsoft's answers, made up: a sign-in, the history and the saves, listed in two pages."""

    def __init__(self, files, titles=None, refuse=""):
        self.files, self.pending, self.refuse = files, 1, refuse
        self.titles = titles if titles is not None else [
            {"name": "Other Game", "pfn": "X.Other_1", "serviceConfigId": "11111111-1111-1111-1111-111111111111"},
            {"name": "Crimson Desert", "pfn": "PearlAbyss.CrimsonDesert_1", "serviceConfigId": SCID}]

    def __call__(self, method, url, headers, body=None):
        def ok(d):
            return 200, d if isinstance(d, bytes) else json.dumps(d).encode()
        if "connect.srf" in url:
            return ok({"user_code": "ABCD1234", "device_code": "dev", "interval": 0, "expires_in": 60})
        if "token.srf" in url:
            if b"device_code" in body and self.pending:
                self.pending -= 1
                return 400, b'{"error": "authorization_pending"}'
            return ok({"access_token": "acc", "refresh_token": "ref"})
        if "auth.xboxlive.com" in url:
            return ok({"Token": "tok", "DisplayClaims": {"xui": [{"uhs": "9", "xid": XUID, "gtg": "Player"}]}})
        assert method == "GET" and headers["Authorization"] == "XBL3.0 x=9;tok" and headers["Signature"]
        if "titlehub" in url:
            return ok({"titles": self.titles})
        if "/scids/" + SCID not in url:
            return 404, b""
        rest = unquote(url.split("/scids/" + SCID, 1)[1])
        if not rest or rest.startswith("?"):
            names = list(self.files)
            page = names[1:] if rest else names[:1]
            return ok({"blobs": [{"fileName": n + ",savedgame", "clientFileTime": "2026-12-20T10:00:00.1234567Z"} for n in page],
                       "pagingInfo": {} if rest else {"continuationToken": "p2"}})
        rest = rest[1:]
        if rest.endswith(",savedgame"):
            n = rest[:-len(",savedgame")]
            return ok({"atoms": {a: f"{n}|{a},binary" for a in self.files[n]}})
        n, a = rest.removesuffix(",binary").split("|")
        return (429, b"") if n == self.refuse else ok(self.files[n][a])


@pytest.fixture
def cloud(monkeypatch, tmp_path):
    def make(fake):
        monkeypatch.setattr(xbox, "app_dir", lambda: tmp_path)
        monkeypatch.setattr(xbox, "request", fake)
        real = xbox.ask_code
        monkeypatch.setattr(xbox, "wait_token", lambda code, stop: {"access_token": "acc", "refresh_token": "ref"})
        assert real()["user_code"] == "ABCD1234"
        got = []
        return xbox.Cloud(lambda names, asked: got.append((sorted(names), asked))), got
    return make


def run(c):
    c._go(*c._begin({"step": "wait"}), False)
    return c.view()


def test_downloads_the_saves(cloud, tmp_path, monkeypatch):
    fake = FakeXbox({"slot1": {"save.save": b"SAVE" + bytes(300), "lobby.save": b"SAVE" + bytes(20)},
                     "slot2": {"save.save": gzip.compress(b"SAVE" + bytes(900))}})
    c, got = cloud(fake)
    v = run(c)
    assert v["step"] == "done" and sorted(v["slots"]) == ["slot1", "slot2"] and got == [(["slot1", "slot2"], True)]
    assert set(v) <= {"step", "slots", "name", "signed"}  # no token or account id ever reaches the page
    assert (tmp_path / "xbox/slot2/save.save").stat().st_size == 904
    mine = [s for s in list_slots(tmp_path / "none") if s.get("store") == "xbox-cloud"]
    assert {s["id"] for s in mine} == {"xbox-cloud/slot1", "xbox-cloud/slot2"}
    assert all(1.7e9 < s["mtime"] < 1.8e9 for s in mine)  # when the player saved, not when it was downloaded

    # when the app starts, with the kept sign-in
    assert c.sync(asked=False)
    for _ in range(300):
        if c.view()["step"] != "read":
            break
        time.sleep(0.01)
    assert c.view()["step"] == "done" and got[-1] == (["slot1", "slot2"], False)

    # signing out aims at the sign-in and the downloaded saves, and at nothing else (recorded, not done)
    gone = []
    monkeypatch.setattr(xbox.shutil, "rmtree", lambda p, **k: gone.append(Path(p)))
    monkeypatch.setattr(Path, "unlink", lambda self, missing_ok=False: gone.append(self))
    c.forget()
    assert gone == [tmp_path / "xbox.key", tmp_path / "xbox"] and c.refresh is None


def test_hidden_history(cloud, monkeypatch):
    """The game is asked about by its id when the history does not show it."""
    f = FakeXbox({"slot1": {"save.save": b"SAVE" + bytes(9)}}, [])
    c, _ = cloud(lambda m, url, h, b=None: (200, json.dumps({"titles": [{"titleId": "1754076455", "name": "?", "serviceConfigId": SCID}]}).encode())
                 if "titleid(1754076455)" in url else f(m, url, h, b))
    assert run(c)["slots"] == ["slot1"]
    monkeypatch.setattr("test_xbox.SCID", xbox.SCID)
    c, _ = cloud(f)
    assert run(c)["slots"] == ["slot1"]


@pytest.mark.parametrize("files,titles,refuse,code", [
    ({"slot1": {"save.save": b"SAVE"}}, [], "", "game"),
    ({}, None, "", "saves"),
    ({XUID + "_x": {"d": b"????"}}, None, "", "format"),
    # one file refused: nothing is kept, so half a download never looks like lost progress
    ({"slot1": {"save.save": b"SAVE" + bytes(9)}, "slot2": {"save.save": b"SAVE"}}, None, "slot2", "ms"),
])
def test_problems(cloud, tmp_path, files, titles, refuse, code):
    c, got = cloud(FakeXbox(files, titles, refuse))
    v = run(c)
    assert (v["step"], v["error"]) == ("error", code) and XUID not in v["detail"]
    assert not got and not (tmp_path / "xbox").exists()


def test_waits_for_the_code(monkeypatch):
    class Stop:
        def wait(self, t):
            return False
    monkeypatch.setattr(xbox, "request", FakeXbox({}))
    assert xbox.wait_token(xbox.ask_code(), Stop())["access_token"] == "acc"


@pytest.mark.parametrize("method,url", [("PUT", "https://titlestorage.xboxlive.com/x"), ("DELETE", "https://titlestorage.xboxlive.com/x"),
                                        ("GET", "https://example.com/"), ("GET", "http://titlestorage.xboxlive.com/x")])
def test_only_reads(method, url):
    with pytest.raises(xbox.XboxError):
        xbox.request(method, url, {})


def test_no_game_uses_the_website(monkeypatch, tmp_path):
    asked = []
    site = {"map/map.json": json.dumps({"version": MAP_VERSION}).encode(), "map/3/1_1.jpg": b"tile"}
    for m in (server, xbox):
        monkeypatch.setattr(m, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(server.sys, "platform", "linux")  # a Mac goes to the website by itself
    monkeypatch.setattr(server.stores, "find_game_dir", lambda: None)
    monkeypatch.setattr(server, "site_get", lambda rel, limit=0: asked.append(rel) or site.get(rel))
    st = server.State(settings.Settings(tmp_path / "s.json"))
    st.ensure_data()
    assert st.job["error"] == "game-not-found" and not asked  # nothing is fetched unless the player asks
    st.s.data["siteData"] = True
    st._data_from_site(False, True)
    assert st.map_ready() and st.map_from_site()
    for _ in range(2):
        st.site_file("map/3/1_1.jpg", st.map_dir() / "3/1_1.jpg")
        st.site_file("map/3/9_9.jpg", st.map_dir() / "3/9_9.jpg")
    assert (st.map_dir() / "3/1_1.jpg").read_bytes() == b"tile"
    assert asked.count("map/3/1_1.jpg") == asked.count("map/3/9_9.jpg") == 1
    st.game_dir = tmp_path  # the game was installed since: its own map is drawn
    assert not st.map_ready()
    st.game_dir = None
    site[f"data/catalog_{st.s.get('locale')}.json"] = json.dumps({"version": CATALOG_VERSION - 1}).encode()
    with pytest.raises(RuntimeError, match="site-version"):
        st._data_from_site(True, False)
