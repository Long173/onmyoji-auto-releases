"""Noticing that a run has stopped getting anywhere, and saying so.

Every loop here can be defeated by a screen nobody has met yet, and until now
it did so in silence. Six weeks of one player's log held 19 spells where Realm
Raid recognised nothing, 18.5 hours in all and 2 h 44 min at the longest, and
one where it recognised everything and still clicked the same card 2,695 times
in 73 minutes. All of it was in the log file, and none of it reached anybody.

Those two look nothing alike from inside a loop: one matches no template, the
other matches the same one for ever. What they share is that nothing *moves on*,
so that is what is timed here. A loop says when something happened that only a
working run produces — a battle ended, a round was thrown — and when it is
waiting on purpose. Anything else lets the clock run.

Over the same log, 148 raid runs showed a battle 33,790 times and 99.9% of the
gaps between them were under 64 seconds, so minutes of nothing is not a slow
run.
"""
from __future__ import annotations

import logging
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, List, Optional, Set

import cv2
import numpy as np

from paths import LOG_DIR

logger = logging.getLogger(__name__)

WARN = "warn"
STOP = "stop"

# The most one pass may add to the clock. The longest real one is a parade
# round, about 100 seconds; anything past this is a machine that slept, and a
# laptop opened again in the morning should find its run still going.
MAX_PASS_SECONDS = 120.0

# Pictures of stuck screens, for whoever has to teach the loop that screen.
SHOT_DIR: Path = LOG_DIR / "ket"
SHOTS_KEPT = 20


class StalledError(RuntimeError):
    """Ends a run that got nowhere. The message is shown to the player."""


class StallWatch:
    """Time since a run last got somewhere. See the module docstring."""

    def __init__(self, warn_after: float, stop_after: float,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._warn_after = warn_after
        self._stop_after = stop_after
        self._clock = clock
        self._idle = 0.0
        self._last: Optional[float] = None
        self._warned = False
        self._held = False
        self._signs: Set[str] = set()
        self._signs_last_pass: Set[str] = set()

    def moved_on(self, sign: str) -> None:
        """Something happened that only a working run produces.

        Counted when it appears, not while it stays: a reward panel whose tap
        never lands says "battle over" on every pass, and that is a stall.
        """
        self._signs.add(sign)
        if sign not in self._signs_last_pass:
            self.restart()

    def restart(self) -> None:
        """Start over: the loop is fine, or is waiting on purpose."""
        self._idle = 0.0
        self._warned = False
        self._last = self._clock()

    def skip_time(self) -> None:
        """Leave out the time since the last pass, without starting over.

        For a pass that was not allowed to act: the player's mouse on the game,
        a pause, a window that could not be captured. Such a pass may not have
        looked at the screen either, so what was on it before still is.
        """
        self._last = self._clock()
        self._held = True

    def end_pass(self) -> Optional[str]:
        """:data:`WARN` once, :data:`STOP` past the limit, else ``None``."""
        now = self._clock()
        if self._last is not None:
            self._idle += min(now - self._last, MAX_PASS_SECONDS)
        self._last = now
        before = self._signs_last_pass if self._held else set()
        self._signs_last_pass, self._signs = self._signs | before, set()
        self._held = False
        if self._idle >= self._stop_after:
            return STOP
        if self._idle >= self._warn_after and not self._warned:
            self._warned = True
            return WARN
        return None


class PictureVariety:
    """Whether a game is still going round its screens, judged by looks alone.

    For the event clicker, which reads no screen and so cannot say what it is
    on. A recorded event showed nine clearly different pictures in 50 seconds;
    a standing screen shows one, and an account out of tickets bounces between
    two — the shop, and the screen behind it.
    """

    SIZE = (64, 36)
    # Mean grey levels apart, out of 255, before two pictures count as
    # different. A screen standing still measured 0.3 between looks.
    DIFFERENT = 8.0
    STANDING_PICTURES = 3

    def __init__(self) -> None:
        self._seen: List[np.ndarray] = []

    def is_moving(self, frame: Optional[np.ndarray]) -> bool:
        """True each time enough different pictures have gone by."""
        if frame is None:
            return False
        small = cv2.resize(cv2.cvtColor(frame[:, :, :3], cv2.COLOR_BGR2GRAY),
                           self.SIZE, interpolation=cv2.INTER_AREA
                           ).astype(np.float32)
        if any(float(np.abs(small - seen).mean()) < self.DIFFERENT
               for seen in self._seen):
            return False
        self._seen = self._seen + [small]
        if len(self._seen) <= self.STANDING_PICTURES:
            return False
        self._seen = []
        return True


def save_shot(frame: Optional[np.ndarray], who: str) -> Optional[Path]:
    """Keep a picture of the stuck screen. ``None`` when there is none to keep.

    Never raises: a full disk must not be what ends a run. Not on Android,
    where the folder is inside the app and nobody could open it.
    """
    if frame is None or hasattr(sys, "getandroidapilevel"):
        return None
    name = "%s_%s.png" % (datetime.now().strftime("%Y-%m-%d_%H%M%S_%f"),
                          re.sub(r"\W+", "", who))
    path = SHOT_DIR / name
    try:
        # imencode, not imwrite: cv2 cannot open a path with 陰陽師 in it.
        ok, data = cv2.imencode(".png", frame)
        if not ok:
            return None
        SHOT_DIR.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data.tobytes())
        for old in sorted(SHOT_DIR.glob("*.png"))[:-SHOTS_KEPT]:
            old.unlink()
    except (OSError, cv2.error):
        logger.warning("Could not keep a picture of the stuck screen",
                       exc_info=True)
        return path if path.is_file() else None
    logger.info("Stuck screen saved to %s", path)
    return path
