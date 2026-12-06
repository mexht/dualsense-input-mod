#!/usr/bin/env bash
# Install the DualSense UI data into VIctory's mods folder.
#
#   ./tools/install_mods_folder.sh [mods folder]
#
# Default mods folder: $VIctory-xmem/mods (VICTORY_MODS_DIR in run.conf).
# This mod requires the separate Mod Loader Extension (mod_loader_ext.dll, 0.1.0+).
#
#   mods/mod_loader_ext.dll                       from the extension release
#   mods/dualsense/mod.json
#   mods/dualsense/rpf/data.rpf
#   mods/dualsense/files/data/ttdb/ui/platform.ttpf
#   mods/mod_loader_ext.log                     (written by the extension)
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
victory_root=${VICTORY_ROOT:-$HOME/scratch/VIctory-xmem-RDNA3}
mods=${1:-${DUALSENSE_MODS_DIR:-$victory_root/mods}}
data=$mods/dualsense
archive=$root/build/data.dualsense.rpf
texture=$root/build/platform.dualsense2x.ttpf

for f in "$archive" "$texture"; do
  [[ -f $f ]] || { echo "missing $f; run ./package.sh or build the data first" >&2; exit 1; }
done

if [[ ! -f $mods/mod_loader_ext.dll ]]; then
  cat >&2 <<'EOF'
The Mod Loader Extension is not installed.
Install mod_loader_ext.dll 0.1.0 or later first, then run this again:
  mods/mod_loader_ext.dll
The DualSense mod depends on it; this package does not bundle the extension.
EOF
  exit 1
fi

mkdir -p "$data/rpf" "$data/files/data/ttdb/ui"
cp -f "$root/mod.json" "$data/mod.json"
cp -f "$archive" "$data/rpf/data.rpf"
cp -f "$texture" "$data/files/data/ttdb/ui/platform.ttpf"

# Clean up the pre-split install if it is still there.
rm -f "$mods/dualsense_mods.dll" "$mods/dualsense_mods.log" \
      "$mods/rpf/data.rpf" "$mods/files/data/ttdb/ui/platform.ttpf"
rmdir -p "$mods/rpf" 2>/dev/null || true
rmdir -p "$mods/files/data/ttdb/ui" 2>/dev/null || true

echo "installed into $data"
echo "  dualsense/mod.json"
echo "  dualsense/rpf/data.rpf"
echo "  dualsense/files/data/ttdb/ui/platform.ttpf"
echo
echo "Extension: $mods/mod_loader_ext.dll"
echo "Launch: ./play.sh   (toggles dualsense/.disabled on the controller)"
