"""Boss candidates already known to be common, so the pick can pass them over.

The three on the pick screen are lit up one by one (see :mod:`parade_rare`) and
compared with shikigami known to be N, R or SR. Knowing the commons is what
helps, not knowing the rares: the commons are one modest crowd that keeps coming
round, while an SSR/SP is seldom offered twice.

They are compared by **colour**, the upper and the lower half apart, and not
pixel by pixel. A shikigami stands at another angle in each of the three columns
and does not match its own picture from the next one, but it wears the same
colours in all of them. Over 189 line-ups labelled on the Steam client, each
candidate looked up among those of the other line-ups:

* pixel by pixel, 58% of the commons were known; by colour, 97%;
* the SSR/SP came to at most 0.84 against any common, where half of the commons
  passed 0.99;
* of the 22 line-ups that held an SSR/SP, picking the biggest found it in 15,
  passing over the commons known pixel by pixel in 17, by colour in all 22 (21
  with the threshold a little to either side).

Two sources are read:

* ``screenshots/DemonParade/common.npz``, shipped, built by
  ``tools/pack_parade_commons.py`` from candidates a player looked through;
* ``cache/parade-common``, which the loop fills: a round won on the boss shows
  its rarity on the result scroll, beside its "Pick" mark.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable, Optional

import cv2
import numpy as np

import parade_rare
import paths

logger = logging.getLogger(__name__)

HUE_BINS, SATURATION_BINS, VALUE_BINS = 18, 4, 3
HALVES = 2
MARK_LENGTH = HUE_BINS * SATURATION_BINS * VALUE_BINS * HALVES
# Below this a pixel is the blacked-out ground around the figure.
BACKGROUND_LEVEL = 12
MATCH_ACCURACY = 0.88
COMMON_RANKS = ("N", "R", "SR")


def packed_path() -> Path:
    return Path(paths.template("DemonParade", "common.npz"))


def learned_dir() -> Path:
    """Read late, so tests can move it."""
    return paths.CACHE_DIR / "parade-common"


def mark(image: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """A lit figure's colours as a unit vector; two of them compare by dot product."""
    figure = image * (mask > 0)[..., None].astype(np.uint8)
    hsv = cv2.cvtColor(figure, cv2.COLOR_BGR2HSV)
    inside = (figure.max(axis=2) > BACKGROUND_LEVEL).astype(np.uint8)
    height = figure.shape[0]
    parts = []
    for half in range(HALVES):
        rows = slice(height * half // HALVES, height * (half + 1) // HALVES)
        histogram = cv2.calcHist(
            [hsv[rows]], [0, 1, 2], inside[rows],
            [HUE_BINS, SATURATION_BINS, VALUE_BINS], [0, 180, 0, 256, 0, 256]).ravel()
        # The root of a share: a patch of one flat colour does not drown the rest.
        parts.append(np.sqrt(histogram / max(1.0, float(histogram.sum()))))
    return (np.concatenate(parts) / np.sqrt(HALVES)).astype(np.float32)


def of_candidate(lit_frame: np.ndarray, candidate) -> np.ndarray:
    """The lit candidate's colours, ready to look up."""
    picture, _, _ = parade_rare.cut(lit_frame, candidate)
    return mark(picture[..., :3], (picture[..., 3] > 127).astype(np.uint8))


def _stack(marks: Iterable[np.ndarray]) -> np.ndarray:
    marks = list(marks)
    return np.stack(marks) if marks else np.zeros((0, MARK_LENGTH), np.float32)


def pack(marks: Iterable[np.ndarray], target: Path) -> None:
    np.savez_compressed(str(target), marks=_stack(marks).astype(np.float16))


def read_packed(path: Path) -> np.ndarray:
    if not path.is_file():
        return _stack(())
    try:
        with np.load(str(path), allow_pickle=False) as bundle:
            marks = bundle["marks"].astype(np.float32)
    except Exception:
        logger.warning("Could not read %s", path, exc_info=True)
        return _stack(())
    if marks.ndim != 2 or marks.shape[1] != MARK_LENGTH:
        logger.warning("%s holds something else than colour marks", path)
        return _stack(())
    return marks


def _learned(folder: Path) -> np.ndarray:
    if not folder.is_dir():
        return _stack(())
    samples = (parade_rare.read_sample(path) for path in sorted(folder.glob("*.png")))
    return _stack(mark(s.image, s.mask) for s in samples if s is not None)


_cache: Optional[np.ndarray] = None


def library() -> np.ndarray:
    """Every common shikigami known, one mark a row, read once per run."""
    global _cache
    if _cache is None:
        shipped, learned = read_packed(packed_path()), _learned(learned_dir())
        _cache = np.concatenate([shipped, learned])
        logger.info("Common boss library: %d shipped, %d learned here",
                    len(shipped), len(learned))
    return _cache


def reload_library() -> None:
    global _cache
    _cache = None


def likeness(seen: np.ndarray, marks: Optional[np.ndarray] = None) -> float:
    """How close the nearest known common comes. 0 to 1."""
    marks = library() if marks is None else marks
    return float((marks @ seen).max()) if len(marks) else 0.0


def is_known(seen: np.ndarray, marks: Optional[np.ndarray] = None) -> bool:
    """Whether this candidate is a shikigami known to be common."""
    return likeness(seen, marks) >= MATCH_ACCURACY


def learn(lit_frame: np.ndarray, candidate) -> bool:
    """Remember a candidate the result scroll showed to be common."""
    global _cache
    seen = of_candidate(lit_frame, candidate)
    if is_known(seen):
        return False
    parade_rare.save(lit_frame, candidate, folder=learned_dir())
    _cache = np.concatenate([library(), seen[None]])
    return True
