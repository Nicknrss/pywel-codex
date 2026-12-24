"""Read-only access to the game's packed files (PAPGT / PAMT / PAZ).

Layout of an install::

    <game>/meta/0.papgt      master list of pack groups
    <game>/0008/0.pamt       per-group index: directories, files, chunks
    <game>/0008/0.paz ...    the chunk files holding (encrypted) entries

Format knowledge comes from the MIT-licensed crimson-rs project
(https://github.com/bbfox0703/crimson-rs); this is an independent Python
implementation of the read path only. Pywel Codex never writes to the game.
"""

from __future__ import annotations

import os
import struct
import zlib
from dataclasses import dataclass, field
from pathlib import Path

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms

from . import lz4
from .. import gentle

# --------------------------------------------------------------------------
# Jenkins hashlittle with the engine's seed. Used for name checksums and for
# the per-entry ChaCha20 nonce.
# --------------------------------------------------------------------------

_M = 0xFFFFFFFF


def _rot(x: int, k: int) -> int:
    return ((x << k) | (x >> (32 - k))) & _M


def checksum(data: bytes) -> int:
    length = len(data)
    a = b = c = (length + 0xDEBA1DCD) & _M
    off = 0
    rem = length
    while rem > 12:
        w0, w1, w2 = struct.unpack_from("<III", data, off)
        a = (a + w0) & _M
        b = (b + w1) & _M
        c = (c + w2) & _M
        a = ((a - c) & _M) ^ _rot(c, 4); c = (c + b) & _M
        b = ((b - a) & _M) ^ _rot(a, 6); a = (a + c) & _M
        c = ((c - b) & _M) ^ _rot(b, 8); b = (b + a) & _M
        a = ((a - c) & _M) ^ _rot(c, 16); c = (c + b) & _M
        b = ((b - a) & _M) ^ _rot(a, 19); a = (a + c) & _M
        c = ((c - b) & _M) ^ _rot(b, 4); b = (b + a) & _M
        off += 12
        rem -= 12
    if rem == 0:
        return c
    tail = data[off:off + rem] + b"\0" * (12 - rem)
    w0, w1, w2 = struct.unpack("<III", tail)
    a = (a + w0) & _M
    b = (b + w1) & _M
    c = (c + w2) & _M
    c = (c ^ b) - _rot(b, 14) & _M
    a = (a ^ c) - _rot(c, 11) & _M
    b = (b ^ a) - _rot(a, 25) & _M
    c = (c ^ b) - _rot(b, 16) & _M
    a = (a ^ c) - _rot(c, 4) & _M
    b = (b ^ a) - _rot(a, 14) & _M
    c = (c ^ b) - _rot(b, 24) & _M
    return c


_ENTRY_BASE_KEY = bytes([
    0x0E, 0x0F, 0x0C, 0x0D, 0x04, 0x05, 0x06, 0x07, 0x02, 0x03, 0x00, 0x01, 0x08, 0x09, 0x0A, 0x0B,
    0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F,
])


def _decrypt_entry(data: bytes, encrypt_info: bytes, entry_path: str) -> bytes:
    filename = entry_path.rsplit("/", 1)[-1]
    counter = struct.pack("<I", checksum(filename.encode("utf-8")))
    nonce16 = counter * 4
    k = encrypt_info[0] ^ encrypt_info[1] ^ encrypt_info[2]
    key = bytes(_ENTRY_BASE_KEY[i] ^ nonce16[i % 16] ^ k for i in range(32))
    # cryptography's ChaCha20 takes counter(4, LE) || nonce(12): exactly nonce16.
    return Cipher(algorithms.ChaCha20(key, nonce16), None).decryptor().update(data)


# --------------------------------------------------------------------------
# PAMT
# --------------------------------------------------------------------------

COMP_NONE, COMP_PARTIAL, COMP_LZ4, COMP_ZLIB, COMP_QUICKLZ = 0, 1, 2, 3, 4
CRYPT_NONE, CRYPT_ICE, CRYPT_AES, CRYPT_CHACHA = 0, 1, 2, 3


@dataclass(slots=True)
class Entry:
    group: str
    dir: str
    name: str
    chunk_id: int
    offset: int
    csize: int
    usize: int
    flags: int

    @property
    def path(self) -> str:
        return f"{self.dir}/{self.name}" if self.dir else self.name

    @property
    def compression(self) -> int:
        return self.flags & 0x0F

    @property
    def crypto(self) -> int:
        return self.flags >> 4


class _Trie:
    def __init__(self, data: bytes, relative: bool):
        self.data = data
        self.relative = relative
        self.cache: dict[int, str] = {}

    def _parent(self, off: int) -> tuple[int, int]:
        d = self.data
        if not self.relative:
            return struct.unpack_from("<i", d, off)[0], off + 4
        pos = off
        dist = 0
        shift = 0
        while True:
            byte = d[pos]
            pos += 1
            dist |= (byte & 0x7F) << shift
            if not byte & 0x80:
                break
            shift += 7
        if dist == 0:
            return -1, pos
        return off - dist, pos

    def get(self, off: int) -> str:
        if off == -1:
            return ""
        hit = self.cache.get(off)
        if hit is not None:
            return hit
        chain: list[tuple[int, str]] = []
        prefix = ""
        cur = off
        while cur != -1:
            hit = self.cache.get(cur)
            if hit is not None:
                prefix = hit
                break
            nxt, at = self._parent(cur)
            ln = self.data[at]
            chain.append((cur, self.data[at + 1:at + 1 + ln].decode("utf-8", "replace")))
            cur = nxt
            if len(chain) > 4096:
                raise ValueError("trie loop")
        value = prefix
        for node, part in reversed(chain):
            value += part
            if node == off or len(value) <= 512:
                self.cache[node] = value
        return value


@dataclass
class PackGroup:
    name: str
    path: Path
    encrypt_info: bytes
    entries: list[Entry] = field(default_factory=list)
    dirs: dict[str, list[Entry]] = field(default_factory=dict)


def read_pamt(group_dir: Path, name: str | None = None) -> PackGroup:
    name = name or group_dir.name
    data = gentle.read_shared(group_dir / "0.pamt")
    _crc, count, unk0, _u8, enc = struct.unpack_from("<IHHB3s", data, 0)
    off = 12
    chunks = {}
    for _ in range(count):
        cid, _ck, size = struct.unpack_from("<III", data, off)
        chunks[cid] = size
        off += 12
    (dlen,) = struct.unpack_from("<I", data, off); off += 4
    dir_buf = data[off:off + dlen]; off += dlen
    (flen,) = struct.unpack_from("<I", data, off); off += 4
    file_buf = data[off:off + flen]; off += flen
    (dcount,) = struct.unpack_from("<I", data, off); off += 4
    raw_dirs = [struct.unpack_from("<IiII", data, off + i * 16) for i in range(dcount)]
    off += dcount * 16
    (fcount,) = struct.unpack_from("<I", data, off); off += 4
    raw_files = [struct.unpack_from("<IIIIHBB", data, off + i * 20) for i in range(fcount)]
    off += fcount * 20
    exts = [""]
    relative = False
    if off < len(data):
        (elen,) = struct.unpack_from("<I", data, off); off += 4
        exts = data[off:off + elen].rstrip(b"\0").decode("utf-8").split("\0")
        relative = True
    dtrie = _Trie(dir_buf, relative)
    ftrie = _Trie(file_buf, relative)
    group = PackGroup(name, group_dir, enc)
    for _ck, name_off, start, n in raw_dirs:
        dpath = dtrie.get(name_off)
        lst = []
        for name_o, coff, cs, us, cid, flags, ext_i in raw_files[start:start + n]:
            name = ftrie.get(name_o) + (exts[ext_i] if ext_i < len(exts) else "")
            e = Entry(group.name, dpath, name, cid, coff, cs, us, flags)
            lst.append(e)
            group.entries.append(e)
        group.dirs.setdefault(dpath, []).extend(lst)
    return group


# --------------------------------------------------------------------------
# Extraction
# --------------------------------------------------------------------------

def _dds_info(d: bytes):
    """Width, height, mip count, data offset and a raw mip-size function."""
    if len(d) < 128 or d[:4] != b"DDS ":
        return None
    height, width = struct.unpack_from("<II", d, 12)
    mips = max(1, struct.unpack_from("<I", d, 28)[0])
    fourcc = d[84:88]
    data_off = 128
    bpb = None  # bytes per 4x4 block
    bpp = None  # bits per pixel (uncompressed)
    if fourcc == b"DX10":
        data_off = 148
        dxgi = struct.unpack_from("<I", d, 128)[0]
        if dxgi in (70, 71, 72, 79, 80, 81):  # BC1, BC4
            bpb = 8
        elif dxgi in (73, 74, 75, 76, 77, 78, 82, 83, 84, 94, 95, 96, 97, 98, 99):  # BC2/3/5/6/7
            bpb = 16
        elif dxgi in (28, 29, 87, 88, 90, 91, 24, 10, 26):
            bpp = 32 if dxgi != 10 else 64
        elif dxgi in (61, 62, 63, 64):
            bpp = 8
        elif dxgi in (49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59):
            bpp = 16
        else:
            return None
    elif fourcc in (b"DXT1", b"ATI1", b"BC4U", b"BC4S"):
        bpb = 8
    elif fourcc in (b"DXT3", b"DXT5", b"ATI2", b"BC5U", b"BC5S"):
        bpb = 16
    elif fourcc == b"\0\0\0\0":
        bpp = struct.unpack_from("<I", d, 88)[0] or 32
    else:
        return None

    def mip_size(w: int, h: int) -> int:
        if bpb:
            return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * bpb
        return w * h * bpp // 8

    return width, height, mips, data_off, mip_size


def _partial(dec: bytes, usize: int, max_px: int | None = None) -> bytes:
    if len(dec) == usize:
        return dec
    if max_px:  # only the mip levels up to max_px wide are wanted: the larger ones stay zero
        try:
            return _partial_mips(dec, usize, max_px)
        except (ValueError, lz4.LZ4Error):
            pass
    # Header kept verbatim + one LZ4 block that may reference it.
    try:
        body = lz4.decompress(dec[128:], usize - 128, dict_prefix=dec[:128])
        return dec[:128] + body
    except lz4.LZ4Error:
        pass
    return _partial_mips(dec, usize)


def _partial_mips(dec: bytes, usize: int, max_px: int | None = None) -> bytes:
    """A DDS whose mip levels are stored one by one, each raw or as its own LZ4 block."""
    info = _dds_info(dec)
    if not info:
        raise ValueError("unrecognised partial entry")
    w, h, mips, doff, msz = info
    raw = [msz(max(1, w >> i), max(1, h >> i)) for i in range(mips)]
    slots = [struct.unpack_from("<I", dec, 0x20 + 4 * i)[0] for i in range(min(mips, 11))]
    out = bytearray(dec[:doff])
    body = dec[doff:]
    pos = 0
    for lvl in range(mips):
        on_disk = slots[lvl] if lvl < len(slots) else 0
        if on_disk == 0:
            for r in raw[lvl:]:
                out += body[pos:pos + r]
                pos += r
            break
        chunk = body[pos:pos + on_disk]
        pos += on_disk
        if on_disk == raw[lvl]:
            out += chunk
        elif max_px and max(w >> lvl, h >> lvl) > max_px:
            out += bytes(raw[lvl])
        else:
            out += lz4.decompress(chunk, raw[lvl])
    if len(out) != usize:
        raise ValueError("partial DDS size mismatch")
    return bytes(out)


class GameFS:
    """Index of every pack group in an install, with lazy loading."""

    def __init__(self, game_dir: str | os.PathLike):
        self.root = Path(game_dir)
        self._groups: dict[str, PackGroup] = {}
        self._heads: dict[str, bytes] = {}

    def group_names(self) -> list[str]:
        """Base pack groups ("0008"), then DLC packs ("dlc/dlc_01/0008"), so DLC content wins in find()."""
        if getattr(self, "_names", None) is None:
            base = sorted(p.name for p in self.root.iterdir() if p.is_dir() and (p / "0.pamt").is_file())
            dlc = []
            droot = self.root / "dlc"
            if droot.is_dir():
                for pack in sorted(x for x in droot.iterdir() if x.is_dir()):
                    dlc += [f"dlc/{pack.name}/{p.name}" for p in sorted(pack.iterdir()) if p.is_dir() and (p / "0.pamt").is_file()]
            self._names = base + dlc
        return self._names

    def dlc_packs(self) -> list[str]:
        """Installed DLC pack names, e.g. ["dlc_01"]."""
        return sorted({n.split("/")[1] for n in self.group_names() if n.startswith("dlc/")})

    def group(self, name: str) -> PackGroup:
        g = self._groups.get(name)
        if g is None:
            g = read_pamt(self.root / name, name)
            self._groups[name] = g
        return g

    def _encrypt_info(self, name: str) -> bytes:
        """From the first bytes of the group's index: a worker process that only reads entries it was
        given does not load the whole index (hundreds of megabytes each)."""
        g = self._groups.get(name)
        if g:
            return g.encrypt_info
        if name not in self._heads:
            with gentle.open_shared(self.root / name / "0.pamt") as fh:
                self._heads[name] = struct.unpack("<IHHB3s", fh.read(12))[4]
        return self._heads[name]

    def all_groups(self) -> list[PackGroup]:
        return [self.group(n) for n in self.group_names()]

    def find(self, path: str, groups: list[str] | None = None) -> Entry | None:
        """Locate an entry by full path. Later (overlay/patch) groups win."""
        d, _, n = path.rpartition("/")
        hit = None
        for name in (groups or self.group_names()):
            for e in self.group(name).dirs.get(d, ()):
                if e.name == n:
                    hit = e
        return hit

    def read(self, entry: Entry, max_px: int | None = None) -> bytes:
        """The entry's bytes. For a DDS, max_px skips decoding the mip levels wider than that
        (they come back as zeros): for callers that only read a smaller level."""
        gentle.checkpoint()
        with gentle.open_shared(self.root / entry.group / f"{entry.chunk_id}.paz") as fh:
            fh.seek(entry.offset)
            raw = fh.read(entry.csize)
        if entry.crypto == CRYPT_CHACHA:
            raw = _decrypt_entry(raw, self._encrypt_info(entry.group), entry.path)
        elif entry.crypto != CRYPT_NONE:
            raise ValueError(f"unsupported crypto {entry.crypto} for {entry.path}")
        comp = entry.compression
        if comp == COMP_NONE:
            return raw
        if comp == COMP_PARTIAL:
            return _partial(raw, entry.usize, max_px)
        if comp == COMP_LZ4:
            return lz4.decompress(raw, entry.usize)
        if comp == COMP_ZLIB:
            return zlib.decompress(raw)
        raise ValueError(f"unsupported compression {comp} for {entry.path}")

    def read_path(self, path: str) -> bytes:
        e = self.find(path)
        if e is None:
            raise FileNotFoundError(path)
        return self.read(e)
