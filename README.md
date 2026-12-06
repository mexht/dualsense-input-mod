# DualSense prompts for GTA VI

A ViceHook-compatible data mod that turns GTA VI's Xbox button prompts into
DualSense marks and replaces the controls-screen Xbox controller drawing with
a DualSense.

Source: <https://github.com/mexht/dualsense-input-mod>

| Xbox hint | DualSense mark |
|---|---|
| A | cross |
| B | circle |
| X | square |
| Y | triangle |
| LB / RB | L1 / R1 |
| LT / RT | L2 / R2 |

The D-pad and analog-stick prompts are the same drawings on both pads and are
left untouched.

## Status

The mod is a folder in VIctory's mods folder, served by the separate
**Mod Loader Extension** (`mod_loader_ext.dll`). The game install is never written to
and no mirror folder is used.

- `rpf/data.rpf` — the eight Xbox-specific sprites in the `input_icons` Scaleform
  movie are replaced. The game's white button bodies, outlines, export names,
  ActionScript and all other sprites stay intact.
- `files/data/ttdb/ui/platform.ttpf` — the controls screen's 2048x1024 BC7
  controller illustration is replaced with a DualSense drawing.

**Dependency:** this mod needs the **Mod Loader Extension**
(`mod_loader_ext.dll`) 0.1.0 or newer, installed in the mods folder. The
extension is a separate project and release; it serves both the rebuilt
archive and the loose texture. The DualSense package does not bundle it.

The `dualsense_input.asi` runtime hook in `src/` is **experimental and not
installed**: the `ReadFile` detour crashes the tested Xbox 1.0.2.1 build during
UI startup, even when it never modifies a buffer. The loader route is the
working one.

## Last tested run

- **Date:** 2026-12-06
- **Game:** GTA VI Xbox Series `1.0.2.1`, PE timestamp `1794606036`, story mode
- **Runtime:** VIctory-xmem `79c9ffe` (RDNA3 fork), GE-Proton 11-16
- **Hardware:** Ryzen 7 7800X3D, Radeon RX 7900 XT, 2560x1440, FSR 4 Quality
- **Loaded:** `mod_loader_ext.dll` 0.1.0 and the `dualsense` mod folder; the
  extension log showed `data.rpf` and
  `G:\.\data\ttdb\ui\platform.ttpf` redirected into `mods/dualsense`.
- **Result:** controls screen showed the DualSense controller art, L1/L2/R1/R2
  capsules, triangle/circle/square/cross prompts and the game's own D-pad and
  stick prompts. No `0xc0000005` or other exceptions; the game stayed in story
  mode.

## Build and install

Requirements: the game's own `data.rpf` and `platform.ttpf` (read only), Python
3.10+, `rsvg-convert`, a local
[TTPF Studio](https://github.com/woreksami/ttpf-studio) checkout for the BC7
encoder, and the separate loader DLL installed in the mods folder.

```sh
# 1. Install the Mod Loader Extension first (mod_loader_ext.dll 0.1.0+).
#    Expected at: /path/to/mods/mod_loader_ext.dll

# 2. Build the DualSense data and install it
./package.sh /path/to/GTA6.Xbox.v1.0.2.1 [/path/to/mods]
```

The installed layout:

```
mods/mod_loader_ext.dll                         from the extension release
mods/dualsense/mod.json
mods/dualsense/rpf/data.rpf
mods/dualsense/files/data/ttdb/ui/platform.ttpf
mods/mod_loader_ext.log                      written by the extension
```

The `.disabled` marker in `mods/dualsense/` is the launch gate; `play.sh`
creates or removes it from the connected controller.

The same steps by hand:

```sh
# 1. Icon movie: extracts from your data.rpf and writes build/data.dualsense.rpf
python3 tools/build_mod.py --data-rpf "/path/to/data.rpf" --patch-rpf

# 2. Controls-screen drawing: 2048x1024 PNG -> patched platform.ttpf
python3 tools/dualsense_art.py --out build/dualsense.png --scale 2
TTPF_STUDIO=/path/to/ttpf-studio \
  python3 tools/pack_controller.py \
    --platform-ttpf "/path/to/data/ttdb/ui/platform.ttpf" \
    --png build/dualsense.png \
    --out build/platform.dualsense2x.ttpf

# 3. Copy into the mods folder (the extension must already be installed)
./tools/install_mods_folder.sh [/path/to/mods]
```

## Launch

```sh
./play.sh            # detects a DualSense, toggles the mod marker, starts
./play.sh --check    # print the decision without starting
```

The mod is on when a Sony DualSense or DualSense Edge is connected (USB,
Bluetooth, or through udev's `by-id` names); otherwise `play.sh` creates
`mods/dualsense/.disabled`, so the extension skips the mod and an Xbox pad keeps
the Xbox prompts. `VICTORY_DUALSENSE=1` forces it on and `=0` forces it off:

```sh
VICTORY_DUALSENSE=1 ./play.sh    # test the DualSense UI without the pad
VICTORY_DUALSENSE=0 ./play.sh    # force the Xbox UI
```

The variable in `run.conf` stays VIctory's own DualSense-features switch and is
not used as the UI gate. Launching `run.sh` directly uses whatever marker state
the last `play.sh` left.

## Icon details

The button hints are one GFx movie, `platform_xbsx.input_icons`. Only these
sprites change:

- 30–33 (A/B/X/Y) keep their original white circular body and outline; the
  black letter is replaced.
- 34–37 (LB/RB/LT/RT) become PS5-style white capsules with the label inside.
  The capsule is 54x30 in the 64-unit stage, so it fits the controls-screen
  cell and the circular prompt frame without being cut.
- Labels use `gta_art_deco_gamer_condensed_bold`, whose numeral **1** is a
  normal upright 1 (the other art-deco faces draw a slanted slash).

Two structural traps found while testing:

- `DefineShape3` and `DefineSprite` share one character-ID space. New shapes
  must start above **all** existing shape and sprite IDs; reusing sprite 169
  made face icons resolve as D-pad art.
- The movie must keep its definitions before `ExportAssets`/`SymbolClass`.

`tools/test_gfx.py` checks both, plus tag lengths, export names, ActionScript
bytes and sprite references.

## Controls-screen texture

`platform.ttpf` is an RDS5 container with one BC7 texture. `tools/bc7.py` is a
small BC7 mode-6 encoder; `tools/pack_controller.py` writes the encoded image
back into a copy of the TTPF. The texture is built at 2048x1024; the packer
updates the descriptor, the virtual size and the chain terminator, and the game
accepts it. It reads the texture back and reports the mean absolute error
(currently 0.727). The drawing keeps the SVG Repo base's own four D-pad arrow
outlines (no extra cross overlay), has no light bar, adds the four face marks
on clean white button discs, and squashes the source silhouette to 94% of its
height so it reads like a real pad rather than a tall icon.

## Tests

```sh
cd tools
python3 test_gfx.py ../build/input_icons_original.gfx ../build/dualsense_input.gfx
g++ -std=c++20 -O2 -Isrc -o build/payload_test tests/payload_test.cpp
./build/payload_test
```

The C++ test covers the buffer substitution of the experimental plugin; it
passes, but that does not make the runtime hook safe.

## Limits

- Xbox Series build `1.0.2.1` (PE timestamp `1794606036`), story mode.
- The controls-screen controller drawing is a new fan-made illustration, not a
  copy of a Sony asset.
- The game's controls text and layout are unchanged.
- The runtime `.asi` hook should not be installed until the startup crash is
  understood.

## Layout

```
tools/build_mod.py       data.rpf icon movie patch + payload
tools/dualsense_icons.py eight new marks and PS5 capsules
tools/gamefont.py        DefineFont3 reader for the interface labels
tools/gfxbuild.py        small GFx tag/shape editor
tools/bc7.py             BC7 mode-6 encoder
tools/dualsense_art.py   DualSense controller SVG
tools/pack_controller.py writes the BC7 image into platform.ttpf
tools/install_mods_folder.sh installs the mod folder (loader required)
mod.json                 mod metadata and loader dependency
package.sh               builds and installs the mod
release.sh               makes the 0.1 release zip
play.sh                  controller-detecting launcher
tools/test_gfx.py        strict movie checker
src/                     experimental ViceHook plugin (not installed)
tests/payload_test.cpp   offline buffer test
```

## Credits

The controls-screen controller base is **"Dualsense" by Alex Martynov on SVG
Repo**, licensed **CC Attribution (CC BY 4.0)**:
<https://www.svgrepo.com/svg/324525/dualsense>. It is recoloured, filled,
scaled, given a shadow, and has the four face marks added; the
modified SVG is kept at `assets/dualsense-svgrepo.svg`. See `NOTICE.md` for the
full attribution and change list.

GFx, DefineFont3 and TTPF layout knowledge came from the GTA VI reverse
engineering community, especially the `ProjectLeonida/mandy` research notes and
the `ramonmennega/xbox_dump` tools. No game code or assets are included in this
repository; every game byte is read from the user's own copy.

MIT for this project's code; the controller base remains CC BY 4.0. GTA VI,
DualSense and PlayStation are trademarks of their respective owners. Not
affiliated with Rockstar Games, Take-Two, Sony, VIctory or ViceHook.

AI coding assistance: OpenCode with DeepSeek V4.1 Flash.
