"""Read Crimson Desert ``save.save`` / ``lobby.save`` files.

File = 0x80-byte header + ChaCha20(LZ4(body)) with an HMAC-SHA256 over the
compressed bytes. The body is self-describing: a schema of reflected types,
a table of contents of top-level objects, then the objects themselves.

The format was documented by the save-editor community (CrimsonAtomtic,
crimson-rs, CRIMSON-DESERT-SAVE-EDITOR); this is an independent, read-only
Python implementation. Pywel Codex never writes saves.
"""

from __future__ import annotations

import hashlib
import hmac
import struct
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms

from ..gamefs import lz4
from ..gentle import read_shared

_BASE = bytes.fromhex("C41B8E730DF259A637CC04E9B12F9668DA107A853E61F9224DB80AD75C13EF90")[:31]
_PREFIX = {
    1: b'^Qgbrm/.#@`zsr]\\@rvfal#"',
    2: b"^Pearl--#Abyss__@!!",
}


def _key(version: int) -> bytes:
    material = _PREFIX[version] + b"PRIVATE_HMAC_SECRET_CHECK"
    return bytes(a ^ b for a, b in zip(_BASE, material)) + b"\0"


class SaveError(ValueError):
    pass


def decrypt(raw: bytes) -> bytes:
    """Return the decompressed body of a save file."""
    if len(raw) < 0x90 or raw[:4] != b"SAVE":
        raise SaveError("not a Crimson Desert save")
    version = struct.unpack_from("<H", raw, 4)[0]
    if version not in _PREFIX:
        raise SaveError(f"unsupported save version {version}")
    usize, psize = struct.unpack_from("<II", raw, 0x12)
    nonce = raw[0x1A:0x2A]
    mac = raw[0x2A:0x4A]
    if 0x80 + psize > len(raw):
        raise SaveError("truncated save (the game may still be writing it)")
    key = _key(version)
    comp = Cipher(algorithms.ChaCha20(key, nonce), None).decryptor().update(raw[0x80:0x80 + psize])
    if not hmac.compare_digest(hmac.new(key, comp, hashlib.sha256).digest(), mac):
        raise SaveError("integrity check failed (save incomplete or modified)")
    return lz4.decompress(comp, usize)


# ---------------------------------------------------------------------------
# Body
# ---------------------------------------------------------------------------

@dataclass(slots=True)
class FieldDef:
    name: str
    type: str
    kind: int
    size: int


@dataclass(slots=True)
class TypeDef:
    name: str
    fields: list[FieldDef]


class _Fail(Exception):
    """Something this reader does not know. ``out``: what was read up to there."""
    out: dict | None = None


_SOFT = (_Fail, struct.error, IndexError)


def _scalar(b: bytes, f: FieldDef) -> Any:
    t = f.type.lower()
    n = len(b)
    if t == "bool" and n == 1:
        return b[0] != 0
    if "float" in t:
        if n == 4:
            return struct.unpack("<f", b)[0]
        if n == 8:
            return struct.unpack("<d", b)[0]
        if n % 4 == 0:
            return list(struct.unpack(f"<{n // 4}f", b))
    if t == "quaternion" and n == 16:
        return list(struct.unpack("<4f", b))
    if t == "transform" and n == 40:
        return list(struct.unpack("<10f", b))
    if n in (1, 2, 4, 8):
        signed = t.startswith("int")
        fmt = {1: "b", 2: "h", 4: "i", 8: "q"}[n]
        return struct.unpack("<" + (fmt if signed else fmt.upper()), b)[0]
    return b.hex()


class SaveBody:
    """Parsed save body. ``objects`` holds every top-level object as a dict."""

    def __init__(self, body: bytes):
        self.raw = body
        if body[:4] != b"\xff\xff\x04\x00":
            raise SaveError("unexpected body magic")
        self.types: list[TypeDef] = []
        self.toc: list[tuple[int, int, int]] = []
        self._parse_schema()
        self.objects: list[dict] = []
        self.partial: set[str] = set()  # objects with a part that could not be read
        for cls, off, size in self.toc:
            if cls >= len(self.types):
                continue
            try:
                obj = self._block(off, off + size, self.types[cls])
            except _SOFT as e:
                obj = {**(getattr(e, "out", None) or {}), "_type": self.types[cls].name, "_error": True}
                self.partial.add(obj["_type"])
            else:
                if self._skipped:
                    self.partial.add(obj["_type"])
            self._skipped = False
            self.objects.append(obj)

    # -- schema / toc ------------------------------------------------------
    def _parse_schema(self) -> None:
        b = self.raw
        p = 0x0E

        def u16():
            nonlocal p
            v = struct.unpack_from("<H", b, p)[0]
            p += 2
            return v

        def u32():
            nonlocal p
            v = struct.unpack_from("<I", b, p)[0]
            p += 4
            return v

        def s():
            nonlocal p
            n = u32()
            v = b[p:p + n].decode("latin-1")
            p += n
            return v

        u16(); u16()
        count = u16()
        name = s()
        for t in range(count):
            fc = u16()
            fields = []
            for _ in range(fc):
                fn = s()
                tn = s()
                kind = u16()
                size = u16()
                u32()
                fields.append(FieldDef(fn, tn, kind, size))
            self.types.append(TypeDef(name, fields))
            if t < count - 1:
                name = s()
        u32()
        n = u32()
        u32()
        for _ in range(n):
            cls, _s1, _s2, off, size = struct.unpack_from("<5I", b, p)
            p += 20
            self.toc.append((cls, off, size))

    # -- decoding ------------------------------------------------------------
    _skipped = False
    _strict = False

    def _resync(self, payload: int, limit: int, same: int | None) -> int | None:
        """Where an element with something unknown in it ends. Every element closes with its own length, so its end
        can be found without understanding it. `same`: the class of the next element of the list."""
        b, at, step = self.raw, payload + 4, 4096
        while at + 4 <= limit:
            stop = min(at + step, limit - 3)
            for c in range(at, stop):
                if b[c] == (c - payload) & 0xFF and struct.unpack_from("<I", b, c)[0] == c - payload:
                    if same is None or self._class_at(c + 4, limit) == same:
                        return c + 4
            at, step = stop, step * 2
            if at - payload > 1 << 20:
                break
        return None

    def _next(self, cur: int, limit: int, same: int | None) -> int | None:
        """The next whole element of a list after a broken one: same class, and its length adds up."""
        if same is None:
            return None
        self._strict = True
        try:
            for p in range(cur + 1, min(limit - 18, cur + (1 << 20))):
                if self.raw[p + 1] or self._class_at(p, limit) != same:
                    continue
                try:
                    self._locator(p, limit, 4)
                    return p
                except _SOFT:
                    continue
        finally:
            self._strict = False
        return None

    def _class_at(self, p: int, limit: int) -> int | None:
        if p + 18 > limit:
            return None
        n = struct.unpack_from("<H", self.raw, p)[0]
        return struct.unpack_from("<H", self.raw, p + 2 + n)[0] if 1 <= n <= 16 else None

    def _block(self, start: int, end: int, td: TypeDef) -> dict:
        b = self.raw
        mbc = struct.unpack_from("<H", b, start)[0]
        if not 1 <= mbc <= 16:
            mbc = max(1, -(-len(td.fields) // 8))
        mask = b[start + 2:start + 2 + mbc]
        cur = start + 2 + mbc + 4
        obj, cur = self._walk(td, mask, cur, end)
        return obj

    def _walk(self, td: TypeDef, mask: bytes, cur: int, limit: int) -> tuple[dict, int]:
        out: dict[str, Any] = {"_type": td.name}
        try:
            return out, self._fields(out, td, mask, cur, limit)
        except _SOFT as e:
            fail = _Fail()
            fail.out = out  # what came before the unknown part is good
            raise fail from e

    def _fields(self, out: dict, td: TypeDef, mask: bytes, cur: int, limit: int) -> int:
        b = self.raw
        for i, f in enumerate(td.fields):
            present = i // 8 < len(mask) and (mask[i // 8] >> (i % 8)) & 1
            k = f.kind
            if not present:
                if k in (3, 6, 7):
                    if cur >= limit or b[cur] != 1:
                        raise _Fail
                    cur += 1
                continue
            if k in (0, 2):
                if f.size == 0 or cur + f.size > limit:
                    raise _Fail
                out[f.name] = _scalar(b[cur:cur + f.size], f)
                cur += f.size
            elif k == 1:
                n = struct.unpack_from("<I", b, cur)[0]
                e = cur + 4 + n * f.size
                if e > limit:
                    raise _Fail
                data = b[cur + 4:e]
                if f.size == 1 and "string" in f.type.lower():
                    out[f.name] = data.decode("utf-8", "replace")
                else:
                    out[f.name] = data.hex()
                cur = e
            elif k == 3:
                if cur + 5 > limit or b[cur] != 0:
                    raise _Fail
                n = struct.unpack_from("<I", b, cur + 1)[0]
                if n >= 0x10000:
                    raise _Fail
                ds = cur + 5
                de = ds + n * f.size
                if de > limit:
                    raise _Fail
                out[f.name] = [_scalar(b[j:j + f.size], f) for j in range(ds, de, f.size)]
                cur = de
            elif k in (4, 5):
                try:
                    child, cur = self._locator(cur, limit, k)
                except _Fail as e:
                    if e.out:
                        out[f.name] = e.out
                    raise
                out[f.name] = child
            elif k in (6, 7):
                if cur + 18 > limit or b[cur] != 0:
                    raise _Fail
                if b[cur + 1] == 0 and b[cur + 2] == 0 and b[cur + 3] == 0:
                    n = struct.unpack_from("<I", b, cur + 4)[0]
                else:
                    n = b[cur + 1] | (b[cur + 2] << 8) | (b[cur + 3] << 16)
                cur += 18
                items = out[f.name] = []
                same, lost = self._class_at(cur, limit), False
                for j in range(n):
                    at = self._class_at(cur, limit)
                    if lost and at != same:
                        break  # more than one was skipped: this is what follows the list
                    try:
                        child, cur = self._locator(cur, limit, 4, j < n - 1)
                        same = at
                    except _Fail as e:
                        if e.out:
                            items.append(e.out)
                        after = None if self._strict else self._next(cur, limit, same)
                        if after is None:
                            raise
                        cur, lost, self._skipped = after, True, True
                        continue
                    items.append(child)
            else:
                raise _Fail
        return cur

    def _locator(self, cur: int, limit: int, kind: int, more: bool = False) -> tuple[dict | None, int]:
        b = self.raw
        body = cur
        if kind == 5:
            for d in range(9):
                p = cur + d
                if p + 2 <= limit and 1 <= struct.unpack_from("<H", b, p)[0] <= 16:
                    body = p
                    break
            else:
                raise _Fail
        if body + 18 > limit:
            raise _Fail
        mbc = struct.unpack_from("<H", b, body)[0]
        if not 1 <= mbc <= 16:
            raise _Fail
        mask = b[body + 2:body + 2 + mbc]
        tidx = struct.unpack_from("<H", b, body + 2 + mbc)[0]
        wrapper_end = body + 2 + mbc + 2 + 1 + 12
        if tidx >= len(self.types) or wrapper_end + 8 > limit:
            raise _Fail
        td = self.types[tidx]
        payload = wrapper_end
        fail = None
        try:
            obj, c = self._walk(td, mask, payload + 4, limit)
        except _Fail as e:
            obj, fail = e.out, e
        if fail is None and c + 4 <= limit and struct.unpack_from("<I", b, c)[0] == c - payload:
            return obj, c + 4
        end = None if self._strict else self._resync(payload, limit, tidx if more else None)
        if end is None:
            fail = fail or _Fail()
            fail.out = obj
            raise fail
        self._skipped = True
        return obj, end

    # -- helpers -------------------------------------------------------------
    def first(self, type_name: str) -> dict | None:
        for o in self.objects:
            if o.get("_type") == type_name:
                return o
        return None

    def all(self, type_name: str) -> list[dict]:
        return [o for o in self.objects if o.get("_type") == type_name]


SETTLE = 3.0  # seconds without a change before a save is touched


def settled(path: str | Path) -> bool:
    """Whether the game is done with a save: it writes the slot's files one after the other, and nothing
    of this app may be in the way while it does."""
    try:
        newest = max(f.stat().st_mtime for f in Path(path).parent.iterdir())
    except (OSError, ValueError):
        return False
    return not -60 < time.time() - newest < SETTLE  # the clocks of Windows differ a little; a day ahead is another PC's clock


def load(path: str | Path) -> SaveBody:
    return SaveBody(decrypt(read_shared(path)))
