"""Reading the Realm Raid ticket counter on the chapter panel — is it 30/30?

A sibling of :mod:`ticket_counter`, which asks the opposite question about the
same counter on a different screen. That one decides whether the raid loop has
run *out* of tickets, from the raid screen, and only needs the leftmost digit.
This one decides whether the map farm should break off and go raiding, from the
chapter panel, and needs the whole numerator: the cost of being wrong is
asymmetric — a missed 30/30 wastes a lap, a false 30/30 abandons the map to raid
with no tickets.

So this does not score the counter, it *reads* it. Lit columns inside the plaque
separate into runs — for "0/30", four of them 8, 5, 8 and 8 px wide — and each
run is one glyph. Three independent things then have to hold before the answer is
"full", and the two values most easily confused with 30/30 fail at the first:

    0/30, 6/30      one glyph before the slash, not two — rejected on the count
    10/30, 20/30    two glyphs, but the first is not a "3"
    30/30           two glyphs, "3" then "0"

Every glyph comparison is against a template cut from this very counter, and the
numbers say the thresholds are not delicate. The "3" template, matched against
each digit that could appear (harvested from the gold and sushi counters in the
same bar, same font, same size):

    3   0.996      the same digit elsewhere on screen, in another string
    8   0.762      the closest impostor of any digit
    6   0.637
    2   0.630      the worst that can actually appear before the slash
    1   0.392

and the "0" template: 1.000 on a real zero, 0.746 on the closest impostor. The
counter tops out at 30, so a two-digit numerator can only be 10-29 or 30 and its
first glyph can only be 1, 2 or 3 — leaving a gap of 0.37 between a real "3" and
the worst thing that could be mistaken for one. :data:`GLYPH_THRESHOLD` sits in
the middle of it.

**The denominator is checked too, and that is not redundant.** The last three
glyphs must read "/30" or nothing is reported at all. It is a free assertion that
the box still holds what this module thinks it holds: if the bar moves, the
window is an odd size, or the panel is not really on screen, the read fails
loudly as :data:`UNREADABLE` instead of quietly answering "not full" forever.

**30/30 has been photographed since, and it found a bug the inference missed.**
The measurements above came from a counter reading 0/30, and the full case was
reasoned from them. The first real 30/30 (2026-10-06) read its digits exactly as
predicted — "3" 0.973/0.996, "0" 0.963/0.980 — and was still never called full:
the box's left edge cuts through the ticket icon, whose last columns became a
sixth glyph. Runs touching either edge of the box are now discarded; the capture
is in tests/fixtures/ticket and tests/test_raid_tickets_live.py reads it.
"""
from __future__ import annotations

import logging
from typing import List, Optional, Tuple

import cv2
import numpy as np

import game_client
import geometry
from paths import template

logger = logging.getLogger(__name__)

TPL_DIGIT_3 = template("Ticket", "digit3.png")
TPL_DIGIT_0 = template("Ticket", "digit0.png")
TPL_SLASH = template("Ticket", "slash.png")
# The same slash as an emulator draws it: 4 px wide against the PC client's 5,
# which scored 0.87 against the PC one — just under the threshold. A slash is
# either; see tests/test_raid_tickets_live.py.
TPL_SLASH_EMULATOR = template("Ticket", "slash_emulator.png")

# A column counts as lit above this. The glyphs are near-white on a near-black
# plaque, so anything from about 60 to 200 segments identically; 110 is the
# middle of that.
LIT = 110
# Runs narrower than this are edge fringing rather than glyphs. The slash, the
# narrowest real glyph, is 5 px.
MIN_GLYPH_WIDTH = 3
# Above this, two glyphs are the same character. See the module docstring for
# the measurements this sits between.
GLYPH_THRESHOLD = 0.9

# The tens digit of the Japanese client's counter stands against the ticket
# icon. See tens_beside_the_icon.
TENS_GAP = 6
DIGIT_PITCH = 11
# With the icon behind it a "3" scored 0.88 and 0.95 laid 11 and 12 px off the
# units digit, and every other digit at most 0.52.
TENS_THRESHOLD = 0.75

UNREADABLE = None

Run = Tuple[int, int]


def runs_of_lit_columns(band: np.ndarray, lit: int = LIT) -> List[Run]:
    """Split a strip into the column ranges that contain something."""
    on = band.max(axis=0) > lit
    found: List[Run] = []
    start: Optional[int] = None
    for index, value in enumerate(on):
        if value and start is None:
            start = index
        elif not value and start is not None:
            found.append((start, index))
            start = None
    if start is not None:
        found.append((start, len(on)))
    return [run for run in found if run[1] - run[0] >= MIN_GLYPH_WIDTH]


def looks_like(glyph: np.ndarray, template_image: np.ndarray) -> float:
    """How well one cut-out glyph matches a template of a known character.

    The glyph is padded before matching: a run's edges land a pixel either way
    depending on antialiasing, and without room to slide, a one-pixel offset
    reads as a different character.
    """
    pad = 4
    canvas = np.zeros(
        (glyph.shape[0] + 2 * pad, glyph.shape[1] + 2 * pad), dtype=glyph.dtype
    )
    canvas[pad:pad + glyph.shape[0], pad:pad + glyph.shape[1]] = glyph
    if canvas.shape[0] < template_image.shape[0] or canvas.shape[1] < template_image.shape[1]:
        return 0.0
    return float(
        cv2.minMaxLoc(cv2.matchTemplate(canvas, template_image, cv2.TM_CCOEFF_NORMED))[1]
    )


def tens_beside_the_icon(icon: Run, units: Run) -> Optional[Run]:
    """Where the tens digit is, if the icon's run has one joined to its end.

    Alone, the icon stops 8 px or more short of the units digit; with a digit
    in between, no more than TENS_GAP. Digits stand DIGIT_PITCH apart.
    """
    if units[0] - icon[1] > TENS_GAP:
        return None
    return max(0, units[0] - DIGIT_PITCH), icon[1]


class TicketReader:
    """Reads the counter. Built once so the templates are loaded once."""

    def __init__(self, control, client: str = game_client.GLOBAL) -> None:
        self._control = control
        self._client = client
        self._digit3 = self._load(TPL_DIGIT_3)
        self._digit0 = self._load(TPL_DIGIT_0)
        self._slashes = (self._load(TPL_SLASH), self._load(TPL_SLASH_EMULATOR))

    def _load(self, path: str) -> np.ndarray:
        path = game_client.localised(path, self._client)
        image = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_GRAYSCALE)
        if image is None:
            raise ValueError("Could not read the glyph template %s" % path)
        return image

    def is_full(self) -> Optional[bool]:
        """True on 30/30, False on any other reading, None if unreadable.

        The three answers are deliberately distinct. A caller that treats "could
        not read" as "not full" merely wastes a lap; one that treats it as
        "full" walks off to raid with no tickets.
        """
        frame = self._control.reference_shot(gray=True)
        return self.read_band(self._band(frame))

    @staticmethod
    def _band(frame: np.ndarray) -> np.ndarray:
        return geometry.cut(frame, geometry.RAID_TICKET_BOX)

    def read_band(self, band: np.ndarray) -> Optional[bool]:
        """The reading itself, given the strip of pixels. Separated for tests."""
        # A run touching either edge of the box is something the box cut in
        # half, not a glyph of the counter. The ticket icon ends at x=811 and
        # the box starts at 805, so its edge always lands here — and at a real
        # 30/30 it was read as a sixth glyph, which made the numerator three
        # glyphs long and the counter "not full" forever. See
        # tests/test_raid_tickets_live.py.
        runs = runs_of_lit_columns(band)
        glyphs = [run for run in runs
                  if run[0] > 0 and run[1] < band.shape[1]]
        # "N/30" is four glyphs at least, five when the numerator has two.
        if len(glyphs) < 4:
            logger.debug("Ticket counter: %d glyphs, too few to be N/30", len(glyphs))
            return UNREADABLE

        def cut(run: Run) -> np.ndarray:
            return band[:, run[0]:run[1]]

        # The denominator, as an assertion that this really is the counter.
        if not (
            looks_like(cut(glyphs[-1]), self._digit0) > GLYPH_THRESHOLD
            and looks_like(cut(glyphs[-2]), self._digit3) > GLYPH_THRESHOLD
            and max(looks_like(cut(glyphs[-3]), slash)
                    for slash in self._slashes) > GLYPH_THRESHOLD
        ):
            logger.debug("Ticket counter: the last three glyphs are not '/30'")
            return UNREADABLE

        numerator = glyphs[:-3]
        if (self._client != game_client.GLOBAL and len(numerator) == 1
                and runs[0][0] == 0):
            # The Japanese and Chinese digits are larger and reach the icon, so a
            # tens digit joins the icon's run and was dropped with it above.
            tens = tens_beside_the_icon(runs[0], numerator[0])
            if tens is not None:
                return bool(
                    looks_like(cut(tens), self._digit3) > TENS_THRESHOLD
                    and looks_like(cut(numerator[0]), self._digit0) > GLYPH_THRESHOLD
                )
        if len(numerator) != 2:
            # One glyph is 0-9; three would not be this counter at all.
            return False
        return bool(
            looks_like(cut(numerator[0]), self._digit3) > GLYPH_THRESHOLD
            and looks_like(cut(numerator[1]), self._digit0) > GLYPH_THRESHOLD
        )
