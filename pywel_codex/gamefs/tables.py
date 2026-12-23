"""Static game-data tables and localization strings.

* ``<table>.staticinfoheader`` lists every row: key, internal name, offset
  and size inside ``<table>.staticinfobody`` (2.01+ layout; older installs use
  ``.pabgh`` / ``.pabgb`` under ``gamedata/binary__/client/bin``).
* ``<lang>/<namespace>.paloc`` maps 64-bit string ids to translated text. Table
  rows embed those ids, so a row's display name and description can be found
  by scanning its bytes for ids the string table knows.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

from . import lz4
from .archive import GameFS

LAYOUTS = [
    ("gamedata/binarystaticinfo__/bin", ".staticinfobody", ".staticinfoheader"),
    ("gamedata/binary__/client/bin", ".pabgb", ".pabgh"),
]

_WIDTHS = [(2, 4), (2, 2), (4, 4), (2, 1), (4, 8), (2, 12), (1, 1), (4, 2), (1, 2),
           (1, 4), (4, 1), (2, 8), (1, 8), (1, 12), (4, 12)]

# Game language folder for each UI locale we ship.
GAME_LANG = {
    "pt-BR": "por-br", "en": "eng", "es": "spa-es", "es-MX": "spa-mx", "fr": "fre",
    "de": "ger", "it": "ita", "pl": "pol", "ru": "rus", "tr": "tur", "ja": "jpn",
    "ko": "kor", "zh-CN": "zho-cn", "zh-TW": "zho-tw", "ar": "ara",
}


@dataclass(slots=True)
class Row:
    key: int
    name: str
    data: bytes


def _uint(b: bytes) -> int:
    return int.from_bytes(b, "little")


def _parse_header(hdr: bytes, cw: int, kw: int):
    if len(hdr) < cw:
        return None
    count = _uint(hdr[:cw])
    if count > len(hdr) // (kw + 12):
        return None
    at = cw
    rows = []
    try:
        for _ in range(count):
            key = _uint(hdr[at:at + kw]); at += kw
            ln = struct.unpack_from("<I", hdr, at)[0]; at += 4
            if at + ln > len(hdr):
                return None
            name = hdr[at:at + ln].decode("utf-8"); at += ln
            off, size = struct.unpack_from("<II", hdr, at); at += 8
            rows.append((key, name, off, size))
    except (struct.error, UnicodeDecodeError):
        return None
    return rows if at == len(hdr) else None


class Tables:
    def __init__(self, fs: GameFS):
        self.fs = fs
        self.layout = None
        for d, be, he in LAYOUTS:
            if self.fs.find(f"{d}/iteminfo{be}", ["0008"]):
                self.layout = (d, be, he)
                break
        if not self.layout:
            raise FileNotFoundError("game data tables not found (unknown game version layout)")
        self._cache: dict[str, list[Row]] = {}
        self.dlc_keys: dict[str, set[int]] = {}  # table -> keys added or replaced by a DLC pack
        self.dlc_new: dict[str, set[int]] = {}   # table -> keys only a DLC pack has

    def rows(self, table: str) -> list[Row]:
        """Rows of a table, with every installed DLC's rows merged in (a DLC row replaces the base row
        with the same key, new keys are appended)."""
        if table in self._cache:
            return self._cache[table]
        d, be, he = self.layout
        out = self._parse(self.fs.read_path(f"{d}/{table}{be}"), self.fs.read_path(f"{d}/{table}{he}"))
        for pack in getattr(self.fs, "dlc_packs", lambda: [])():
            groups = [n for n in self.fs.group_names() if n.startswith(f"dlc/{pack}/")]
            eb = self.fs.find(f"{d}/{table}.{pack}{be}", groups)
            eh = self.fs.find(f"{d}/{table}.{pack}{he}", groups)
            if not (eb and eh):
                continue
            try:
                extra = self._parse(self.fs.read(eb), self.fs.read(eh))
            except Exception:
                continue
            if extra:
                self.dlc_keys.setdefault(table, set()).update(r.key for r in extra)
                pos = {r.key: i for i, r in enumerate(out)}
                self.dlc_new.setdefault(table, set()).update(r.key for r in extra if r.key not in pos)
                for r in extra:
                    if r.key in pos:
                        out[pos[r.key]] = r
                    else:
                        out.append(r)
        self._cache[table] = out
        return out

    @staticmethod
    def _parse(body: bytes, hdr: bytes) -> list[Row]:
        out: list[Row] = []
        for cw, kw in _WIDTHS:
            rows = _parse_header(hdr, cw, kw)
            if not rows:
                continue
            nxt = 0
            packed = True
            for _k, _n, off, size in rows:
                if off != nxt:
                    packed = False
                    break
                nxt += size
            if not packed or nxt != len(body):
                continue
            if not all(_uint(body[o:o + kw]) == k for k, _n, o, _s in rows[:50]):
                continue
            out = [Row(k, n, body[o:o + s]) for k, n, o, s in rows]
            break
        return out


def read_paloc(data: bytes) -> dict[int, str]:
    if data[:5] == b"paloc":
        _bl, ul = struct.unpack_from("<II", data, 9)
        data = lz4.decompress(data[0x200:], ul)
    n = struct.unpack_from("<I", data, len(data) - 4)[0]
    o = 0
    out: dict[int, str] = {}
    for _ in range(n):
        o += 8
        ln = struct.unpack_from("<I", data, o)[0]; o += 4
        k = data[o:o + ln]; o += ln
        ln = struct.unpack_from("<I", data, o)[0]; o += 4
        v = data[o:o + ln].decode("utf-8", "replace"); o += ln
        try:
            out[int(k)] = v
        except ValueError:
            pass
    return out


class Strings:
    """All string namespaces of one game language, merged into one id map."""

    def __init__(self, fs: GameFS, game_lang: str):
        self.lang = game_lang
        self.map: dict[int, str] = {}
        self.by_ns: dict[str, dict[int, str]] = {}
        for g in fs.group_names():
            grp = fs.group(g)
            for e in grp.dirs.get(f"gamedata/stringtable/binary__/{game_lang}", ()):
                if e.name.endswith(".paloc"):
                    m = read_paloc(fs.read(e))
                    self.by_ns[e.name[:-6]] = m
                    self.map.update(m)

    def refs(self, data: bytes) -> list[tuple[int, int, str]]:
        """(offset, id, text) for every 8-byte-aligned-or-not string id in data."""
        out = []
        m = self.map
        n = len(data)
        for o in range(0, n - 7):
            v = struct.unpack_from("<Q", data, o)[0]
            if v > 0xFFFFFFFF and v in m:
                out.append((o, v, m[v]))
        return out
