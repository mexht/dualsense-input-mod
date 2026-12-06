#!/usr/bin/env bash
# Build dualsense_input.asi with MinGW-w64.
#
#   ./build.sh                build build/dualsense_input.asi
#   ./build.sh payload        regenerate src/payload.h from DATA_RPF
#   ./build.sh test           compile and run the offline stream test
#   ./build.sh install        copy the .asi and default ini to the ViceHook mods folder
#   ./build.sh payload install test
#
# Env:
#   DATA_RPF        game's data.rpf (default: the local Xbox 1.0.2.1 dump)
#   VICEHOOK_SDK_INC  ViceHook SDK headers (default ../vicehook/sdk/inc)
#   VICEHOOK_MODS     folder with ViceHook.dll (default ../VIctory-xmem-RDNA3/mods)
#   CXX               cross compiler (default x86_64-w64-mingw32-g++)
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
sdk_inc=${VICEHOOK_SDK_INC:-$(cd "$root/../vicehook/sdk/inc" 2>/dev/null && pwd)}
mods=${VICEHOOK_MODS:-$(cd "$root/../VIctory-xmem-RDNA3/mods" 2>/dev/null && pwd)}
cxx=${CXX:-x86_64-w64-mingw32-g++}
data_rpf=${DATA_RPF:-/mnt/ext_nvme/Games/GTAVI/GTA6.Xbox.v1.0.2.1/data.rpf}

if [[ ! -f "$sdk_inc/main.h" ]]; then
    echo "no ViceHook SDK headers at $sdk_inc (set VICEHOOK_SDK_INC)" >&2
    exit 1
fi
if [[ ! -f "$mods/ViceHook.dll" ]]; then
    echo "no ViceHook.dll at $mods (set VICEHOOK_MODS)" >&2
    exit 1
fi

common=(-std=c++20 -O2 -Wall -Wextra -DNOMINMAX -DWIN32_LEAN_AND_MEAN)

if [[ " $* " == *" payload "* || ! -f "$root/src/payload.h" ]]; then
    if [[ ! -f "$data_rpf" ]]; then
        echo "no game data.rpf at $data_rpf (set DATA_RPF, or run tools/build_mod.py yourself)" >&2
        exit 1
    fi
    echo "building the icon payload from $data_rpf"
    python3 "$root/tools/build_mod.py" --data-rpf "$data_rpf" --out "$root/build"
fi

mkdir -p "$root/build"
echo "building build/dualsense_input.asi"
"$cxx" "${common[@]}" -shared -s -fno-exceptions -fno-rtti -static-libgcc -static-libstdc++ \
    -Wno-unused-parameter \
    -I"$sdk_inc" -I"$root/src" -o "$root/build/dualsense_input.asi" "$root/src/dualsense_input.cpp" \
    -L"$mods" -l:ViceHook.dll

if [[ " $* " == *" test "* ]]; then
    if [[ -f "$root/build/input_icons_original.gfx" && -f "$root/build/dualsense_input.gfx" ]]; then
        echo "checking the generated movie"
        python3 "$root/tools/test_gfx.py" "$root/build/input_icons_original.gfx" "$root/build/dualsense_input.gfx"
    fi
    if [[ "$(uname -s)" != MINGW* && "$(uname -s)" != MSYS* ]] && command -v g++ >/dev/null; then
        echo "building tests/payload_test with the host compiler"
        g++ -std=c++20 -O2 -Wall -Wextra -I"$root/src" \
            -o "$root/build/payload_test" "$root/tests/payload_test.cpp"
        "$root/build/payload_test"
    else
        echo "building tests/payload_test.exe"
        "$cxx" "${common[@]}" -static-libgcc -static-libstdc++ \
            -I"$root/src" -o "$root/build/payload_test.exe" "$root/tests/payload_test.cpp"
        echo "running the offline stream test under wine"
        ( cd "$root" && WINEDEBUG=-all wine build/payload_test.exe )
    fi
fi

if [[ " $* " == *" install "* ]]; then
    cp "$root/build/dualsense_input.asi" "$mods/dualsense_input.asi"
    if [[ ! -f "$mods/dualsense_input.ini" ]]; then
        cp "$root/config/dualsense_input.ini" "$mods/dualsense_input.ini"
    fi
    echo "installed $mods/dualsense_input.asi"
    echo "start the game, or press Insert in game to reload ViceHook plugins"
fi
