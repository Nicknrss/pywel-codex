"""A made-up PS5 and a made-up GarlicSaves, both on this computer, for testing the whole trip."""

import hashlib
import io
import json
import re
import socket
import sqlite3
import struct
import threading
import time
import zipfile
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

HOST_ID, PREFIX = "0A1B2C3D4E5F", bytes(range(32))


def derive(client: bytes, server: bytes) -> tuple[bytes, bytes, bytes, bytes]:
    d = hashlib.sha512(client + server).digest()
    return d[:16], d[16:32], d[32:36], d[36:40]


def exact(s, n):
    b = b""
    while len(b) < n:
        c = s.recv(n - len(b))
        if not c:
            raise EOFError
        b += c
    return b


class Wire:
    """One encrypted connection, seen from the console."""

    def __init__(self, s, client: bool):
        self.s = s
        mine = b"\x07" * 16
        if client:
            theirs = exact(s, 64)[:16]
            s.sendall(mine + bytes(48))
            a, b, x, y = derive(mine, theirs)
        else:
            theirs = exact(s, 64)[:16]
            s.sendall(mine + bytes(48))
            b, a, y, x = derive(theirs, mine)
        self.sk, self.rk, self.sn, self.rn, self.si, self.ri = a, b, x, y, 0, 0

    def send(self, data):
        n = 16 - len(data) % 16
        data += bytes(n - 1) + bytes([n])
        head = struct.pack("<QQQ", 8, self.si, len(data))
        self.s.sendall(head + AESGCM(self.sk).encrypt(self.sn + struct.pack("<Q", self.si), data, head))
        self.si += 1

    def recv(self):
        head = exact(self.s, 24)
        _, i, n = struct.unpack("<QQQ", head)
        assert i == self.ri
        p = AESGCM(self.rk).decrypt(self.rn + struct.pack("<Q", i), exact(self.s, n + 16), head)
        self.ri += 1
        return p[:-p[-1]]

    def ask(self):
        cmd, sub, _, _, size = struct.unpack("<BBHIQ", self.recv())
        body = b""
        while len(body) < size:
            body += self.recv()
        return cmd, sub, body

    def answer(self, cmd, sub, result=0, body=b""):
        self.send(struct.pack("<BBHIQ", cmd, sub, 0x130, result, len(body)))
        if body:
            self.send(body)


class FakePs5:
    """``saves``: {(user id, title, file): (data, time)}. It listens where a PS5 does."""

    def __init__(self, saves, users=None, ip="127.0.0.2", press=0.0, refuse=0):
        self.saves, self.users = saves, users or {0x10000001: "Player"}
        self.ip, self.press, self.refuse, self.log, self.open = ip, press, refuse, [], True
        self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp.bind((ip, 1006))
        self.tcp = {p: socket.create_server((ip, p)) for p in (1004, 1005)}
        for f, a in ((self._udp, ()), (self._serve, (1004, self._command)), (self._serve, (1005, self._data))):
            threading.Thread(target=f, args=a, daemon=True).start()

    def close(self):
        self.open = False
        for s in (self.udp, *self.tcp.values()):
            s.close()

    def _udp(self):
        while self.open:
            try:
                d, a = self.udp.recvfrom(4096)
            except ConnectionResetError:
                continue
            except OSError:
                return
            self.log.append(d.split()[0].decode())
            self.udp.sendto(f"HTTP/1.1 200 Ok\nhost-id:{HOST_ID}\nhost-type:PS5\nhost-name:PS5 居間 ção\nhost-request-port:1004\n"
                            "device-discovery-protocol-version:00030010\nsystem-version:14230000\n".encode(), a)

    def choose(self, pc="127.0.0.1", tries=100):
        """The player picks the computer in Data Transfer: this is the pairing."""
        for _ in range(tries):
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
                u.bind((self.ip, 0))
                u.settimeout(0.3)
                try:
                    u.sendto(b"SRCH * HTTP/1.1\n", (pc, 1006))
                    found = u.recvfrom(4096)[0].decode()
                    break
                except OSError:
                    time.sleep(0.1)
        else:
            raise TimeoutError("the computer did not answer")
        name, port = re.search(r"host-name:(.*)", found)[1], int(re.search(r"host-request-port:(\d+)", found)[1])
        with socket.create_connection((pc, port), timeout=10, source_address=(self.ip, 0)) as s:
            w = Wire(s, True)
            w.send(b"")
            w.send(struct.pack("<BBHIQ", 0x91, 1, 0x130, 0, 88))
            w.send(PREFIX + bytes.fromhex(HOST_ID) + bytes(50))
            try:
                s.recv(1)
            except OSError:
                pass
        return name

    def _serve(self, port, f):
        while self.open:
            try:
                c, _ = self.tcp[port].accept()
            except OSError:
                return
            threading.Thread(target=self._one, args=(c, f), daemon=True).start()

    def _one(self, c, f):
        with c:
            try:
                w = Wire(c, False)
                assert w.recv() == b""
                while True:
                    f(w, *w.ask())
            except (EOFError, OSError):
                pass

    def _command(self, w, cmd, sub, body):
        self.log.append(hex(cmd))
        if cmd == 0x91:
            if body[:32] != PREFIX or body[32:38].hex().upper() != HOST_ID or self.refuse:
                self.refuse = max(0, self.refuse - 1)
                return w.answer(cmd, sub, 0x11)
            w.answer(cmd, sub, 33)
            time.sleep(self.press)
        w.answer(cmd, sub)

    def _entries(self):
        return sorted({k[:2] for k in self.saves})

    def _data(self, w, cmd, sub, body):
        if cmd == 0xA0:
            w.answer(cmd, sub, 0x23)
            return w.answer(cmd, sub)
        if cmd == 0xB5:  # a registry value it does not have
            return w.answer(cmd, sub, 2)
        assert cmd == 0xB2
        kind, entry = struct.unpack("<II", body)
        if kind == 1:
            return w.answer(cmd, sub, 0, self._metadata())
        w.answer(cmd, sub)
        u, title = self._entries()[entry - 1]
        for (a, b, name), (data, when) in self.saves.items():
            if (a, b) != (u, title):
                continue
            head = bytearray(1304)
            struct.pack_into("<II", head, 0, 0x35504647, entry)
            struct.pack_into("<Q", head, 0xD0, int(when))
            struct.pack_into("<Q", head, 240, len(data))
            path = f"/user/home/{u:08x}/savedata_prospero/{title}/{name}".encode()
            head[276:276 + len(path)] = path
            w.send(bytes(head))
            for i in range(0, len(data), 1 << 20):
                w.send(data[i:i + (1 << 20)])
        end = bytearray(1304)
        struct.pack_into("<II", end, 0, 0x35504647, entry)
        end[274] = 1
        w.send(bytes(end))

    def _metadata(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "m.db"
            with closing(sqlite3.connect(p)) as db:
                db.execute("CREATE TABLE dir_entry_info_tbl (id INTEGER, path TEXT, actual_size INTEGER, target_type INTEGER)")
                db.execute("CREATE TABLE user_info_tbl (user_id INTEGER, user_name TEXT, login_id TEXT, online_id TEXT, uuid TEXT, target_owner INTEGER, online_user INTEGER)")
                for i, (u, title) in enumerate(self._entries(), 1):
                    size = sum(len(v[0]) for k, v in self.saves.items() if k[:2] == (u, title))
                    db.execute("INSERT INTO dir_entry_info_tbl VALUES (?,?,?,3)", (i, f"/user/home/{u:08x}/savedata_prospero/{title}", size))
                for u, n in self.users.items():
                    db.execute("INSERT INTO user_info_tbl VALUES (?,?,?,?,?,1,1)", (u, n, "", "", "0123456789abcdef"))
                db.commit()
            return p.read_bytes()


def lock(files: dict) -> bytes:
    """What stands for a console-encrypted save here: only the made-up service opens it."""
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        for n, d in files.items():
            f.writestr(n, d)
    return bytes(b ^ 0x5A for b in z.getvalue())


class FakeGarlic:
    def __init__(self, ppr=True, wait=1):
        self.jobs, self.uploads, self.log, self.polls, self.ppr, self.wait = {}, {}, [], 0, ppr, wait
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def out(self, st, body):
                raw = body if isinstance(body, bytes) else json.dumps(body).encode()
                self.send_response(st)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self):
                self.out(*fake.post(self.path, self.headers, self.rfile.read(int(self.headers.get("Content-Length") or 0))))

            def do_GET(self):
                self.out(*fake.get(self.path, self.headers))

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.http.server_address[1]}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def post(self, path, head, body):
        if path == "/api/v1/device/code":
            return 201, {"device_code": "d" * 43, "user_code": "ABCD-1234", "interval": 0, "expires_in": 600,
                         "verification_uri": "https://garlicsaves.com/device?code=ABCD-1234"}
        if path == "/api/v1/device/token":
            self.polls += 1
            return (202, {"status": "authorization_pending"}) if self.polls < 2 else \
                (200, {"worker_key": "wk", "installation_id": "inst", "username": "someone"})
        if (head.get("X-Worker-Key"), head.get("X-Installation-Id")) != ("wk", "inst"):
            return 401, {"error": "no", "code": "invalid_key"}
        if path == "/api/upload/init":
            self.uploads["upload-0001"] = {"n": json.loads(body)["filename"], "d": b""}
            return 200, {"upload_id": "upload-0001"}
        if path.startswith("/api/upload/"):
            if "/chunk/" in path:
                self.uploads["upload-0001"]["d"] += body
            return 200, {}
        mark = re.search(r"boundary=(.+)", head["Content-Type"])[1].encode()
        f = {}
        for part in body.split(b"--" + mark)[1:-1]:
            h, d = part[2:-2].split(b"\r\n\r\n", 1)
            f[re.search(rb' name="([^"]+)"', h)[1].decode()] = d
        op = f["operation"].decode()
        self.log.append(op)
        jid = f"job-{len(self.jobs):05d}"
        if op == "ppr_derive":
            if not self.ppr:
                return 403, {"error": "PPR is off for this key", "code": "ppr_disabled"}
            k = derive(bytes.fromhex(f["client_value"].decode()), bytes.fromhex(f["server_value"].decode()))
            self.jobs[jid] = [0, dict(zip(("key1", "key2", "nonce1", "nonce2"), (x.hex() for x in k)))]
        else:
            data = f["files"] if "files" in f else self.uploads[json.loads(f["upload_ids"])[0]]["d"]
            z = bytes(b ^ 0x5A for b in data)
            self.jobs[jid] = [self.wait, z if z[:2] == b"PK" else None]
        return 200, {"job_id": jid, "status": "queued"}

    def get(self, path, head):
        j = self.jobs[path.split("/")[4]]
        if path.endswith("/result"):
            return 200, j[1]
        if j[0] > 0:
            j[0] -= 1
            return 200, {"status": "queued", "queue_position": j[0] + 1}
        return 200, {"status": "done"} if j[1] else {"status": "failed", "error": "bad save"}
