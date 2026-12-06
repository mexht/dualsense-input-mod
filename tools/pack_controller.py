#!/usr/bin/env python3
"""Write the DualSense drawing into a copy of the game's platform.ttpf.

The controls screen's big controller is one BC7 texture in
``data/ttdb/ui/platform.ttpf``.  This replaces that texture with the RGBA PNG
made by tools/dualsense_art.py, using the same BC7 mode-6 encoder as the build.

A 2048x1024 PNG is also accepted: the descriptor, the index's virtual size and
the chain terminator are updated so the game sees the larger texture.  The
2x path keeps the same 2:1 aspect and gives the upscaler a cleaner source.
"""
from __future__ import annotations

import argparse
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bc7  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--platform-ttpf", required=True)
    ap.add_argument("--png", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    # The TTPF reader/writer is small; import the local ttp-studio checkout.
    ttp_dir = os.environ.get("TTPF_STUDIO", os.path.join(HERE, "..", "..", "ttpf-studio"))
    sys.path.insert(0, os.path.abspath(ttp_dir))
    import ttpf_tool  # noqa: E402
    import texcodec  # noqa: E402
    from PIL import Image  # noqa: E402

    img = Image.open(args.png).convert("RGBA")
    width, height = img.size
    if (width, height) not in ((1024, 512), (2048, 1024)):
        raise SystemExit("controller PNG must be 1024x512 or 2048x1024, got %r" % (img.size,))

    linear = bc7.encode_bc7(width, height, img.tobytes())
    pack = ttpf_tool.Pack(args.platform_ttpf)
    tex = pack.textures[0]
    if tex.fmt != "BC7" or tex.w != 1024 or tex.h != 512:
        raise SystemExit("unexpected platform texture: %s %dx%d" % (tex.fmt, tex.w, tex.h))
    if len(tex.chain) != 1:
        raise SystemExit("expected one mip in platform.ttpf, got %d" % len(tex.chain))
    entry = tex.chain[0]
    old = pack.blob(entry)
    if old is None:
        raise SystemExit("could not read the platform texture")
    swizzled = texcodec.swizzle("BC7", linear, width, height, old, tex.tiling)
    pack.set_blob(entry, swizzled)
    etpf = pack.m.find(b"ETPF")
    if etpf < 0:
        raise SystemExit("no ETPF descriptor table in platform.ttpf")
    pack.save_as(args.out)
    pack.close()

    if (width, height) != (1024, 512):
        # The saved file appended the larger blob; point the descriptor and the
        # virtual size at the new dimensions and move the chain terminator.
        virtual_end = 0x1000 + width * height
        with open(args.out, "r+b") as f:
            f.seek(0x8)
            f.write(struct.pack("<I", virtual_end))

            f.seek(etpf + 16)
            a, b, page, extra = struct.unpack("<IIII", f.read(16))
            a = (width - 1) | ((height - 1) << 14) | (a & (0xF << 28))
            f.seek(etpf + 16)
            f.write(struct.pack("<IIII", a, b, page, extra))

            f.seek(0, 2)
            file_end = f.tell()
            f.seek(0x18 + 8)
            raw = struct.unpack("<Q", f.read(8))[0]
            raw = (raw & ~0x3FFFFFF) | (file_end // 256)
            raw = (raw & ~(0x3FFFFF << 30)) | ((virtual_end // 0x1000) << 30)
            f.seek(0x18 + 8)
            f.write(struct.pack("<Q", raw))

    # Read the saved texture back and compare it with the source image.
    check = ttpf_tool.Pack(args.out)
    back, _ = check.image(check.textures[0])
    check.close()
    if back is None:
        raise SystemExit("patched TTPF did not read back")
    import numpy as np
    a = np.asarray(img, dtype=np.int16)
    b = np.asarray(back.convert("RGBA"), dtype=np.int16)
    mae = float(np.abs(a - b).mean())
    print("wrote", args.out, "%dx%d" % (width, height), "BC7 MAE %.3f" % mae)


if __name__ == "__main__":
    main()
