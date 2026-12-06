#!/usr/bin/env bash
# Start GTA VI through VIctory with the DualSense UI mod gated on the pad.
#
#   ./play.sh [play|warm|shaders] [VAR=value ...]
#   ./play.sh --check                 # print the decision, do not start
#
# This mod depends on the Mod Loader Extension (mod_loader_ext.dll).  The extension
# serves mods/dualsense/rpf/data.rpf and mods/dualsense/files/...; this script
# only toggles mods/dualsense/.disabled from the connected controller.
#
# A connected Sony DualSense (or DualSense Edge, USB or Bluetooth) turns the
# mod on; otherwise the marker disables it and the game keeps its Xbox prompts.
# VICTORY_DUALSENSE=1 forces it on, =0 forces it off; the run.conf setting
# stays VIctory's own DualSense-features switch.
#
# Env:
#   VICTORY_ROOT        VIctory checkout (default ${VICTORY_ROOT:-$HOME/scratch/VIctory-xmem-RDNA3})
#   DUALSENSE_MODS_DIR  mods folder (default <VICTORY_ROOT>/mods)
#   DUALSENSE_ORIGINAL  game folder (default GAME= from run.conf)
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
victory_root=${VICTORY_ROOT:-$HOME/scratch/VIctory-xmem-RDNA3}
conf=$victory_root/run.conf
mods=${DUALSENSE_MODS_DIR:-$victory_root/mods}
mod=$mods/dualsense
loader=$mods/mod_loader_ext.dll

check=
if [[ ${1:-} == --check ]]; then
  check=1
  shift
fi

mode=play
case ${1:-} in
  play|warm|shaders) mode=$1; shift ;;
esac

original=${DUALSENSE_ORIGINAL:-}
if [[ -z $original && -f $conf ]]; then
  original=$(sed -n 's/^GAME=//p' "$conf" | tail -n 1)
  original=${original%$'\r'}
  original=${original#\"}; original=${original%\"}
  original=${original#\'}; original=${original%\'}
fi

override=${VICTORY_DUALSENSE:-}
args=()
for arg in "$@"; do
  case $arg in
    VICTORY_DUALSENSE=*) override=${arg#*=} ;;
    GAME=*) ;;
    *) args+=("$arg") ;;
  esac
done

dualsense_connected() {
  local f id name

  shopt -s nullglob
  for f in /sys/bus/hid/devices/*/HID_ID; do
    IFS= read -r id < "$f" || continue
    id=${id^^}
    case $id in
      *:0000054C:00000CE6|*:0000054C:00000DF2) return 0 ;;
    esac
  done

  for f in /sys/class/input/input*/name; do
    IFS= read -r name < "$f" || continue
    case $name in *DualSense*) return 0 ;; esac
  done

  for f in /dev/input/by-id/*DualSense*; do
    [[ -e $f ]] && return 0
  done

  for f in /sys/bus/usb/devices/*; do
    [[ -r $f/idVendor ]] || continue
    IFS= read -r id < "$f/idVendor" || continue
    [[ $id == 054c ]] || continue
    IFS= read -r id < "$f/idProduct" || continue
    case $id in 0ce6|0df2) return 0 ;; esac
  done

  return 1
}

on=0
why=
case ${override:-} in
  1|true|on|yes)
    on=1
    why="VICTORY_DUALSENSE=$override"
    ;;
  0|false|off|no)
    on=0
    why="VICTORY_DUALSENSE=$override"
    ;;
  '')
    if dualsense_connected; then
      on=1
      why="DualSense connected"
    else
      on=0
      why="no DualSense connected"
    fi
    ;;
  *)
    echo "play.sh: VICTORY_DUALSENSE must be 0 or 1 (got '$override')" >&2
    exit 2
    ;;
esac

if [[ -z $original || ! -f $original/game_scarlett_master.exe ]]; then
  echo "play.sh: no game folder; set DUALSENSE_ORIGINAL or GAME= in $conf" >&2
  exit 1
fi

state=$([[ $on == 1 ]] && echo on || echo off)
marker=$mod/.disabled
if [[ -n $check ]]; then
  echo "dualsense-ui: $state ($why)"
  echo "  game: $original"
  echo "  mods: $mods"
  if [[ -f $loader ]]; then
    echo "  extension: installed"
  else
    echo "  extension: missing (install mod_loader_ext.dll first)"
  fi
  if [[ -f $mod/rpf/data.rpf && -f $mod/files/data/ttdb/ui/platform.ttpf ]]; then
    echo "  mod: installed ($mod)"
  else
    echo "  mod: missing (run tools/install_mods_folder.sh)"
  fi
  echo "  marker: $( [[ -f $marker ]] && echo disabled || echo enabled )"
  [[ -n $override ]] && echo "  VICTORY_DUALSENSE: $override (override)"
  exit 0
fi

if [[ ! -f $loader ]]; then
  echo "play.sh: missing $loader — install the Mod Loader Extension 0.1.0+ first" >&2
  exit 1
fi
for f in "$mod/rpf/data.rpf" "$mod/files/data/ttdb/ui/platform.ttpf"; do
  if [[ ! -f $f ]]; then
    echo "play.sh: missing $f; run ./tools/install_mods_folder.sh" >&2
    exit 1
  fi
done

if [[ $on == 1 ]]; then
  rm -f "$marker"
else
  : > "$marker"
fi

cmd=("$victory_root/run.sh" "$mode")
if ((${#args[@]})); then
  cmd+=("${args[@]}")
fi
cmd+=("GAME=$original")
[[ -n $override ]] && cmd+=("VICTORY_DUALSENSE=$override")

echo "dualsense-ui: $state ($why)" >&2
exec "${cmd[@]}"
