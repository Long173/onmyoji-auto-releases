"""The Demon Duel loop: match after match of the game's eight-player board game.

The player puts the lineup they want first in "My Presets" and opens the Demon
Duel screen. The task presses Battle, votes for a realm, puts that first lineup
in use, plays every round and starts the next match. The game then marks the
lineup's shikigami "Suggested", in the shop and in the hand, and that mark is
all the task goes by: it knows no shikigami by name.

What to buy and where to put it is :mod:`demon_duel_plan`; what is on screen is
:mod:`demon_duel_screen`. This module decides *when*, and does the clicking.

Rules that came out of the one recorded match (recordings/demon_duel):

* **Only the Prep phase is played.** The word beside the clock says so, but it
  already reads Prep while the last battle is still being fought, with a
  "Waiting for other battles to finish" banner; both are looked at. The last
  three seconds are left alone too, so that no drag runs on into the battle.
* **A card dropped on a unit takes its place**, also on a full board, and the
  unit comes back to the hand. That is how a filler is replaced. Dropped on a
  free slot of a full board, it is only refused.
* **The shop hides the board** and opens by itself, so the two are worked on in
  turn: first the board, then the shop, and back when something was bought.
* **Every step is checked** against the hand afterwards, and what does not work
  is tried a fixed number of times a round.

Templates score 0.95+ on their own screen and under 0.7 on every other of the
5,408 recorded frames, except the clock's words (0.6 between each other).
"""
from __future__ import annotations

import logging
import random
import time
from collections import Counter
from dataclasses import replace
from typing import Dict, List, Optional, Set, Tuple

import numpy as np

import demon_duel_plan as plan
import demon_duel_screen as screen
import demon_duel_view
import geometry
import stall
import wanted_invite
from demon_duel_plan import Board, Buy, BuyExp, Unit
from demon_duel_screen import FRONT, REAR, SHIKIGAMI, SOUL, HandCard, Slot
from demon_duel_view import View
from game_control import CaptureError, GameControl
from geometry import Point, Region, bottom, centre, left, right, top
from i18n import tr
from paths import template
from task_worker import Callback, TaskWorker

logger = logging.getLogger(__name__)


def _tpl(name: str) -> str:
    return template("DemonDuel", name + ".png")


# --- Template images, and where each is looked for (reference coordinates) --
TPL_BATTLE = _tpl("battle")                    # the lobby's button
TPL_WEEKLY_ITACHI = _tpl("weeklyItachi")
TPL_TUTORIALS = _tpl("startTutorials")        # asked once, on the first Battle
TPL_VOTE = _tpl("decide")                      # "All eight players decide…"
TPL_PRESETS = _tpl("presetTitle")
TPL_USE = _tpl("use")
TPL_IN_USE = _tpl("cancel")                    # what Use turns into
TPL_LINEUP = _tpl("lineup")
TPL_PREP = _tpl("prep")
TPL_PARADE = _tpl("demon")                     # the clock's word in a parade
TPL_YOUR_TURN = _tpl("yourTurn")
TPL_AMULET = _tpl("amulet")
TPL_SHOP = _tpl("refresh")
TPL_FRONT, TPL_REAR = _tpl("front"), _tpl("rear")
TPL_SELL = _tpl("sell")
TPL_HAND_FULL = _tpl("handFull")
TPL_BEST_FOR, TPL_SURVIVALIST = _tpl("bestFor"), _tpl("survivalist")
TPL_FOUND_USE = _tpl("emblemUse")               # on an "Emblem found" or "Soul found" card
# "Please select any one to obtain", under the three it holds once used. The
# title above them names what was found, so that one is not the thing to know.
TPL_FOUND_CHOICE = _tpl("foundChoice")
TPL_LEAVE = _tpl("leaveMatch")
TPL_TAP_CONTINUE = _tpl("tapContinue")
TPL_ANOTHER, TPL_TO_LOBBY = _tpl("another"), _tpl("toLobby")

REGIONS: Dict[str, Region] = {
    TPL_BATTLE: ((980, 510), (1110, 600)),
    TPL_WEEKLY_ITACHI: ((340, 545), (475, 590)),
    TPL_TUTORIALS: ((460, 250), (665, 306)),
    TPL_VOTE: ((230, 66), (530, 114)),
    TPL_PRESETS: ((60, 8), (220, 54)),
    TPL_USE: ((930, 76), (1030, 126)),
    TPL_IN_USE: ((930, 76), (1030, 126)),
    TPL_LINEUP: ((215, 5), (290, 50)),
    TPL_PREP: ((610, 0), (740, 32)),
    TPL_PARADE: ((610, 0), (740, 32)),
    TPL_YOUR_TURN: ((440, 200), (690, 290)),
    TPL_AMULET: ((430, 52), (700, 110)),
    TPL_SHOP: ((1000, 412), (1104, 458)),
    TPL_FRONT: ((860, 115), (940, 155)),
    TPL_REAR: ((860, 115), (940, 155)),
    # As high up as the emblem panel has it, which hides the hand like the rest.
    TPL_SELL: ((900, 95), (1100, 565)),
    TPL_HAND_FULL: ((500, 425), (600, 460)),
    TPL_BEST_FOR: ((855, 72), (950, 112)),
    TPL_SURVIVALIST: ((915, 72), (1090, 112)),
    TPL_FOUND_USE: ((900, 125), (1010, 168)),
    TPL_FOUND_CHOICE: ((410, 320), (715, 372)),
    TPL_LEAVE: ((300, 500), (820, 580)),
    TPL_TAP_CONTINUE: ((460, 580), (660, 630)),
    TPL_ANOTHER: ((905, 565), (1122, 620)),
    TPL_TO_LOBBY: ((40, 565), (200, 620)),
}
ACCURACY = 0.85

# --- Fixed places to press -------------------------------------------------
REALMS: Tuple[Point, ...] = tuple(centre(p) for p in ((281, 250), (558, 250), (850, 250)))
TUTORIALS_SKIP: Point = centre((462, 386))
AMULETS: Tuple[Point, ...] = tuple(centre(p) for p in ((318, 300), (563, 300), (807, 300)))
FOUND: Tuple[Point, ...] = tuple(top(p) for p in ((372, 303), (562, 303), (752, 303)))
LINEUP_BUTTON: Point = left(top((252, 28)))
PRESETS_BACK: Point = left(top((37, 32)))
COIN_BAG: Point = right(bottom((1045, 582)))                   # opens the shop, and closes it
EXP_BUTTON: Point = left(bottom((78, 568)))
REFRESH_BUTTON: Point = right(bottom((1051, 395)))
# Bare floor on the enemy's side, empty during Prep: closes a card's panel.
# Tapped to put a panel away. A tall unit answers for the floor well above its
# head and opens its own panel instead, so there is another place to try.
EMPTY_FLOORS: Tuple[Point, ...] = ((330, 150), (640, 180), (470, 190))
SELL_ZONE: Point = right(bottom((1045, 570)))
RESULT_TAP: Point = (715, 110)
PARADE_THROW_Y = 362
# A throw takes about half a second to land, and figures walk 205 px/s.
PARADE_LEAD = 120
PARADE_THROW_FROM = 60                          # left of this nothing is hit

# --- Tuning ----------------------------------------------------------------
LOOP_LOG_EVERY = 60
POLL_SECONDS = 1.0
AFTER_CLICK_SECONDS = 0.7
AFTER_DRAG_SECONDS = 1.0
AFTER_SCREEN_SECONDS = 1.5
# Leaving a match, the lobby shows for a moment before the result covers it.
LOBBY_SETTLE_SECONDS = 8.0
NEW_SHOP_SECONDS = 0.35
NEW_SHOP_LOOKS = 8
# With Prep unseen for this long it is a battle, not one frame that did not read.
BATTLE_SURE_SECONDS = 5.0
CAPTURE_RETRY_SECONDS = 1.0
REPEAT_SECONDS = 3.0
# A Prep pass this long after the last one belongs to a new round.
ROUND_GAP_SECONDS = 20.0
CLOCK_SLACK_SECONDS = 3
MIN_SECONDS_LEFT = 5
PARADE_TURN_SECONDS = 12.0
PARADE_THROW_EVERY = 1.2

# Presses or passes in a row that change nothing, after which it will not.
BATTLE_LIMIT = 5
ANOTHER_LIMIT = 5
USE_LIMIT = 4
PRESETS_OPEN_LIMIT = 5
EMPTY_PRESET_PASSES = 4
IN_USE_PASSES = 3
ITACHI_PASSES = 10
RESULT_TAPS = 12
# In one round.
ROUND_ACTIONS = 45
BATTLE_ACTIONS = 160
WAITING_SETTLE_SECONDS = 4.0         # the round's result lies over the board
BATTLE_SHOP_OPENS = 12
BATTLE_SHOP_LOOKS = 3                # skills hide the shop for a moment
SHOP_OPENS = 6
BUY_FAILURES = 3
# Refused this often, whoever stands there cannot be swapped: a creature a
# shikigami brought along takes a slot, but does not count as one deployed.
REFUSALS = 2
CARD_FAILURES = 4
SOUL_FAILURES = 6
MOVE_TRIES = 3
SURVEYS = 4                          # units looked up a round
UNREAD_LIMIT = 4


class _Round:
    """What was tried this round. A new one starts everything afresh."""

    def __init__(self) -> None:
        self.actions = 0
        self.fighting = False            # the battle after it: the shop only
        self.waiting_since: Optional[float] = None     # for others' battles
        self.waiting = False             # the board can be worked on again
        self.shut_looks = 0
        self.new_shop_looks = 0          # left before it is taken as it reads
        self.shop_seen: Tuple[screen.ShopCard, ...] = ()
        self.shop_opens = 0
        self.buy_failures = 0
        self.card_failures = 0
        self.coins: Optional[int] = None      # as last read in the shop
        self.hand_full = False           # a card was refused: ten are held
        self.tried_slots: Set[Slot] = set()     # a swap there changed nothing
        self.sale_failures = 0
        self.moves = 0
        self.surveys = 0
        self.soul_failures = 0
        self.unread = 0
        self.board_done = False
        self.bought = False
        self.done = False
        self.bought_slot: Optional[int] = None
        self.no_emblem: Tuple[Slot, ...] = ()   # refused one: has the bond already


def _unit_of(card: HandCard) -> Unit:
    return Unit(main=card.suggested, price=card.price)


def _kinds(hand: Tuple[HandCard, ...]) -> Counter:
    """The shikigami in hand, by all that tells one from another."""
    return Counter((card.suggested, card.price) for card in hand
                   if card.kind == SHIKIGAMI)


ALL_SLOTS = tuple((row, index) for row in screen.ROWS
                  for index in range(screen.SLOTS_PER_ROW))


class DemonDuelWorker(TaskWorker):
    """Plays Demon Duel until the week's Itachi are in, or until stopped."""

    def __init__(
        self,
        hwnd: int,
        stop_at_weekly_itachi: bool = True,
        accept_wanted_quest: bool = False,
        accuracy: float = ACCURACY,
        on_finished: Callback = None,
        on_error: Callback = None,
        control: Optional[GameControl] = None,
        reader: Optional[screen.TableReader] = None,
    ) -> None:
        super().__init__("DemonDuelWorker", hwnd, control, on_finished, on_error)
        self._stop_at_weekly_itachi = stop_at_weekly_itachi
        self._accept_wanted_quest = accept_wanted_quest
        self._accuracy = accuracy
        self._reader = (reader if reader is not None
                        else screen.TableReader(self._control.client))

        self._matches = 0
        self._result_counted = False
        self._leaving = False           # past the match, towards the ranking
        self._result_taps = 0
        self._battles = 0
        self._anothers = 0
        self._itachi_passes = 0
        self._voted = False
        self._start_match()

        self._pressed_at: Dict[str, float] = {}
        self._finish_message = ""

    def _start_match(self) -> None:
        self._lineup_ready = False
        self._lineup_size = 0
        self._uses = 0
        self._presets_opened = 0
        self._empty_passes = 0
        self._in_use_passes = 0
        self._units: Board = {}
        self._faces: Dict[Slot, np.ndarray] = {}     # who was put where
        self._rows: Dict[Slot, str] = {}             # and where they belong
        self._who: Dict[Slot, Optional[np.ndarray]] = {}   # by their panels
        self._panel_face: Optional[np.ndarray] = None
        self._refusals: Dict[Slot, int] = {}        # swaps the game did not make
        self._twin_cards: Tuple[np.ndarray, ...] = ()      # in hand, on the board too
        self._arena = screen.HOME
        self._floor = 0
        self._has_room = False
        self._level: Optional[int] = None
        self._hp: Optional[int] = None
        self._round = _Round()
        self._rounds = 0
        self._clock: Optional[int] = None
        self._lobby_since: Optional[float] = None
        self._prep_seen_at = float("-inf")
        self._turn_until = float("-inf")

    @property
    def progress(self) -> int:
        """Matches this run played to the end."""
        return self._matches

    def run(self) -> None:
        logger.info("Demon Duel worker starting — %s", self._control.describe())
        if not self._geometry.is_reference_size:
            logger.warning(
                "Client area is %dx%d but templates were captured near %dx%d "
                "— detection accuracy will suffer",
                self._geometry.client_width,
                self._geometry.client_height,
                *geometry.REFERENCE_CLIENT_SIZE,
            )
        self._begin_timing()
        try:
            finished = self._loop()
        except Exception as exc:  # noqa: BLE001 - surfaced to the UI below
            logger.exception("Demon Duel loop crashed")
            self._notify(self._on_error, str(exc))
            return
        finally:
            self._end_timing()
            self._control.close()

        logger.info("Demon Duel run over: %d matches. %s",
                    self._matches, self._finish_message)
        if finished:
            self._notify(self._on_finished, self._finish_message)

    # ---------- main loop ----------

    def _loop(self) -> bool:
        """Returns True when the run ended by itself rather than by Stop."""
        while not self._stop_event.is_set():
            self._wait_while_paused()
            if self._stop_event.is_set():
                break
            self._iteration += 1
            if self._iteration % LOOP_LOG_EVERY == 1:
                logger.info("loop iter=%d matches=%d round=%d level=%s hp=%s units=%d",
                            self._iteration, self._matches, self._rounds,
                            self._level, self._hp, len(self._units))
            try:
                self._control.begin_frame()
                if self._step():
                    return True
                self._end_pass()
            except CaptureError:
                self._capture_failed(CAPTURE_RETRY_SECONDS)
            finally:
                self._control.end_frame()
        return False

    def _step(self) -> bool:
        """One decision pass. Returns True when the run is over."""
        if self._holding_for_the_cursor():
            return False

        invite = wanted_invite.find_reply(
            self._control, self._geometry, self._accept_wanted_quest)
        if invite is not None:
            logger.info("Wanted Quest invite: %s",
                        "chấp nhận" if self._accept_wanted_quest else "từ chối")
            self._press("invite", invite)
            return False

        # The dimmed ranking still matches under the reward popup, whose tap
        # anywhere is the same press.
        another = self._find(TPL_ANOTHER)
        if another is not None:
            return self._on_ranking(another)
        if self._sees(TPL_TUTORIALS):           # over the lobby, which still matches
            if self._press("skip tutorials", self._point(TUTORIALS_SKIP),
                           wait=AFTER_SCREEN_SECONDS):
                logger.info("Skipping the tutorials")
                self._battles = 0
            return False
        if self._sees(TPL_WEEKLY_ITACHI):
            battle = self._find(TPL_BATTLE)
            if battle is not None:
                return self._lobby_stays() and self._on_lobby(battle)
        self._lobby_since = None
        if self._sees(TPL_VOTE):
            return self._on_vote()
        if self._sees(TPL_PRESETS):
            return self._on_presets()
        if self._leave_match():
            return False
        if self._sees(TPL_AMULET):
            return self._on_amulet()
        if self._sees(TPL_FOUND_CHOICE):
            return self._on_found_choice()
        if self._sees(TPL_PARADE):
            return self._on_parade()
        if self._prep_clock() is not None:
            return self._on_prep()

        return self._on_battle()

    # ---------- between matches ----------

    def _lobby_stays(self) -> bool:
        """Not the lobby that passes by between a match and its result: there a
        press on Battle lands on the result's Share, at the very same place."""
        if not self._leaving and not self._rounds:
            return True
        now = time.monotonic()
        if self._lobby_since is None:
            self._lobby_since = now
        if now - self._lobby_since >= LOBBY_SETTLE_SECONDS:
            return True
        self._sleep(POLL_SECONDS)
        return False

    def _on_lobby(self, battle: Point) -> bool:
        self._leaving = self._result_counted = False
        self._voted = False
        self._anothers = 0
        self._start_match()
        if self._stop_at_weekly_itachi:
            itachi = self._reader.itachi(self._frame().lobby)
            if itachi is None:
                self._itachi_passes += 1
                if self._itachi_passes < ITACHI_PASSES:
                    self._sleep(POLL_SECONDS)
                    return False
                # Without the picture nobody can say why it would not read.
                saved = stall.save_shot(self._control.last_frame(), self.name)
                return self._finish(
                    tr("Không đọc được số Itachi tuần ở sảnh Demon Duel nên tác vụ "
                       "dừng. Muốn đánh tiếp thì bỏ tick \"Dừng khi đủ Itachi "
                       "tuần\".")
                    + (tr(" Ảnh màn hình lúc kẹt nằm trong logs/ket.")
                       if saved else ""))
            self._itachi_passes = 0
            have, limit = itachi
            if have >= limit:
                return self._finish(
                    tr("Đã đủ %d/%d Itachi tuần. Lượt này đánh %d trận.")
                    % (have, limit, self._matches))
        if self._battles >= BATTLE_LIMIT:
            return self._finish(
                tr("Bấm Battle %d lần mà game không tìm trận. Lượt này đánh %d "
                   "trận.") % (BATTLE_LIMIT, self._matches))
        if self._press("battle", battle, wait=AFTER_SCREEN_SECONDS):
            logger.info("Looking for a match")
            self._battles += 1
            self._stall.moved_on("lobby")
        return False

    def _on_vote(self) -> bool:
        """Any realm will do. One vote: a second would only move it."""
        self._battles = self._anothers = 0
        self._leaving = self._result_counted = False
        if self._voted:
            self._sleep(POLL_SECONDS)
            return False
        self._start_match()
        if self._press("vote", self._point(random.choice(REALMS)),
                       wait=AFTER_SCREEN_SECONDS):
            self._voted = True
            self._stall.moved_on("vote")
        return False

    def _leave_match(self) -> bool:
        """The way from the last battle to the ranking. True while on it."""
        leave = self._find(TPL_LEAVE)
        if leave is not None:
            self._leaving, self._result_taps = True, 0
            self._stall.moved_on("match over")
            self._press("leave", leave, wait=AFTER_SCREEN_SECONDS)
            return True
        if self._sees(TPL_TAP_CONTINUE):
            self._leaving, self._result_taps = True, 0
            self._stall.moved_on("result")
        elif (not self._leaving or self._result_taps >= RESULT_TAPS
              or self._sees(TPL_LINEUP)):
            return False
        # Between the result and the ranking come screens without a prompt (the
        # tier, a reward). The way there is known, so bare ground is tapped, a
        # fixed number of times.
        if self._press("result", self._point(RESULT_TAP),
                       wait=AFTER_SCREEN_SECONDS, repeat=0):
            self._result_taps += 1
        return True

    def _on_ranking(self, another: Point) -> bool:
        if not self._result_counted:
            self._result_counted = True
            self._matches += 1
            logger.info("Match %d over", self._matches)
        self._voted = self._leaving = False
        self._start_match()
        self._stall.moved_on("ranking")
        lobby = self._find(TPL_TO_LOBBY)
        # The week's count is only shown in the lobby.
        if lobby is not None and (self._stop_at_weekly_itachi
                                  or self._anothers >= ANOTHER_LIMIT):
            self._press("to lobby", lobby, wait=AFTER_SCREEN_SECONDS)
            return False
        if self._press("another", another, wait=AFTER_SCREEN_SECONDS):
            self._anothers += 1
        return False

    # ---------- the lineup ----------

    def _open_presets(self) -> bool:
        if self._presets_opened >= PRESETS_OPEN_LIMIT:
            return self._finish(tr("Không mở được bảng Lineup trong trận Demon "
                                   "Duel nên tác vụ dừng."))
        if self._press("lineup", self._point(LINEUP_BUTTON),
                       wait=AFTER_SCREEN_SECONDS):
            self._presets_opened += 1
        return False

    def _on_presets(self) -> bool:
        """Use the first row, whatever it is: the player chose the order."""
        in_use = self._find(TPL_IN_USE)
        if in_use is not None:
            self._note_lineup_size(in_use)
            self._empty_passes = 0
            self._lineup_ready = True
            self._in_use_passes += 1
            if self._in_use_passes < IN_USE_PASSES:
                self._sleep(POLL_SECONDS)       # after Use the game goes back itself
                return False
            self._press("back", self._point(PRESETS_BACK),
                        wait=AFTER_SCREEN_SECONDS)
            return False
        use = self._find(TPL_USE)
        if use is None:
            self._empty_passes += 1
            if self._empty_passes < EMPTY_PRESET_PASSES:
                self._sleep(POLL_SECONDS)
                return False
            return self._finish(
                tr("Chưa có đội hình nào ở dòng đầu My Presets. Bạn lưu đội hình "
                   "muốn đánh lên dòng đầu (Lineup > My Presets) rồi bấm Bắt đầu "
                   "lại."))
        self._empty_passes = 0
        self._note_lineup_size(use)
        if self._uses >= USE_LIMIT:
            return self._finish(tr("Bấm Use %d lần mà game không nhận đội hình.")
                                % USE_LIMIT)
        if self._press("use", use, wait=AFTER_SCREEN_SECONDS):
            logger.info("First lineup in use")
            self._uses += 1
            self._stall.moved_on("lineup")
        return False

    def _note_lineup_size(self, button: Point) -> None:
        """Once the board holds the whole lineup, coins go to the shop."""
        _, y = demon_duel_view.page_place(self._geometry, button)
        size = self._reader.lineup_size(self._frame().page, y)
        if size > self._lineup_size:            # less while the page fades in
            self._lineup_size = size
            logger.info("The lineup has %d shikigami", size)

    # ---------- amulet and parade ----------

    def _on_amulet(self) -> bool:
        if self._press("amulet", self._point(random.choice(AMULETS)),
                       wait=AFTER_SCREEN_SECONDS):
            logger.info("Picked an amulet")
        return False

    def _on_found_choice(self) -> bool:
        """Emblems or souls. It lies over the table until one is taken."""
        if self._press("found", self._point(random.choice(FOUND)),
                       wait=AFTER_SCREEN_SECONDS):
            logger.info("Picked one of the three found")
        return False

    def _on_parade(self) -> bool:
        """Catch one figure when it is the player's turn. Any figure."""
        self._stall.moved_on("parade")
        now = time.monotonic()
        if self._sees(TPL_YOUR_TURN):
            self._turn_until = now + PARADE_TURN_SECONDS
        if now >= self._turn_until:
            self._sleep(POLL_SECONDS / 2)       # the banner stays about a second
            return False
        figures = [x for x in self._reader.parade_figures(self._frame().bridge)
                   if x - PARADE_LEAD >= PARADE_THROW_FROM]
        if not figures:
            self._sleep(POLL_SECONDS / 5)
            return False
        # The one furthest right stays in reach longest.
        self._press("throw",
                    demon_duel_view.bridge_point(
                        self._geometry, (figures[-1] - PARADE_LEAD, PARADE_THROW_Y)),
                    wait=PARADE_THROW_EVERY, repeat=0)
        return False

    # ---------- a round ----------

    def _prep_clock(self) -> Optional[int]:
        """Seconds of Prep left; 0 when it is over or not to be read; None off
        the board, in a battle, or while the last one is still being fought."""
        prep = self._find(TPL_PREP)
        if prep is None or not self._sees(TPL_LINEUP):
            return None
        page = self._frame().page
        if self._reader.others_fighting(page):
            return None
        prep_x, _ = demon_duel_view.page_place(self._geometry, prep)
        return self._reader.seconds_left(page, prep_x) or 0

    def _on_prep(self) -> bool:
        clock = self._prep_clock() or 0
        self._note_round(clock)
        if clock < MIN_SECONDS_LEFT:
            self._sleep(POLL_SECONDS)
            return False
        if not self._lineup_ready:
            if not self._uses:
                return self._open_presets()
            self._lineup_ready = True           # Use sends us back here itself

        this = self._round
        if this.done or this.actions >= ROUND_ACTIONS:
            self._sleep(POLL_SECONDS)
            return False
        this.actions += 1
        self._close_panel()
        shop_open = self._sees(TPL_SHOP)
        if not this.board_done:
            if shop_open:
                self._tap(self._point(COIN_BAG))
            elif not self._work_on_board():
                this.board_done, this.bought = True, False
            return False
        if shop_open:
            self._work_in_shop()
        elif this.shop_opens < SHOP_OPENS:
            if self._tap(self._point(COIN_BAG)):
                this.shop_opens += 1
        else:
            this.done = True
        return False

    def _on_battle(self) -> bool:
        """Shop while the battle plays, as players do: Prep is too short for the
        board and the shop both. Also matchmaking and loading, with no table up."""
        if (not self._lineup_ready or not self._sees(TPL_LINEUP)
                or time.monotonic() - self._prep_seen_at < BATTLE_SURE_SECONDS):
            self._sleep(POLL_SECONDS)
            return False
        if not self._round.fighting:
            self._round = _Round()
            self._round.fighting = True
        this = self._round
        self._note_waiting()
        if this.done and this.coins is not None:
            # The battle's yield comes in while others are still fighting.
            this.done = (self._reader.coins(self._frame().bag) or 0) <= this.coins
        if this.done or this.actions >= BATTLE_ACTIONS:
            self._sleep(POLL_SECONDS)
            return False
        this.actions += 1
        self._close_panel()
        frame = self._frame()
        hand = self._reader.hand(frame.hand)
        if self._hand_is_full() and self._clear_hand(hand, frame):
            return False
        if self._sell_useless(hand):
            return False
        # The bag shuts an open shop, so it has to be missed several times over.
        is_open = self._sees(TPL_SHOP) or bool(self._reader.shop(self._frame().shop))
        if this.waiting and not this.board_done:
            if is_open:
                self._tap(self._point(COIN_BAG))
            elif not self._work_on_board():
                this.board_done, this.bought = True, False
            return False
        this.shut_looks = 0 if is_open else this.shut_looks + 1
        if is_open:
            self._work_in_shop()
        elif this.shut_looks < BATTLE_SHOP_LOOKS:
            self._sleep(AFTER_CLICK_SECONDS)
        elif this.shop_opens < BATTLE_SHOP_OPENS:
            this.shut_looks = 0
            if self._tap(self._point(COIN_BAG)):
                this.shop_opens += 1
        else:
            this.done = True
        return False

    def _note_waiting(self) -> None:
        """Our battle is over and others still fight: the board is ours again."""
        this = self._round
        if this.waiting or not self._reader.others_fighting(self._frame().page):
            return
        now = time.monotonic()
        if this.waiting_since is None:
            this.waiting_since = now
        if now - this.waiting_since >= WAITING_SETTLE_SECONDS:
            this.waiting = True
            this.board_done = this.done = this.bought = False
            this.actions = 0

    def _close_panel(self) -> bool:
        """Put an open panel away. False when there was none."""
        if not self._panel_open():
            return False
        for _ in EMPTY_FLOORS:
            self._tap(self._scene_point(EMPTY_FLOORS[self._floor]))
            if not self._panel_open():
                break
            self._floor = (self._floor + 1) % len(EMPTY_FLOORS)
        return True

    def _note_round(self, clock: int) -> None:
        now = time.monotonic()
        restarted = (self._clock is not None
                     and clock > self._clock + CLOCK_SLACK_SECONDS)
        if restarted or now - self._prep_seen_at > ROUND_GAP_SECONDS:
            self._rounds += 1
            self._round = _Round()
            self._twin_cards = ()
            self._clock = clock or None
            logger.info("Round %d of this run's match, %ds to prepare",
                        self._rounds, clock)
            self._stall.moved_on("round %d" % self._rounds)
        elif clock:
            self._clock = clock
        self._prep_seen_at = now

    # ---------- the board ----------

    def _work_on_board(self) -> bool:
        """One thing on the board. False when there is nothing left to do."""
        frame = self._frame()
        hand = self._reader.hand(frame.hand)
        self._arena, free = self._reader.board(frame.scene)
        self._has_room = self._reader.has_room(frame.scene)
        hp = self._reader.hp(frame.players)
        self._hp = hp if hp is not None else self._hp
        # Three of a kind join into one, which leaves the others' slots free.
        # The game puts the first ones down itself: those, and any from before
        # this run, count as fillers.
        if free:                                # none at all is a frame unread
            unknown = Unit(main=False, price=plan.UNKNOWN_PRICE)
            self._units = {slot: self._units.get(slot, unknown)
                           for slot in ALL_SLOTS if slot not in free}
            self._faces = {slot: seen for slot, seen in self._faces.items()
                           if slot in self._units}
            self._rows = {slot: row for slot, row in self._rows.items()
                          if slot in self._units}
            self._who = {slot: seen for slot, seen in self._who.items()
                         if slot in self._units}
            self._refusals = {slot: count for slot, count in self._refusals.items()
                              if slot in self._units}

        cards = sorted((c for c in hand if c.kind == SHIKIGAMI),
                       key=lambda card: (not card.suggested, -card.price))
        this = self._round
        # The game swaps nothing while the hand holds more than it may.
        if self._hand_is_full() and self._clear_hand(hand, frame):
            return True
        if self._move_to_own_row(free):
            return True
        if this.card_failures < CARD_FAILURES:
            if cards and self._has_room and free:
                fresh = [c for c in cards if not self._stands(c, frame)]
                self._deploy((fresh or cards)[0], hand, free)
                return True
            better = next((c for c in cards if not self._has_room
                           and self._slot_to_take(c, FRONT) is not None
                           and not self._stands(c, frame)), None)
            if better is not None:
                self._replace_filler(better, hand, free)
                return True
        souls = [card for card in hand if card.kind == SOUL]
        if (souls and this.soul_failures < SOUL_FAILURES
                and plan.slot_for_soul(True, self._present()) is not None):
            # After a refusal the next card: an emblem nobody takes, for one, must
            # not keep the souls behind it from being given.
            self._equip(souls[this.soul_failures % len(souls)], hand)
            return True
        return self._sell_useless(hand) or self._survey()

    def _hand_is_full(self) -> bool:
        """The banner shows past ten cards; at ten the shop only refuses."""
        return self._round.hand_full or self._sees(TPL_HAND_FULL)

    def _clear_hand(self, hand: Tuple[HandCard, ...], frame: View) -> bool:
        """Take one card out of a full hand: a soul to a unit, else sell what is
        missed least."""
        this = self._round
        this.hand_full = False
        souls = [card for card in hand if card.kind == SOUL]
        takes_soul = (this.soul_failures < SOUL_FAILURES
                      and plan.slot_for_soul(True, self._present()) is not None)
        if souls and takes_soul and not this.fighting:
            self._equip(souls[this.soul_failures % len(souls)], hand)
            return True
        if this.sale_failures >= CARD_FAILURES:
            return False
        cards = sorted((c for c in hand if c.kind == SHIKIGAMI),
                       key=lambda card: card.price)
        plain = [card for card in cards if not card.suggested]
        twins = [card for card in cards if card.suggested
                 and self._stands(card, frame)]
        spare = souls if not takes_soul else []
        least = next(iter(plain + spare + twins), None)
        if least is None:
            return False
        self._sell(least, hand)
        return True

    def _stands(self, card: HandCard, frame: View) -> bool:
        """Is this shikigami on the board already? A second one adds little there
        and joins the first from the hand once there are three."""
        mine = screen.face(frame.hand, card)
        return any(screen.same_face(mine, seen)
                   for seen in (*self._faces.values(), *self._twin_cards))

    def _put(self, slot: Slot, card: HandCard, frame: View, row: str) -> None:
        """Remember who was put where, and the row their badge names."""
        self._rows = {**self._rows, slot: row}
        self._who = {**self._who, slot: self._panel_face}
        self._units = {**self._units, slot: _unit_of(card)}
        self._refusals = {s: count for s, count in self._refusals.items() if s != slot}
        self._faces = {**self._faces, slot: screen.face(frame.hand, card)}

    def _survey(self) -> bool:
        """Open the panel of one unit the run did not place, to know who it is."""
        this = self._round
        slot = next((slot for slot in self._units if slot not in self._who), None)
        if (slot is None or self._has_room or this.surveys >= SURVEYS
                or not self._can_drag()):
            return False
        this.surveys += 1
        self._panel_face = None
        self._look_up(self._slot_point(slot))
        self._who = {**self._who, slot: self._panel_face}
        self._close_panel()
        if slot in self._twins():
            logger.info("%s %d is the same shikigami as another one there", *slot)
        return True

    def _twins(self) -> Set[Slot]:
        """The slots of second copies. The one kept is of the lineup, or else the
        dearer, or the one with souls."""
        best_first = sorted((slot for slot in self._units
                             if self._who.get(slot) is not None),
                            key=lambda slot: (self._units[slot].main,
                                              self._units[slot].price,
                                              self._units[slot].souls), reverse=True)
        kept: List[Slot] = []
        twins: Set[Slot] = set()
        for slot in best_first:
            if any(screen.same_face(self._who[slot], self._who[k]) for k in kept):
                twins.add(slot)
            else:
                kept.append(slot)
        return twins

    def _board(self) -> Board:
        """The units, second copies marked."""
        twins = self._twins()
        return {slot: replace(unit, twin=slot in twins)
                for slot, unit in self._units.items()}

    def _move_to_own_row(self, free: Tuple[Slot, ...]) -> bool:
        """Move one unit that took a place in the other row to its own.

        What happened is read off the board: a drag is lost now and then, and a
        Rear shikigami was left standing in front for it.
        """
        this = self._round
        move = next(((slot, better) for slot, row in self._rows.items()
                     if slot[0] != row
                     for better in (plan.slot_for(row, free),)
                     if better is not None and better[0] == row), None)
        if move is None or this.moves >= MOVE_TRIES:
            return False
        this.moves += 1
        slot, better = move
        if self._someone_else_at(slot):
            return True
        if not self._drag(self._slot_point(slot), self._slot_point(better)):
            return True
        self._close_panel()
        _, now_free = self._reader.board(self._frame().scene)
        if slot not in now_free or better in now_free:
            return True
        logger.info("Moved to its own row: %s %d -> %s %d", *slot, *better)
        for kept in ("_units", "_faces", "_rows", "_who"):
            held = getattr(self, kept)
            setattr(self, kept, {better if s == slot else s: v
                                 for s, v in held.items()})
        return True

    def _someone_else_at(self, slot: Slot) -> bool:
        """Is the one put here gone, and the slot only hidden by a tall unit behind?

        The drag would take that one. It did: the run then forgot who it was and
        put a second one down beside it.
        """
        known = self._who.get(slot)
        if known is None:
            return False
        self._panel_face = None
        self._look_up(self._slot_point(slot))
        found = self._panel_face
        self._close_panel()
        if found is not None and screen.same_face(known, found):
            return False
        logger.info("Nobody is left at %s %d", *slot)
        self._who = {**self._who, slot: None}
        self._rows = {s: row for s, row in self._rows.items() if s != slot}
        self._faces = {s: face for s, face in self._faces.items() if s != slot}
        return True

    def _present(self) -> Board:
        """The units, less the slots whose look-up found nobody."""
        return {slot: unit for slot, unit in self._units.items()
                if self._who.get(slot, True) is not None}

    def _sell_useless(self, hand: Tuple[HandCard, ...]) -> bool:
        """Sell the cheapest card outside the lineup, when the board is full and
        holds none it is better than: it only takes up the hand."""
        plain = [card for card in hand
                 if card.kind == SHIKIGAMI and not card.suggested]
        if (not plain or self._has_room or not self._units
                or self._round.sale_failures >= CARD_FAILURES):
            return False
        card = min(plain, key=lambda card: card.price)
        if (self._slot_to_take(card, FRONT) is not None
                and not self._stands(card, self._frame())):
            return False
        self._sell(card, hand)
        return True

    def _deploy(self, card: HandCard, hand: Tuple[HandCard, ...],
                free: Tuple[Slot, ...]) -> None:
        looked = self._frame()
        row = self._row_of(card)
        slot = plan.slot_for(row, free) if row is not None else None
        if slot is None or not self._drag_card(card, self._slot_point(slot)):
            self._round.card_failures += 1
            return
        if self._count_in_hand(SHIKIGAMI) < _count(hand, SHIKIGAMI):
            self._put(slot, card, looked, row)
            logger.info("Deployed a %s card at %s %d",
                        "lineup" if card.suggested else "filler", *slot)
        else:
            self._round.card_failures += 1

    def _replace_filler(self, card: HandCard, hand: Tuple[HandCard, ...],
                        free: Tuple[Slot, ...]) -> None:
        """Swap a better card in for a filler, in whichever row that stands."""
        looked = self._frame()
        row = self._row_of(card)
        slot = self._slot_to_take(card, row) if row is not None else None
        if slot is not None and self._panel_face is not None and any(
                seen is not None and s != slot
                and screen.same_face(self._panel_face, seen)
                for s, seen in self._who.items()):
            # Already on the board: a second one would only make it weaker.
            self._twin_cards += (screen.face(looked.hand, card),)
            return
        if slot is None or not self._drag_card(card, self._slot_point(slot)):
            self._round.card_failures += 1
            return
        self._close_panel()
        frame = self._frame()
        if _kinds(hand) == _kinds(self._reader.hand(frame.hand)):
            # One swap a slot, never the same two cards back and forth.
            self._round.tried_slots.add(slot)
            if screen.same_faces(looked.hand, frame.hand, hand):
                self._round.card_failures += 1
                self._refusals = {**self._refusals,
                                  slot: self._refusals.get(slot, 0) + 1}
                return
            logger.info("As good a card was already at %s %d", *slot)
            self._put(slot, card, looked, row)
            return
        logger.info("A %s card took a filler's place at %s %d",
                    "lineup" if card.suggested else "%d-coin" % card.price, *slot)
        self._put(slot, card, looked, row)

    def _sell(self, card: HandCard, hand: Tuple[HandCard, ...]) -> None:
        if self._drag_card(card, self._point(SELL_ZONE)) and (
                self._count_in_hand(card.kind) < _count(hand, card.kind)):
            logger.info("Sold a %s", "filler" if card.kind == SHIKIGAMI
                        and not card.suggested else "spare card")
        else:
            self._round.sale_failures += 1

    def _equip(self, soul: HandCard, hand: Tuple[HandCard, ...]) -> None:
        self._tap(self._hand_point(soul.x))
        use = self._find(TPL_FOUND_USE)
        if use is not None:                     # opens the choice of three
            self._press("found box", use, wait=AFTER_SCREEN_SECONDS)
            self._round.soul_failures += 1      # in case the game ignores it
            return
        is_soul = self._sees(TPL_BEST_FOR)
        if is_soul:
            slot = plan.slot_for_soul(self._sees(TPL_SURVIVALIST), self._present())
        else:
            slot = plan.slot_for_soul(None, {
                s: u for s, u in self._present().items()
                if s not in self._round.no_emblem})
        if slot is None or not self._drag_card(soul, self._slot_point(slot)):
            self._round.soul_failures += 1
            return
        unit = self._units[slot]
        if self._count_in_hand(SOUL) < _count(hand, SOUL):
            logger.info("Gave %s to %s %d", "a soul" if is_soul else "an emblem", *slot)
            souls = unit.souls + 1
        elif not is_soul:
            # Someone with that bond already takes no emblem, but still a soul.
            self._round.soul_failures += 1
            self._round.no_emblem += (slot,)
            return
        else:
            # It takes no more, so the next try goes to another.
            self._round.soul_failures += 1
            souls = plan.SOULS_PER_UNIT
        self._units = {**self._units, slot: Unit(unit.main, souls)}

    def _slot_to_take(self, card: HandCard, row: str) -> Optional[Slot]:
        """The filler this card is better than: any, for one of the lineup."""
        # A slot whose look-up opened no panel has nobody on it.
        board = {slot: unit for slot, unit in self._board().items()
                 if slot not in self._round.tried_slots
                 and self._refusals.get(slot, 0) < REFUSALS
                 and self._who.get(slot, True) is not None}
        return plan.filler_to_replace(row, board,
                                      None if card.suggested else card.price)

    def _slot_point(self, slot: Slot) -> Point:
        return self._scene_point(screen.slot_point(slot, self._arena))

    def _hand_point(self, x: int, y: int = screen.HAND_Y) -> Point:
        return self._point(bottom((x, y)))

    def _row_of(self, card: HandCard) -> Optional[str]:
        """The Front/Rear badge on the panel a tap on the card opens."""
        return self._look_up(self._hand_point(card.x))

    def _look_up(self, where: Point) -> Optional[str]:
        """Open a shikigami's panel: remembers the portrait, returns the row."""
        self._tap(where)
        row = (FRONT if self._sees(TPL_FRONT)
               else REAR if self._sees(TPL_REAR) else None)
        self._panel_face = screen.portrait(self._frame().panel) if row else None
        return row

    def _count_in_hand(self, kind: str, suggested: Optional[bool] = None) -> int:
        """Counted with the panel closed: it covers the right of the hand."""
        self._close_panel()
        return _count(self._reader.hand(self._frame().hand), kind, suggested)

    # ---------- the shop ----------

    def _wants_strong(self, hand: Tuple[HandCard, ...]) -> bool:
        """A cheap filler is on the board, and no strong card waits for its place."""
        waiting = any(card.price >= plan.STRONG_PRICE and not card.suggested
                      for card in hand if card.kind == SHIKIGAMI)
        return not waiting and plan.filler_to_replace(
            FRONT, self._units, plan.STRONG_PRICE) is not None

    def _wants_other(self, hand: Tuple[HandCard, ...]) -> bool:
        """One stands there twice, and nothing in hand could take its place."""
        return (_count(hand, SHIKIGAMI) == 0
                and any(not self._units[slot].main for slot in self._twins()))

    def _work_in_shop(self) -> None:
        this = self._round
        frame = self._frame()
        coins = self._reader.coins(frame.bag)
        level = self._reader.level(frame.level)
        self._level = level if level is not None else self._level
        cards = self._reader.shop(frame.shop)
        hand = self._reader.hand(frame.hand)

        if this.bought_slot is not None:
            if any(card.slot == this.bought_slot for card in cards):
                this.buy_failures += 1          # the hand is full, most likely
                this.hand_full = True
            else:
                this.bought = True
            this.bought_slot = None
        if this.new_shop_looks:
            # The new cards turn over for a second or so, unread until they lie
            # still. Judged too soon, a shop with lineup cards was refreshed away.
            settled = len(cards) == screen.SHOP_SLOTS and cards == this.shop_seen
            this.shop_seen = cards
            this.new_shop_looks = 0 if settled else this.new_shop_looks - 1
            if not settled:
                this.actions -= 1
                self._sleep(NEW_SHOP_SECONDS)
                return
        if coins is None:
            # A skill drawn over the bag passes, and a battle is full of them.
            this.unread += 1
            if this.unread >= UNREAD_LIMIT and not this.fighting:
                this.done = True
            self._sleep(AFTER_CLICK_SECONDS)
            return
        this.unread, this.coins = 0, coins

        wants_filler = (self._has_room and not this.bought and not this.fighting
                        and _count(hand, SHIKIGAMI) == 0)
        spend = plan.next_spend(cards, coins, self._level, self._hp, wants_filler,
                                can_hold_more=(this.buy_failures < BUY_FAILURES
                                               and not self._hand_is_full()),
                                lineup_size=self._lineup_size,
                                wants_strong=self._wants_strong(hand),
                                wants_other=self._wants_other(hand))
        if spend is None:
            # What was bought has to be put on the board before the round is done.
            board_is_closed = this.fighting and not this.waiting
            this.board_done = this.done = board_is_closed or not this.bought
        elif isinstance(spend, Buy):
            if self._tap(self._point(right(top(screen.shop_point(spend.card.slot))))):
                this.bought_slot = spend.card.slot
                logger.info("Buying a %d-coin %s card with %d coins",
                            spend.card.price,
                            "lineup" if spend.card.suggested else "filler", coins)
        elif isinstance(spend, BuyExp):
            if self._tap(self._point(EXP_BUTTON)):
                this.bought = True              # a new level is a new slot
        else:
            if self._tap(self._point(REFRESH_BUTTON)):
                this.new_shop_looks, this.shop_seen = NEW_SHOP_LOOKS, ()

    # ---------- shared ----------

    def _finish(self, message: str) -> bool:
        self._finish_message = message
        return True

    def _frame(self) -> View:
        """This pass's colour frame, cut up as the reader measures it."""
        return View(self._control.reference_shot(gray=False), self._geometry)

    def _point(self, where: Point) -> Point:
        return self._geometry.point(where)

    def _scene_point(self, where: Point) -> Point:
        """On the board, in this client's pixels."""
        return demon_duel_view.scene_point(self._geometry, where)

    def _find(self, template_path: str) -> Optional[Point]:
        return self._control.find(
            template_path, threshold=self._accuracy,
            region=self._geometry.region(REGIONS[template_path]))

    def _sees(self, template_path: str) -> bool:
        return self._find(template_path) is not None

    def _panel_open(self) -> bool:
        return any(self._sees(t) for t in (TPL_SELL, TPL_FRONT, TPL_REAR,
                                           TPL_BEST_FOR))

    def _tap(self, where: Point, wait: float = AFTER_CLICK_SECONDS) -> bool:
        """Press a place of this client, and let it answer."""
        sent = self._control.click(where)
        self._sleep(wait)
        return bool(sent)

    def _drag_card(self, card: HandCard, to: Point) -> bool:
        # Its own panel lies over a card on the right: take that by the foot.
        y = screen.HAND_FOOT_Y if card.x >= screen.PANEL_LEFT else screen.HAND_Y
        return self._drag(self._hand_point(card.x, y), to)

    def _can_drag(self) -> bool:
        return self._round.fighting or (self._prep_clock() or 0) >= MIN_SECONDS_LEFT

    def _drag(self, start: Point, end: Point) -> bool:
        """Drag, if there is still time for it. True only if it was sent."""
        if not self._can_drag():
            return False
        sent = self._control.drag(start, end)
        self._sleep(AFTER_DRAG_SECONDS)
        return bool(sent)

    def _press(self, name: str, where: Point, wait: float = AFTER_CLICK_SECONDS,
               repeat: Optional[float] = None) -> bool:
        """Press, unless the same thing was pressed a moment ago.

        True only for a click that was really sent: one withheld for the
        player's cursor changed nothing on screen.
        """
        repeat = REPEAT_SECONDS if repeat is None else repeat
        now = time.monotonic()
        last = self._pressed_at.get(name)
        if last is not None and now - last < repeat:
            self._sleep(min(POLL_SECONDS, repeat))
            return False
        sent = self._control.click(where)
        if sent:
            self._pressed_at[name] = now
        self._sleep(wait)
        return bool(sent)


def _count(hand: Tuple[HandCard, ...], kind: str,
           suggested: Optional[bool] = None) -> int:
    matching: List[HandCard] = [
        card for card in hand if card.kind == kind
        and (suggested is None or card.suggested == suggested)]
    return len(matching)
