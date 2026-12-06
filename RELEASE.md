# dualsense-input 0.1.0

Source: https://github.com/mexht/dualsense-input-mod

First public release of the DualSense prompts and controls-screen art for
GTA VI on VIctory/Darner.

## Dependency

Requires the separate **Mod Loader Extension** `mod_loader_ext.dll` 0.1.0 or newer.
Install the extension first; this package does not bundle it.

## Assets

- `dualsense-input-0.1.0.zip` (full mod folder)
  SHA-256: `5db328cab4e07d6ea9fe221db383f03a774c534b80906da12d332df1bbb6c2f9`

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
