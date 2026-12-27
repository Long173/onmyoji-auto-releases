"""How a Demon Parade round spreads its beans.

A round starts with 250 beans, gains some from Got Beans fliers, and ends the
moment they run out; whatever is left when the parade is over is lost. Two ways
to waste them, both filmed on the Steam client:

* gone too soon — a boss came at 57 seconds to a purse of 30;
* kept too long — counted by throws alone, a round that had won beans back was
  held at 250 for a boss that was never seen, and ended with 150 unspent. Five
  of 19 rounds ended with 60 or more.

So the pace follows the number on screen: what is above the reserve is spread
over what is left of the parade.
"""
from __future__ import annotations

import logging
from typing import Optional

import parade_purse

logger = logging.getLogger(__name__)

FULL_PURSE = 250
# The game takes one throw in this time, however fast it is clicked: 104 throws
# in 101 seconds of clicking every 0.3 seconds. A click sooner than that is
# dropped, not kept, so throws paced any closer come out slower.
GAME_THROW_SECONDS = 0.97
# The last figure walks in some 48 to 64 seconds into the round, later under
# Freeze. By the earliest of it all but the reserve should be thrown.
PARADE_SECONDS = 46.0
# Kept until the boss has been on stage: it crosses in about seven seconds. No
# more than the seconds after the last figure can still throw.
BOSS_RESERVE_THROWS = 9
# Kept for the seconds between the last figure and Time's up.
END_RESERVE_THROWS = 8


class Purse:
    """The beans left: read off the screen, and counted where they cannot be."""

    def __init__(self, beans_per_throw: int) -> None:
        self._beans_per_throw = beans_per_throw
        self._last_throw = float("-inf")
        self.left = FULL_PURSE
        # Read off the screen, never counted: a miscount would end the round early.
        self.is_empty = False

    def look(self, frame) -> None:
        try:
            beans = parade_purse.beans_left(frame)
        except Exception:
            logger.debug("Could not read the beans left", exc_info=True)
            return
        if beans is not None:
            self.left = beans
            self.is_empty = beans == 0

    def is_ready(self, now: float) -> bool:
        """Whether the game would take a throw now, so soon after the last one."""
        return now - self._last_throw >= GAME_THROW_SECONDS

    def threw(self, now: float) -> None:
        """A click at the stage. Too soon after the last throw it was not one."""
        if not self.is_ready(now):
            return
        self._last_throw = now
        self.left = max(0, self.left - self._beans_per_throw)


def seconds_to_next(beans: int, beans_per_throw: int, elapsed: float, awaiting_boss: bool,
                    longest: float) -> Optional[float]:
    """The wait before another throw at the parade, or None to keep the beans."""
    reserve = BOSS_RESERVE_THROWS if awaiting_boss else END_RESERVE_THROWS
    spare = beans / beans_per_throw - reserve
    if spare <= 0:
        return None
    return min(longest, max(GAME_THROW_SECONDS, (PARADE_SECONDS - elapsed) / spare))
