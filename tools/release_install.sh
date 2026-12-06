#!/usr/bin/env bash
# Install a DualSense release package into VIctory's mods folder.
#
#   ./install.sh [/path/to/mods]
#
# The separate Mod Loader Extension (mod_loader_ext.dll 0.1.0+) must be installed
# first.  This package does not bundle it.
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
if [[ $# -gt 0 ]]; then
  mods=$1
elif [[ -n ${MODS_DIR:-} ]]; then
  mods=$MODS_DIR
else
  victory_root=${VICTORY_ROOT:-$HOME/scratch/VIctory-xmem-RDNA3}
  mods=$victory_root/mods
fi

if [[ ! -f $mods/mod_loader_ext.dll ]]; then
  cat >&2 <<'EOF'
The Mod Loader Extension is not installed.
Install mod_loader_ext.dll 0.1.0 or later first, then run this again.
The DualSense package does not bundle the extension.
EOF
  exit 1
fi

mkdir -p "$mods/dualsense"
cp -rf "$here/dualsense/." "$mods/dualsense/"
echo "installed into $mods/dualsense"
echo "Launch with ./play.sh, or README.md for the plain run.sh path."
