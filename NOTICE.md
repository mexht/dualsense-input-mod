# Third-party notice

## DualSense controller base

`assets/dualsense-svgrepo.svg` is the "Dualsense" icon by **Alex Martynov**,
published on **SVG Repo**:

- Source: https://www.svgrepo.com/svg/324525/dualsense
- Author: Alex Martynov — https://www.svgrepo.com/author/Alex%20Martynov/
- Licence: **CC Attribution (CC BY 4.0)** —
  https://www.svgrepo.com/page/licensing/#CC%20Attribution
  and https://creativecommons.org/licenses/by/4.0/

Changes made for this project: the paths are recoloured, the body silhouette
is filled, the controller is scaled and cropped, a lilac drop shadow is added,
and triangle/circle/cross/square marks are drawn
inside the face buttons. The modified drawing is rasterised to 1024x512 and
packed into the game's `platform.ttpf` at build time. The SVG source is kept in
`assets/` so the attribution and the exact base are reproducible.

The rest of this repository's code is MIT; the controller base remains CC BY
4.0 as described above.
