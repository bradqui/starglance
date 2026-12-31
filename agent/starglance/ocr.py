"""Reading text in a picture, on the PC and offline (spec decision 280.1).

Two of PaddleOCR's models, as RapidOCR converts them to ONNX (``ocrmodels/``, Apache-2.0:
``ocrmodels/CREDITS.md``), run by onnxruntime: one finds lines of text (DBNet), the other
reads each (a CTC recogniser). The steps around them are RapidOCR's, written here with numpy
and Pillow alone, so the exe doesn't carry OpenCV, Shapely and the rest of its package.

Nothing here knows what it reads, or keeps it: a picture goes in, boxes of text come out.
"""

from __future__ import annotations

import logging
import math
import threading
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

MODELS = Path(__file__).parent / "ocrmodels"

DET_LIMIT = 736
"""The shorter side the finder sees, at least (RapidOCR's ``limit_side_len``, type min)."""
DET_THRESH = 0.3
BOX_THRESH = 0.5
UNCLIP = 1.6
REC_HEIGHT = 48
REC_MIN_WIDTH = 320


@dataclass(frozen=True)
class Box:
    """A line of text: where it is in the picture given, what it says, how sure."""

    x0: int
    y0: int
    x1: int
    y1: int
    text: str
    score: float

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2

    @property
    def height(self) -> int:
        return self.y1 - self.y0


def available() -> bool:
    """onnxruntime and numpy are there, and so are the models."""
    try:
        import numpy  # noqa: F401
        import onnxruntime  # noqa: F401
    except ImportError:
        return False
    return (MODELS / "det.onnx").is_file() and (MODELS / "rec.onnx").is_file()


class Reader:
    """The two models, loaded on first use and kept: a read takes a fraction of a second."""

    def __init__(self, models: Path = MODELS) -> None:
        self.models = models
        self._lock = threading.Lock()
        self._det = None
        self._rec = None
        self._chars: list[str] = []

    def _load(self) -> None:
        if self._det is not None:
            return
        import onnxruntime as ort

        opts = ort.SessionOptions()
        opts.log_severity_level = 3
        opts.intra_op_num_threads = 2  # beside the game: never all of the PC's cores
        opts.inter_op_num_threads = 1
        providers = ["CPUExecutionProvider"]
        self._det = ort.InferenceSession(str(self.models / "det.onnx"), opts, providers=providers)
        self._rec = ort.InferenceSession(str(self.models / "rec.onnx"), opts, providers=providers)
        meta = self._rec.get_modelmeta().custom_metadata_map
        # The model's own alphabet; index 0 is CTC's blank, and a space comes last.
        self._chars = ["", *meta["character"].splitlines(), " "]

    def read(self, image) -> list[Box]:
        """Every line of text in ``image`` (a Pillow image), top to bottom."""
        with self._lock:
            self._load()
            rgb = image.convert("RGB")
            boxes = []
            for x0, y0, x1, y1 in self._find(rgb):
                text, score = self._recognise(rgb.crop((x0, y0, x1, y1)))
                if text.strip():
                    boxes.append(Box(x0, y0, x1, y1, text, score))
            return sorted(boxes, key=lambda b: (b.y0, b.x0))

    def line(self, image) -> tuple[str, float]:
        """What one line says, and how sure that is, where it's known that there is one: a digit
        by itself is too small for the first model to find."""
        with self._lock:
            self._load()
            return self._recognise(image.convert("RGB"))

    # ---------------------------------------------------------------- finding lines

    def _find(self, rgb) -> list[tuple[int, int, int, int]]:
        import numpy as np
        from PIL import Image

        w, h = rgb.size
        ratio = DET_LIMIT / min(w, h) if min(w, h) < DET_LIMIT else 1.0
        rw = max(32, int(round(w * ratio / 32) * 32))
        rh = max(32, int(round(h * ratio / 32) * 32))
        small = np.asarray(rgb.resize((rw, rh), Image.BILINEAR), dtype=np.float32)[:, :, ::-1]
        x = ((small / 255.0 - 0.5) / 0.5).transpose(2, 0, 1)[np.newaxis]
        assert self._det is not None
        pred = self._det.run(None, {self._det.get_inputs()[0].name: x})[0][0, 0]
        mask = pred > DET_THRESH
        mask[:-1, :-1] |= mask[1:, 1:] | mask[:-1, 1:] | mask[1:, :-1]  # a 2x2 dilation
        sx, sy = w / rw, h / rh
        out = []
        for ys, xs in _components(mask):
            if len(ys) < 4:
                continue
            score = float(pred[ys, xs].mean())
            if score < BOX_THRESH:
                continue
            bx0, bx1, by0, by1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
            bw, bh = bx1 - bx0, by1 - by0
            if min(bw, bh) < 3:
                continue
            d = bw * bh * UNCLIP / (2 * (bw + bh))  # RapidOCR's unclip, for a rectangle
            x0 = max(0, int((bx0 - d) * sx))
            y0 = max(0, int((by0 - d) * sy))
            x1 = min(w, int(math.ceil((bx1 + d) * sx)))
            y1 = min(h, int(math.ceil((by1 + d) * sy)))
            if x1 - x0 >= 4 and y1 - y0 >= 4:
                out.append((x0, y0, x1, y1))
        return out

    # ---------------------------------------------------------------- reading one line

    def _recognise(self, crop) -> tuple[str, float]:
        import numpy as np
        from PIL import Image

        w, h = crop.size
        width = max(REC_MIN_WIDTH, int(math.ceil(REC_HEIGHT * w / h)))
        rw = min(width, int(math.ceil(REC_HEIGHT * w / h)))
        line = np.asarray(crop.resize((rw, REC_HEIGHT), Image.BILINEAR), dtype=np.float32)
        x = np.zeros((1, 3, REC_HEIGHT, width), dtype=np.float32)
        x[0, :, :, :rw] = ((line[:, :, ::-1] / 255.0 - 0.5) / 0.5).transpose(2, 0, 1)
        assert self._rec is not None
        probs = self._rec.run(None, {self._rec.get_inputs()[0].name: x})[0][0]
        best = probs.argmax(axis=1)
        conf = probs.max(axis=1)
        text, scores, last = [], [], 0
        for i, c in enumerate(best):
            if c != 0 and c != last and c < len(self._chars):
                text.append(self._chars[c])
                scores.append(float(conf[i]))
            last = c
        return "".join(text), (sum(scores) / len(scores) if scores else 0.0)


def _components(mask):
    """Each 8-connected group of True in ``mask``, as (rows, cols) arrays: runs per row,
    joined by a union-find, so a few thousand runs take milliseconds."""
    import numpy as np

    parent: list[int] = []

    def find(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    runs: list[tuple[int, int, int]] = []  # (row, start, end exclusive)
    prev: list[int] = []
    for r in range(mask.shape[0]):
        row = mask[r]
        if not row.any():
            prev = []
            continue
        d = np.diff(np.concatenate(([0], row.view(np.int8), [0])))
        starts, ends = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
        here = []
        for s, e in zip(starts.tolist(), ends.tolist(), strict=True):
            i = len(runs)
            runs.append((r, s, e))
            parent.append(i)
            for j in prev:
                _, ps, pe = runs[j]
                if ps <= e and pe >= s:  # touching, diagonals included
                    a, b = find(i), find(j)
                    if a != b:
                        parent[a] = b
            here.append(i)
        prev = here
    groups: dict[int, list[int]] = {}
    for i in range(len(runs)):
        groups.setdefault(find(i), []).append(i)
    for members in groups.values():
        ys = np.concatenate([np.full(runs[i][2] - runs[i][1], runs[i][0]) for i in members])
        xs = np.concatenate([np.arange(runs[i][1], runs[i][2]) for i in members])
        yield ys, xs
