"""Reading how many beans are left in a Demon Parade round.

The number stands at the bottom left, right after an icon of three gold beans.
It tells what no template says: whether a throw left the hand, whether a hit on
Got Beans paid, and when there is nothing left to throw.

A wrong number is worse than none — a loop that believes 0 stops throwing, one
that believes 200 throws at nothing — so every step here may answer ``None``:

* the icon is found first, and the digits are looked for from where it is. No
  icon, no round. It also makes the reading independent of which edge the pair
  keeps to on a wide screen, which nobody has seen yet;
* the digits are cream and everything behind them is darker, the frost of
  Freeze included, so only what is bright enough to be ink is compared. Frosted
  and plain frames then look the same and need one set of digits;
* digits are all one width and the number is centred on one spot, so there are
  exactly three layouts — one, two or three digits — and each digit has its
  place. A layout stands only if every place holds a clear digit **and** no ink
  is left over outside them, which is what keeps "200" from being read as the
  "0" in its middle;
* beans are spent by 5 or by 10, so a number that is not a multiple of 5 was
  misread.

The digits under ``screenshots/DemonParade/purse`` are averages of many frames
of the Steam client, plain and frosted, already reduced to ink. They are kept
at twice the reference size: a stroke is two pixels wide, and on a client a few
pixels out it falls half a pixel off, which at that size cost most of the score.

The Japanese client draws the number in another typeface. Its 0, 1 and 4 are
close enough to be read, and right, but most of its numbers come out ``None``.
"""
from __future__ import annotations

from functools import lru_cache
from typing import List, Optional, Tuple

import cv2
import numpy as np

import geometry
from game_control import read_image
from paths import template

# A plain frame scores 0.95 and up. Frost and the blossom of a tall screen show
# in the icon's corners and take it to 0.79. The digits are the real test: of
# 4853 other screens, none that was not a round led to a number.
ICON_ACCURACY = 0.7
# Where to look for the icon: a few pixels around it, standing on the bottom.
# It does not say which side it keeps to, so on a wide screen it grows to cover
# both the left edge and the middle.
ICON_REGION: geometry.Region = geometry.bottom(((56, 559), (107, 600)))

# The strip the digits stand in, from the icon's top left corner.
STRIP_OFFSET = (41, 3)
STRIP_SIZE = (50, 28)
# How much the strip is enlarged before the digits are compared.
DETAIL = 2
# Darker than the first is background, brighter than the second is ink. Frost
# behind the digits seldom passes 120; the digits are about 230.
INK_VALUES = (120, 230)

# The digits' own width, how far apart they are set, and the middle of the
# number, in the strip — in reference pixels, like everything but the digits.
DIGIT_WIDTH = 13
DIGIT_PITCH = 14
NUMBER_MIDDLE = 22.5
MOST_DIGITS = 3
# How far a digit may sit from its place: the icon is found to a pixel, and a
# scaled frame is a pixel out by itself.
MAX_SHIFT = 2
# Over 124 frames, four of each number, at eight other client sizes, the right
# digit never scored under 0.90 nor led by less than 0.12.
DIGIT_ACCURACY = 0.8
# How far ahead of the runner-up a digit must be.
DIGIT_MARGIN = 0.07
# Ink allowed outside the digits, as a share of all the ink there is.
MAX_STRAY_INK = 0.1

BEANS_STEP = 5
# The most seen is about 330: 250 to start with, and what Got Beans adds.
MAX_BEANS = 500


@lru_cache(maxsize=None)
def _icon() -> np.ndarray:
    return read_image(template("DemonParade", "purse", "icon.png"))


@lru_cache(maxsize=None)
def _digits() -> Tuple[np.ndarray, ...]:
    """The ten digits as ink, in order."""
    return tuple(
        read_image(template("DemonParade", "purse", "%d.png" % digit),
                   cv2.IMREAD_GRAYSCALE).astype(np.float32) / 255.0
        for digit in range(10))


def _corner(frame: np.ndarray) -> Optional[np.ndarray]:
    """The stretch holding the icon and the number, at template scale.

    Cut before it is scaled: scaling a whole emulator frame costs more than
    everything else here together.
    """
    height, width = frame.shape[:2]
    layout = geometry.Geometry(width, height)
    (x1, y1), (x2, y2) = layout.region(ICON_REGION)
    scale_x, scale_y = layout.scale
    x2 += round((STRIP_OFFSET[0] + STRIP_SIZE[0]) * scale_x)
    corner = frame[max(0, y1):y2, max(0, x1):x2]
    if corner.shape[0] < y2 - y1 or corner.shape[1] < x2 - x1:
        return None
    size = (round((x2 - x1) / scale_x), round((y2 - y1) / scale_y))
    if size == (corner.shape[1], corner.shape[0]):
        return corner
    # INTER_AREA is for shrinking; enlarging with it gives blocks, not strokes.
    shrinks = size[0] < corner.shape[1]
    return cv2.resize(corner, size,
                      interpolation=cv2.INTER_AREA if shrinks else cv2.INTER_CUBIC)


def _strip(corner: np.ndarray) -> Optional[np.ndarray]:
    """The pixels the number stands in, placed by the icon — or None without one."""
    reach = corner[:, :corner.shape[1] - STRIP_OFFSET[0] - STRIP_SIZE[0]]
    icon = _icon()
    if reach.shape[0] < icon.shape[0] or reach.shape[1] < icon.shape[1]:
        return None
    scores = cv2.matchTemplate(reach, icon, cv2.TM_CCOEFF_NORMED)
    _, score, _, (x, y) = cv2.minMaxLoc(scores)
    if score < ICON_ACCURACY:
        return None
    x, y = x + STRIP_OFFSET[0], y + STRIP_OFFSET[1]
    strip = corner[y:y + STRIP_SIZE[1], x:x + STRIP_SIZE[0]]
    return strip if strip.shape[:2] == STRIP_SIZE[::-1] else None


def _ink(strip: np.ndarray) -> np.ndarray:
    """How much each pixel is digit rather than what is behind it, 0 to 1.

    The darkest channel, not the brightness: cream is bright in all three,
    while gold, sakura and the red ribbon are not.
    """
    dark, bright = INK_VALUES
    detailed = cv2.resize(strip, None, fx=DETAIL, fy=DETAIL,
                          interpolation=cv2.INTER_CUBIC)
    value = detailed.min(axis=2).astype(np.float32)
    return np.clip((value - dark) / (bright - dark), 0.0, 1.0)


def _scores(ink: np.ndarray) -> np.ndarray:
    """How well each digit fits with its left edge at each x: digits by columns."""
    return np.stack([
        cv2.matchTemplate(ink, digit, cv2.TM_CCOEFF_NORMED).max(axis=0)
        for digit in _digits()])


def _places(count: int) -> List[int]:
    """The left edge of each digit of a number that long."""
    first = NUMBER_MIDDLE - count * DIGIT_PITCH / 2
    return [round(first + index * DIGIT_PITCH) for index in range(count)]


def _digit_at(scores: np.ndarray, x: int) -> Optional[int]:
    """The one digit that clearly stands here, or None."""
    start, stop = max(0, x - MAX_SHIFT) * DETAIL, (x + MAX_SHIFT) * DETAIL + 1
    near = scores[:, start:stop].max(axis=1)
    second, best = np.argsort(near)[-2:]
    if near[best] < DIGIT_ACCURACY or near[best] - near[second] < DIGIT_MARGIN:
        return None
    return int(best)


def _read_as(ink: np.ndarray, scores: np.ndarray, count: int) -> Optional[int]:
    """The number, if it is one of ``count`` digits and nothing else is there."""
    places = _places(count)
    total = float(ink.sum())
    start = max(0, places[0] - MAX_SHIFT) * DETAIL
    stop = (places[-1] + DIGIT_WIDTH + MAX_SHIFT) * DETAIL
    if total - float(ink[:, start:stop].sum()) > MAX_STRAY_INK * total:
        return None
    digits = [_digit_at(scores, x) for x in places]
    if None in digits:
        return None
    value = int("".join(map(str, digits)))
    return value if _is_possible(value, count) else None


def _is_possible(value: int, count: int) -> bool:
    return (value % BEANS_STEP == 0 and value <= MAX_BEANS
            and len(str(value)) == count)


def beans_left(frame: np.ndarray) -> Optional[int]:
    """How many beans are left to throw, or None when it cannot be told.

    Takes a frame of any size the game is drawn at.
    """
    corner = _corner(frame)
    strip = None if corner is None else _strip(corner)
    if strip is None:
        return None
    ink = _ink(strip)
    scores = _scores(ink)
    readings = [_read_as(ink, scores, count) for count in range(1, MOST_DIGITS + 1)]
    found = [value for value in readings if value is not None]
    return found[0] if len(found) == 1 else None
