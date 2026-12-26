"""Download the player's own Crimson Desert saves from the Xbox cloud, for who plays on the console.

The Xbox keeps saves in Microsoft's "connected storage". The player signs in on Microsoft's own page
with a short code, and this module lists the game's saves and downloads them. It only ever reads:
storage is asked with GET, and no address outside ``HOSTS`` is contacted.

Microsoft has no public way to do this. The sign-in and storage requests follow
xbox-cloud-save-downloader (https://github.com/ardax12/xbox-cloud-save-downloader), used under its licence:

    MIT License - Copyright (c) 2026 Arda Günaydın

    Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
    associated documentation files (the "Software"), to deal in the Software without restriction,
    including without limitation the rights to use, copy, modify, merge, publish, distribute,
    sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is
    furnished to do so, subject to the following conditions:

    The above copyright notice and this permission notice shall be included in all copies or
    substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT
    NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
    NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
    DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT
    OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
"""

from __future__ import annotations

import base64
import gzip
import json
import os
import re
import shutil
import struct
import threading
import time
import traceback
import urllib.error
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

from . import stores
from .save.reader import decrypt
from .settings import app_dir

HOSTS = {"login.live.com", "device.auth.xboxlive.com", "user.auth.xboxlive.com", "xsts.auth.xboxlive.com",
         "titlehub.xboxlive.com", "titlestorage.xboxlive.com"}
# Connected storage refuses apps registered by third parties; this public id is Minecraft's, and
# Microsoft's page may show that name (the window says so before the sign-in)
CLIENT_ID = "0000000048183522"
SCOPE = "service::user.auth.xboxlive.com::MBI_SSL"
LINK = "https://www.microsoft.com/link"
STORAGE = "https://titlestorage.xboxlive.com/connectedstorage/users/xuid({xuid})/scids/{scid}"
MAX_FILE, MAX_TOTAL = 64 << 20, 400 << 20
# Crimson Desert in Microsoft's catalog; the storage id of games of this age is made from the title id
TITLE_ID, PACKAGE = 1754076455, "PearlAbyss.CrimsonDesert_bs8qf1ajnj9cw"
SCID = f"00000000-0000-0000-0000-0000{TITLE_ID:08x}"
ACCOUNT_ERRORS = {2148916233, 2148916235, 2148916236, 2148916237, 2148916238}


class XboxError(Exception):
    """``code`` picks the text the player reads; ``detail`` is for a bug report (never a token or an id)."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code, self.detail = code, detail


# --------------------------------------------------------------------------
# Requests
# --------------------------------------------------------------------------

def why(e: Exception, host: str) -> str:
    """What stopped a connection, for a bug report: "URLError SSLCertVerificationError garlicsaves.com"."""
    r = getattr(e, "reason", None)
    return " ".join(x for x in (type(e).__name__, type(r).__name__ if isinstance(r, Exception) else "", host) if x)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _open(req, timeout: float):
    """The opener is made when it is used, not when the app is loading: it reads the certificates at once, and on a
    Mac they are only known after `trust_store()`. Made too early, every Xbox request said "no internet"."""
    return urllib.request.build_opener(_NoRedirect).open(req, timeout=timeout)


def request(method: str, url: str, headers: dict, body: bytes | None = None) -> tuple[int, bytes]:
    u = urlsplit(url)
    if u.scheme != "https" or u.hostname not in HOSTS:
        raise XboxError("ms", "address not allowed")
    if u.hostname in ("titlehub.xboxlive.com", "titlestorage.xboxlive.com") and method != "GET":
        raise XboxError("ms", "only reading is allowed")
    try:
        with _open(urllib.request.Request(url, data=body, headers=headers, method=method), timeout=30) as r:
            data = r.read(MAX_FILE + 1)
            if len(data) > MAX_FILE:
                raise XboxError("ms", "answer too big")
            return r.status, data
    except urllib.error.HTTPError as e:
        return e.code, e.read(1 << 16)
    except (OSError, ValueError) as e:
        raise XboxError("net", why(e, u.hostname)) from None


def _json(data: bytes) -> dict:
    try:
        j = json.loads(data)
        return j if isinstance(j, dict) else {}
    except ValueError:
        return {}


def _live(path: str, form: dict) -> tuple[int, dict]:
    st, data = request("POST", "https://login.live.com/" + path, {"Content-Type": "application/x-www-form-urlencoded"},
                       urlencode({"client_id": CLIENT_ID, **form}).encode())
    return st, _json(data)


# --------------------------------------------------------------------------
# Signing in
# --------------------------------------------------------------------------

def ask_code() -> dict:
    st, j = _live("oauth20_connect.srf", {"scope": SCOPE, "response_type": "device_code"})
    if st != 200 or not j.get("user_code") or not j.get("device_code"):
        raise XboxError("ms", f"code {st}")
    return j


def wait_token(code: dict, stop: threading.Event) -> dict:
    """Ask Microsoft every few seconds whether the player has typed the code."""
    every, end = max(2, int(code.get("interval") or 5)), time.monotonic() + int(code.get("expires_in") or 900)
    while time.monotonic() < end:
        if stop.wait(every):
            raise XboxError("cancelled")
        try:
            st, j = _live("oauth20_token.srf", {"grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                                               "device_code": code["device_code"]})
        except XboxError as e:
            if e.code != "net":
                raise
            continue  # a hiccup of the connection: the code is still good
        if st == 200 and j.get("access_token"):
            return j
        err = j.get("error")
        if err == "slow_down":
            every += 5
        elif err in ("access_denied", "authorization_declined", "declined"):
            raise XboxError("cancelled")
        elif err in ("expired_token", "bad_verification_code"):
            break
        elif err != "authorization_pending":
            raise XboxError("ms", f"token {st}")
    raise XboxError("expired")


def renew(refresh: str) -> dict:
    st, j = _live("oauth20_token.srf", {"grant_type": "refresh_token", "refresh_token": refresh, "scope": SCOPE})
    if st != 200 or not j.get("access_token"):
        raise XboxError("expired" if 400 <= st < 500 else "ms", f"renew {st}")
    j.setdefault("refresh_token", refresh)
    return j


class Signer:
    """The key this session proves itself with: Xbox signs its tokens to it."""

    def __init__(self):
        self.key = ec.generate_private_key(ec.SECP256R1())

    def proof(self) -> dict:
        n = self.key.public_key().public_numbers()
        enc = lambda v: base64.urlsafe_b64encode(v.to_bytes(32, "big")).rstrip(b"=").decode()
        return {"crv": "P-256", "alg": "ES256", "use": "sig", "kty": "EC", "x": enc(n.x), "y": enc(n.y)}

    def sign(self, method: str, url: str, body: bytes = b"", auth: str = "", now: float | None = None) -> str:
        ts = (int(time.time() if now is None else now) + 11644473600) * 10_000_000  # Windows file time
        u = urlsplit(url)
        path = (u.path or "/") + (f"?{u.query}" if u.query else "")
        msg = b"".join(p + b"\0" for p in (struct.pack(">I", 1), struct.pack(">Q", ts), method.encode(),
                                           path.encode(), auth.encode(), body))
        r, s = decode_dss_signature(self.key.sign(msg, ec.ECDSA(hashes.SHA256())))
        return base64.b64encode(struct.pack(">IQ", 1, ts) + r.to_bytes(32, "big") + s.to_bytes(32, "big")).decode()


class Session:
    """An Xbox sign-in: who the player is and the header that goes with each request."""

    def __init__(self, access: str):
        self.signer = Signer()
        rp = "http://auth.xboxlive.com"
        device = self._token("https://device.auth.xboxlive.com/device/authenticate", rp, {
            "AuthMethod": "ProofOfPossession", "Id": "{%s}" % uuid.uuid4(), "DeviceType": "Win32",
            "SerialNumber": "{%s}" % uuid.uuid4(), "Version": "0.0.0", "ProofKey": self.signer.proof()})
        user = self._token("https://user.auth.xboxlive.com/user/authenticate", rp, {
            "AuthMethod": "RPS", "SiteName": "user.auth.xboxlive.com", "RpsTicket": "t=" + access})
        x = self._token("https://xsts.auth.xboxlive.com/xsts/authorize", "http://xboxlive.com", {
            "SandboxId": "RETAIL", "UserTokens": [user["Token"]], "DeviceToken": device["Token"]})
        me = ((x.get("DisplayClaims") or {}).get("xui") or [{}])[0]
        self.xuid, self.name = str(me.get("xid") or ""), str(me.get("gtg") or "")
        if not self.xuid.isdigit() or not me.get("uhs"):
            raise XboxError("account")
        self.auth = f"XBL3.0 x={me['uhs']};{x['Token']}"

    def _token(self, url: str, party: str, props: dict) -> dict:
        body = json.dumps({"RelyingParty": party, "TokenType": "JWT", "Properties": props}, separators=(",", ":")).encode()
        st, data = request("POST", url, {"Content-Type": "application/json", "Accept": "application/json",
                                         "x-xbl-contract-version": "1", "Signature": self.signer.sign("POST", url, body)}, body)
        j = _json(data)
        if st != 200 or not j.get("Token"):
            raise XboxError("account" if j.get("XErr") in ACCOUNT_ERRORS else "ms",
                            f"{urlsplit(url).hostname.split('.')[0]} {st} {j.get('XErr') or ''}".strip())
        return j

    def get(self, url: str, version: str, pfn: str | None = None) -> tuple[int, bytes]:
        h = {"Authorization": self.auth, "x-xbl-contract-version": version, "Accept": "application/json, */*",
             "Accept-Language": "en-US", "Signature": self.signer.sign("GET", url, auth=self.auth)}
        if pfn:
            h["x-xbl-pfn"] = pfn
        return request("GET", url, h)


# --------------------------------------------------------------------------
# The saves
# --------------------------------------------------------------------------

def find_game(s: Session) -> list[tuple[str, str]]:
    """[(storage id, package)] of Crimson Desert in the player's history (console and PC may differ)."""
    out = []
    # the history can be hidden by the privacy settings or cut short: then the game itself is asked about
    for what in ("titlehistory", f"titleid({TITLE_ID})"):
        st, data = s.get(f"https://titlehub.xboxlive.com/users/xuid({s.xuid})/titles/{what}/decoration/scid,image,detail", "2")
        for g in (_json(data).get("titles") or []) if st == 200 else []:
            name = re.sub(r"[^a-z]", "", f"{g.get('name')}{g.get('pfn')}".lower())
            scid, pfn = str(g.get("serviceConfigId") or g.get("scid") or ""), str(g.get("pfn") or "")
            if ("crimsondesert" in name or str(g.get("titleId")) == str(TITLE_ID)) and re.fullmatch(r"[0-9A-Fa-f-]{36}", scid) \
                    and scid.lower() not in [o[0].lower() for o in out]:
                out.append((scid, pfn or PACKAGE))
        if out:
            return out
    return [(SCID, PACKAGE)]


def _when(v) -> float:
    try:  # Microsoft writes seven decimals, Python reads six
        return datetime.fromisoformat(re.sub(r"(\.\d{6})\d+", r"\1", str(v)).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return time.time()


def fetch(s: Session, tmp: Path, step=lambda n, of: None) -> list[tuple[str, Path]]:
    """Download every file of the game's storage to ``tmp``: [(name the game gave it, file)]."""
    out, total, refused, known = [], 0, "", False
    for scid, pfn in find_game(s):
        base = STORAGE.format(xuid=s.xuid, scid=scid)
        blobs, token = [], None
        for _ in range(50):
            st, data = s.get(base + (f"?continuationToken={quote(token, safe='')}" if token else ""), "107", pfn)
            if st == 404:
                break  # nothing stored for this edition
            if st != 200:
                refused = f"list {st}"
                break
            known = True
            j = _json(data)
            blobs += [b for b in j.get("blobs") or [] if b.get("fileName")]
            nxt = (j.get("pagingInfo") or {}).get("continuationToken")
            if not nxt or nxt == token:
                break
            token = nxt
        for i, b in enumerate(blobs):
            step(i + 1, len(blobs))
            name = str(b["fileName"])
            st, data = s.get(f"{base}/{quote(name, safe=',._-')}", "107", pfn)
            if st != 200:
                refused = f"file {st}"
                continue
            for atom, aid in (_json(data).get("atoms") or {}).items():
                st, raw = s.get(f"{base}/{quote(str(aid), safe=',._-')}", "107", pfn)
                if st != 200:
                    refused = f"data {st}"
                    continue
                raw = unwrap(raw)
                total += len(raw)
                if total > MAX_TOTAL:
                    raise XboxError("ms", "too much data")
                f = tmp / f"{len(out)}.bin"
                f.write_bytes(raw)
                t = _when(b.get("clientFileTime"))
                os.utime(f, (t, t))
                out.append((f"{re.sub(r',savedgame$', '', name, flags=re.I)}/{atom}", f))
    if refused:  # part of the saves missing would look like lost progress
        raise XboxError("ms", refused)
    if not out:
        raise XboxError("saves" if known else "game")
    return out


def unwrap(raw: bytes) -> bytes:
    """The game's own file, when the console's storage has it compressed or after a header."""
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    at = -1 if raw[:4] == b"SAVE" else raw.find(b"SAVE", 1, 1 << 16)
    while at > 0:
        try:
            decrypt(raw[at:])  # its own check: these four letters can also be there by chance
            return raw[at:]
        except (ValueError, IndexError, struct.error):
            at = raw.find(b"SAVE", at + 1, 1 << 16)
    return raw


def cloud_dir(name: str = "xbox") -> Path:
    return app_dir() / name


def keep(files: list[tuple[str, Path]], dest: Path) -> list[str]:
    """Put the downloaded slots in ``dest`` as slotN/save.save, in place of the previous download."""
    slots = stores.slots_of(files)
    if not slots:
        seen = "; ".join(f"{re.sub(r'[0-9]{6,}', '#', n)[:60]} {f.stat().st_size} {f.read_bytes()[:4].hex()}" for n, f in files[:12])
        raise XboxError("format", seen)
    new, old = dest.with_name(dest.name + ".new"), dest.with_name(dest.name + ".old")
    for d in (new, old):
        shutil.rmtree(d, ignore_errors=True)
    names = []
    for s in slots:
        name = re.sub(r"[^\w-]+", "_", s["slot"])[:60] or "save"
        d = new / name
        d.mkdir(parents=True, exist_ok=True)
        shutil.copy2(s["save"], d / "save.save")
        if s["lobby"]:
            shutil.copy2(s["lobby"], d / "lobby.save")
        names.append(name)
    if dest.exists():
        dest.rename(old)
    new.rename(dest)
    shutil.rmtree(old, ignore_errors=True)
    return names


# --------------------------------------------------------------------------
# Staying signed in: the renewal token, encrypted by Windows for this user
# --------------------------------------------------------------------------

def _dpapi(data: bytes, protect: bool) -> bytes | None:
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("n", wintypes.DWORD), ("p", ctypes.POINTER(ctypes.c_char))]

    buf = ctypes.create_string_buffer(data, len(data))
    src, out = Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), Blob()
    fn = getattr(ctypes.windll.crypt32, "CryptProtectData" if protect else "CryptUnprotectData")
    if not fn(ctypes.byref(src), None, None, None, None, 1, ctypes.byref(out)):  # 1: never show a window
        return None
    try:
        return ctypes.string_at(out.p, out.n)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(out.p, ctypes.c_void_p))


class Trip:
    """A download in the background; the window asks ``view()`` how it is going."""

    NAME = ""

    def __init__(self, on_saves=lambda names, asked: None):
        self.on_saves = on_saves
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.refresh: str | None = None
        self.state: dict = {"step": "idle"}
        self.run_id = 0

    def dir(self) -> Path:
        return cloud_dir(self.NAME)

    def _key(self) -> Path:
        return app_dir() / f"{self.NAME}.key"

    def _load(self) -> str | None:
        if not self.refresh:
            try:
                raw = _dpapi(self._key().read_bytes(), False)
                self.refresh = raw.decode() if raw else None
            except (OSError, ValueError):
                pass
        return self.refresh

    def _store(self, token: str | None) -> None:
        self.refresh = token
        if not token:
            self._key().unlink(missing_ok=True)
            return
        sealed = _dpapi(token.encode(), True)
        if sealed:  # elsewhere than Windows it only lasts while the app is open
            self._key().write_bytes(sealed)

    def view(self) -> dict:
        with self.lock:
            return {**self.state, "signed": bool(self._load())}

    def _begin(self, state: dict) -> tuple[int, threading.Event]:
        with self.lock:
            self.stop.set()
            self.stop = threading.Event()
            self.run_id += 1
            self.state = state
            return self.run_id, self.stop

    def _set(self, run: int, **state) -> None:
        with self.lock:
            if run == self.run_id:
                self.state = state

    def cancel(self) -> None:
        self._begin({"step": "idle"})

    def forget(self) -> None:
        """Sign out; the saves already downloaded go too."""
        self._begin({"step": "idle"})
        self._store(None)
        shutil.rmtree(self.dir(), ignore_errors=True)
        self.on_saves([], True)


class Cloud(Trip):
    """The Xbox trip: sign in, list, download."""

    NAME = "xbox"

    def start(self) -> None:
        run, stop = self._begin({"step": "wait"})
        threading.Thread(target=self._go, args=(run, stop, False), daemon=True, name="xbox").start()

    def sync(self, asked: bool = True) -> bool:
        """Download again with the kept sign-in. ``asked``: by the player, not by the app starting."""
        if not self._load():
            return False
        run, stop = self._begin({"step": "read"})
        threading.Thread(target=self._go, args=(run, stop, True, asked), daemon=True, name="xbox").start()
        return True

    def _go(self, run: int, stop: threading.Event, renewing: bool, asked: bool = True) -> None:
        tmp = cloud_dir().with_name("xbox.tmp%d" % run)
        try:
            if renewing:
                tok = renew(self._load() or "")
            else:
                code = ask_code()
                self._set(run, step="code", code=code["user_code"], url=LINK)
                tok = wait_token(code, stop)
            if stop.is_set():
                return
            self._store(tok.get("refresh_token"))
            self._set(run, step="read")
            s = Session(tok["access_token"])
            shutil.rmtree(tmp, ignore_errors=True)
            tmp.mkdir(parents=True)
            files = fetch(s, tmp, lambda n, of: self._set(run, step="read", n=n, of=of))
            if stop.is_set():
                return
            names = keep(files, cloud_dir())
            self._set(run, step="done", slots=names, name=s.name)
            self.on_saves(names, asked)
        except XboxError as e:
            if e.code == "expired" and renewing:
                self._store(None)
            self._set(run, **({"step": "idle"} if e.code == "cancelled" else {"step": "error", "error": e.code, "detail": e.detail}))
        except Exception as e:
            traceback.print_exc()
            self._set(run, step="error", error="ms", detail=type(e).__name__)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
