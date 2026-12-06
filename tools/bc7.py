#!/usr/bin/env python3
"""Minimal BC7 mode-6 encoder (RGBA, 4x4 blocks).

BC7 mode 6 is the one every Xbox Series texture decoder supports.  It stores
two RGBA endpoints per 4x4 block and 16 four-bit interpolation indices.  This
encoder uses the block's min/max endpoints and a least-squares nearest index;
for the flat, outlined controller artwork that is visually clean and keeps the
code small.
"""
from __future__ import annotations

W4 = (0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64)


def _quant(value: int, parity: int) -> int:
    q = (value - parity + 1) >> 1
    return 0 if q < 0 else 127 if q > 127 else q


def _palette(e0, e1):
    out = []
    for w in W4:
        out.append(tuple(((64 - w) * a + w * b + 32) >> 6 for a, b in zip(e0, e1)))
    return out


def _indices(pixels, palette):
    idx = []
    err = 0
    for p in pixels:
        best_i, best_e = 0, 1 << 30
        for i, q in enumerate(palette):
            e = (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2 + (p[3] - q[3]) ** 2
            if e < best_e:
                best_i, best_e = i, e
        idx.append(best_i)
        err += best_e
    return idx, err


def encode_block(pixels):
    """pixels: 16 RGBA tuples -> 16 bytes."""
    opaque = [p for p in pixels if p[3] > 0] or pixels
    mins = [min(p[k] for p in opaque) for k in range(3)] + [min(p[3] for p in opaque)]
    maxs = [max(p[k] for p in opaque) for k in range(3)] + [max(p[3] for p in opaque)]
    best = None
    for swap in (0, 1):
        a, b = (maxs, mins) if swap else (mins, maxs)
        for p0 in (0, 1):
            for p1 in (0, 1):
                e0 = [_quant(a[k], p0) for k in range(4)]
                e1 = [_quant(b[k], p1) for k in range(4)]
                c0 = [(q << 1) | p0 for q in e0]
                c1 = [(q << 1) | p1 for q in e1]
                pal = _palette(c0, c1)
                idx, err = _indices(pixels, pal)
                if best is None or err < best[0]:
                    best = (err, e0, e1, p0, p1, idx)
    _, e0, e1, p0, p1, idx = best
    # Mode 6's first index is 3 bits, so its high bit must be zero.
    if idx[0] >= 8:
        e0, e1 = e1, e0
        p0, p1 = p1, p0
        idx = [15 - i for i in idx]
    bits = 1 << 6
    n = 7
    for value in (e0[0], e1[0], e0[1], e1[1], e0[2], e1[2], e0[3], e1[3]):
        bits |= value << n
        n += 7
    bits |= p0 << n
    bits |= p1 << (n + 1)
    n += 2
    for i, value in enumerate(idx):
        width = 3 if i == 0 else 4
        bits |= value << n
        n += width
    return bits.to_bytes(16, "little")


def encode_bc7(w: int, h: int, rgba: bytes) -> bytes:
    if w % 4 or h % 4:
        raise ValueError("BC7 needs dimensions that are multiples of 4")
    out = bytearray()
    stride = w * 4
    for by in range(0, h, 4):
        for bx in range(0, w, 4):
            px = []
            for y in range(4):
                o = (by + y) * stride + bx * 4
                for x in range(4):
                    q = o + x * 4
                    px.append(tuple(rgba[q:q + 4]))
            out += encode_block(px)
    return bytes(out)
