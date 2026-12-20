"""The Demon Parade's stage, as a 16:9 screen would show it.

Everything else in the game keeps its size on a taller screen and only moves:
see ``geometry``. The parade's stage does not. It is a scene seen by a camera,
and at 16:10 that camera stands further back: the shikigami are drawn at four
fifths of the size, lower down, on a wider stretch of bridge. What the parade
knows — how much area a rare silhouette covers, how far a bean must lead, which
rows anyone walks on — was measured at 16:9.

So on a tall screen the stage is redrawn the way 16:9 shows it before any of
that is applied, and what comes out is taken back to the screen. At 16:9 a
view *is* the frame and nothing is touched.

On a screen wider than 16:9 the stage is taken to keep its height and show
more at the sides, as the interface does, so the view is the middle of the
frame at 16:9. Not yet seen in a real parade: the parade was closed while
wide screens were measured.

Only what stands on the stage goes through here. The labels over the fliers,
the "Picked" badge, the counter and the slider are interface: drawn at their
usual size and looked for on the frame itself.
"""
from __future__ import annotations

from typing import Tuple

import cv2
import numpy as np

import geometry

# Measured at 16:10 on the carpet the shikigami walk along, against the same
# carpet at 16:9: drawn at this scale about the middle of the screen, and what
# was at row 510 is at row 607. A shape between the two is taken part way.
FULL_EXTRA = 68.0
FULL_SCALE = 0.811
ROW_AT_16_9 = 510.0
ROW_AT_16_10 = 607.0
# Below this row of the view is no stage, only the hint and the slider, which a
# tall screen brings closer to the feet. Blanked, or the hint's dark box joins
# the silhouettes standing on it.
FLOOR_ROW = 532
FLOOR_COLOUR = 128


class Stage:
    """Between the stage as 16:9 shows it and the client's own pixels."""

    def __init__(self, layout: geometry.Geometry) -> None:
        self._layout = layout
        self._is_tall = layout.extra_height > 0
        self._is_wide = layout.extra_width > 0
        # How much a wide client shows on each side of a 16:9 middle, in its
        # own pixels, and the same in reference units.
        self._side = (layout.client_width
                      - _width_at_16_9(layout.client_height)) / 2
        self._side_reference = layout.extra_width / 2
        # Never past the shape it was measured on.
        part = min(1.0, layout.extra_height / FULL_EXTRA)
        self._scale = 1.0 - (1.0 - FULL_SCALE) * part
        self._middle = geometry.REFERENCE_CLIENT_SIZE[0] / 2
        self._row = ROW_AT_16_9 + (ROW_AT_16_10 - ROW_AT_16_9) * part

    def view(self, frame: np.ndarray) -> np.ndarray:
        """The frame itself, a wide one's middle, or a tall one's stage at the
        reference size."""
        if self._is_wide:
            height, width = frame.shape[:2]
            inner = _width_at_16_9(height)
            left = round((width - inner) / 2)
            return frame[:, left:left + round(inner)]
        if not self._is_tall:
            return frame
        size = geometry.template_size(frame.shape[1], frame.shape[0])
        if (frame.shape[1], frame.shape[0]) != size:
            frame = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
        x, y = self._from_view((0.0, 0.0))
        to_frame = np.float32([[self._scale, 0, x], [0, self._scale, y]])
        view = cv2.warpAffine(frame, to_frame, geometry.REFERENCE_CLIENT_SIZE,
                              flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
        view[FLOOR_ROW:] = FLOOR_COLOUR
        return view

    def on_screen(self, place: Tuple[float, float]) -> geometry.Point:
        """Where something seen in a view is, in client pixels."""
        if self._is_wide:
            return (round(place[0] + self._side), place[1])
        if not self._is_tall:
            return (place[0], place[1])
        return self._layout.point(self._from_view(place))

    def point(self, place: Tuple[float, float]) -> geometry.Point:
        """Where a place on the 16:9 stage, in reference units, is on screen."""
        return self._layout.point(self._from_view(place) if self._is_tall else place)

    def seen_at(self, place: Tuple[float, float]) -> Tuple[float, float]:
        """Where something found on the frame, in reference units, is in a view."""
        if self._is_wide:
            return (place[0] - self._side_reference, place[1])
        if not self._is_tall:
            return place
        return (self._middle + (place[0] - self._middle) / self._scale,
                ROW_AT_16_9 + (place[1] - self._row) / self._scale)

    def _from_view(self, place: Tuple[float, float]) -> Tuple[float, float]:
        return (self._middle + (place[0] - self._middle) * self._scale,
                self._row + (place[1] - ROW_AT_16_9) * self._scale)


def _width_at_16_9(height: float) -> float:
    """How wide a 16:9 picture of this height is."""
    ref_w, ref_h = geometry.REFERENCE_CLIENT_SIZE
    return height * ref_w / ref_h
