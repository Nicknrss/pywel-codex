"""3.0: staying out of the game's way, the save file brought by hand, work skills, the uninstaller, the Mac."""

import json
import os
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from pywel_codex import builder, gentle, savefile, stores
from pywel_codex.save import progress, reader

WEB = Path(__file__).parent.parent / "pywel_codex" / "web"


@pytest.fixture
def home(tmp_path, monkeypatch):
    for k in ("LOCALAPPDATA", "APPDATA", "USERPROFILE", "HOME", "XDG_DATA_HOME", "XDG_CONFIG_HOME"):
        monkeypatch.setenv(k, str(tmp_path))
    return tmp_path


# -- the save, built the way the game writes it ------------------------------
def _str(s):
    return struct.pack("<I", len(s)) + s.encode()


def body(objects):
    """objects: [(class, [(field, type, kind, size)], mask, payload)], one per class."""
    head = b"\xff\xff\x04\x00" + bytes(10) + struct.pack("<HHH", 0, 0, len(objects))
    for name, fields, _, _ in objects:
        head += _str(name) + struct.pack("<H", len(fields))
        for f, t, kind, size in fields:
            head += _str(f) + _str(t) + struct.pack("<HHI", kind, size, 0)
    start = len(head) + 12 + 20 * len(objects)
    toc, data = b"", b""
    for i, (_, fields, mask, payload) in enumerate(objects):
        d = struct.pack("<H", len(mask)) + mask + bytes(4) + payload
        toc += struct.pack("<IIIII", i, 0, 0, start + len(data), len(d))
        data += d
    return head + struct.pack("<III", 0, len(objects), len(data)) + toc + data


def lz4_plain(b):
    """An LZ4 block of literals only."""
    n = len(b) - 15
    return (bytes([0xF0]) + b"\xff" * (n // 255) + bytes([n % 255]) if n >= 0 else bytes([len(b) << 4])) + b


def save_file(raw_body, version=2):
    import hashlib
    import hmac
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms
    comp, key, nonce = lz4_plain(raw_body), reader._key(version), bytes(range(16))
    enc = Cipher(algorithms.ChaCha20(key, nonce), mode=None).encryptor().update(comp)
    h = bytearray(0x80)
    h[:4] = b"SAVE"
    struct.pack_into("<H", h, 4, version)
    struct.pack_into("<II", h, 0x12, len(raw_body), len(comp))
    h[0x1A:0x2A], h[0x2A:0x4A] = nonce, hmac.new(key, comp, hashlib.sha256).digest()
    return bytes(h) + enc


U32 = lambda *v: struct.pack(f"<{len(v)}I", *v)


def small_save(version=2):
    """Quests 10 (done) and 11 (open), knowledge 7 and a lone flag: enough for both readers."""
    def elem(cls, payload):  # a list element: mask, class, flag, 12 bytes, 4 bytes, fields, size
        return struct.pack("<H", 1) + b"\x03" + struct.pack("<HB", cls, 0) + bytes(12) + bytes(4) + payload + U32(4 + len(payload))
    lst = lambda els: b"\x00" + bytes([len(els), 0, 0]) + bytes(14) + b"".join(els)
    quests = lst([elem(1, U32(10, 5)), elem(1, U32(11, 2))])
    know = lst([elem(3, U32(7, 0))])
    return save_file(body([
        ("QuestSaveData", [("_questStateList", "object", 6, 0)], b"\x01", quests),
        ("QuestState", [("_questKey", "uint32", 0, 4), ("_state", "uint32", 0, 4)], b"\x00", b""),
        ("KnowledgeSaveData", [("_list", "object", 6, 0)], b"\x01", know),
        ("Knowledge", [("_key", "uint32", 0, 4), ("_x", "uint32", 0, 4)], b"\x00", b"")]), version)


@pytest.mark.parametrize("version", [1, 2])
def test_the_browser_reads_a_save_like_the_app(tmp_path, version):
    f = tmp_path / "save.save"
    f.write_bytes(small_save(version))
    p = progress.read_progress(str(f))
    assert p["quests"] == {10: 5, 11: 2} and list(p["knowledge"]) == [7]
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    js = ("const S=require(process.argv[1]),b=new Uint8Array(require('fs').readFileSync(process.argv[2]));"
          "S.read(b).then(p=>console.log(JSON.stringify([p.quests,p.know])))")
    r = subprocess.run([node, "-e", js, str(WEB / "savefile.js"), str(f)], capture_output=True, text=True)
    assert json.loads(r.stdout or "null") == [{"10": 5, "11": 2}, [7]], r.stderr
    f.write_bytes(b"not a save" * 50)
    bad = js.replace("process.argv[2]", "process.argv[2]") + ".catch(e=>console.log(e.code))"
    assert subprocess.run([node, "-e", bad, str(WEB / "savefile.js"), str(f)], capture_output=True, text=True).stdout.strip() == "bad"


# -- the save file brought by hand -------------------------------------------
def test_save_file_brought_by_hand(home, monkeypatch):
    savefile.take(small_save())
    kept = [s for s in progress.list_slots() if s["id"].startswith("file-cloud/")]
    assert len(kept) == 1
    with pytest.raises(ValueError, match="bad"):
        savefile.take(b"x" * 500)
    with pytest.raises(ValueError, match="bad"):
        savefile.take(small_save()[:-20])
    with pytest.raises(ValueError, match="lobby"):
        savefile.take(save_file(body([("LobbySaveData", [("_a", "uint32", 0, 4)], b"\x01", U32(1))])))
    assert Path(kept[0]["path"]).read_bytes() == small_save()  # a wrong file never replaces the good one
    d = home / "Downloads"
    d.mkdir()
    monkeypatch.setattr(savefile, "downloads", lambda: d)
    t = time.time()
    (d / "save.save").write_bytes(small_save(1))
    os.utime(d / "save.save", (t - 5, t - 5))
    assert savefile.look(t + 60) is None and savefile.look(t - 10) == "slot0"
    assert Path(kept[0]["path"]).read_bytes() == small_save(1)


# -- staying out of the game's way -------------------------------------------
def test_reading_never_blocks_the_game(tmp_path):
    f = tmp_path / "save.save"
    f.write_bytes(b"old")
    with gentle.open_shared(f) as h:
        os.rename(f, tmp_path / "save.bak")
        f.write_bytes(b"new")
        assert h.read() == b"old"
        os.remove(tmp_path / "save.bak")
    assert gentle.read_shared(f) == b"new"
    with pytest.raises(FileNotFoundError):
        gentle.read_shared(tmp_path / "nothing")


def test_a_save_being_written_is_left_alone(tmp_path):
    (tmp_path / "save.save").write_bytes(b"x")
    assert not reader.settled(tmp_path / "save.save")
    old = time.time() - 10
    os.utime(tmp_path / "save.save", (old, old))
    assert reader.settled(tmp_path / "save.save")
    soon = time.time() + 0.5  # the file's clock may be a little ahead of the program's
    os.utime(tmp_path / "save.save", (soon, soon))
    assert not reader.settled(tmp_path / "save.save")
    os.utime(tmp_path / "save.save", (old, old))
    (tmp_path / "lobby.save").write_bytes(b"x")  # the slot's other file, still being written
    assert not reader.settled(tmp_path / "save.save")


def test_few_workers_next_to_the_game(monkeypatch):
    monkeypatch.setattr(gentle, "game_running", lambda: True)
    assert gentle.workers(8, 0.1) == 1
    monkeypatch.setattr(gentle, "game_running", lambda: False)
    monkeypatch.setattr(gentle, "free_memory", lambda: 1 << 30)
    assert gentle.workers(8, 0.4) <= 2


def test_live_position_is_the_players_choice(home):
    from pywel_codex.settings import Settings, app_dir
    assert Settings().get("livePosition") is False
    f = app_dir() / "settings.json"
    f.write_text(json.dumps({"livePosition": True}), "utf-8")  # as 2.x left it
    s = Settings()
    assert s.get("livePosition") is False and s.live_was_on
    s.set("livePosition", True)
    s = Settings()
    assert s.get("livePosition") is True and not s.live_was_on


def test_the_heavy_work_runs_apart_and_can_be_stopped(tmp_path):
    with pytest.raises(RuntimeError):
        builder.run("catalog", {"game": str(tmp_path), "locale": "en", "out": str(tmp_path / "c.json")})
    t = time.monotonic()
    assert builder.run("catalog", {"game": str(tmp_path), "locale": "en", "out": str(tmp_path / "c.json")}, should_stop=lambda: True) is False
    assert time.monotonic() - t < 15


def test_nothing_is_built_while_the_game_is_open(home, monkeypatch):
    from pywel_codex import server
    from pywel_codex.settings import Settings
    game = home / "Crimson Desert"
    (game / "meta").mkdir(parents=True)
    (game / "meta" / "0.papgt").write_bytes(b"x")
    ran, playing = [], [True]
    monkeypatch.setattr(gentle, "game_running", lambda: playing[0])
    monkeypatch.setattr(stores, "find_game_dir", lambda: game)
    monkeypatch.setattr(stores, "valid", lambda p: None)
    monkeypatch.setattr(builder, "run", lambda task, args, **kw: ran.append(task) or True)
    st = server.State(Settings())
    st.game_dir = game
    monkeypatch.setattr(st, "resolve_game", lambda: game)
    monkeypatch.setattr(st, "swap_map", lambda tmp: None)
    st.ensure_data()
    time.sleep(1.5)
    assert st.job["waiting"] and st.job["running"] and not ran
    playing[0] = False
    for _ in range(50):
        if not st.job["running"]:
            break
        time.sleep(0.1)
    assert ran[:1] == ["catalog"] and not st.job["waiting"]


def test_another_language_is_shown_until_the_right_one_is_ready(home):
    from pywel_codex import server
    from pywel_codex.data.extract import CATALOG_VERSION
    from pywel_codex.settings import Settings
    s = Settings()
    s.data["locale"] = "de"
    st = server.State(s)
    assert not st.load_catalog() and not st.load_catalog(stale=True)
    empty = {"version": CATALOG_VERSION, "locale": "en", "quests": {}, "missions": {}, "knowledge": {}, "knowledgeGroups": {}, "chapters": []}
    st.cache_dir().mkdir(parents=True, exist_ok=True)
    (st.cache_dir() / "catalog_en.json").write_text(json.dumps(empty), "utf-8")
    assert not st.load_catalog() and st.load_catalog(stale=True) and st.catalog["locale"] == "en"


# -- the work skills ---------------------------------------------------------
def test_work_skills_of_a_comrade():
    from pywel_codex.data.items import skills_of, work_skills

    class Row:
        def __init__(self, key, name):
            self.key, self.name = key, name

    class T:
        rows = staticmethod(lambda table: [Row(66001, "Skill_Forging_I"), Row(66002, "Skill_Forging_II"), Row(66003, "Skill_Mining_III"),
                                           Row(66050, "Skill_Refining_I"), Row(900, "Skill_DrawSword_I"), Row(5, "Other")])
    names = {"Knowledge_Forging": "Smithing", "Knowledge_Mining": "Mining", "Knowledge_Exploring": "Exploration", "Knowledge_Skill_Forging_I": "a",
             "Knowledge_Skill_Forging_II": "b", "Knowledge_Skill_Mining_III": "c", "Knowledge_Skill_Refining_I": "d"}
    rows, fam = work_skills(T, lambda n: names.get(n, ""))
    assert fam == {"Forging": "Smithing", "Mining": "Mining", "Refining": "Exploration"} and 900 not in rows
    d = b"\x01\x02\x03" + U32(4, 66001, 66002, 66003, 70123) + b"\x09" * 9
    assert skills_of(d, rows) == [["Mining", 3], ["Forging", 2]]
    assert skills_of(b"\x00" * 64, rows) == [] and skills_of(b"", rows) == []


# -- installing and uninstalling ---------------------------------------------
def test_only_our_own_files_are_ours_to_delete(tmp_path):
    from pywel_codex import winsetup as w
    other = tmp_path / "Games"
    other.mkdir()
    assert w.own_folder(other) == other and w.own_folder(tmp_path / "new") == tmp_path / "new"
    (other / "mine.txt").write_text("x")
    assert w.own_folder(other) == other / "PywelCodex"
    (other / w.EXE).write_text("x")
    assert w.own_folder(other) == other


@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_the_uninstaller_leaves_other_files(tmp_path):
    from pywel_codex import winsetup as w
    d, data = tmp_path / "It's here", tmp_path / "data"
    (d / "_internal").mkdir(parents=True)
    data.mkdir()
    for f in (d / w.EXE, d / "_internal" / "a.dll", d / "photo.jpg", data / "s.json"):
        f.write_text("x")
    script = w.cleanup_script(d, data, 0x7FFFFFF0)
    assert "ping" not in script and "cmd" not in script
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout=60, creationflags=w.NO_WINDOW)
    assert [f.name for f in d.iterdir()] == ["photo.jpg"] and not data.exists()


# -- the Mac -----------------------------------------------------------------
def test_mac_save_folders(home, monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(Path, "home", classmethod(lambda c: home))
    a, b = progress.save_roots()
    assert a == home / "Library/Application Support/Pearl Abyss/CD/save"
    assert "Containers/com.pearlabyss.CrimsonDesert/Data" in b.as_posix()
    if os.name != "nt":
        for r, u in ((a, "1"), (b, "2")):
            (r / u / "slot0").mkdir(parents=True)
            (r / u / "slot0" / "save.save").write_bytes(b"x")
        assert {s["id"] for s in progress.list_slots()} >= {"1/slot0", "2/slot0"}


def test_the_web_version_ships_the_save_reader():
    from pywel_codex import site
    html = site._index("1", ["en"])
    assert html.index("core.js") < html.index("savefile.js") < html.index("static.js")


def test_reports_are_read_and_grouped():
    import importlib.util
    f = Path(__file__).parent.parent / "tools" / "reports.py"
    spec = importlib.util.spec_from_file_location("reports", f)
    r = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(r)
    body = lambda d, right="": f"### What is wrong\n\nWrong place on the map\n\n### What is right\n\n{right or '_No response_'}\n\n### Details from the app\n\n```json\n{d}\n```"
    ok = json.dumps({"v": 1, "name": "Mission_X_0", "what": "place", "shown": [-1, 2, -3], "here": [-9, 0, "x"]})
    g = r.grouped([{"number": 1, "title": "a\x1b[2J", "body": body(ok, "By the bridge")}, {"number": 2, "title": "b", "body": body(ok)},
                   {"number": 3, "title": "by hand", "body": "no form at all"}, {"number": 4, "title": "c", "body": body("[1")}])
    assert [(n, len(x)) for n, x in g] == [("Mission_X_0", 2), ("#3", 1), ("#4", 1)]
    first = g[0][1][0]
    assert first["right"] == "By the bridge" and first["shown"] == [-1, 2, -3] and first["here"] is None and "\x1b" not in first["title"]


def test_secure_connections_find_certificates(tmp_path, monkeypatch):
    """A player's Mac has none where the machine that built the app keeps them (issue 2)."""
    import ssl
    from types import SimpleNamespace as NS
    from pywel_codex.__main__ import trust_store
    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    monkeypatch.setitem(sys.modules, "certifi", NS(where=lambda: "bundle.pem"))
    paths = {"cafile": "there.pem", "capath": None}
    monkeypatch.setattr(ssl, "get_default_verify_paths", lambda: NS(**paths))
    if os.name == "nt":
        trust_store()
        assert "SSL_CERT_FILE" not in os.environ  # Windows has its own store
        monkeypatch.setattr(os, "name", "posix")
    trust_store()
    assert "SSL_CERT_FILE" not in os.environ
    paths.update(cafile=None, capath=str(tmp_path))  # an empty folder is as good as none
    trust_store()
    assert os.environ.pop("SSL_CERT_FILE") == "bundle.pem"


def test_a_chosen_save_replaces_the_questionnaire(home, monkeypatch):
    """The questionnaire was answered, then the save folder set: the save was found and all stayed at 0%."""
    import threading
    import urllib.request
    from pywel_codex import server
    from pywel_codex.settings import Settings
    slots = []
    monkeypatch.setattr(server, "list_slots", lambda root=None: slots)
    monkeypatch.setattr(server.State, "refresh_progress", lambda self, force=False: False)
    st = server.State(Settings(home / "s.json"))
    httpd = server.Server(("127.0.0.1", 0), server.make_handler(st))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    def send(**kw):
        st.manual.update({"enabled": True})
        req = urllib.request.Request(f"http://127.0.0.1:{httpd.server_address[1]}/api/settings", json.dumps(kw).encode(), {"Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(req, timeout=10).read())["manual"]["enabled"]
    try:
        assert send(saveDir="C:/nothing") is True  # no save there: the marks stay on screen
        slots.append({"id": "1/slot0", "slot": "slot0", "path": "x", "mtime": 1})
        assert send(saveDir="C:/saves") is False
        assert send(slot="1/slot0") is False
        assert send(theme="dark") is True
    finally:
        httpd.shutdown()


def odd_save(broken_last=False):
    """Three quests; the second has a field of a kind no reader knows, between its key and its state."""
    def elem(cls, payload, mask=b"\x03"):
        return struct.pack("<H", 1) + mask + struct.pack("<HB", cls, 0) + bytes(12) + bytes(4) + payload + U32(4 + len(payload))
    els = [elem(1, U32(10, 5)), elem(1, U32(11) + b"\x07" * 9 + U32(5), b"\x05"), elem(1, U32(12, 5))]
    if broken_last:
        els[2] = els[2][:-4] + U32(999999)
    quests = b"\x00" + bytes([3, 0, 0]) + bytes(14) + b"".join(els)
    return save_file(body([
        ("QuestSaveData", [("_questStateList", "object", 6, 0)], b"\x01", quests),
        ("QuestState", [("_questKey", "uint32", 0, 4), ("_state", "uint32", 0, 4), ("_new", "mystery", 9, 4)], b"\x00", b"")]))


@pytest.mark.parametrize("broken_last", [False, True])
def test_an_unknown_part_of_a_save_does_not_lose_the_rest(tmp_path, broken_last):
    f = tmp_path / "save.save"
    f.write_bytes(odd_save(broken_last))
    p = progress.read_progress(str(f))
    assert p["quests"] == {10: 5, 11: 0, 12: 5} and p["partial"] == ["QuestSaveData"]
    f2 = tmp_path / "ok.save"
    f2.write_bytes(small_save())
    assert progress.read_progress(str(f2))["partial"] == []
    node = shutil.which("node")
    if node:
        js = ("const S=require(process.argv[1]),b=new Uint8Array(require('fs').readFileSync(process.argv[2]));"
              "S.read(b).then(p=>console.log(JSON.stringify([p.quests,p.partial])))")
        r = subprocess.run([node, "-e", js, str(WEB / "savefile.js"), str(f)], capture_output=True, text=True)
        assert json.loads(r.stdout or "null") == [{"10": 5, "11": 0, "12": 5}, ["QuestSaveData"]], r.stderr


def test_a_save_without_quests_says_so(tmp_path):
    f = tmp_path / "save.save"
    f.write_bytes(save_file(body([("QuestSaveData", [("_a", "uint32", 0, 4)], b"\x01", U32(1))])))
    with pytest.raises(reader.SaveError, match="no quests"):
        progress.read_progress(str(f))
    with pytest.raises(ValueError, match="bad"):
        savefile.take(f.read_bytes())


@pytest.mark.parametrize("how", ["empty", "error"])
def test_a_game_that_is_not_read_whole_uses_the_website_guide(home, tmp_path, monkeypatch, how):
    """Another version of the game gave an empty guide, and everything said 0% with the save read."""
    from pywel_codex import server
    from pywel_codex.data.extract import CATALOG_VERSION, fingerprint
    from pywel_codex.settings import Settings
    game = tmp_path / "game"
    (game / "meta").mkdir(parents=True)
    (game / "meta" / "0.papgt").write_bytes(b"old")
    cat = lambda loc: {"version": CATALOG_VERSION, "rev": 99, "locale": loc, "fingerprint": fingerprint(game), "quests": {}, "missions": {},
                       "knowledge": {}, "knowledgeGroups": {}, "chapters": []}
    ran = []

    def run(task, args, **kw):
        ran.append(task)
        if how == "error":
            raise RuntimeError("unknown layout")
        Path(args["out"]).parent.mkdir(parents=True, exist_ok=True)
        Path(args["out"]).write_text(json.dumps(cat("game")), "utf-8")
        return True
    monkeypatch.setattr(builder, "run", run)
    monkeypatch.setattr(gentle, "game_running", lambda: False)
    monkeypatch.setattr(stores, "valid", lambda p: game)
    monkeypatch.setattr(server, "site_get", lambda rel, *a: json.dumps(
        {"version": server.MAP_VERSION} if rel == "map/map.json" else cat("site")).encode() if rel.endswith("map.json") or "catalog_" in rel else None)

    def built(st, **kw):
        st.ensure_data(**kw)
        for _ in range(100):
            if not st.job["running"]:
                return
            time.sleep(0.05)
    st = server.State(Settings(home / "s.json"))
    built(st)
    assert ran == ["catalog"] and st.catalog["locale"] == "site" and not st.job["error"] and st.status()["game"]["unread"]
    again = server.State(Settings(home / "s.json"))  # the next start does not read the game again
    built(again)
    assert ran == ["catalog"] and again.catalog["locale"] == "site"
    (game / "meta" / "0.papgt").write_bytes(b"updated game")  # an updated game gets another chance
    built(again)
    assert ran == ["catalog"] * 2


def test_an_empty_questionnaire_does_not_hide_a_save(home, monkeypatch):
    from pywel_codex import server
    from pywel_codex.settings import Settings
    slots = []
    monkeypatch.setattr(server, "list_slots", lambda root=None: slots)
    st = server.State(Settings(home / "s.json"))
    st.manual.update({"enabled": True, "asked": True, "platform": "pc"})
    st.drop_empty_answers()
    assert st.manual.data["enabled"]  # no save: the questionnaire stays
    slots.append({"id": "1/slot0"})
    st.manual.update({"quests": {"10": 1}})
    st.drop_empty_answers()
    assert st.manual.data["enabled"]  # something was marked by hand: the player decides
    st.manual.data["quests"] = {}
    st.drop_empty_answers()
    assert not st.manual.data["enabled"]


def test_the_xbox_requests_use_certificates_set_after_the_app_loaded(tmp_path, monkeypatch):
    """On a Mac the certificates are only known after trust_store(); the opener was made before, and always failed."""
    import datetime
    import http.server
    import ipaddress
    import ssl
    import threading
    import urllib.request
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from pywel_codex import ps5, xbox
    key, now = ec.generate_private_key(ec.SECP256R1()), datetime.datetime.now(datetime.timezone.utc)
    name, day = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "test")]), datetime.timedelta(days=1)
    pub = key.public_key()
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(pub).serial_number(1)
            .not_valid_before(now - day).not_valid_after(now + day)
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), False)
            .add_extension(x509.BasicConstraints(True, None), True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(pub), False)
            .add_extension(x509.KeyUsage(True, False, False, False, False, True, True, False, False), True)
            .sign(key, hashes.SHA256()))
    pem = tmp_path / "c.pem"
    pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    (tmp_path / "k.pem").write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), http.server.SimpleHTTPRequestHandler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(pem, tmp_path / "k.pem")
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"https://127.0.0.1:{srv.server_address[1]}/nothing"
    try:
        for mod in (xbox, ps5):
            monkeypatch.delenv("SSL_CERT_FILE", raising=False)
            with pytest.raises(OSError, match="CERTIFICATE"):
                mod._open(urllib.request.Request(url), timeout=5)
            monkeypatch.setenv("SSL_CERT_FILE", str(pem))
            with pytest.raises(urllib.request.HTTPError) as e:  # reached: there is just no such page
                mod._open(urllib.request.Request(url), timeout=5)
            assert e.value.code == 404
    finally:
        srv.shutdown()


def test_only_the_conditions_a_quest_names_are_requirements():
    from pywel_codex.data.steploc import prerequisites

    class Row:
        def __init__(self, key, name, data=b""):
            self.key, self.name, self.data = key, name, data
    named = lambda k: bytes(4) + U32(k, 8)
    tables = {
        "conditioninfo": [Row(101, "CompleteQuest(Quest_A), parserType:4"), Row(102, "!CompleteQuest(Quest_C)"), Row(103, "CompleteMission(M_A1)"),
                          Row(104, "CompleteMission(M_A2)"), Row(105, "CompleteQuest(Quest_A) || Knowledge(K)")],
        "questinfo": [Row(1, "Quest_A"), Row(2, "Quest_B", U32(101) + b"\x01" * 8 + named(102) + named(103) + named(105)),
                      Row(3, "Quest_C", b"\x07" * 3 + named(104)), Row(4, "Quest_D", named(101))],
        "missioninfo": [Row(11, "M_A1"), Row(12, "M_A2")]}
    T = type("T", (), {"rows": staticmethod(tables.get)})
    quests = {k: {"name": n, "title": n, "missions": ms} for k, n, ms in ((1, "Quest_A", [11, 12]), (2, "Quest_B", []), (3, "Quest_C", []), (4, "Quest_D", []))}
    prerequisites(T, quests, {11: {"title": "x"}, 12: {"title": "y"}})
    assert {k: q.get("req") for k, q in quests.items()} == {1: None, 2: None, 3: [1], 4: [1]}


def test_the_map_shows_who_is_being_played():
    class Body:
        objects = ()

        def all(self, n):
            return []

        def __init__(self, focus):
            self.d = {
                "TransformSaveData": {"_lastfieldInfoKey": 1, "_fieldSaveDataList": [{"_fieldInfoKey": 1, "_position": [1.0, 2.0, 3.0], "_rotation": [0, 0, 0, 1]}]},
                "MercenaryClanSaveData": {"_lastFocusCharacterKey": focus, "_mercenaryDataList": [
                    None, {"_characterKey": 4, "_spawnPosition": [10.0, 20.0, 30.0], "_spawnYaw": 0.0}, {"_characterKey": 6}, {"_characterKey": 30070, "_spawnPosition": [5.0, 5.0, 5.0]}]}}

        def first(self, n):
            return self.d.get(n)
    kliff, dam = progress.extract(Body(1)), progress.extract(Body(4))
    assert kliff["player"]["id"] == "kliff" and kliff["player"]["x"] == 1.0 and [h["id"] for h in kliff["heroes"]] == ["kliff", "damian"]
    assert dam["player"]["id"] == "damian" and dam["player"]["x"] == 10.0
    assert progress.extract(Body(6))["player"]["id"] == "kliff"  # played, but the save has no place for them
    assert "player" not in progress.extract(type("B", (Body,), {"first": lambda s, n: None})(1))


def test_real_time_does_not_search_the_game_again_when_another_character_is_played(monkeypatch):
    from pywel_codex import live
    r = live.LiveReader({}, lambda p: None)
    r.h, r.offset, ran = 1, 5, []
    monkeypatch.setattr(r, "calibrate", lambda *a: ran.append(a))
    monkeypatch.setattr(r, "_xyz", lambda off: (10.0, 20.0, 30.0))
    kliff, dam = {"x": 5000.0, "y": 0, "z": 0}, {"x": 11.0, "y": 20, "z": 31.0}
    r.saw_save(kliff, time.time(), [kliff, dam])
    assert not ran
    for i in range(9):  # really lost: a few tries, not one per save for ever
        r.saw_save(kliff, time.time() + i / 100, [kliff])
    assert len(ran) == live.SEARCHES == 3


@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_real_time_uses_the_place_that_moves_not_the_copy_a_save_leaves(monkeypatch):
    """#34: the position only changed when the game saved."""
    import ctypes
    from pywel_codex import live
    mem = (ctypes.c_float * 65536)()  # stands in for the game's data, in this very process
    copy, real = 100, 5000
    def put(i, x, z): mem[i], mem[i + 1], mem[i + 2], mem[i + 3] = x, 600.0, z, 1.0
    class Cfg(dict):
        def set(self, k, v): self[k] = v
    cfg = Cfg(livePosition=True)
    r = live.LiveReader(cfg, lambda p: None)
    r.h = live._k32.OpenProcess(live.PROCESS_VM_READ | live.PROCESS_QUERY_LIMITED, False, os.getpid())
    r.base, r.size, r.build = ctypes.addressof(mem), ctypes.sizeof(mem), "b"
    try:
        r.offset = copy * 4  # what 3.7.1 may have remembered
        save = lambda x, z: {"x": x, "y": 600.0, "z": z}
        put(copy, -10000, -4000); put(real, -10000, -4000)
        r.saw_save(save(-10000, -4000), time.time())
        assert r.offset == copy * 4 and not r._searches  # nothing says it is wrong yet
        put(copy, -9900, -4000); put(real, -9895, -4000)  # saved again, 100 m on, and the character kept walking
        r.saw_save(save(-9900, -4000), time.time())
        assert r.offset is None and {copy * 4, real * 4} <= set(r._found)
        r.saw_save(save(-9900, -4001), time.time())
        assert r._searches == 1  # standing still is no reason to search again
        for i in range(live.PROOF):
            put(real, -9894 + i, -4000)
            r._prove()
        assert r.offset == real * 4 and cfg["liveOffsets"] == {"b": real * 4} and not r._found
    finally:
        live._k32.CloseHandle(r.h)


@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_real_time_says_when_windows_refuses(monkeypatch):
    from pywel_codex import live
    r = live.LiveReader({"livePosition": True}, lambda p: None)
    monkeypatch.setattr(live, "game_pid", lambda: 4)  # the system's own process: nobody may read it
    monkeypatch.setattr(live, "SETTLE", 0)
    assert not r._attach() and r._denied
    monkeypatch.setattr(live, "game_pid", lambda: None)
    assert not r._attach() and not r._denied


@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_the_bundled_certificates_are_added_to_those_of_windows(monkeypatch):
    import ssl
    from pywel_codex.__main__ import trust_store
    monkeypatch.setattr(ssl, "_create_default_https_context", ssl.create_default_context)
    names = lambda c: {dict(x[0] for x in a["subject"]).get("commonName") for a in c.get_ca_certs() if a.get("subject")}
    before = names(ssl.create_default_context())
    trust_store()
    now = names(ssl._create_default_https_context())
    assert before <= now and {"ISRG Root X1", "ISRG Root X2"} <= now and ssl._create_default_https_context().verify_mode == ssl.CERT_REQUIRED


def test_the_one_who_walked_alone_is_the_one_being_played(tmp_path, monkeypatch):
    from pywel_codex.server import State
    st = State.__new__(State)
    st.s, st.progress, st.progress_slot = {"hero": None}, None, None
    class Cfg(dict):
        def set(self, k, v):
            self[k] = v
    st.s = Cfg(hero=None)
    at = lambda k, d, o: {"heroes": [{"id": "kliff", "x": k, "z": 0}, {"id": "damian", "x": d, "z": 0}, {"id": "oongka", "x": o, "z": 0}], "player": {"id": "kliff"}}

    def save(p, slot="1/slot0"):
        st.who_moved(p, slot)
        st.progress, st.progress_slot = p, slot
        return p["player"]["id"]
    assert save(at(0, 0, 0)) == "kliff"
    assert save(at(0, 90, 0), "1/slot1") == "damian"
    assert save(at(0, 90, 0)) == "damian"                      # nobody walked
    st.s["hero"] = "kliff"
    assert save(at(0, 190, 0)) == "damian" and st.s["hero"] is None  # the choice by hand was for somebody else
    st.s["hero"] = "oongka"
    assert save(at(50, 190, 80)) == "damian" and st.s["hero"] == "oongka"  # two walked: not known, the choice stays
    assert save(at(500, 900, 80), "2/slot0") == "damian"       # another account's save says nothing


def test_map_points_are_marked_by_hand_over_a_save(tmp_path):
    from pywel_codex.manual import Manual
    model = type("M", (), {"cat": {"points": {"treasure": [{"pos": [10.4, 0, -20.6]}, {"pos": [500, 0, 500]}]}}})
    m = Manual(tmp_path / "m.json")
    m.update({"overP": {"treasure": {"10,-21": True}}})
    assert m.points_over({"treasure": [1]}, model) == {"treasure": [0, 1]}
    m.update({"overP": {"treasure": {"500,500": False}}})
    assert Manual(tmp_path / "m.json").points_over({"treasure": [1]}, model) == {"treasure": [0]}


def test_the_witches_are_courted_where_they_live():
    from pywel_codex.data.markers import MARKERS
    for who in ("Lyseleah", "Bari", "Areciel", "Elowen"):
        assert f"Mission_Graymane_Kliff_LoveStory_{who}_0" in MARKERS


def test_one_witch_married_leaves_the_other_three_optional():
    from pywel_codex.compute import Model
    m = Model.__new__(Model)
    m.quests = {k: {"key": k, "name": f"Quest_LoveStory_{k}", "missions": [k * 10]} for k in (1, 2, 3, 4)}
    m.missions = {k * 10: {"key": k * 10, "steps": [k * 100]} for k in m.quests}
    save = {"quests": {1: 3, 2: 5, 3: 3}, "missions": {10: 3}, "missionPos": {10: [0, 0, 0]}}
    assert m.one_wedding(save) is save                          # the game leaves them open, and so does the guide
    out = m.one_wedding({**save, "loveSkip": True})
    assert all(out["quests"][k] == 5 and out["missions"].get(k * 100) == 5 for k in (1, 3, 4))
    assert out["closed"] == {1: 2, 3: 2, 4: 2} and out["missionPos"] == {}
    assert save["quests"] == {1: 3, 2: 5, 3: 3}                 # what was read is left alone
    courting = {"quests": {1: 3, 2: 3}, "missions": {}, "loveSkip": True}
    assert m.one_wedding(courting) is courting                  # nobody married yet: all still open


def test_another_device_only_changes_what_is_on_screen():
    from pywel_codex.server import control, remote_settings
    assert control({"hash": "#/quests/12", "view": [1, -2.5, 4], "x": 1}) == {"hash": "#/quests/12", "view": [1, -2.5, 4]}
    assert control({"hash": "javascript:alert(1)", "view": [1, "2", 3]}) == {}
    assert control({"hash": "#/a\"><img>"}) == {}
    assert remote_settings({"theme": "light", "gameDir": "C:/", "saveDir": "C:/", "lanKey": "x", "lan": True, "pins": "no"}) == {"theme": "light"}


def test_a_save_is_only_fetched_from_the_home_network():
    import pytest
    from pywel_codex import savefile
    for u in ("http://example.com/api/save.save?key=abcdefgh1", "http://8.8.8.8/api/save.save?key=abcdefgh1", "http://127.0.0.1/api/save.save?key=abcdefgh1",
              "http://192.168.0.2/other?key=abcdefgh1", "http://169.254.169.254/api/save.save?key=abcdefgh1", "file:///c:/x", "https://192.168.0.2/api/save.save?key=abcdefgh1"):
        with pytest.raises(ValueError):
            savefile.fetch(u)


def test_what_players_send_is_read_as_data():
    import json
    import sys
    from pathlib import Path
    root = Path(__file__).parent.parent
    sys.path.insert(0, str(root / "tools"))
    import community
    img = "https://github.com/user-attachments/assets/0f8fad5b-d9cb-469f-a165-70867728950e"
    body = f"### Title\n\nCave\x1b[2J\n\n### Text\n\nBehind the fall\n\n### Images\n\n![a]({img}) ![b](https://evil.example/x.png)\n\n### Spoilers\n\nNo spoilers\n\n### Details from the app\n\n```json\n" + json.dumps({"kind": "place", "pos": [1, 2, 3], "lang": "en"}) + "\n```"
    r = community.parse({"number": 5, "title": "[place] Cave", "body": body, "author": {"login": "someone"}})
    assert (r["kind"], r["pos"], r["images"], r["by"]) == ("place", [1, 2, 3], [img], "someone") and "\x1b" not in r["title"]
    d = json.loads((root / "docs/community/content.json").read_text("utf-8"))
    assert d["v"] == 1
    for box in ("guides", "places", "notices"):
        for e in d[box]:
            community.check(dict(e), box)


def test_the_big_ruins_are_on_the_map():
    import re
    from pywel_codex.data.points import CATEGORIES
    rx = next(c[1] for c in CATEGORIES if c[0] == "ancient_ruins")
    assert re.match(rx, "puzzle_hugehintpuzzle_pororin_0001_standstone") and re.match(rx, "puzzle_maze_0001_standstone")


def test_every_guide_is_whole_in_both_languages():
    import json
    from pathlib import Path
    d = json.loads((Path(__file__).parent.parent / "docs/community/content.json").read_text("utf-8"))
    seen = [n for g in d["guides"] for n in g["for"]]
    assert len(seen) == len(set(seen)) >= 57
    for g in d["guides"]:
        assert g["src"] and all(u.startswith("https://") for u in g["src"]) and g["steps"], g["id"]
        for t in (g["title"], g["intro"], *(s["t"] for s in g["steps"])):
            assert t["en"].strip() and t["pt-BR"].strip() and "{" not in t["en"] + t["pt-BR"], g["id"]


def test_the_guide_sheet_and_the_tool_that_reads_it_agree():
    import re
    import sys
    from pathlib import Path
    root = Path(__file__).parent.parent
    sys.path.insert(0, str(root / "tools"))
    import community
    form = (root / ".github/ISSUE_TEMPLATE/guide.yml").read_text("utf-8")
    ids = re.findall(r"^    id: (\w+)", form, re.M)
    js = (root / "pywel_codex/web/community.js").read_text("utf-8")
    sent = re.search(r"const f = \{(.*?)\};", js, re.S).group(1)
    for k in re.findall(r"(?:^|, |\s)(\w+): ", sent):  # each thing the app fills in exists on the sheet
        assert k in ids, k
    answers = {"Guide name / Nome do guia": "Cave", "Step by step / Passo a passo": "Go in\nPull the lever", "Has spoilers? / Tem spoiler?": "No / Não",
               "Which spoiler / Qual é o spoiler": "_No response_", **{h: k for k, h in community.SHEET.items()}}
    for h in answers:
        assert h in form, h
    read = lambda a: community.parse({"number": 1, "title": "x", "author": {"login": "a"}, "body": "\n\n".join(f"### {h}\n\n{v}" for h, v in a.items())})
    r = read(answers)
    assert (r["kind"], r["title"], r["spoiler"], r["reward"], r["text"]) == ("guide", "Cave", "no", "reward", "Go in\nPull the lever")
    assert read({**answers, "Has spoilers? / Tem spoiler?": "Yes / Sim"})["spoiler"].startswith("yes")
    assert read({**answers, "Which spoiler / Qual é o spoiler": "the end"})["spoiler"] == "yes: the end"  # said which one, forgot to mark it


# -- how the runs of the game ended ------------------------------------------
def _run_log(home, start, pid, last, end=None):
    d = home / "Pearl Abyss" / "log"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"Launcher_{time.strftime('%Y_%m_%d_%H_%M_%S', time.localtime(start))}_{pid}.log"
    f.write_text("(x) [Success](0) [GameVersion: 2.07.03]]\n(x) [SessionUid: 3244470C9B8051F84DD02891204B0C9EBFDC]]\n" + last + "\n", "utf-8")
    os.utime(f, (end or start + 600,) * 2)


@pytest.fixture
def watch(home, monkeypatch):
    from pywel_codex import gamewatch
    monkeypatch.setattr(gamewatch, "home", lambda: home / "Pearl Abyss")
    monkeypatch.setattr(gamewatch, "windows_errors", lambda since: ([], []))
    monkeypatch.setattr(gamewatch, "WAIT", 0)
    monkeypatch.setattr(gentle, "game_pid", lambda *a: None)
    return gamewatch


def test_a_run_that_broke_off_is_told_from_one_that_was_closed(home, watch, monkeypatch):
    t = int(time.time()) - 50000
    _run_log(home, t, 11, "(x) [Success](0) [Terminate 시작.]]")
    _run_log(home, t + 5000, 12, "(x) [End Load SaveSlot100]]")
    _run_log(home, t + 9000, 13, "(x) [End Load SaveSlot100]]")
    _run_log(home, t + 20000, 14, "(x) [End Load SaveSlot100]]")
    err = [{"at": t + 9700, "what": "c0000005 (access violation) in CrimsonDesert.exe +1a"}]
    pc = [{"at": t + 9690, "what": "graphics driver reset"}, {"at": t + 100, "what": "Windows ran out of memory"}]
    monkeypatch.setattr(watch, "windows_errors", lambda since: (err, pc))
    monkeypatch.setattr(gentle, "game_pid", lambda *a: 14)
    w = watch.GameWatch(home / "n.json", dict, None)
    w.notes = [{"from": t + 9010, "to": t + 9600, "v": "3.5.1", "live": 300, "other": 60, "searches": 1, "ram": 2048}]
    r = w.runs()
    assert [x["state"] for x in r] == ["running", "crash", "sudden", "closed"]
    assert r[1]["errors"] == [err[0]["what"]] and r[1]["pc"] == ["graphics driver reset"] and r[1]["live"] == 300 and r[1]["app"] == 590
    assert r[2]["app"] is None and not r[2]["errors"] and not r[3]["pc"]
    w.notes = [{"from": t + 700, "to": t + 800, "v": "3.5.1"}]  # another run, whose log is gone
    assert w.runs()[3]["app"] is None and w.runs()[3]["end"] == t + 600
    text = watch.report(r)
    assert "CRASHED" in text["text"] and "real-time position 5 min" in text["text"] and "2.0 GB" in text["text"]
    assert "3244470C" not in text["tail"]


def test_the_player_is_told_only_when_the_game_broke_off(home, watch):
    for last, told in (("[Terminate]", 0), ("[End Load]", 1)):
        shutil.rmtree(home / "Pearl Abyss", ignore_errors=True)
        got, t = [], int(time.time())
        w = watch.GameWatch(home / "n.json", lambda: {"live": True, "searches": 2}, got.append)
        w.notes = []
        _run_log(home, t - 900, 77, last, t)
        w.tick(None)
        w.tick(77)
        w._at -= 5
        w.tick(77)
        assert w.now["live"] >= 5 and w.now["searches"] == 2
        w.tick(None)
        for th in [x for x in threading.enumerate() if x.name == "gamewatch"]:
            th.join(10)
        assert len(got) == told
        assert watch.GameWatch(home / "n.json", dict, None).notes[-1]["searches"] == 2


def test_the_record_says_nothing_about_who_plays():
    from pywel_codex.gamewatch import clean
    s = clean(r"C:\Users\Maria\AppData 192.168.0.12 a.b@mail.com 76561198000000000 bb1201fe-28cb-4310-fed1-1ff16275de2f /home/ze/x SaveSlot100")
    assert not any(x in s for x in ("Maria", "192.168", "mail.com", "7656", "bb1201fe", "/ze/")) and "SaveSlot100" in s


def test_windows_error_events_are_read():
    from pywel_codex.gamewatch import parse_events
    x = "<Event xmlns='http://schemas.microsoft.com/win/2004/08/events/event'><System><Provider Name='Application Error'/><EventID>1000</EventID><TimeCreated SystemTime='2026-12-27T10:00:00.1234567Z'/></System><EventData><Data>CrimsonDesert.exe</Data><Data>1</Data></EventData></Event>"
    e = parse_events(x + "<Event broken</Event>" + x)
    assert len(e) == 2 and e[0]["id"] == 1000 and e[0]["by"] == "Application Error" and e[0]["data"][0] == "CrimsonDesert.exe" and e[0]["at"] == 1798365600.0


# -- 3.5.2: what each entry is about, and the nexuses the save forgets ----------
def test_every_entry_says_what_it_is_and_where_it_was_checked():
    import json
    import sys
    import pytest
    root = Path(__file__).parent.parent
    sys.path.insert(0, str(root / "tools"))
    import community
    js = (root / "pywel_codex/web/community.js").read_text("utf-8")
    assert re.findall(r"'(\w+)'", re.search(r"const CM_CATS = \[(.*?)\]", js)[1]) == list(community.CATS)
    d = json.loads((root / "docs/community/content.json").read_text("utf-8"))
    ok = d["places"][0]
    for drop in ("cat", "src", "spoiler"):
        with pytest.raises(SystemExit):
            community.check({k: v for k, v in ok.items() if k != drop}, "places")
    for p in d["places"]:
        assert p["how"]["en"] and p["how"]["pt-BR"] and (p["cat"] != "memory" or p["know"]), p["id"]


def test_a_lit_nexus_counts_when_the_save_has_no_entry_for_it():
    from pywel_codex.compute import DONE, Model
    m = Model.__new__(Model)
    m.cat = {"points": {"abyss_ruins": [{"mission": 1, "pos": [100, 5, 100]}, {"mission": 2, "pos": [900, 5, 900]}, {"mission": 3, "pos": [500, 5, 500]}]}}
    out = m.lit_nexuses({"missions": {2: 2, 3: DONE}, "lit": [[103.0, 98.0]]})["missions"]
    assert out == {1: DONE, 2: 2, 3: DONE}
    same = {"missions": {2: 2}}
    assert m.lit_nexuses(same) is same  # a save read by an older version has no list


def test_every_ocean_ruin_has_a_guide_and_a_point():
    """3.5.3: the nine ruins of the expansion, which the map had left out."""
    root = Path(__file__).parent.parent
    d = json.loads((root / "docs/community/content.json").read_text("utf-8"))
    l = [g for g in d["guides"] if g["cat"] == "ocean"]
    assert len({g["for"][0] for g in l}) == len(l) == 9
    assert all(g["for"][0].startswith("Challenge_Standstone_Ocean_") and g["steps"] and g["reward"] for g in l)
    js = (root / "pywel_codex/web/mapview.js").read_text("utf-8")
    fn = re.search(r"function sortRuins\(cat\) \{.*?\n\}\n", js, re.S)[0]
    m = lambda k, x: {"key": k, "title": f"M{k}", "pos": [x, 0, 0]}
    cat = {"quests": {"8": {"key": 8, "name": "Challenge_Maze", "missions": [4, 5]}, "9": {"key": 9, "name": "Challenge_Standstone_Puzzle_II", "missions": [1]}},
           "missions": {"1": m(1, 3000), "4": m(4, 5000), "5": m(5, 7000)},
           "points": {"maze": [{"pos": [5000, 0, 0], "mission": 4}],
                      "ancient_ruins": [{"pos": [9000, 0, 0], "mission": 7, "src": "puzzle_bell_0001_standstone"},
                                        {"pos": [5020, 0, 0], "src": "puzzle_maze_0001_standstone"}, {"pos": [7010, 0, 0], "src": "puzzle_maze_0004_standstone"},
                                        {"pos": [3010, 0, 0], "src": "puzzle_ocean_0001_standstone"}]}}
    if not shutil.which("node"):
        pytest.skip("node")
    out = subprocess.run(["node", "-e", f"{fn}const c={json.dumps(cat)};sortRuins(c);sortRuins(c);sortRuins(null);console.log(JSON.stringify(c.points.ancient_ruins.map(p=>[p.mission,p.layer])))"],
                         capture_output=True, encoding="utf-8", check=True).stdout
    # the ruin stays, the maze that has its point gives none, the other maze and the ocean ruin go to their layers, in the same order
    assert json.loads(out) == [[7, None], [None, ""], [5, "maze"], [1, "ocean_ruins"]]


def test_a_sealed_artifact_taken_is_read_from_the_save():
    """3.5.4 (#25): every one had to be marked by hand. The app and the website agree."""
    from pywel_codex.compute import DONE, Model
    m = Model.__new__(Model)
    pts = [{"pos": [100, 5, 100]}, {"pos": [200, 5, 200]}, {"pos": [300, 5, 300]}, {"pos": [400, 5, 400]}]
    m.missions = {7: {"key": 7, "name": "Challenge_SealedArtifact_Crime_I_1", "pos": [200, 5, 200]}, 8: {"key": 8, "name": "Challenge_SealedArtifact_Crime_II_1", "pos": [300, 5, 300]},
                  9: {"key": 9, "name": "Mission_Other", "pos": [400, 5, 400]}}
    m.cat = {"points": {"sealed_artifact": pts}, "missions": m.missions}
    prog = {"missions": {7: DONE, 8: 2, 9: DONE}, "quests": {}, "discovered": [], "taken": [[100.5, 99.8]]}
    assert m.points_done(prog) == {"sealed_artifact": [0, 1]}
    assert m.points_done({**prog, "taken": None, "missions": {}}) == {}
    if not shutil.which("node"):
        pytest.skip("node")
    js = (Path(__file__).parent.parent / "pywel_codex/web/savefile.js").read_text("utf-8")
    fn = re.search(r"  function pointsDone\(p, cat\) \{.*?\n  \}\n", js, re.S)[0]
    out = subprocess.run(["node", "-e", f"const DONE=5;{fn}console.log(JSON.stringify(pointsDone({json.dumps(prog)},{json.dumps(m.cat)})))"],
                         capture_output=True, encoding="utf-8", check=True).stdout
    assert json.loads(out) == {"sealed_artifact": [0, 1]}


def test_marks_made_before_the_save_took_over_stay(tmp_path):
    from pywel_codex.manual import Manual
    model = type("M", (), {"cat": {"points": {"treasure": [{"pos": [10, 0, 20]}, {"pos": [50, 0, 50]}, {"pos": [90, 0, 90]}], "maze": [{"pos": [1, 0, 1], "mission": 4}]}}})
    m = Manual(tmp_path / "m.json")
    m.update({"enabled": True, "points": {"treasure": [0, 1, 99], "maze": [0]}})
    m.update({"enabled": False})
    assert m.points_over({"treasure": [2]}, model) == {"treasure": [0, 1, 2]}  # the save decides about the maze
    m.update({"overP": {"treasure": {"50,50": False}}})
    assert m.points_over({"treasure": [2]}, model) == {"treasure": [0, 2]}


def test_a_nexus_the_player_found_is_read_by_its_id():
    """3.5.5 (#25): the save lists the nexuses found by id. With no entry in the challenge, that is all there is to go by;
    with an open entry it is only told. The app and the website agree."""
    from pywel_codex.compute import DONE, Model
    from pywel_codex.save.nexus_ids import IDS
    js = (Path(__file__).parent.parent / "pywel_codex/web/savefile.js").read_text("utf-8")
    assert json.loads(re.search(r"const NEXUS_ID = (\{.*?\});", js)[1]) == IDS and len(set(IDS.values())) == len(IDS) == 240
    names = ["abyssruins_cd_0006_dlc01", "abyssruins_cd_0002", "abyssruins_cd_0007_dlc01", "abyssruins_cd_0010"]
    pts = [{"mission": k, "src": n, "pos": [k * 1000, 5, 0]} for k, n in enumerate(names, 1)]
    m = Model.__new__(Model)
    m.cat = {"points": {"abyss_ruins": pts}}
    found = [IDS[n] for n in (names[0], names[1], names[3])]
    out = m.lit_nexuses({"missions": {2: 2, 4: DONE}, "lit": [], "found": found})
    assert out["missions"] == {1: DONE, 2: 2, 4: DONE} and out["nexusFound"] == [2]
    assert m.lit_nexuses(None) is None
    if not shutil.which("node"):
        pytest.skip("node")
    fn = re.search(r"  function normalize\(p, cat\) \{.*?\n  \}\n", js.replace("\r\n", "\n"), re.S)[0]
    p = {"missions": {2: 2, 4: DONE}, "quests": {}, "lit": [], "know": [], "items": [], "discovered": [{"id": x} for x in found]}
    cat = {**m.cat, "quests": {}, "missions": {}}
    r = subprocess.run(["node", "-e", f"const DONE=5,NEXUS_ID={json.dumps(IDS)};{fn}const p=normalize({json.dumps(p)},{json.dumps(cat)});console.log(JSON.stringify([p.missions,p.nexusFound]))"],
                       capture_output=True, encoding="utf-8", check=True).stdout
    assert json.loads(r) == [{"1": 5, "2": 2, "4": 5}, [2]]


def test_a_nexus_unmarked_by_hand_stays_unmarked(tmp_path):
    from pywel_codex.compute import DONE, Model
    from pywel_codex.manual import Manual
    m = Model.__new__(Model)
    m.cat, m.quests = {"points": {"abyss_ruins": [{"mission": 1, "src": "x", "pos": [100, 5, 100]}]}}, {}
    m.missions = {1: {"key": 1, "quest": 9, "steps": [], "parent": None}}
    hand = Manual(tmp_path / "m.json")
    lit = lambda: hand.corrected(m.lit_nexuses({"missions": {}, "quests": {}, "lit": [[100, 100]]}), m)["missions"]
    assert lit() == {1: DONE}
    hand.update({"overM": {"1": 0}})
    assert lit() == {}
    src = (Path(__file__).parent.parent / "pywel_codex/server.py").read_text("utf-8")
    assert "corrected(model.lit_nexuses(prog), model)" in src


def test_open_chests_finish_their_grottos():
    """3.5.6 (#25): chests and grottos read from the save. The app and the website agree."""
    from pywel_codex.compute import Model
    from pywel_codex.save.progress import LIDS
    js = (Path(__file__).parent.parent / "pywel_codex/web/savefile.js").read_text("utf-8")
    assert {int(x) for x in re.search(r"const LIDS = new Set\(\[(.*?)\]", js)[1].split(",")} == LIDS and len(LIDS) > 40
    m = Model.__new__(Model)
    m.missions = {}
    m.cat = {"missions": {}, "points": {"treasure": [{"src": "a", "pos": [100, 5, 100]}, {"src": "b", "pos": [500, 5, 500]}, {"src": "b", "pos": [520, 5, 500]}, {"src": "c", "pos": [100, 90, 100]}],
                                        "cave": [{"src": "a", "pos": [110, 5, 100]}, {"src": "b", "pos": [500, 5, 510]}, {"src": "near", "pos": [130, 5, 100]}, {"src": "none", "pos": [300, 5, 100]}]}}
    prog = {"missions": {}, "quests": {}, "discovered": [], "taken": [], "opened": [[100.4, 5.1, 99.9], [500, 5, 500]]}
    want = {"treasure": [0, 1], "cave": [0, 2]}  # one of b's two chests is still closed; c's is far above
    assert m.points_done(prog) == want
    if not shutil.which("node"):
        pytest.skip("node")
    fn = re.search(r"  function pointsDone\(p, cat\) \{.*?\n  \}\n", js.replace("\r\n", "\n"), re.S)[0]
    out = subprocess.run(["node", "-e", f"const DONE=5,VEINS={{}},MINES={{}},LOOT=[];{fn}console.log(JSON.stringify(pointsDone({json.dumps(prog)},{json.dumps(m.cat)})))"], capture_output=True, encoding="utf-8", check=True).stdout
    assert json.loads(out) == want


def test_grottos_without_a_chest():
    """3.5.7 (#25): gold veins, ore and gold bars prove a grotto; the ones with none of these stay open."""
    from pywel_codex.compute import Model
    from pywel_codex.save.grotto_ids import LOOT, MINES, VEINS
    from pywel_codex.save.progress import BARS
    js = (Path(__file__).parent.parent / "pywel_codex/web/savefile.js").read_text("utf-8").replace("\r\n", "\n")
    tables = re.search(r"const VEINS = .*?const LOOT = .*?;\n", js, re.S)[0]
    m = Model.__new__(Model)
    m.missions = {}
    names = [*VEINS, "04_aka_her_cave_0015", "04_aka_her_cave_0021", *LOOT[1:4], "none"]
    ore, other = sorted(MINES["04_aka_her_cave_0015"])[0], sorted(MINES["04_aka_her_cave_0021"])[0]
    m.cat = {"missions": {}, "gimmickTypes": {"1": VEINS[names[0]], "2": "MineCopper_04", "3": "CampFire04"},
             "points": {"cave": [{"src": n, "pos": [1000 * i, 5, 100]} for i, n in enumerate(names)]}}
    prog = {"missions": {}, "quests": {}, "taken": [], "bars": [[4010, 5, 100], [7000, 5, 100]], "opened": [[5000, 5, 110], [6000, 90, 100]],
            "discovered": [{"type": 1, "uuid": "00", "id": "00"}, {"type": 2, "uuid": ore + "00000000", "id": ore + "00000000"}, {"type": 3, "uuid": other, "id": other}]}
    want = {"cave": [0, 2, 4, 5]}  # a campfire is not ore; a chest 85 m above is another place; nothing proves the last one
    assert m.points_done(prog) == want
    if not shutil.which("node"):
        pytest.skip("node")
    fn = re.search(r"  function pointsDone\(p, cat\) \{.*?\n  \}\n", js, re.S)[0]
    out = json.loads(subprocess.run(["node", "-e", f"const DONE=5;{tables}{fn}console.log(JSON.stringify([pointsDone({json.dumps(prog)},{json.dumps(m.cat)}),VEINS,MINES,LOOT,[...BARS]]))"],
                                    capture_output=True, encoding="utf-8", check=True).stdout)
    assert out[0] == want
    assert out[1] == VEINS and {k: set(v.split()) for k, v in out[2].items()} == {k: set(v) for k, v in MINES.items()}
    assert tuple(out[3]) == LOOT and set(out[4]) == BARS


def test_objects_around_zero_do_not_move_a_place():
    """3.5.6 (#28): the average of the real spot and of objects placed relative to it was a place halfway to the origin."""
    from pywel_codex.data.points import _centroid, near_zero
    real, own = [(-12172, 1126, -3330), (-12150, 1098, -3298)], [(22, -35, 31), (18, -30, 28)]
    assert _centroid(real + own) == _centroid(real) == [-12161, 1112, -3314]
    assert _centroid(own) is None and near_zero(own + own + real) and not near_zero(real)


def test_gold_and_silver_veins_are_read_from_the_save():
    """3.6.0: a layer of its own, one place per vein, done when the save lists the vein's own type. App and website agree."""
    from pywel_codex.compute import Model
    from pywel_codex.data.points import CATEGORIES
    rx = re.compile(next(p for c, p, *_ in CATEGORIES if c == "vein"))
    names = ["vein_minerals_north_gold_levelindex_03", "vein_minerals_south_silver_levelindex_65", "vein_minerals_desert_gold_levelindex_11"]
    assert all(rx.match(n) for n in names) and not rx.match("vein_minerals_north") and not rx.match("vein_minerals")
    m = Model.__new__(Model)
    m.missions = {}
    m.cat = {"missions": {}, "gimmickTypes": {"1": "Vein_Minerals_North_Gold_Levelindex_03", "2": "MineCopper_04", "3": "Vein_Minerals_Desert_Gold_Levelindex_11"},
             "points": {"vein": [{"src": n, "pos": [1000 * i, 5, 100]} for i, n in enumerate(names)]}}
    prog = {"missions": {}, "quests": {}, "taken": [], "bars": [], "opened": [], "discovered": [{"type": 1}, {"type": 2}, {"type": 3}, {"type": 99}]}
    want = {"vein": [0, 2]}
    assert m.points_done(prog) == want and m.points_done({**prog, "discovered": [{"type": 99}, {"type": None}]}) == {}
    if not shutil.which("node"):
        pytest.skip("node")
    js = (Path(__file__).parent.parent / "pywel_codex/web/savefile.js").read_text("utf-8").replace("\r\n", "\n")
    fn = re.search(r"  function pointsDone\(p, cat\) \{.*?\n  \}\n", js, re.S)[0]
    out = subprocess.run(["node", "-e", f"const DONE=5;{fn}console.log(JSON.stringify(pointsDone({json.dumps(prog)},{json.dumps(m.cat)})))"], capture_output=True, encoding="utf-8", check=True).stdout
    assert json.loads(out) == want


def test_the_site_keeps_its_google_verification():
    """Search Console loses its owner when the tag is left out of a build (it was, from 2.1.0 to 3.6.0)."""
    from pywel_codex import site
    assert site._index("1", ["en"]).count(f'<meta name="google-site-verification" content="{site.GOOGLE_VERIFY}">') == 1
    page = site._index("1", ["en"])  # the text for search engines: missing from 1.5.0 to 3.6.3
    assert page.count("<h1>") == 1 and page.index("<main") < page.index("<h1>") < page.index("</main>")


def test_the_old_address_leads_to_the_new_one():
    """3.6.3: the page left at the old address takes only this project's progress along: another project lives there too."""
    from pywel_codex import server, site
    p = site.moved_page()
    assert server.SITE == site.SITE_URL != site.OLD_URL and f"const WEB_URL = '{site.SITE_URL}'" in (Path(site.WEB) / "core.js").read_text("utf-8")
    assert "%" not in p and f'<link rel="canonical" href="{site.SITE_URL}">' in p and site.OLD_URL not in p
    assert set(re.findall(r"localStorage\.(\w+)\(([^)]*)", p)) == {("getItem", "'pywel.site.' + k")}  # read, never changed
    head = site._index("1", ["en"])
    assert '"@type": "WebSite", "name": "Pywel Codex"' in head and '<link rel="icon" href="icon-192.png" type="image/png" sizes="192x192">' in head


def test_the_offline_edition_never_goes_online(tmp_path, monkeypatch):
    """3.6.3: for sites that take no program with internet access. What it has of the website came with it."""
    import urllib.request
    from pywel_codex import edition, server, updater
    (tmp_path / "community").mkdir()
    (tmp_path / "community/content.json").write_text('{"v": 1}')
    (tmp_path.parent / "secret.txt").write_text("x")
    asked = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: asked.append(a) or (_ for _ in ()).throw(OSError("net")))
    monkeypatch.setattr(edition, "DATA", tmp_path)
    for m in (server, updater):
        assert m.OFFLINE is False  # the usual edition
        monkeypatch.setattr(m, "OFFLINE", True)
    assert server.site_get("community/content.json") == b'{"v": 1}'
    for rel in ("data/catalog_en.json", "../secret.txt"):
        with pytest.raises(OSError):
            server.site_get(rel)
    st = updater.Updater().check()
    assert not st["available"] and st["error"] is None and asked == []
