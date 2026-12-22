"""LZ4 block decompression in pure Python.

The game stores saves and most archive entries as raw LZ4 blocks (no frame
header). PyPI's ``lz4`` package has no wheel for every Python version we ship
with, so this small decoder keeps the app dependency-free here. A 7.5 MB save
body decodes in about 0.2 s.
"""

from __future__ import annotations


class LZ4Error(ValueError):
    pass


def decompress(src: bytes | bytearray | memoryview, size: int, dict_prefix: bytes = b"") -> bytes:
    """Decode one LZ4 block into exactly ``size`` bytes.

    ``dict_prefix`` lets back-references reach into bytes that precede the
    block (used by the archive's "header + LZ4" partial entries). The prefix is
    not part of the returned data.
    """
    src = bytes(src)
    out = bytearray(dict_prefix)
    base = len(out)
    limit = base + size
    i = 0
    n = len(src)
    while i < n:
        token = src[i]
        i += 1
        lit = token >> 4
        if lit == 15:
            while True:
                if i >= n:
                    raise LZ4Error("truncated literal length")
                b = src[i]
                i += 1
                lit += b
                if b != 255:
                    break
        if lit:
            if i + lit > n:
                raise LZ4Error("literal run past end of input")
            out += src[i:i + lit]
            i += lit
        if i >= n:
            break
        if i + 2 > n:
            raise LZ4Error("truncated match offset")
        off = src[i] | (src[i + 1] << 8)
        i += 2
        if off == 0 or off > len(out):
            raise LZ4Error("invalid match offset")
        mlen = token & 15
        if mlen == 15:
            while True:
                if i >= n:
                    raise LZ4Error("truncated match length")
                b = src[i]
                i += 1
                mlen += b
                if b != 255:
                    break
        mlen += 4
        start = len(out) - off
        if off >= mlen:
            out += out[start:start + mlen]
        else:
            chunk = out[start:]
            reps = -(-mlen // off)
            out += (chunk * reps)[:mlen]
        if len(out) > limit:
            raise LZ4Error("output larger than declared size")
    if len(out) != limit:
        raise LZ4Error(f"decoded {len(out) - base} bytes, expected {size}")
    return bytes(out[base:])
