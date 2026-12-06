#!/usr/bin/env python3
"""Make the controls-screen DualSense drawing from the SVG Repo base.

Base: "Dualsense" by Alex Martynov, SVG Repo,
https://www.svgrepo.com/svg/324525/dualsense
Licensed CC Attribution (CC BY 4.0).  We recolour it, fill the body, add the
shadow and the face symbols, and rasterise it to 1024x512 (or 2048x1024
with --scale 2).

The original SVG is kept in assets/ so the build is reproducible and the
attribution travels with the source.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BASE = os.path.join(ROOT, "assets", "dualsense-svgrepo.svg")

INK = "#0b0b0f"
LILAC = "#8f78cc"


def read_paths(path):
    text = open(path).read()
    return re.findall(r'<path[^>]*d="([^"]+)"[^>]*>', text)


def tag(d, fill="none", stroke=INK, width=1.1, extra=""):
    return (f'<path d="{d}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{width}" fill-rule="evenodd" '
            f'stroke-linejoin="round" stroke-linecap="round"{extra}/>')


def symbol(cx, cy, kind, size=1.8, width=0.8):
    a = size
    if kind == "triangle":
        return (f'<path d="M{cx} {cy-a} L{cx+a} {cy+a} L{cx-a} {cy+a} Z" '
                f'fill="none" stroke="{INK}" stroke-width="{width}" stroke-linejoin="round"/>')
    if kind == "circle":
        return f'<circle cx="{cx}" cy="{cy}" r="{a}" fill="none" stroke="{INK}" stroke-width="{width}"/>'
    if kind == "cross":
        return (f'<path d="M{cx-a} {cy-a} L{cx+a} {cy+a} M{cx+a} {cy-a} L{cx-a} {cy+a}" '
                f'stroke="{INK}" stroke-width="{width}" stroke-linecap="round"/>')
    return (f'<rect x="{cx-a}" y="{cy-a}" width="{2*a}" height="{2*a}" rx="0.8" '
            f'fill="none" stroke="{INK}" stroke-width="{width}"/>')


def build_overlay(paths):
    """Filled details and outlines drawn over the white body."""
    parts = []
    # Touchpad: light face with a black outline.
    parts.append(tag(paths[0], fill="#f7f4ff", width=1.1))
    # Body and shoulder outlines: no fill, the body fill is behind.
    for i in (1, 9, 10, 11, 12):
        parts.append(tag(paths[i], width=1.1))
    # Face buttons: clean white discs with a thin outline.  The source's
    # 2/3/4/13 are thin black bezel rings; stroking them turns each button
    # into a black disc, and their hairline double edges pixelate badly.
    for cx, cy in ((99, 40), (107, 48), (99, 56), (91, 48)):
        parts.append(f'<circle cx="{cx}" cy="{cy}" r="3.6" fill="#fbfaff" '
                     f'stroke="{INK}" stroke-width="0.5"/>')
    parts.append(symbol(99, 40, "triangle", width=1.0))
    parts.append(symbol(107, 48, "circle", width=1.0))
    parts.append(symbol(99, 56, "cross", width=1.0))
    parts.append(symbol(91, 48, "square", width=1.0))
    # Analog sticks: a dark disc behind the source's ring outlines.
    parts.append(f'<circle cx="45.5" cy="64.5" r="6.9" fill="#14121a"/>')
    parts.append(f'<circle cx="82.5" cy="64.5" r="6.9" fill="#14121a"/>')
    for i in (5, 6):
        parts.append(tag(paths[i], fill="none", width=0.9))
    for i in (7, 8):
        parts.append(tag(paths[i], fill="none", width=0.8))
    # D-pad: the source SVG's four arrow outlines, with no extra cross
    # overlay behind them.
    for i in (15, 16, 17, 18):
        parts.append(tag(paths[i], fill="#1b1b22", width=0.8))
    for i in (14, 21, 22):
        parts.append(tag(paths[i], fill="#1b1b22", width=0.7))
    for i in (19, 20):
        parts.append(tag(paths[i], fill="#ffffff", width=0.8))
    return "".join(parts)


def render(svg_text, size, out):
    svg_path = out + ".svg"
    with open(svg_path, "w") as f:
        f.write(svg_text)
    subprocess.run(["rsvg-convert", "-w", str(size), "-h", str(size), svg_path, "-o", out],
                   check=True)
    os.unlink(svg_path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "dualsense.png"))
    ap.add_argument("--size", type=int, default=4096)
    ap.add_argument("--scale", type=int, default=1,
                    help="output multiplier: 1 = 1024x512, 2 = 2048x1024")
    ap.add_argument("--squash-y", type=float, default=0.94,
                    help="vertical proportion correction; 1.0 keeps the source aspect")
    args = ap.parse_args()
    if args.scale not in (1, 2):
        raise SystemExit("--scale must be 1 or 2")
    out_w, out_h = 1024 * args.scale, 512 * args.scale

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    paths = read_paths(args.base)
    if len(paths) < 23:
        raise SystemExit("unexpected SVG Repo source (need 23 paths)")

    # 1. Line-art mask.  Render on white, flood the outside, keep the rest.
    lines = ['<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">',
             '<rect width="128" height="128" fill="#ffffff"/>']
    lines.extend(tag(p, width=1.0) for p in paths)
    lines.append("</svg>")
    with tempfile.TemporaryDirectory() as td:
        line_png = os.path.join(td, "lines.png")
        render("".join(lines), args.size, line_png)
        im = Image.open(line_png).convert("RGB")
        ImageDraw.floodfill(im, (0, 0), (255, 0, 255))
        arr = np.asarray(im)
        mask = (~np.all(arr == (255, 0, 255), axis=2)).astype(np.uint8) * 255

    mask_img = Image.fromarray(mask, "L")
    # 2. Body gradient under the mask.
    body = Image.new("RGBA", (args.size, args.size), (0, 0, 0, 0))
    grad = Image.new("RGBA", (1, args.size))
    for y in range(args.size):
        t = y / (args.size - 1)
        grad.putpixel((0, y), (int(255 * (1 - t) + 216 * t),
                               int(255 * (1 - t) + 204 * t),
                               int(255 * (1 - t) + 236 * t), 255))
    body.paste(grad.resize((args.size, args.size)), (0, 0), mask_img)

    # 3. Overlay of the detailed line art.
    overlay = ['<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">',
               build_overlay(paths), "</svg>"]
    with tempfile.TemporaryDirectory() as td:
        overlay_png = os.path.join(td, "overlay.png")
        render("".join(overlay), args.size, overlay_png)
        body.alpha_composite(Image.open(overlay_png).convert("RGBA"))

    # 4. Trim, fit the output canvas, lilac shadow.
    bbox = body.getbbox()
    body = body.crop(bbox)
    scale = min(out_w / body.width, out_h / body.height)
    body = body.resize((max(1, int(body.width * scale)),
                        max(1, int(body.height * scale * args.squash_y))), Image.LANCZOS)
    dx, dy = 10 * args.scale, 14 * args.scale
    canvas = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
    tint = Image.new("RGBA", body.size, (143, 120, 204, 190))
    tint.putalpha(body.getchannel("A").point(lambda a: a * 190 // 255))
    shadow.alpha_composite(tint, ((out_w - body.width) // 2 + dx, (out_h - body.height) // 2 + dy))
    canvas.alpha_composite(shadow)
    canvas.alpha_composite(body, ((out_w - body.width) // 2, (out_h - body.height) // 2))
    canvas.save(args.out)
    print("wrote", args.out, "source", args.base)


if __name__ == "__main__":
    main()
