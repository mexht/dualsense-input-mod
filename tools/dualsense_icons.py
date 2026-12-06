#!/usr/bin/env python3
"""DualSense glyphs for the eight Xbox-specific button prompts.

Only ``Main_Button_30`` .. ``Main_Button_37`` differ between the Xbox layout
and a DualSense:

    30 A -> cross          31 B -> circle
    32 X -> square         33 Y -> triangle
    34 LB -> L1            35 LT -> L2
    36 RB -> R1            37 RT -> R2

The white button body and its black outline are kept from the game's own
movie, so the drawings below only describe the black mark in the middle.  The
D-pad, sticks, Menu and View symbols are already generic and are not touched.
"""
from __future__ import annotations

import gamefont
from gfxbuild import Drawing, circle, polygon, polyline, rectangle

BLACK = (0, 0, 0, 255)
WHITE = (255, 255, 255, 255)


def _rounded_rect(x, y, w, h, r):
    """Closed rounded rectangle with quadratic corners."""
    r = min(r, w / 2, h / 2)
    start = (x + r, y)
    segs = []
    # top edge, top-right corner
    segs += [("L", x + w - r, y)]
    segs += [("Q", x + w, y, x + w, y + r)]
    # right edge, bottom-right
    segs += [("L", x + w, y + h - r), ("Q", x + w, y + h, x + w - r, y + h)]
    # bottom edge, bottom-left
    segs += [("L", x + r, y + h), ("Q", x, y + h, x, y + h - r)]
    # left edge, top-left
    segs += [("L", x, y + r), ("Q", x, y, x + r, y)]
    return start, segs, True


def face_cross():
    """PlayStation cross: two diagonal strokes, not the letter X."""
    return Drawing(
        [polyline([(20.0, 20.0), (44.0, 44.0)]),
         polyline([(44.0, 20.0), (20.0, 44.0)])],
        fill=None, stroke=BLACK, width=7.0,
    )


def face_circle():
    return Drawing([circle(32.0, 32.0, 13.8, 8)],
                   fill=None, stroke=BLACK, width=6.6)


def face_square():
    return Drawing([_rounded_rect(19.0, 19.0, 26.0, 26.0, 2.0)],
                   fill=None, stroke=BLACK, width=6.2)


def face_triangle():
    return Drawing([polygon([(32.0, 17.0), (46.5, 43.0), (17.5, 43.0)])],
                   fill=None, stroke=BLACK, width=6.2)


def _label(font, text, cx, cy, cap=22.2):
    contours = gamefont.centered_text(font, text, cap, cx, cy)
    return Drawing(contours, fill=BLACK, stroke=None)


def _ps5_button(font, text):
    """A PS5-style shoulder/trigger icon: a white capsule with its name.

    The controls screen puts every sprite in the same small cell, so the
    silhouette has to fit with a margin.  The plain capsule also gives the
    label room and looks like the prompt capsules on the PS5 UI.
    """
    body = Drawing([_rounded_rect(5.0, 14.0, 54.0, 30.0, 9.0)],
                   fill=WHITE, stroke=BLACK, width=3.0)
    label = _label(font, text, 32.0, 29.0, cap=20.0)
    return [body, label]


def make_drawings(font):
    return {
        30: face_cross(),
        31: face_circle(),
        32: face_square(),
        33: face_triangle(),
        34: _ps5_button(font, "L1"),
        35: _ps5_button(font, "L2"),
        36: _ps5_button(font, "R1"),
        37: _ps5_button(font, "R2"),
    }


def preview_svg(drawings, out_path, cell=96):
    """A small standalone SVG sheet for eyeballing the marks."""
    parts = []
    for i, (number, d) in enumerate(sorted(drawings.items())):
        x = (i % 4) * cell
        y = (i // 4) * cell
        parts.append('<g transform="translate(%d %d)">' % (x, y))
        parts.append('<rect width="64" height="64" fill="#fff" fill-opacity="0.06"/>')
        for drawing in (d if isinstance(d, (list, tuple)) else [d]):
            for start, segs, closed in drawing.subpaths:
                path = "M%.3f %.3f" % start
                for seg in segs:
                    if seg[0] == "Q":
                        path += " Q%.3f %.3f %.3f %.3f" % seg[1:]
                    else:
                        path += " L%.3f %.3f" % seg[1:]
                if closed:
                    path += " Z"
                fill = "none" if drawing.fill is None else "rgb(%d,%d,%d)" % drawing.fill[:3]
                stroke = "none" if drawing.stroke is None else "rgb(%d,%d,%d)" % drawing.stroke[:3]
                parts.append('<path d="%s" fill="%s" stroke="%s" stroke-width="%.2f" '
                             'stroke-linecap="round" stroke-linejoin="round"/>'
                             % (path, fill, stroke, drawing.width))
        parts.append('<text x="0" y="74" font-size="7" fill="#8a8">%d</text>' % number)
        parts.append('</g>')
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
           'viewBox="0 0 %d %d"><rect width="100%%" height="100%%" fill="#1b1b22"/>%s</svg>'
           % (cell * 4, cell * 2, cell * 4, cell * 2, "".join(parts)))
    with open(out_path, "w") as f:
        f.write(svg)
