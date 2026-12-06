#!/usr/bin/env bash
# Build the DualSense data mod and install it into VIctory's mods folder.
#
#   ./package.sh /path/to/GTA6.Xbox.v1.0.2.1 [/path/to/mods]
#
# The game folder is only read.  The mod lands in the mods folder as
# dualsense_mods.dll + rpf/data.rpf + files/data/ttdb/ui/platform.ttpf.
#
# Env:
#   TTPF_STUDIO        path to the ttp-studio checkout (default ../ttpf-studio)
#   DUALSENSE_MODS_DIR mods folder (default ${VICTORY_ROOT:-$HOME/scratch/VIctory-xmem-RDNA3}/mods)
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
game=${1:?usage: package.sh <game folder> [mods folder]}
victory_root=${VICTORY_ROOT:-$HOME/scratch/VIctory-xmem-RDNA3}
mods=${2:-${DUALSENSE_MODS_DIR:-$victory_root/mods}}
data_rpf=${DATA_RPF:-$game/data.rpf}
platform=${PLATFORM_TTPF:-$game/data/ttdb/ui/platform.ttpf}
ttpf_dir=${TTPF_STUDIO:-$(cd "$root/../ttpf-studio" && pwd)}

if [[ ! -f "$data_rpf" ]]; then echo "no data.rpf at $data_rpf" >&2; exit 1; fi
if [[ ! -f "$platform" ]]; then echo "no platform.ttpf at $platform" >&2; exit 1; fi
if [[ ! -d "$ttpf_dir" ]]; then echo "no ttp-studio at $ttpf_dir (set TTPF_STUDIO)" >&2; exit 1; fi

mkdir -p "$root/build"
python3 "$root/tools/build_mod.py" --data-rpf "$data_rpf" --patch-rpf

python3 "$root/tools/dualsense_art.py" --out "$root/build/dualsense.png" --scale 2
TTPF_STUDIO="$ttpf_dir" python3 "$root/tools/pack_controller.py" \
    --platform-ttpf "$platform" \
    --png "$root/build/dualsense.png" \
    --out "$root/build/platform.dualsense2x.ttpf"

DUALSENSE_MODS_DIR="$mods" "$root/tools/install_mods_folder.sh" "$mods"

echo
echo "Installed into: $mods/dualsense"
echo "Extension needed:  $mods/mod_loader_ext.dll (Mod Loader Extension 0.1.0+)"
echo "Start:          $root/play.sh   (toggles dualsense/.disabled on the controller)"
