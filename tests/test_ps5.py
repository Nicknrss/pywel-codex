"""Saves from a PS5: the real helper program against a made-up console and service. Nothing leaves this computer."""

import json
import os
import subprocess
import threading
import time

import pytest

import fake_ps5 as fake
from pywel_codex import ps5, xbox
from pywel_codex.save.progress import list_slots

GAME, OTHER = "PPSA25286", "PPSA00001"
U1, U2 = 0x10000001, 0x10000002
SAVE = b"SAVE" + bytes(300)

pytest.importorskip("psutil")
wire = pytest.mark.skipif(os.name != "nt", reason="the ports a PS5 uses need an administrator here")


def save(n, body=SAVE, t=1.79e9):
    return (f"sdimg_{n}", (fake.lock({f"sdimg_{n}/save.save": body, f"sdimg_{n}/lobby.save": b"SAVE" + bytes(9),
                                      f"sdimg_{n}/sce_sys/param.sfo": b"x"}), t))


def saves(*rows, user=U1, title=GAME):
    return {(user, title, n): v for n, v in rows}


@pytest.fixture
def trip(monkeypatch, tmp_path):
    made = []
    for m in (ps5, xbox):
        monkeypatch.setattr(m, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(ps5.Garlic, "nap", lambda self, s: self.stop.wait(0.01) and None)

    def make(files, garlic=None, **kw):
        g, c = garlic or fake.FakeGarlic(), fake.FakePs5(files, **kw)
        made.extend((g.http.shutdown, c.close))
        monkeypatch.setattr(ps5, "SERVICE", g.url)
        got = []
        return ps5.Ps5(lambda names, asked: got.append(sorted(names))), c, g, got
    yield make
    for f in made:
        f()


def follow(p, console, seen=None, **on):
    """Do what the player would at each step, until the end."""
    seen, end = [] if seen is None else seen, time.time() + 20
    while time.time() < end:
        v = p.view()
        if not seen or seen[-1] != v["step"]:
            seen.append(v["step"])
            if v["step"] == "pair":
                threading.Thread(target=lambda: on.setdefault("name", console.choose()), daemon=True).start()
            if v["step"] == "pick":
                p.pick(v["users"][-1]["id"])
        if v["step"] in ("done", "error"):
            return v, seen, on.get("name")
        time.sleep(0.01)
    raise AssertionError(seen)


@wire
def test_whole_trip(trip, tmp_path):
    big = os.urandom(11 << 20)  # over one part of an upload
    p, c, g, got = trip({**saves(save("slot1"), save("slot2", SAVE + big, 1.78e9), ("sdimg_bad", (b"??", 1.7e9))),
                         **saves(save("x"), title=OTHER)}, press=0.3)
    p.start("127.0.0.2")
    v, seen, name = follow(p, c)
    assert v["step"] == "done", v
    assert name == "Pywel Codex" and v["name"] == "PS5 居間 ção"
    assert [s for s in ("code", "pair", "power", "decrypt") if s in seen] == ["code", "pair", "power", "decrypt"]
    assert sorted(v["slots"]) == ["slot1", "slot2"] and v["missed"] == 1 and got == [["slot1", "slot2"]]
    assert g.log.count("decrypt") == 3  # only this game's saves are ever sent
    assert c.log[-1] == "0x94"  # the console is told to go back to normal
    mine = {s["id"]: s for s in list_slots(tmp_path / "none") if "-cloud/" in s["id"]}
    assert set(mine) == {"ps5-cloud/slot1", "ps5-cloud/slot2"} and abs(mine["ps5-cloud/slot1"]["mtime"] - 1.79e9) < 2
    assert (tmp_path / "ps5/slot2/save.save").read_bytes() == SAVE + big
    for _ in range(200):  # the encrypted copies go right after
        if not list(tmp_path.glob("ps5.tmp*")):
            break
        time.sleep(0.02)
    assert not list(tmp_path.glob("ps5.tmp*"))
    # again: already signed in and paired
    p.start("127.0.0.2")
    v, seen, _ = follow(p, c)
    assert v["step"] == "done" and not {"code", "pair"} & set(seen)


@wire
def test_two_users_and_a_refused_pairing(trip):
    p, c, g, got = trip({**saves(save("slot1")), **saves(save("slot5"), user=U2)}, users={U1: "Ana", U2: "Bia"}, refuse=1)
    p.start("127.0.0.2")
    v, seen, _ = follow(p, c)
    assert v["step"] == "done" and v["slots"] == ["slot5"] and seen.count("pair") == 2


@wire
@pytest.mark.parametrize("files,garlic,code", [
    (saves(save("x"), title=OTHER), {}, "game"),
    (saves(save("slot1", b"????")), {}, "format"),
    (saves(save("slot1")), {"ppr": False}, "denied"),
])
def test_problems(trip, tmp_path, files, garlic, code):
    p, c, g, got = trip(files, fake.FakeGarlic(**garlic))
    p.start("127.0.0.2")
    v, _, _ = follow(p, c)
    assert (v["step"], v["error"]) == ("error", code), v
    assert not got and not (tmp_path / "ps5").exists()


@wire
def test_the_helper_ends_with_the_app():
    h = subprocess.Popen([*ps5.helper_command(), "pair"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    h.stdin.write(b'{"bad": 1}\n')
    h.stdin.close()
    assert h.wait(30) is not None


def test_details_carry_no_ids():
    assert ps5.scrub("192.168.0.12 refused 0x11 for 1234567890123 0A1B2C3D4E5F") == "# refused 0x11 for # #"


def test_unwrap(monkeypatch):
    monkeypatch.setattr(xbox, "decrypt", lambda b: b[4:6] == b"\x02\x00" or (_ for _ in ()).throw(ValueError()))
    real = b"SAVE\x02\x00" + bytes(20)
    assert xbox.unwrap(b"head SAVE no" + real) == real
    assert xbox.unwrap(b"SAVE no") == b"SAVE no" and xbox.unwrap(b"none") == b"none"
