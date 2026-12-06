#!/usr/bin/env bash
# Build the DualSense 0.1.0 release zip (loader is a separate dependency).
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
version=0.1.0
archive=$root/build/data.dualsense.rpf
texture=$root/build/platform.dualsense2x.ttpf

for f in "$archive" "$texture"; do
  [[ -f $f ]] || {
    echo "missing $f" >&2
    echo "build it first with ./package.sh or tools/build_mod.py + pack_controller.py" >&2
    exit 1
  }
done

out=$root/dist
pkg=$out/dualsense-input-$version
rm -rf "$pkg"
mkdir -p "$pkg/dualsense/rpf" "$pkg/dualsense/files/data/ttdb/ui"
cp "$root/README.md" "$root/LICENSE" "$root/NOTICE.md" "$root/CHANGELOG.md" "$root/play.sh" "$pkg/"
cp "$root/mod.json" "$pkg/dualsense/mod.json"
cp "$archive" "$pkg/dualsense/rpf/data.rpf"
cp "$texture" "$pkg/dualsense/files/data/ttdb/ui/platform.ttpf"
cp "$root/tools/release_install.sh" "$pkg/install.sh"
chmod +x "$pkg/install.sh" "$pkg/play.sh"

python3 - "$out" "dualsense-input-$version" <<'PYTHON'
import os, sys, zipfile
out, name = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(os.path.join(out, name + ".zip"), "w", zipfile.ZIP_STORED) as z:
    for root, _, files in os.walk(os.path.join(out, name)):
        for f in files:
            p = os.path.join(root, f)
            z.write(p, os.path.relpath(p, out))
PYTHON
( cd "$out" && sha256sum "dualsense-input-$version.zip" > "dualsense-input-$version.zip.sha256" )
echo "wrote $out/dualsense-input-$version.zip"
