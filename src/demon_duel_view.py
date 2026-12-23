"""One frame of a Demon Duel match, cut up as the reader wants it.

:mod:`demon_duel_screen` measures everything on a 1122x633 picture. On a phone
or a tablet the screen is a wider or a taller one, and each part of it keeps to
an edge of its own: the coin bag to the bottom right, the hand to the bottom
middle, the clock to the top. So there is no single picture to read, but one for
every part, in which that part lies where it lies on a PC.

The board is not drawn with the rest but seen through the game's camera, which
always fits the height: on a tall screen everything on it is larger, about the
middle, and its sides are cut off. The bridge of the Demon Parade round is seen
through another camera, which stands further back there.
"""

from __future__ import annotations

from functools import cached_property
from typing import Tuple

import cv2
import numpy as np

from geometry import REFERENCE_CLIENT_SIZE, Geometry, Point

LEFT, MIDDLE, RIGHT = 0.0, 0.5, 1.0             # across
TOP, CENTRE, BOTTOM = 0.0, 0.5, 1.0             # down
# Measured at 16:10 against the same bridge at 16:9: its scale, and the railing's
# row on each. A shape between the two is taken part way.
BRIDGE_EXTRA, BRIDGE_SCALE, BRIDGE_ROWS = 68.0, 0.94, (320.0, 412.0)


class View:
    """Pictures are cut as they are asked for: a pass seldom needs them all."""

    def __init__(self, frame: np.ndarray, geometry: Geometry) -> None:
        self._frame = frame                     # already at the templates' scale
        self._geometry = geometry

    def _cut(self, across: float, down: float) -> np.ndarray:
        width, height = REFERENCE_CLIENT_SIZE
        left = round(across * self._geometry.extra_width)
        top = round(down * self._geometry.extra_height)
        return self._frame[top:top + height, left:left + width]

    @property
    def page(self) -> np.ndarray:
        """The clock and the banners under it, and My Presets."""
        return self._cut(MIDDLE, TOP)

    @property
    def lobby(self) -> np.ndarray:
        return self._cut(MIDDLE, BOTTOM)

    @property
    def hand(self) -> np.ndarray:
        return self._cut(MIDDLE, BOTTOM)

    @property
    def level(self) -> np.ndarray:
        return self._cut(LEFT, BOTTOM)

    @property
    def bag(self) -> np.ndarray:
        return self._cut(RIGHT, BOTTOM)

    @property
    def shop(self) -> np.ndarray:
        return self._cut(RIGHT, TOP)

    @property
    def panel(self) -> np.ndarray:
        """A tapped card's."""
        return self._cut(RIGHT, TOP)

    @property
    def players(self) -> np.ndarray:
        return self._cut(RIGHT, CENTRE)

    @cached_property
    def scene(self) -> np.ndarray:
        """The board."""
        if not self._geometry.extra_height:
            return self._cut(MIDDLE, TOP)
        width, height = REFERENCE_CLIENT_SIZE
        seen = self._frame.shape[0] / height
        smaller = cv2.resize(self._frame, (round(self._frame.shape[1] / seen), height),
                             interpolation=cv2.INTER_AREA)
        # What a tall screen cuts off is left black: nothing there is ever read.
        side = width - smaller.shape[1]
        return cv2.copyMakeBorder(smaller, 0, 0, side // 2, side - side // 2,
                                  cv2.BORDER_CONSTANT)

    @property
    def bridge(self) -> np.ndarray:
        """The Demon Parade round's."""
        if not self._geometry.extra_height:
            return self._cut(MIDDLE, TOP)
        scale, left, top = _bridge_place(self._geometry)
        return cv2.warpAffine(self._frame, np.float32([[scale, 0, left], [0, scale, top]]),
                              REFERENCE_CLIENT_SIZE,
                              flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)


def _bridge_place(geometry: Geometry) -> Tuple[float, float, float]:
    """The bridge's scale on a tall screen, and where its corner is."""
    part = min(1.0, geometry.extra_height / BRIDGE_EXTRA)
    scale = 1 - (1 - BRIDGE_SCALE) * part
    row = BRIDGE_ROWS[0] + (BRIDGE_ROWS[1] - BRIDGE_ROWS[0]) * part
    return scale, REFERENCE_CLIENT_SIZE[0] / 2 * (1 - scale), row - BRIDGE_ROWS[0] * scale


def bridge_point(geometry: Geometry, where: Point) -> Point:
    """Where a place on the bridge is on this screen."""
    if not geometry.extra_height:
        return geometry.point(where)
    scale, left, top = _bridge_place(geometry)
    return geometry.found((where[0] * scale + left, where[1] * scale + top))


def scene_point(geometry: Geometry, where: Point) -> Point:
    """Where a place on the board is on this screen."""
    width, height = REFERENCE_CLIENT_SIZE
    scale = geometry.client_height / height
    if not (geometry.extra_width or geometry.extra_height):
        return geometry.point(where)
    return (round(geometry.client_width / 2 + (where[0] - width / 2) * scale),
            round(where[1] * scale))


def page_place(geometry: Geometry, found: Point) -> Point:
    """A place found on this screen, as it lies in :attr:`View.page`."""
    across, down = geometry.scale
    return (round(found[0] / across - MIDDLE * geometry.extra_width),
            round(found[1] / down))
