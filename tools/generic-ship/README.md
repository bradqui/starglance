# The generic ship's files

Starglance's generic ship (spec decision 73) is adapted from "SF-1 WHITE GHOST – Futuristic
Starfighter" by ARTEL_3D_STUDIO, CC BY 4.0 (credit: `web/src/lib/holo/generic-ship.CREDITS.md`).
To make its files again from the original `spaceship.glb` (downloaded from the model's
Sketchfab page, "glb, original format"), in a scratch folder outside the repo:

1. `npm install @gltf-transform/core@4.1.1 @gltf-transform/extensions@4.1.1 @gltf-transform/functions@4.1.1 draco3dgltf@1.5.7 meshoptimizer@0.22.0`
2. `node prep.mjs spaceship.glb gs.glb 0.1`: the shape only, a tenth of the triangles,
   Draco. Copy `gs.glb` to `web/src/lib/holo/generic-ship.glb`.
3. Serve the folder (`python -m http.server`) with `top.html` and `gs.glb` in it, open
   `top.html`, and save `window.result`: `silhouette` and `lines` (PNG data URLs) as
   `top-silhouette.png` and `top-lines.png`, the rest as `top.json`.
4. `python trace.py .`: traces the outline and writes `generic2d.json` and
   `generic-ship-lines.webp`. Copy the webp to `web/src/lib/holo/` and the outline and
   landmarks into `web/src/lib/holo/generic2d.ts`.

Check the result in the Ship panel with `?models=generic` (the hologram) and
`?models=outline` (the 2D drawing), landed and flying, in every design.
