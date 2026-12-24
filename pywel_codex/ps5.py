"""Bring the player's Crimson Desert saves from their PS5, over the local network and without a jailbreak.

The PS5 has a Data Transfer feature meant for moving to another PS5. A separate program, ``ps5helper``
(GPL-3.0, its own process, see that folder), answers it and receives the save. Two things only a PS5
can do are asked of GarlicSaves (https://garlicsaves.com), with the player's own free account: the keys
of the transfer and opening the encrypted save. This module is the conversation between the window,
that program and that service, written from the service's public documentation
(https://garlicsaves.com/api/docs). Nothing is ever written to the console.
"""

from __future__ import annotations

import io
import json
import os
import queue
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

from . import __version__
from .settings import app_dir
from .xbox import MAX_TOTAL, Trip, XboxError as TripError, _NoRedirect, keep, unwrap

SERVICE = "https://garlicsaves.com"
TITLES = {"PPSA25286"}  # Crimson Desert, the same everywhere
CHUNK = 10 << 20
MAX_SAVES = 12          # the newest ones; each is a job in the service's queue
_open = urllib.request.build_opener(_NoRedirect).open


def scrub(text: str) -> str:
    """A detail for a bug report without account, console or user numbers and addresses."""
    text = re.sub(r"\d+\.\d+\.\d+\.\d+", "#", str(text))
    return re.sub(r"\b(?:0x)?[0-9a-fA-F]{6,}\b", "#", text)[:200]


# --------------------------------------------------------------------------
# GarlicSaves
# --------------------------------------------------------------------------

class Garlic:
    def __init__(self, cred: dict | None = None, stop: threading.Event | None = None):
        self.cred, self.stop = cred or {}, stop or threading.Event()

    def call(self, method: str, path: str, body: bytes | None = None, ctype: str = "", limit: int = 1 << 22) -> tuple[int, dict, bytes]:
        h = {"User-Agent": f"PywelCodex/{__version__}", "Accept": "application/json"}
        if ctype:
            h["Content-Type"] = ctype
        if self.cred:
            h["X-Worker-Key"], h["X-Installation-Id"] = self.cred["key"], self.cred["install"]
        try:
            with _open(urllib.request.Request(SERVICE + path, data=body, headers=h, method=method), timeout=120) as r:
                raw = r.read(limit + 1)
                if len(raw) > limit:
                    raise TripError("service", "answer too big")
                return r.status, dict(r.headers), raw
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers or {}), e.read(1 << 16)
        except (OSError, ValueError) as e:
            raise TripError("net", type(e).__name__) from None

    def nap(self, s: float) -> None:
        if self.stop.wait(s):
            raise TripError("cancelled")

    def ask(self, method: str, path: str, body: bytes | None = None, ctype: str = "") -> dict:
        """One request, with patience for a full queue and for hiccups."""
        tries = 0
        while True:
            if self.stop.is_set():
                raise TripError("cancelled")
            try:
                st, head, raw = self.call(method, path, body, ctype)
            except TripError as e:
                if e.code != "net" or tries >= 3:
                    raise
                st, head, raw = 599, {}, b""
            try:
                j = json.loads(raw)
            except ValueError:
                j = None
            if 200 <= st < 300 and isinstance(j, dict):
                return j
            if st in (401, 403) and isinstance(j, dict):  # the sign-in ended, or this account may not do this
                raise TripError("expired" if st == 401 else "denied", f"{st} {j.get('code') or ''}".strip())
            tries += 1
            if tries > (10 if st == 429 else 3) or 400 <= st < 500 and st != 429:
                raise TripError("service", f"{path.split('/')[3]} {st}")
            wait = str(head.get("Retry-After") or "")
            self.nap(min(120, int(wait)) if wait.isdigit() else (30 if st == 429 else 4 * tries))

    # -- signing in: a code typed on their site, never a password here
    def ask_code(self) -> dict:
        j = self.ask("POST", "/api/v1/device/code", json.dumps({"name": "Pywel Codex"}).encode(), "application/json")
        u = urlsplit(str(j.get("verification_uri") or ""))
        if not j.get("device_code") or not j.get("user_code") or (u.scheme, u.hostname) != ("https", "garlicsaves.com"):
            raise TripError("service", "code")
        return j

    def wait_key(self, code: dict) -> dict:
        body = json.dumps({"device_code": code["device_code"]}).encode()
        every, end = max(3, int(code.get("interval") or 3)), time.monotonic() + int(code.get("expires_in") or 600)
        while time.monotonic() < end:
            self.nap(every)
            try:
                st, _, raw = self.call("POST", "/api/v1/device/token", body, "application/json")
            except TripError as e:
                if e.code != "net":
                    raise
                continue
            if st == 200:
                j = json.loads(raw)
                if not j.get("worker_key") or not j.get("installation_id"):
                    raise TripError("service", "token")
                self.cred = {"key": str(j["worker_key"]), "install": str(j["installation_id"])}
                return self.cred
            if st == 403:
                raise TripError("cancelled")
            if st in (400, 404, 410):
                break
            if st == 429:
                every += 5
        raise TripError("expired")

    # -- jobs
    def job(self, fields: dict, file: tuple[str, bytes] | None = None, tell=lambda pos: None, limit: float = 1800) -> bytes:
        if file and len(file[1]) > CHUNK:
            fields, file = {**fields, "upload_ids": json.dumps([self._upload(*file)])}, None
        mark = "----pywel" + secrets.token_hex(12)
        parts = [f'--{mark}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items()]
        if file:
            name = re.sub(r"[^\w.-]", "_", file[0])
            parts += [f'--{mark}\r\nContent-Disposition: form-data; name="files"; filename="{name}"\r\n'
                      "Content-Type: application/octet-stream\r\n\r\n".encode(), file[1], b"\r\n"]
        j = self.ask("POST", "/api/v1/jobs", b"".join(parts) + f"--{mark}--\r\n".encode(), f"multipart/form-data; boundary={mark}")
        jid = str(j.get("job_id") or "")
        if not re.fullmatch(r"[\w-]{8,64}", jid):
            raise TripError("service", "job")
        end, every = time.monotonic() + limit, 1.0
        while j.get("status") != "done":
            if j.get("status") == "failed":
                raise TripError("job", scrub(j.get("error") or "failed"))
            if time.monotonic() > end:
                raise TripError("service", "queue")
            pos = next((j[k] for k in ("queue_position", "position") if isinstance(j.get(k), int)), None)
            tell(pos)
            self.nap(every)
            every = min(5.0, every + 0.5)
            j = self.ask("GET", f"/api/v1/jobs/{jid}")
        for i in range(4):
            st, _, raw = self.call("GET", f"/api/v1/jobs/{jid}/result", limit=MAX_TOTAL)
            if st == 200:
                return raw
            self.nap(2 + 2 * i)
        raise TripError("service", f"result {st}")

    def _upload(self, name: str, data: bytes) -> str:
        j = self.ask("POST", "/api/upload/init", json.dumps({"filename": name, "total_size": len(data), "chunk_size": CHUNK}).encode(), "application/json")
        uid = str(j.get("upload_id") or "")
        if not re.fullmatch(r"[\w-]{8,64}", uid):
            raise TripError("service", "upload")
        for i in range(0, len(data), CHUNK):
            self.ask("POST", f"/api/upload/{uid}/chunk/{i // CHUNK}", data[i:i + CHUNK], "application/octet-stream")
        self.ask("POST", f"/api/upload/{uid}/complete", b"")
        return uid

    def keys(self, client: bytes, server: bytes) -> bytes:
        r = json.loads(self.job({"operation": "ppr_derive", "client_value": client.hex(), "server_value": server.hex()}, limit=300))
        out = bytes.fromhex(r["key1"] + r["key2"] + r["nonce1"] + r["nonce2"])
        if len(out) != 40:
            raise TripError("service", "keys")
        return out

    def open_save(self, name: str, data: bytes, tell) -> list[tuple[str, bytes]]:
        raw = self.job({"operation": "decrypt"}, (name, data), tell)
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                infos = [i for i in z.infolist() if not i.is_dir()]
                if len(infos) > 2000 or sum(i.file_size for i in infos) > MAX_TOTAL:
                    raise TripError("service", "result too big")
                return [(i.filename.replace("\\", "/"), z.read(i)) for i in infos if "sce_sys/" not in i.filename]
        except zipfile.BadZipFile:
            raise TripError("service", "result") from None


class KeyDoor:
    """The helper asks for the transfer's keys here (this computer only): 32 bytes in, 40 out."""

    def __init__(self, garlic: Garlic):
        self.garlic, self.error = garlic, None
        self.sock = socket.create_server(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self._serve, daemon=True, name="ps5-keys").start()

    def _serve(self) -> None:
        while True:
            try:
                c, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self._one, args=(c,), daemon=True).start()

    def _one(self, c: socket.socket) -> None:
        with c:
            try:
                c.settimeout(20)
                got = b""
                while len(got) < 32:
                    b = c.recv(32 - len(got))
                    if not b:
                        return
                    got += b
                keys = self.garlic.keys(got[:16], got[16:])
                self.error = None
                c.sendall(keys)
            except TripError as e:
                self.error = e
            except (OSError, ValueError, KeyError) as e:
                self.error = self.error or TripError("service", type(e).__name__)

    def close(self) -> None:
        self.sock.close()


# --------------------------------------------------------------------------
# The helper program
# --------------------------------------------------------------------------

def helper_command() -> list[str] | None:
    if getattr(sys, "frozen", False):
        exe = Path(sys.executable).with_name("ps5") / ("PywelPS5.exe" if os.name == "nt" else "PywelPS5")
        return [str(exe)] if exe.is_file() else None
    src = Path(__file__).resolve().parent.parent / "ps5helper" / "ps5helper.py"
    return [sys.executable, "-u", str(src)] if src.is_file() else None


def supported() -> bool:
    """Windows only: elsewhere a normal user cannot listen on the ports the PS5 looks for."""
    return os.name == "nt" and helper_command() is not None


class Helper:
    def __init__(self, verb: str, options: dict | None = None, args: tuple = ()):
        env = {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1", "PYTHONIOENCODING": "utf-8"}
        self.p = subprocess.Popen([*(helper_command() or []), verb, *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, env=env, creationflags=0x08000000 if os.name == "nt" else 0)
        self.q: queue.Queue = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()
        if options is not None:
            self.send(options)

    def _read(self) -> None:
        for line in self.p.stdout:
            try:
                j = json.loads(line)
            except ValueError:
                continue  # the helper's own log
            if isinstance(j, dict):
                self.q.put(j)
        self.q.put(None)

    def send(self, d: dict) -> None:
        try:
            self.p.stdin.write(json.dumps(d).encode() + b"\n")
            self.p.stdin.flush()
        except OSError:
            pass

    def events(self, stop: threading.Event, limit: float, door: KeyDoor | None = None):
        """Its lines as they come, until it ends or the service says no for good."""
        end = time.monotonic() + limit
        while True:
            if stop.is_set():
                raise TripError("cancelled")
            if time.monotonic() > end:
                raise TripError("ps5", "time out")
            if door and door.error and door.error.code in ("denied", "expired"):
                raise door.error
            try:
                j = self.q.get(timeout=0.3)
            except queue.Empty:
                continue
            if j is None:
                return
            yield j

    def close(self) -> None:
        if self.p.poll() is None:
            self.p.terminate()
        for s in (self.p.stdin,):
            try:
                s.close()
            except OSError:
                pass


# --------------------------------------------------------------------------
# The whole trip
# --------------------------------------------------------------------------

class Ps5(Trip):
    NAME = "ps5"

    def start(self, host: str | None = None) -> None:
        if host and not re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", host):
            host = None
        self.choice: queue.Queue = queue.Queue()
        run, stop = self._begin({"step": "find"})
        threading.Thread(target=self._go, args=(run, stop, host), daemon=True, name="ps5").start()

    def pick(self, user: str) -> None:
        if getattr(self, "choice", None):
            self.choice.put(user)

    def forget(self) -> None:
        super().forget()
        for f in app_dir().glob("ps5-*.pair"):
            f.unlink(missing_ok=True)

    def _find(self, stop: threading.Event, host: str | None) -> list[dict]:
        for _ in range(3):
            h = Helper("discover", args=(host,) if host else ())
            try:
                for j in h.events(stop, 30):
                    got = [c for c in j.get("consoles") or [] if c.get("type") == "PS5" and re.fullmatch(r"[0-9A-Fa-f]{12}", str(c.get("hostId")))]
                    if got:
                        return got
            finally:
                h.close()
        raise TripError("find")

    def _go(self, run: int, stop: threading.Event, host: str | None) -> None:
        tmp, door = app_dir() / f"ps5.tmp{run}", None
        try:
            found = self._find(stop, host)
            if len(found) > 1:
                self._set(run, step="consoles", consoles=[{"host": c["host"], "name": c["name"]} for c in found])
                return
            ps5 = found[0]
            cred = json.loads(self._load() or "null")
            g = Garlic(cred, stop)
            if not cred:
                code = g.ask_code()
                self._set(run, step="code", code=code["user_code"], url=code["verification_uri"])
                self._store(json.dumps(g.wait_key(code)))
            door = KeyDoor(g)
            for d in app_dir().glob("ps5.tmp*"):  # also what an app closed halfway left behind
                shutil.rmtree(d, ignore_errors=True)
            tmp.mkdir(parents=True)
            pair = app_dir() / f"ps5-{ps5['hostId'].lower()}.pair"
            for again in (False, True):
                if not pair.is_file():
                    self._pair(run, stop, ps5, pair, door)
                if self._download(run, stop, ps5, pair, door, tmp):
                    break
                pair.unlink(missing_ok=True)  # refused: another user, a reset or a new system version
                if again:
                    raise TripError("pair")
            names, missed = self._open(run, g, tmp)
            self._set(run, step="done", slots=names, name=ps5["name"], missed=missed)
            self.on_saves(names, True)
        except TripError as e:
            # the helper only sees that no keys came; the service said why
            e = door.error if door and door.error and e.code in ("ps5", "pair") else e
            if e.code == "expired":
                self._store(None)
            self._set(run, **({"step": "idle"} if e.code == "cancelled" else {"step": "error", "error": e.code, "detail": e.detail}))
        except Exception as e:
            traceback.print_exc()
            self._set(run, step="error", error="ps5", detail=type(e).__name__)
        finally:
            if door:
                door.close()
            shutil.rmtree(tmp, ignore_errors=True)

    def _pair(self, run, stop, ps5, pair: Path, door: KeyDoor) -> None:
        """Once per console: the PS5 shows "Pywel Codex" in Data Transfer and picking it is the pairing."""
        self._set(run, step="pair")
        h = Helper("pair", {"ps5Ip": ps5["host"], "hostId": ps5["hostId"], "systemVersion": ps5["firmware"], "oracleHost": "127.0.0.1",
                            "oraclePort": door.port, "prefixPath": str(pair.resolve()), "duration": 600,
                            "announceAfter": 20, "keyRetry": 600})
        why = ""
        try:
            for j in h.events(stop, 620, door):
                if j.get("type") == "keywait":  # the service was slow and the PS5 gave up: pick it again
                    self._set(run, step="pair", again=True)
                if j.get("type") == "paired":
                    return
                if j.get("type") == "error":
                    m = str(j.get("message"))  # how far the PS5 got says what is in the way
                    why = next((w for w in ("never connected", "never asked where to connect", "no search from the PS5",
                                            "did not match") if w in m), m.split(")")[0])
        finally:
            h.close()
        raise TripError("pair", scrub(why))

    def _download(self, run, stop, ps5, pair: Path, door: KeyDoor, tmp: Path) -> bool:
        """The saves, still encrypted, to ``tmp``. False when the PS5 no longer accepts the pairing."""
        self._set(run, step="wait")
        h = Helper("download", {"clientHost": ps5["host"], "hostId": ps5["hostId"], "systemVersion": ps5["firmware"], "oracleHost": "127.0.0.1",
                                "oraclePort": door.port, "interface": "", "preferIpv6": "auto", "output": str(tmp),
                                "approvalPrefixPath": str(pair.resolve()), "waitForSelection": True})
        entries, users, asked, got, problem = [], {}, False, False, None
        ready = False
        try:
            for j in h.events(stop, 2400, door):
                kind = j.get("type")
                if kind == "powerRequired":
                    self._set(run, step="power")
                elif kind == "status" and j.get("step") == 3:
                    self._set(run, step="read")
                elif kind == "entries":
                    entries = [e for e in j["entries"] if e.get("kind") == "save" and e.get("title") in TITLES]
                    users = {u["id"]: u["name"] for u in j.get("users") or []}
                elif kind == "ready" and not asked:
                    asked = ready = True
                    if not entries:
                        problem = TripError("game")
                        h.send({"action": "finish"})
                        continue
                    owners = sorted({e["owner"] for e in entries})
                    who = owners[0] if len(owners) == 1 else self._who(run, stop, owners, users)
                    self._set(run, step="read")
                    h.send({"entryIds": [e["id"] for e in entries if e["owner"] == who]})
                elif kind == "file-progress":
                    self._set(run, step="read", n=round(j["received"] / 1e6, 1), of=round(j["total"] / 1e6, 1))
                elif kind == "downloaded":
                    got = True
                    h.send({"action": "finish"})  # the PS5 leaves transfer mode and restarts
                elif kind == "pairingRejected":
                    return False
                elif kind == "error" and not got:
                    m = str(j.get("message"))
                    problem = TripError("psn" if "signed in to PSN" in m else "power" if "result 0x12" in m else "find" if "timed out" in m and not ready else "ps5", scrub(m))
        except TripError:
            if ready and not got:  # cancelled with the PS5 waiting: let it go back to normal first
                h.send({"action": "finish"})
                try:
                    h.p.wait(8)
                except subprocess.TimeoutExpired:
                    pass
            raise
        finally:
            h.close()
        if not got:
            raise problem or TripError("ps5", "ended")
        return True

    def _who(self, run, stop, owners, users) -> str:
        self._set(run, step="pick", users=[{"id": o, "name": users.get(o, o)} for o in owners])
        end = time.monotonic() + 300
        while time.monotonic() < end and not stop.is_set():
            try:
                u = self.choice.get(timeout=0.3)
            except queue.Empty:
                continue
            if u in owners:
                return u
        raise TripError("cancelled")

    def _open(self, run, g: Garlic, tmp: Path) -> tuple[list[str], int]:
        """Have each save opened by the service, newest first, and keep what is a Crimson Desert save."""
        raw = [f for f in tmp.rglob("*") if f.is_file() and any(p in TITLES for p in f.parts) or f.is_file() and f.name.startswith("sdimg_")]
        raw = sorted({f for f in raw if f.suffix not in (".json", ".db", ".part")}, key=lambda f: f.stat().st_mtime, reverse=True)[:MAX_SAVES]
        out, missed, last = [], 0, None
        work = tmp / "open"
        work.mkdir(exist_ok=True)
        for i, f in enumerate(raw):
            tell = lambda pos=None: self._set(run, step="decrypt", n=i + 1, of=len(raw), pos=pos)
            tell()
            try:
                inside = g.open_save(f.name, f.read_bytes(), tell)
            except TripError as e:
                if e.code != "job":
                    raise
                missed, last = missed + 1, e
                continue
            t = f.stat().st_mtime
            box = re.sub(r"^sdimg_", "", f.name)
            for name, data in inside:
                d = work / f"{len(out)}.bin"
                d.write_bytes(unwrap(data))
                os.utime(d, (t, t))
                out.append((f"{box}/{name}", d))
        if not out:
            raise TripError("service" if last else "saves", last.detail if last else "")
        return keep(out, self.dir()), missed
