"""Inviting a friend before each Demon Parade round, so somebody throws beans too.

The game's own words: friends help throw beans, inviting them raises the hit rate
and the shards, they get a few shards by mail, and each player can be invited
three times a day. Nobody has to accept.

Seen live on the Steam client:

* a "+" ring at the bottom left of the entry screen opens a panel of two tabs,
  Friends and Guildmates, and tapping a card puts that player in the ring's place;
* the ring is empty again after every round, and the panel opens at the top of
  its list;
* a player invited three times is moved to the end of the list and greyed out, but
  not always at once: they were also seen still in their place and in colour, and
  tapping them only said so in a line over the first row, the panel staying open.

So the cards are gone through in order, and one is kept for as long as it fills the
ring. A tap that does not fill it means that player is used up, and the next card is
tried. Somebody leaving their place moves everybody after them up, past the card
being tapped, so a tab is gone through again until nobody in it can be invited.

The panel is known by its magnifier and the ring by its "+". Neither has a word
on it, so they are the same picture on every server's client.
"""
from __future__ import annotations

import logging
import time
from typing import Callable

import cv2
import numpy as np

import geometry
from game_control import GameControl
from paths import template

logger = logging.getLogger(__name__)

# 1.00 where they are, against 0.72 with a friend in the ring, 0.50 anywhere else.
TPL_PLUS = template("DemonParade", "invitePlus.png")
TPL_PANEL = template("DemonParade", "invitePanel.png")
ACCURACY = 0.85

# From the magnifier to the tabs and to the cards, in reference pixels.
TABS = (("Friends", (-443, -6)), ("Guildmates", (-353, -6)))
# Three rows to a page: four fit in the list, but only at some places are all whole.
CARDS = tuple((-344 + 237 * column, 74 * row) for row in range(3) for column in range(2))
# A strip down the list, where the edges of the cards are its darkest lines, and
# how far apart those are. The list slides on by itself after a drag, 8 to 23 px
# measured, so where its rows came to rest is read, not reckoned.
STRIP = ((-315, 56), (-243, 363))
ROW_PITCH = 74
CARD_HEIGHT = 62
# The middle of a card's portrait, from the middle of the card, and half its size.
# Grey levels there spread by 45 and more, against under 10 on the bare panel.
PORTRAIT = (-90, 0)
PORTRAIT_HALF = (16, 18)
CARD_SPREAD = 20.0
# How far apart the three colours of a pixel are there: 28 and more, 10 and less
# on a player greyed out. They come last, so two together are the end of the list;
# one alone may be a grey picture.
GREY_DIFFERENCE = 18.0
GREYS_AT_THE_END = 2
# One page of the list is dragged past, slowly for it not to slide far: 205 px and
# the slide are the three rows.
SCROLL = ((-225, 333), (-225, 128))
SCROLL_STEPS = 30
# The rows looked at to see whether the list moved. Not the first one: the line
# saying somebody is used up covers it, and comes and goes by itself.
LIST_AREA = ((-440, 130), (0, 340))
MOVED_DIFFERENCE = 8.0
# Each page costs 2 s, and every round starts from the top again. Those used up
# leave the list, so the rest come up to these pages by themselves.
MOST_PAGES = 8

PANEL_SETTLE_SECONDS = 1.5
TAB_SETTLE_SECONDS = 0.8
CARD_SETTLE_SECONDS = 1.2
SCROLL_SETTLE_SECONDS = 0.8
# Players tapped for nothing before a round is played alone, at about 1.5 s each.
# The next round goes on from there.
MOST_REFUSALS = 16
# Taps on the ring that may go nowhere before the round is played alone.
ATTEMPTS = 2
# Everybody can be invited again the next day, and a run may well last until then.
REST_SECONDS = 3600.0


class FriendInviter:
    """Fills the invite ring on the entry screen, one step to a look."""

    def __init__(self, control: GameControl, place: geometry.Geometry,
                 sleep: Callable[[float], None],
                 is_held: Callable[[], bool] = lambda: False) -> None:
        self._control = control
        self._geometry = place
        self._sleep = sleep
        self._is_held = is_held       # stopped or paused
        self._opened = 0
        self._rest_until = float("-inf")
        self.invited = 0
        self._start_over()

    def _start_over(self) -> None:
        self._tab = self._page = self._card = 0       # whose turn it is
        self._shown = None            # the page the open panel shows, once it is known
        self._first_row = 0           # the middle of that page's first whole row
        self._is_at_end = False       # the list goes no further than that page
        self._greys = 0
        self._is_stale = False        # the panel has to be opened again, at the top
        self._is_tapped = False       # that card was tapped, and is to be judged
        self._refusals = 0
        self._is_alone = False        # this round is played without anybody
        self._has_invited = False     # this time through the tab got somebody

    def is_done(self) -> bool:
        """Whether the round can be entered; otherwise one thing was just done.

        One thing to a look, so that whatever else can come up is seen in between:
        a Wanted Quest invite over the panel, the panel gone, Stop, Pause.
        """
        is_resting = time.monotonic() < self._rest_until
        panel = self._control.find(TPL_PANEL, threshold=ACCURACY)
        if panel is not None:
            self._opened = 0
            if is_resting or self._is_alone or self._is_stale:
                self._close()
            else:
                self._work_through(panel)
            return False

        self._shown, self._is_stale = None, False
        if is_resting:
            return True
        ring = self._control.find(TPL_PLUS, threshold=ACCURACY)
        if ring is None:
            self._ring_is_filled()
            return True
        if self._is_alone:
            self._is_alone, self._refusals = False, 0
            return True
        if self._opened >= ATTEMPTS:
            logger.warning("The invite panel does not open; playing alone")
            self._rest()
            return True
        if self._control.click(ring):
            self._opened += 1
        self._sleep(PANEL_SETTLE_SECONDS)
        return False

    def _ring_is_filled(self) -> None:
        if self._is_tapped:
            self.invited += 1
            self._has_invited = True
            logger.info("Invited a player from %s, card %d (%d so far)", TABS[self._tab][0],
                        self._page * len(CARDS) + self._card + 1, self.invited)
        self._is_tapped = False
        self._opened = self._refusals = 0

    def _work_through(self, panel: geometry.Point) -> None:
        """One step towards tapping the card whose turn it is."""
        if self._shown is None:
            # It opens on whichever tab was looked at last.
            if self._control.click(self._from(panel, TABS[self._tab][1])):
                self._shown, self._is_at_end, self._greys = 0, False, 0
            self._sleep(TAB_SETTLE_SECONDS)
            self._first_row = self._find_first_row(panel)
            return
        if self._is_tapped:
            self._is_tapped = False
            self._next_card()
            self._refusals += 1
            if self._refusals >= MOST_REFUSALS:
                logger.info("%d players in a row are used up; playing this round alone",
                            self._refusals)
                self._is_alone = True
                return
        if self._shown < self._page:
            self._turn_page(panel)
            return
        portrait = self._portrait(panel)
        if portrait.std() <= CARD_SPREAD:
            self._end_of_tab()
        elif np.ptp(portrait, axis=2).mean() < GREY_DIFFERENCE:
            self._greys += 1
            if self._greys >= GREYS_AT_THE_END:
                self._end_of_tab()
            else:
                self._next_card()
        # An invitation cannot be taken back, and there are three a day.
        elif not self._is_held():
            self._is_tapped = self._control.click(self._from(panel, self._card_place()))
            self._sleep(CARD_SETTLE_SECONDS)

    def _next_card(self) -> None:
        self._card += 1
        if self._card == len(CARDS):
            self._page, self._card = self._page + 1, 0

    def _turn_page(self, panel: geometry.Point) -> None:
        if self._is_at_end or self._page >= MOST_PAGES:
            self._end_of_tab()
            return
        before = self._look(panel, LIST_AREA)
        # Held back for the player's cursor, or stopped: that is no sign of the end.
        if self._is_held() or not self._control.drag(
                *(self._from(panel, end) for end in SCROLL), steps=SCROLL_STEPS):
            self._is_stale = True
            return
        self._sleep(SCROLL_SETTLE_SECONDS)
        self._shown += 1
        if float(np.abs(self._look(panel, LIST_AREA) - before).mean()) > MOVED_DIFFERENCE:
            self._first_row = self._find_first_row(panel)
            return
        # The last page may show a fourth row under the three.
        self._is_at_end = True
        self._first_row += ROW_PITCH
        self._card = max(self._card, len(CARDS) - 2)

    def _end_of_tab(self) -> None:
        """The same tab again if it still got somebody, the other one, or a rest."""
        self._page = self._card = 0
        self._is_stale = True
        if self._has_invited:
            self._has_invited = False
            return
        logger.info("Nobody left to invite in %s", TABS[self._tab][0])
        self._tab += 1
        if self._tab == len(TABS):
            self._rest()

    def _card_place(self) -> geometry.Point:
        across, down = CARDS[self._card]
        return across, down + self._first_row

    def _portrait(self, panel: geometry.Point) -> np.ndarray:
        across, down = (sum(pair) for pair in zip(self._card_place(), PORTRAIT))
        half_width, half_height = PORTRAIT_HALF
        # Under the badge with the level, which is brown on every card.
        return self._look(panel, ((across - half_width, down - half_height + 6),
                                  (across + half_width, down + half_height)), gray=False)

    def _find_first_row(self, panel: geometry.Point) -> int:
        (left, top), (right, bottom) = STRIP
        strip = cv2.resize(self._look(panel, STRIP), (right - left, bottom - top))
        lines = strip.mean(axis=1)
        shades = [lines[start::ROW_PITCH].mean() + lines[start + CARD_HEIGHT::ROW_PITCH].mean()
                  for start in range(ROW_PITCH)]
        return top + int(np.argmin(shades)) + CARD_HEIGHT // 2

    def _look(self, panel: geometry.Point, area, gray: bool = True) -> np.ndarray:
        (left, top), (right, bottom) = (self._from(panel, corner) for corner in area)
        return self._control.full_shot(gray=gray)[top:bottom, left:right].astype(np.float32)

    def _rest(self) -> None:
        logger.info("No invitations for the next %d minutes", REST_SECONDS / 60)
        self._rest_until = time.monotonic() + REST_SECONDS
        self._opened = 0
        self._start_over()

    def _close(self) -> None:
        self._control.click(self._geometry.point(geometry.PARADE_DISMISS))
        self._sleep(TAB_SETTLE_SECONDS)

    def _from(self, panel: geometry.Point, offset: geometry.Point) -> geometry.Point:
        across, down = self._geometry.found(offset)
        return panel[0] + across, panel[1] + down
