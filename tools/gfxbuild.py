#!/usr/bin/env python3
"""Small Scaleform GFx editor used by the DualSense icon build.

The game's button prompts are one GFx movie (``platform_xbsx.input_icons``)
with 38 exported sprites.  Only the eight face/shoulder symbols differ between
an Xbox pad and a DualSense, so this tool edits those sprites in place:

* the original white button body and its black outline are kept untouched;
* the old letter/glyph shape is removed;
* a new vector glyph is added;
* the sprite's export id, name and the movie's ActionScript stay byte-for-byte.

The output is a valid GFX file; nothing is copied from the game into this
repository.  The caller supplies a movie extracted from its own copy.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field

TWIPS = 20.0


# --------------------------------------------------------------------------
# bit-level helpers (SWF, MSB first)
# --------------------------------------------------------------------------
class BitWriter:
    def __init__(self):
        self.bits = []

    def u(self, value: int, n: int) -> None:
        for i in range(n - 1, -1, -1):
            self.bits.append((value >> i) & 1)

    def s(self, value: int, n: int) -> None:
        self.u(value & ((1 << n) - 1), n)

    def align(self) -> None:
        while len(self.bits) % 8:
            self.bits.append(0)

    def bytes(self) -> bytes:
        self.align()
        return bytes(int("".join(map(str, self.bits[i:i + 8])), 2)
                     for i in range(0, len(self.bits), 8))


class Bits:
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


def signed_bits(*values: int) -> int:
    return max(max((abs(v).bit_length() + 1) for v in values), 1)


def rect_bytes(x0: int, x1: int, y0: int, y1: int) -> bytes:
    # The five bits at the start are the *field width*; the coordinates need
    # enough bits for their own range (a 64-unit icon is 1280 twips wide).
    n = max(signed_bits(x0, x1, y0, y1), 1)
    w = BitWriter()
    w.u(n, 5)
    for value in (x0, x1, y0, y1):
        w.s(value, n)
    return w.bytes()


def read_rect(data: bytes, pos: int):
    b = Bits(data, pos)
    n = b.u(5)
    values = [b.s(n) for _ in range(4)]
    b.align()
    return values


def tag(code: int, body: bytes) -> bytes:
    if len(body) < 0x3F and code not in (32, 39):
        return struct.pack("<H", (code << 6) | len(body)) + body
    return struct.pack("<HI", (code << 6) | 0x3F, len(body)) + body


def read_tags(data: bytes, pos: int):
    """Return [(code, body, full_tag_bytes)] until the End tag."""
    out = []
    while pos + 2 <= len(data):
        start = pos
        head = struct.unpack_from("<H", data, pos)[0]
        code, size = head >> 6, head & 0x3F
        pos += 2
        if size == 0x3F:
            size = struct.unpack_from("<I", data, pos)[0]
            pos += 4
        body = data[pos:pos + size]
        out.append((code, body, data[start:pos + size]))
        pos += size
        if code == 0:
            break
    return out


def header_end(data: bytes) -> int:
    if data[:3] not in (b"GFX", b"FWS"):
        raise ValueError("not an uncompressed GFX/SWF movie")
    nbits = data[8] >> 3
    return 8 + (5 + 4 * nbits + 7) // 8 + 4


# --------------------------------------------------------------------------
# drawings
# --------------------------------------------------------------------------
@dataclass
class Drawing:
    """Vector art in the movie's 0..64 unit space.

    A subpath is ``(start, segments, closed)``; a segment is ``("L", x, y)``
    or ``("Q", cx, cy, x, y)``.  Fill and stroke can both be present; they are
    encoded as one DefineShape3 with one fill style and one line style.
    """

    subpaths: list
    fill: tuple | None = None
    stroke: tuple | None = None
    width: float = 3.0
    extra: list = field(default_factory=list)


def circle(cx: float, cy: float, r: float, steps: int = 8):
    """A closed circle made of quadratic arcs."""
    import math
    start = (cx + r, cy)
    segs = []
    for i in range(steps):
        a0 = 2 * math.pi * i / steps
        a1 = 2 * math.pi * (i + 1) / steps
        mid = (a0 + a1) / 2
        k = r / math.cos((a1 - a0) / 2)
        segs.append(("Q", cx + k * math.cos(mid), cy + k * math.sin(mid),
                     cx + r * math.cos(a1), cy + r * math.sin(a1)))
    return start, segs, True


def rectangle(x: float, y: float, w: float, h: float):
    pts = [(x + w, y), (x + w, y + h), (x, y + h), (x, y)]
    return (x, y), [("L", px, py) for px, py in pts], True


def polyline(points):
    return points[0], [("L", x, y) for x, y in points[1:]], False


def polygon(points):
    return points[0], [("L", x, y) for x, y in points[1:]] + [("L", points[0][0], points[0][1])], True


def _polygon_points(subpath):
    start, segs, _ = subpath
    pts = [start]
    for seg in segs:
        if seg[0] == "Q":
            pts.append((seg[1], seg[2]))
            pts.append((seg[3], seg[4]))
        else:
            pts.append((seg[1], seg[2]))
    return pts


def _area(points):
    return sum(points[i - 1][0] * points[i][1] - points[i][0] * points[i - 1][1]
               for i in range(len(points))) / 2.0


def _inside(points, p):
    x, y = p
    inside = False
    for i in range(len(points)):
        x0, y0 = points[i - 1]
        x1, y1 = points[i]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


def orient_for_fill(subpaths):
    """SWF nonzero fill: outer contours one way, holes the other."""
    loops = [_polygon_points(s) for s in subpaths]
    out = []
    for i, (start, segs, closed) in enumerate(subpaths):
        if not closed or len(loops[i]) < 3:
            out.append((start, segs, closed))
            continue
        depth = sum(1 for j, other in enumerate(loops) if j != i and _inside(other, loops[i][0]))
        area = _area(loops[i])
        want_positive = depth % 2 == 0
        if (area > 0) != want_positive:
            pts = [start]
            for seg in segs:
                pts.append((seg[1], seg[2]) if seg[0] == "L" else (seg[3], seg[4]))
            rev = []
            for k in range(len(segs) - 1, -1, -1):
                seg = segs[k]
                end = pts[k]
                if seg[0] == "Q":
                    rev.append(("Q", seg[1], seg[2], end[0], end[1]))
                else:
                    rev.append(("L", end[0], end[1]))
            out.append((pts[-1], rev, closed))
        else:
            out.append((start, segs, closed))
    return out


# --------------------------------------------------------------------------
# shape encoding
# --------------------------------------------------------------------------
def shape_tag(sid: int, drawing: Drawing) -> bytes:
    if drawing.fill is not None:
        subpaths = orient_for_fill(drawing.subpaths)
        fill = drawing.fill
    else:
        subpaths = drawing.subpaths
        fill = None
    stroke = drawing.stroke

    def tw(p):
        return int(round(p[0] * TWIPS)), int(round(p[1] * TWIPS))

    converted = []
    for start, segs, closed in subpaths:
        s0 = tw(start)
        gs = [((tw((seg[1], seg[2])) if seg[0] == "Q" else None),
               tw((seg[3], seg[4])) if seg[0] == "Q" else tw((seg[1], seg[2])))
              for seg in segs]
        converted.append((s0, gs, closed))

    xs, ys = [], []
    for start, segs, _ in converted:
        xs.append(start[0])
        ys.append(start[1])
        for ctrl, end in segs:
            xs.append(end[0])
            ys.append(end[1])
            if ctrl:
                xs.append(ctrl[0])
                ys.append(ctrl[1])
    if not xs:
        raise ValueError("empty drawing")
    half = int(round((drawing.width if stroke else 0) * TWIPS / 2))
    x0, x1, y0, y1 = min(xs) - half, max(xs) + half, min(ys) - half, max(ys) + half
    body = struct.pack("<H", sid) + rect_bytes(x0, x1, y0, y1)

    if fill is None:
        body += b"\x00"
    else:
        body += bytes([1, 0x00]) + bytes(fill)
    if stroke is None:
        body += b"\x00"
    else:
        body += bytes([1]) + struct.pack("<H", max(1, int(round(drawing.width * TWIPS)))) + bytes(stroke)

    nf = 1 if fill is not None else 0
    nl = 1 if stroke is not None else 0
    w = BitWriter()
    w.u(nf, 4)
    w.u(nl, 4)

    first = True
    for start, segs, _closed in converted:
        # StyleChangeRecord with an absolute MoveTo
        w.u(0, 1)
        w.u(0, 1)                       # StateNewStyles
        w.u(1 if (first and nl) else 0, 1)
        w.u(0, 1)                       # StateFillStyle1
        w.u(1 if (first and nf) else 0, 1)
        w.u(1, 1)                       # StateMoveTo
        n = signed_bits(start[0], start[1])
        w.u(n, 5)
        w.s(start[0], n)
        w.s(start[1], n)
        if first and nf:
            w.u(1, nf)                  # first fill style
        if first and nl:
            w.u(1, nl)                  # first line style
        first = False

        cur = start
        for ctrl, end in segs:
            if end == cur:
                continue
            if ctrl is None:
                dx, dy = end[0] - cur[0], end[1] - cur[1]
                n = max(signed_bits(dx, dy), 2)
                w.u(1, 1)               # straight edge
                w.u(1, 1)
                w.u(n - 2, 4)
                if dx != 0 and dy != 0:
                    w.u(1, 1)
                    w.s(dx, n)
                    w.s(dy, n)
                else:
                    w.u(0, 1)
                    w.u(1 if dx == 0 else 0, 1)
                    w.s(dy if dx == 0 else dx, n)
            else:
                cx, cy = ctrl[0] - cur[0], ctrl[1] - cur[1]
                ax, ay = end[0] - ctrl[0], end[1] - ctrl[1]
                n = max(signed_bits(cx, cy, ax, ay), 2)
                w.u(1, 1)               # curved edge
                w.u(0, 1)
                w.u(n - 2, 4)
                for value in (cx, cy, ax, ay):
                    w.s(value, n)
            cur = end
    w.u(0, 6)                           # EndShapeRecord
    body += w.bytes()
    return tag(32, body)


# --------------------------------------------------------------------------
# movie structure
# --------------------------------------------------------------------------
def parse_sprite(body: bytes):
    sid, frames = struct.unpack_from("<HH", body, 0)
    inner = read_tags(body, 4)
    return sid, frames, inner


def place_character(body: bytes):
    """(flags, depth, character id or None) of a PlaceObject2 body."""
    if not body:
        return None
    flags = body[0]
    if len(body) < 3:
        return None
    depth = struct.unpack_from("<H", body, 1)[0]
    char = struct.unpack_from("<H", body, 3)[0] if (flags & 0x02 and len(body) >= 5) else None
    return flags, depth, char


def place_tag(depth: int, character: int) -> bytes:
    # HasCharacter | HasMatrix, depth, character, identity matrix
    return tag(26, bytes([0x06]) + struct.pack("<HH", depth, character) + b"\x00")


def export_names(tags):
    names = {}
    for code, body, _raw in tags:
        if code != 56:
            continue
        count = struct.unpack_from("<H", body, 0)[0]
        q = 2
        for _ in range(count):
            cid = struct.unpack_from("<H", body, q)[0]
            q += 2
            end = body.index(b"\x00", q)
            names[cid] = body[q:end].decode("latin1")
            q = end + 1
    return names


def build(movie: bytes, replacements: dict, *, pad_to_original: bool = True) -> bytes:
    """Replace the glyph shapes of the selected button numbers.

    ``replacements`` maps button number (30..37) to a Drawing.  The white body
    and black outline of the original sprite are kept exactly as they are.
    """
    start = header_end(movie)
    tags = read_tags(movie, start)
    names = export_names(tags)
    targets = {}
    for sid, name in names.items():
        if name.rsplit("Main_Button_", 1)[-1].isdigit():
            number = int(name.rsplit("Main_Button_", 1)[-1])
            if number in replacements:
                targets[number] = sid
    missing = set(replacements) - set(targets)
    if missing:
        raise ValueError("button(s) not found in the movie: %s" % sorted(missing))

    target_sids = set(targets.values())
    new_shapes = []          # (button number, new shape id, bytes)
    new_sprites = []         # (sprite id, bytes)
    # L1/R1 get a new, smaller bumper face as well as a label: the original
    # RB/LB face is tall enough that the game's circular prompt frame clips its
    # bottom edge.  The trigger sprites keep their original face.
    replace_all = {34, 35, 36, 37}
    removed_chars = set()
    kept_chars = set()
    all_sprite_chars = set()
    # DefineShape3 and DefineSprite share one character-id namespace.  Taking
    # only the shape ids can collide with a sprite id (the original movie has
    # sprites up to 169), which makes the player resolve the wrong character
    # and can visibly swap a face icon with a D-pad sprite.
    next_shape = max((struct.unpack_from("<H", body, 0)[0]
                      for code, body, _ in tags if code in (32, 39)), default=0) + 1

    # A shape can in principle be shared by more than one sprite; never remove
    # one that a sprite we are not replacing still references.
    for code, body, _ in tags:
        if code != 39:
            continue
        sprite_id = struct.unpack_from("<H", body, 0)[0]
        if sprite_id in target_sids:
            continue
        _, _, inner = parse_sprite(body)
        for inner_code, inner_body, _ in inner:
            if inner_code == 26:
                parsed = place_character(inner_body)
                if parsed and parsed[2] is not None:
                    all_sprite_chars.add(parsed[2])

    for number, sid in sorted(targets.items()):
        found = None
        for code, body, raw in tags:
            if code == 39:
                s, _frames, _inner = parse_sprite(body)
                if s == sid:
                    found = body
                    break
        if found is None:
            raise ValueError("sprite %d for button %d not found" % (sid, number))
        sid2, frames, inner = parse_sprite(found)
        placements = []
        for code, body, raw in inner:
            if code == 26:
                parsed = place_character(body)
                if parsed is None:
                    continue
                flags, depth, char = parsed
                placements.append((depth, char, raw))
        drawings = replacements[number]
        if not isinstance(drawings, (list, tuple)):
            drawings = [drawings]

        # The first two placements are the white body and its black outline.
        # Everything after them is the old lettering.  For the two bumpers the
        # whole body is replaced with a smaller one that fits the prompt frame.
        if number in replace_all:
            keep = []
            drop = placements
        else:
            keep = placements[:2]
            drop = placements[2:]
        if not drop:
            raise ValueError("unexpected sprite layout for button %d: %d placements"
                             % (number, len(placements)))
        kept_chars.update(c for _, c, _ in keep if c is not None)
        removed_chars.update(c for _, c, _ in drop if c is not None)

        body = struct.pack("<HH", sid, frames)
        for _depth, _char, raw in keep:
            body += raw
        depth = max((d for d, _, _ in keep), default=0) + 1
        for drawing in drawings:
            new_shape_id = next_shape
            next_shape += 1
            new_shapes.append((number, new_shape_id, shape_tag(new_shape_id, drawing)))
            body += place_tag(depth, new_shape_id)
            depth += 1
        body += b"\x00\x00"          # End tag inside the sprite
        new_sprites.append((sid, tag(39, body)))

    removed_chars -= kept_chars
    removed_chars -= all_sprite_chars

    out_tags = []
    inserted = False
    for code, body, raw in tags:
        if code == 32:
            shape_id = struct.unpack_from("<H", body, 0)[0]
            if shape_id in removed_chars:
                continue
        if code == 39:
            sprite_id = struct.unpack_from("<H", body, 0)[0]
            if sprite_id in target_sids:
                # Keep the definitions before ExportAssets/SymbolClass: put
                # the replacement shapes and sprites where the first old
                # sprite was, not after the ActionScript at the end.
                if not inserted:
                    out_tags.extend(t for _, _, t in new_shapes)
                    out_tags.extend(t for _, t in new_sprites)
                    inserted = True
                continue
        if code == 0 and not inserted:
            out_tags.extend(t for _, _, t in new_shapes)
            out_tags.extend(t for _, t in new_sprites)
            inserted = True
        out_tags.append(raw)
    if not inserted:
        raise ValueError("movie has no End tag")

    body = movie[8:start] + b"".join(out_tags)
    if pad_to_original:
        if 8 + len(body) > len(movie):
            raise ValueError("new movie is larger than the original (%d > %d)"
                             % (8 + len(body), len(movie)))
        body += b"\x00" * (len(movie) - 8 - len(body))
    return movie[:4] + struct.pack("<I", 8 + len(body)) + body


def summary(movie: bytes):
    tags = read_tags(movie, header_end(movie))
    names = export_names(tags)
    sprites = sum(1 for code, _, _ in tags if code == 39)
    shapes = sum(1 for code, _, _ in tags if code == 32)
    return {
        "size": len(movie),
        "tags": len(tags),
        "sprites": sprites,
        "shapes": shapes,
        "names": sorted(names.values()),
    }
