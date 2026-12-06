# dualsense-input 0.1.0

Source: https://github.com/mexht/dualsense-input-mod

First public release of the DualSense prompts and controls-screen art for
GTA VI on VIctory/Darner.

## Dependency

Requires the separate **mods-folder loader** `mods_loader.dll` 0.1.0 or newer.
Install the loader first; this package does not bundle it.

## Assets

- `dualsense-input-0.1.0.zip` (full mod folder)
  SHA-256: `cc032bcae35bb2a390ed3759228ee2dbbf8099aa3f8f5d804e26a67dadda5fd9`

## Install

Extract the zip and run:

```sh
./install.sh /path/to/mods
```

Then launch with `./play.sh` (sets `dualsense/.disabled` from the controller)
or `run.sh play`.

## Last tested run

- 2026-12-06, GTA VI Xbox Series 1.0.2.1 (PE `1794606036`), story mode
- VIctory-xmem `79c9ffe`, GE-Proton 11-16
- Loader redirected `data.rpf` and `G:\.\data\ttdb\ui\platform.ttpf` into
  `mods/dualsense`; the controls screen showed DualSense prompts and art; no
  exceptions.

## Licence

MIT for the project's code; the controller base is CC BY 4.0 (see NOTICE.md).
The patched game data in the release is derived from GTA VI and is not MIT;
use it only with a game copy you own.

AI coding assistance: OpenCode with DeepSeek V4.1 Flash.
