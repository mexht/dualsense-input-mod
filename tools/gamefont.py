#!/usr/bin/env python3
"""Read Scaleform GFx fonts from a game library and turn text into outlines.

GTA VI keeps the interface fonts as DefineFont3 tags inside
``gfxfontlib_efigs.gfx`` in ``data.rpf``.  This reader is deliberately small:
it handles the subset of the SWF font format that file uses (DefineFont3,
wide offsets and codes, layout metrics, quadratic glyph shapes).

The module is used by the icon builder, never by the game.  It reads only the
file the user extracted from their own copy.
"""
from __future__ import annotations

import struct
import zlib

EM = 1024 * 20  # DefineFont3 glyph coordinates: 1/20 unit on a 1024 em square


class Bits:
    """MSB-first bit reader, the order SWF uses."""

    def __init__(self, data: bytes, pos: int):
        self.data = data
        self.pos = pos
        self.bit = 0

    def u(self, n: int) -> int:
        value = 0
        for _ in range(n):
            value = (value << 1) | ((self.data[self.pos] >> (7 - self.bit)) & 1)
            self.bit += 1
            if self.bit == 8:
                self.bit = 0
                self.pos += 1
        return value

    def s(self, n: int) -> int:
        value = self.u(n)
        if n and value & (1 << (n - 1)):
            value -= 1 << n
        return value

    def align(self) -> None:
        if self.bit:
            self.bit = 0
            self.pos += 1


def _read_tags(data: bytes, pos: int):
    while pos + 2 <= len(data):
        head = struct.unpack_from("<H", data, pos)[0]
        code, size = head >> 6, head & 0x3F
        pos += 2
        if size == 0x3F:
            size = struct.unpack_from("<I", data, pos)[0]
            pos += 4
        yield code, pos, size
        pos += size
        if code == 0:
            break


def _glyph_edges(data: bytes, pos: int):
    """Return (x0, y0, cx, cy, x1, y1, fill0, fill1) edges of one glyph shape."""
    b = Bits(data, pos)
    nf, nl = b.u(4), b.u(4)
    x = y = 0
    f0 = f1 = 0
    edges = []
    while True:
        if b.u(1) == 0:
            new_styles, line, fill1, fill0, move = b.u(1), b.u(1), b.u(1), b.u(1), b.u(1)
            if not (new_styles or line or fill1 or fill0 or move):
                break
            if move:
                n = b.u(5)
                x, y = b.s(n), b.s(n)
            if fill0:
                f0 = b.u(nf)
            if fill1:
                f1 = b.u(nf)
            if line:
                b.u(nl)
        elif b.u(1):
            n = b.u(4) + 2
            if b.u(1):
                dx, dy = b.s(n), b.s(n)
            elif b.u(1):
                dx, dy = 0, b.s(n)
            else:
                dx, dy = b.s(n), 0
            edges.append((x, y, None, None, x + dx, y + dy, f0, f1))
            x, y = x + dx, y + dy
        else:
            n = b.u(4) + 2
            cx, cy = x + b.s(n), y + b.s(n)
            ax, ay = b.s(n), b.s(n)
            edges.append((x, y, cx, cy, cx + ax, cy + ay, f0, f1))
            x, y = cx + ax, cy + ay
    return edges


def _contours(edges):
    """Join the filled edges into closed contours (twips, y down)."""
    segs = [(e[0], e[1], e[2], e[3], e[4], e[5]) for e in edges if e[7]]
    segs += [(e[4], e[5], e[2], e[3], e[0], e[1]) for e in edges if e[6] and not e[7]]
    by_start = {}
    for seg in segs:
        by_start.setdefault((seg[0], seg[1]), []).append(seg)
    used = set()
    out = []
    for seg in segs:
        if id(seg) in used:
            continue
        used.add(id(seg))
        loop = [seg]
        start, cur = (seg[0], seg[1]), (seg[4], seg[5])
        while cur != start:
            nxt = next((s for s in by_start.get(cur, []) if id(s) not in used), None)
            if nxt is None:
                break
            used.add(id(nxt))
            loop.append(nxt)
            cur = (nxt[4], nxt[5])
        out.append(loop)
    return out


class Font:
    def __init__(self, name, glyphs, advance, ascent, descent):
        self.name = name
        self.glyphs = glyphs  # char -> list of contour loops, twips
        self.advance = advance
        self.ascent = ascent
        self.descent = descent


def _read_font(data: bytes, p: int):
    font_id, flags, _lang, name_len = struct.unpack_from("<HBBB", data, p)
    name = data[p + 5:p + 5 + name_len].rstrip(b"\0").decode("latin1")
    q = p + 5 + name_len
    count = struct.unpack_from("<H", data, q)[0]
    table = q + 2
    wide_offset = bool(flags & 0x08)
    wide_codes = bool(flags & 0x04)
    offset_fmt, offset_size = ("<I", 4) if wide_offset else ("<H", 2)
    offsets = [struct.unpack_from(offset_fmt, data, table + i * offset_size)[0]
               for i in range(count)]
    code_offset = struct.unpack_from(offset_fmt, data, table + count * offset_size)[0]
    codes_at = table + code_offset
    if wide_codes:
        codes = [struct.unpack_from("<H", data, codes_at + 2 * i)[0] for i in range(count)]
        after_codes = codes_at + 2 * count
    else:
        codes = list(data[codes_at:codes_at + count])
        after_codes = codes_at + count
    glyphs = {}
    for i, code in enumerate(codes):
        loops = _contours(_glyph_edges(data, table + offsets[i]))
        if loops:
            glyphs[chr(code)] = loops
    advance = {}
    ascent, descent = int(EM * 0.8), int(-EM * 0.2)
    if flags & 0x80:
        ascent, descent = struct.unpack_from("<hh", data, after_codes)
        adv = struct.unpack_from("<%dh" % count, data, after_codes + 6)
        advance = {chr(code): adv[i] for i, code in enumerate(codes)}
    return font_id, Font(name, glyphs, advance, ascent, descent)


def load(path: str):
    """Return {font name: Font} for every DefineFont3 in a GFX/SWF file."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:3] == b"CFX":
        data = data[:8] + zlib.decompress(data[8:])
    if data[:3] not in (b"GFX", b"FWS"):
        raise ValueError("not an uncompressed GFX/SWF font library")
    nbits = data[8] >> 3
    pos = 8 + (5 + 4 * nbits + 7) // 8 + 4
    fonts = {}
    for code, p, size in _read_tags(data, pos):
        if code == 75:
            _, font = _read_font(data, p)
            fonts[font.name] = font
    return fonts


def contours_from_text(font: Font, text: str, cap_height: float):
    """Text as SVG-style contours in user units.

    The returned coordinates put the baseline at y=0 and grow downwards, like
    the rest of the icon drawings.  ``cap_height`` is the height of a capital
    letter in the same units.  Each contour is a list of ``("L", x, y)`` or
    ``("Q", cx, cy, x, y)`` segments after an implicit start point.
    """
    size = cap_height / 0.70  # the game's gta_art_deco faces have cap/size = 0.70
    scale = size / float(EM)
    x = 0.0
    out = []
    for ch in text:
        for loop in font.glyphs.get(ch, []):
            start = (x + loop[0][0] * scale, loop[0][1] * scale)
            segs = []
            # Every edge in the loop, including the first: its endpoint is a
            # real corner.  Skipping it cut a diagonal slice out of glyphs
            # such as "L", whose first edge ends at the top-left corner.
            for x0, y0, cx, cy, x1, y1 in loop:
                if cx is not None:
                    segs.append(("Q", x + cx * scale, cy * scale, x + x1 * scale, y1 * scale))
                else:
                    segs.append(("L", x + x1 * scale, y1 * scale))
            out.append((start, segs, True))
        x += font.advance.get(ch, EM * 0.5) * scale
    return out


def text_box(contours):
    xs, ys = [], []
    for start, segs, _closed in contours:
        xs += [start[0]]
        ys += [start[1]]
        for seg in segs:
            if seg[0] == "Q":
                xs += [seg[1], seg[3]]
                ys += [seg[2], seg[4]]
            else:
                xs += [seg[1]]
                ys += [seg[2]]
    return min(xs), max(xs), min(ys), max(ys)


def translate_contours(contours, dx: float, dy: float):
    out = []
    for start, segs, closed in contours:
        s = (start[0] + dx, start[1] + dy)
        g = []
        for seg in segs:
            if seg[0] == "Q":
                g.append(("Q", seg[1] + dx, seg[2] + dy, seg[3] + dx, seg[4] + dy))
            else:
                g.append(("L", seg[1] + dx, seg[2] + dy))
        out.append((s, g, closed))
    return out


def centered_text(font: Font, text: str, cap_height: float, cx: float, cy: float):
    """Text contours centered on (cx, cy) by its own bounding box."""
    contours = contours_from_text(font, text, cap_height)
    if not contours:
        return contours
    x0, x1, y0, y1 = text_box(contours)
    return translate_contours(contours, cx - (x0 + x1) / 2.0, cy - (y0 + y1) / 2.0)
