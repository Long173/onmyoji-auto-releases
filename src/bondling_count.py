"""Read how many of one Bondling are waiting, from the count under it on the map.

Each of the four creatures on a Bondling Fairyland map has a small mark under
it: "+" while none has been found, "×N" once N are waiting to be fought.

Read by segmenting rather than by matching the whole mark, for the reason the
raid ticket counter is: "×1" is a part of "×10". The mark is cut out of the
frame, its cream ink separated from everything else, and each glyph read on
its own:

* the ink is bright and nearly colourless, while the pill behind it is dark
  brown and the Ominous Land sky around it is pale tan. Otsu, which the ticket
  counter uses, put the split between the pill and the sky on that map and
  returned the whole pill as one blob. A fixed line on brightness *and*
  saturation keeps only the ink on both maps.
* "+" is one glyph of about 18x18, a third to a half of it inked. The "×" is
  about 7x7 and must come just before the digits. Digits are 3-9 wide and 12-13
  tall, so their height alone tells them from the other two.
* a digit is named by comparing a fixed window round its centre with stored
  windows cut from real marks (screenshots/Bondling/digits: "4.png", "4_b.png"
  ...). Glyphs 13 pixels tall render a little differently on each map and slot:
  a digit scored 0.92-1.00 against another sample of itself, but 5 against 6
  scored 0.86, 8 against 6 0.84 and 3 against 8 0.82. So a digit is named only
  when it is close to one of its samples *and* clearly closer than to any other
  digit's. A mark with a "×" whose digits are not named still says that at
  least one is waiting: :func:`shows_count`.

Anything else — a creature or the player's character walking over the mark, a
banner across it — reads as ``None``, never as a number.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Half the size of the patch cut round a mark's centre, reference pixels.
HALF_SIZE = (34, 14)

# What counts as ink.
INK_MIN_VALUE = 170
INK_MAX_SATURATION = 120
MIN_GLYPH_AREA = 6

# Glyph sizes, from the measurements in the module docstring.
PLUS_MIN_SIDE = 15
PLUS_MAX_SIDE = 24
PLUS_MAX_SKEW = 4         # pixels between its width and its height
PLUS_MAX_FILL = 0.6       # ink over its box: a cross fills 0.3-0.5 of it
TIMES_MIN_SIDE = 4
TIMES_MAX_SIDE = 9
TIMES_MAX_GAP = 12        # from the "×" to the first digit
DIGIT_MIN_HEIGHT = 10
DIGIT_MAX_HEIGHT = 16
DIGIT_MAX_WIDTH = 11

# The window compared, centred on a digit: the widest digit with a pixel to
# spare, and clear of its neighbour.
DIGIT_WINDOW = (10, 15)
# See the module docstring for the measurements behind both.
DIGIT_MIN_SCORE = 0.88
DIGIT_MIN_MARGIN = 0.06
# The game stops counting at 99.
MAX_COUNT = 99

# x, y, width, height, ink pixels
Glyph = Tuple[int, int, int, int, int]
# Stored digit windows: every sample of each digit.
Digits = Dict[int, List[np.ndarray]]


def ink(patch: np.ndarray) -> np.ndarray:
    """The cream ink of a mark, as a 0/1 mask."""
    hsv = cv2.cvtColor(patch, cv2.COLOR_BGR2HSV)
    return ((hsv[:, :, 2] >= INK_MIN_VALUE)
            & (hsv[:, :, 1] <= INK_MAX_SATURATION)).astype(np.uint8)


def glyphs(patch: np.ndarray) -> List[Glyph]:
    """Boxes of the ink's pieces, left to right."""
    count, _, stats, _ = cv2.connectedComponentsWithStats(ink(patch), 8)
    return sorted((int(x), int(y), int(w), int(h), int(area))
                  for x, y, w, h, area in stats[1:count]
                  if area >= MIN_GLYPH_AREA)


def is_plus(box: Glyph) -> bool:
    """A cross: square-ish, mostly empty. A pale creature over the mark is
    neither, and must not read as "none left"."""
    _, _, width, height, area = box
    return (PLUS_MIN_SIDE <= min(width, height)
            and max(width, height) <= PLUS_MAX_SIDE
            and abs(width - height) <= PLUS_MAX_SKEW
            and area <= PLUS_MAX_FILL * width * height)


def is_times(box: Glyph) -> bool:
    return (TIMES_MIN_SIDE <= box[2] <= TIMES_MAX_SIDE
            and TIMES_MIN_SIDE <= box[3] <= TIMES_MAX_SIDE)


def is_digit(box: Glyph) -> bool:
    return (DIGIT_MIN_HEIGHT <= box[3] <= DIGIT_MAX_HEIGHT
            and box[2] <= DIGIT_MAX_WIDTH)


def _led_by_times(boxes: List[Glyph], first: Glyph) -> bool:
    """A count is "×" then digits. Digit-sized scraps of a half-hidden "+"
    have no "×" before them, and are not a count."""
    return any(is_times(box) and 0 <= first[0] - (box[0] + box[2]) <= TIMES_MAX_GAP
               for box in boxes)


def digit_window(grey: np.ndarray, box: Glyph) -> Optional[np.ndarray]:
    """The fixed window round a digit's centre, or None at the patch's edge."""
    width, height = DIGIT_WINDOW
    left = box[0] + box[2] // 2 - width // 2
    top = box[1] + box[3] // 2 - height // 2
    if left < 0 or top < 0:
        return None
    window = grey[top:top + height, left:left + width]
    return window if window.shape == (height, width) else None


def name_digit(window: np.ndarray, digits: Digits) -> Optional[int]:
    """The digit the window is, when it is plainly that one and no other."""
    scores = sorted(
        ((max(float(cv2.matchTemplate(window, sample,
                                      cv2.TM_CCOEFF_NORMED)[0][0])
              for sample in samples), value)
         for value, samples in digits.items() if samples),
        reverse=True)
    if not scores or scores[0][0] < DIGIT_MIN_SCORE:
        return None
    if len(scores) > 1 and scores[0][0] - scores[1][0] < DIGIT_MIN_MARGIN:
        return None
    return scores[0][1]


def _count_digits(patch: Optional[np.ndarray]) -> Optional[List[Glyph]]:
    """The digit glyphs of a "×N" mark, or None when the patch is not one."""
    if patch is None or patch.size == 0:
        return None
    boxes = glyphs(patch)
    if any(is_plus(box) for box in boxes):
        return None
    found = [box for box in boxes if is_digit(box)]
    if not found or not _led_by_times(boxes, found[0]):
        return None
    return found


def shows_plus(patch: Optional[np.ndarray]) -> bool:
    if patch is None or patch.size == 0:
        return False
    return any(is_plus(box) for box in glyphs(patch))


def shows_count(patch: Optional[np.ndarray]) -> bool:
    """A "×N" mark, read or not: at least one is waiting."""
    return _count_digits(patch) is not None


def read(patch: Optional[np.ndarray], digits: Digits) -> Optional[int]:
    """0 for "+", N for "×N", None when the mark cannot be read."""
    if shows_plus(patch):
        return 0
    found = _count_digits(patch)
    if not found or not digits:
        return None
    grey = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY)
    value = 0
    for box in found:
        window = digit_window(grey, box)
        digit = None if window is None else name_digit(window, digits)
        if digit is None:
            logger.debug("Unreadable digit at %s in a Bondling count", box)
            return None
        value = value * 10 + digit
    return value if 1 <= value <= MAX_COUNT else None


def load_digits(folder: Path) -> Digits:
    """Every stored digit window, by value: "4.png", "4_b.png"... A digit
    with no sample is left out, and is never named."""
    stored: Digits = {}
    for path in sorted(Path(folder).glob("*.png")):
        name = path.stem.split("_")[0]
        if not (len(name) == 1 and name.isdigit()):
            continue
        image = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8),
                             cv2.IMREAD_GRAYSCALE)
        if image is not None and image.shape == DIGIT_WINDOW[::-1]:
            stored = {**stored, int(name): stored.get(int(name), []) + [image]}
    return stored
