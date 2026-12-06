#!/usr/bin/env python3
"""Offline structural checks for a generated input_icons movie.

    python3 tools/test_gfx.py build/input_icons_original.gfx build/dualsense_input.gfx

It is deliberately stricter than the preview renderers: it walks every
DefineShape3 record, checks the sprite references, and proves the code and
export tables did not change.
"""
from __future__ import annotations

import struct
import sys

import gfxbuild


class ShapeReader(gfxbuild.Bits):
    def rect(self):
        n = self.u(5)
        values = [self.s(n) for _ in range(4)]
        self.align()
        return values

    def matrix(self):
        if self.u(1):
            n = self.u(5)
            self.s(n)
            self.s(n)
        if self.u(1):
            n = self.u(5)
            self.s(n)
            self.s(n)
        n = self.u(5)
        self.s(n)
        self.s(n)
        self.align()

    def styles(self, shape_version=3):
        count = self.u(8)
        if count == 0xFF:
            count = self.u(16)
        out = []
        for _ in range(count):
            kind = self.u(8)
            if kind == 0:
                out.append(tuple(self.u(8) for _ in range(4)))
            elif kind in (0x10, 0x12, 0x13):
                self.matrix()
                stops = self.u(4) & 0x0F
                for _ in range(stops):
                    self.u(8)
                    for _ in range(4):
                        self.u(8)
                if kind == 0x13:
                    self.u(16)
                out.append(("gradient",))
            elif 0x40 <= kind <= 0x43:
                self.u(16)
                self.matrix()
                out.append(("bitmap",))
            else:
                raise ValueError("bad fill style 0x%x" % kind)
        return out

    def lines(self, shape_version=3):
        count = self.u(8)
        if count == 0xFF:
            count = self.u(16)
        out = []
        for _ in range(count):
            width = self.u(16)
            if shape_version == 4:
                raise ValueError("DefineShape4 not used here")
            out.append((width, tuple(self.u(8) for _ in range(4))))
        return out


def parse_shape(body: bytes, sid: int):
    b = ShapeReader(body, 2)
    bounds = b.rect()
    fills = b.styles()
    lines = b.lines()
    b.align()
    nf, nl = b.u(4), b.u(4)
    while True:
        if b.u(1) == 0:
            new_styles, line, fill1, fill0, move = b.u(1), b.u(1), b.u(1), b.u(1), b.u(1)
            if not (new_styles or line or fill1 or fill0 or move):
                break
            if move:
                n = b.u(5)
                b.s(n)
                b.s(n)
            if fill0:
                b.u(nf)
            if fill1:
                b.u(nf)
            if line:
                b.u(nl)
            if new_styles:
                fills = b.styles()
                lines = b.lines()
                b.align()
                nf, nl = b.u(4), b.u(4)
        else:
            if b.u(1):
                n = b.u(4) + 2
                if b.u(1):
                    b.s(n)
                    b.s(n)
                elif b.u(1):
                    b.s(n)
                else:
                    b.s(n)
            else:
                n = b.u(4) + 2
                for _ in range(4):
                    b.s(n)
    b.align()
    if b.pos != len(body):
        raise ValueError("shape %d has %d trailing bytes" % (sid, len(body) - b.pos))
    if not (bounds[0] <= bounds[1] and bounds[2] <= bounds[3]):
        raise ValueError("shape %d has inverted bounds %r" % (sid, bounds))
    return {"bounds": bounds, "fills": fills, "lines": lines}


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: test_gfx.py <original.gfx> <new.gfx>")
    failures = 0

    def check(ok, what):
        nonlocal failures
        print(("PASS " if ok else "FAIL ") + what)
        failures += 0 if ok else 1

    old = open(sys.argv[1], "rb").read()
    new = open(sys.argv[2], "rb").read()
    check(new[:3] == b"GFX", "new file is an uncompressed GFX")
    check(new[:4] == old[:4] and new[8:gfxbuild.header_end(old)] == old[8:gfxbuild.header_end(old)],
          "header RECT/fps/frame count unchanged")
    check(struct.unpack_from("<I", new, 4)[0] == len(new), "header length matches file size")

    old_tags = gfxbuild.read_tags(old, gfxbuild.header_end(old))
    new_tags = gfxbuild.read_tags(new, gfxbuild.header_end(new))
    old_names = gfxbuild.export_names(old_tags)
    new_names = gfxbuild.export_names(new_tags)
    check(old_names == new_names, "ExportAssets names unchanged")

    def tag_bytes(tags, code, pred=lambda body: True):
        found = []
        for c, body, raw in tags:
            if c == code and pred(body):
                found.append(raw)
        return found

    check(tag_bytes(old_tags, 82) == tag_bytes(new_tags, 82), "DoABC byte-for-byte unchanged")
    check(tag_bytes(old_tags, 76) == tag_bytes(new_tags, 76), "SymbolClass byte-for-byte unchanged")
    check(tag_bytes(old_tags, 56) == tag_bytes(new_tags, 56), "ExportAssets byte-for-byte unchanged")

    # Every shape parses to exactly its tag length.
    shapes = {}
    shape_errors = 0
    for c, body, raw in new_tags:
        if c == 32:
            sid = struct.unpack_from("<H", body, 0)[0]
            try:
                shapes[sid] = parse_shape(body, sid)
            except Exception as exc:  # noqa: BLE001
                print("  shape %d: %s" % (sid, exc))
                shape_errors += 1
    check(shape_errors == 0, "every DefineShape3 parses to exactly its tag length")

    # Every sprite character id resolves to a shape.
    sprite_errors = 0
    checked_sprites = 0
    for c, body, raw in new_tags:
        if c != 39:
            continue
        checked_sprites += 1
        sid, frames, inner = gfxbuild.parse_sprite(body)
        for ic, ib, _ in inner:
            if ic == 26:
                parsed = gfxbuild.place_character(ib)
                if parsed and parsed[2] is not None and parsed[2] not in shapes:
                    print("  sprite %d references missing shape %d" % (sid, parsed[2]))
                    sprite_errors += 1
    check(sprite_errors == 0, "every sprite character resolves to a DefineShape3")
    check(checked_sprites == 38, "38 exported sprites present")

    # DefineShape3 and DefineSprite share one character-id space.  A new shape
    # reusing a sprite id is how a face symbol can end up drawn as a D-pad.
    char_ids = [struct.unpack_from("<H", body, 0)[0] for c, body, _ in new_tags if c in (32, 39)]
    check(len(char_ids) == len(set(char_ids)), "shape and sprite character ids are unique")

    # The eight targets have their names and a playable placement.
    target_ok = True
    for number in range(30, 38):
        name = "platform_xbsx.input_icons.Main_Button_%d" % number
        ids = [sid for sid, n in new_names.items() if n == name]
        if len(ids) != 1:
            target_ok = False
            print("  missing/duplicate name", name)
            continue
        sid = ids[0]
        body = next((b for c, b, _ in new_tags if c == 39 and struct.unpack_from("<H", b, 0)[0] == sid), None)
        if body is None:
            target_ok = False
            print("  missing sprite", sid)
            continue
        _, _, inner = gfxbuild.parse_sprite(body)
        chars = [gfxbuild.place_character(b)[2] for c, b, _ in inner if c == 26]
        # The L1/R1 sprites intentionally have two new shapes (body + label);
        # the other six keep the original body/outline and add one glyph.
        need = 2 if number in (34, 35, 36, 37) else 3
        if len(chars) < need or any(ch not in shapes for ch in chars if ch is not None):
            target_ok = False
            print("  bad placements for", name, chars)
    check(target_ok, "all eight target sprites keep their name and valid placements")

    # Old lettering shapes may not be referenced by a sprite we kept.
    removed = set()
    for code, body, _ in old_tags:
        if code == 39:
            sid, _, inner = gfxbuild.parse_sprite(body)
            if sid in (77, 86, 94, 108, 147, 151, 155, 164):
                placed = [gfxbuild.place_character(b)[2] for c, b, _ in inner if c == 26]
                removed.update(placed[2:])
    new_refs = set()
    for c, body, _ in new_tags:
        if c == 39:
            _, _, inner = gfxbuild.parse_sprite(body)
            for ic, ib, _ in inner:
                if ic == 26:
                    p = gfxbuild.place_character(ib)
                    if p and p[2] is not None:
                        new_refs.add(p[2])
    check(not (removed & new_refs), "old lettering shapes are not still referenced")

    if failures:
        print("%d failure(s)" % failures)
        return 1
    print("OK (0 failures)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
