"""Trace the generic ship's top-down silhouette into an SVG path, and make the panel-line
mask, for the Ship panel's 2D drawing. Output: generic2d.json (path in a 0..100 frame,
landmarks) and generic-ship-lines.webp (white lines on black: a luminance mask)."""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

base = Path(sys.argv[1])
sil = np.array(Image.open(base / "top-silhouette.png").convert("L")) > 127
h, w = sil.shape

# Moore-neighbour tracing of the outer boundary.
ys, xs = np.nonzero(sil)
start = (ys.min(), xs[ys == ys.min()].min())
dirs = [(-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1)]


def filled(y, x):
    return 0 <= y < h and 0 <= x < w and sil[y, x]


contour = [start]
cur = start
back = 6  # came from the west
for _ in range(200000):
    found = False
    for k in range(8):
        d = (back + 1 + k) % 8
        ny, nx = cur[0] + dirs[d][0], cur[1] + dirs[d][1]
        if filled(ny, nx):
            back = (d + 4) % 8
            cur = (ny, nx)
            found = True
            break
    if not found or cur == start:
        break
    contour.append(cur)


def rdp(pts, eps):
    if len(pts) < 3:
        return pts
    a, b = np.array(pts[0], float), np.array(pts[-1], float)
    ab = b - a
    n = np.hypot(*ab) or 1.0
    d = [abs(ab[0] * (p[1] - a[1]) - ab[1] * (p[0] - a[0])) / n for p in pts[1:-1]]
    i = int(np.argmax(d)) + 1
    if d[i - 1] > eps:
        return rdp(pts[: i + 1], eps)[:-1] + rdp(pts[i:], eps)
    return [pts[0], pts[-1]]


sys.setrecursionlimit(100000)
pts = [(x, y) for y, x in contour]
half = len(pts) // 2
simple = rdp(pts[: half + 1], 1.6)[:-1] + rdp(pts[half:] + [pts[0]], 1.6)[:-1]
frame = [(round(x / w * 100, 2), round(y / h * 100, 2)) for x, y in simple]
d = "M" + " L".join(f"{x} {y}" for x, y in frame) + " Z"

lines = (
    Image.open(base / "top-lines.png")
    .convert("L")
    .filter(ImageFilter.MaxFilter(3))
    .resize((512, 512), Image.LANCZOS)
)
lines.save(base / "generic-ship-lines.webp", "WEBP", quality=80, method=6)

marks = json.loads((base / "top.json").read_text())
out = {"outline": d, "points": len(frame), **marks}
(base / "generic2d.json").write_text(json.dumps(out))
print(
    len(contour),
    "contour points ->",
    len(frame),
    "| path",
    len(d),
    "chars | lines webp",
    (base / "generic-ship-lines.webp").stat().st_size,
    "bytes",
)
