"""Bondling Fairyland (Khế linh) loop: stock up one Bondling, then capture it.

Built from two hand-played runs and a live session on 2026-12-18
(recordings/bondling*, bond_challenge1*, bond_search*).

    map ── Search (6 sushi) ──> Ready ─> battle ─> rewards ──> map
     │                      a win sometimes adds one Bondling of this map
     │ the count under it
     v
    Pact-forming ── Challenge (6 sushi) ──> Ready ─> battle ─> discs thrown
          ^                                                    │
          │       caught: card ─> rewards ─────────────────────┤
          └── missed: "Pact Not Formed" ── Try Again ──────────┘

Each map holds four Bondlings and shows under each how many are waiting: "+"
for none, "×N" for N, up to 99. A Search fights one battle and, now and then,
adds one to a random Bondling of the map it was pressed on. The player picks
one Bondling and a stock: Search runs until that many are waiting, then each
is fought for in turn until none is left, and round again.

**"+" is never pressed.** It opens the Echo Pact, which spends star stones to
summon one. The task reads the count first and presses only a "×N"; an Echo
Pact that opens anyway is closed with its X, and its own button is never
touched.

**The game keeps the capture settings.** Disc, Commune with Runes and Auto
pact-form are the player's, set once in the game. A miss costs discs but not
the Bondling, so "Try Again" is pressed when the game does not press it
itself.

**Unless the player wants the misses.** With ``cancel_on_miss`` a miss is
cancelled for its rewards, which keeps the Bondling to be fought again. The run
then sets the game's own panel once, for the poorest chance of a catch: Basic
Disc, one disc a battle, no Bonded shikigami in the line-up.

**Pact-forming is left only when none remains.** After a catch the "Remaining:
N/99" under Challenge says whether to fight on; at 0, or unread, the task goes
back to the map, whose count decides. A cancelled miss keeps the Bondling, so
nothing is read after one.

Templates scored on 266 frames; worst on its own screen / best on any other:

    fairyland  0.99 / 0.65     pactForming  0.96 / 0.66
    search     0.88 / 0.55     challenge    0.88 / 0.79
    goHeian    0.91 / 0.73     echoPact     0.98 / 0.52
    goOminous  0.99 / 0.46     tryAgain     0.99 / 0.51
    cardBonus  0.99 / 0.75     ready (Area Boss)  0.94 / 0.53
    tapContinue (Souls)  0.97 / 0.51
"""
from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import cv2

import bondling_count
import geometry
import wanted_invite
from game_control import CaptureError, GameControl, read_image
from geometry import Point, Region, bottom, centre
from paths import template
from task_worker import Callback, TaskWorker
from i18n import tr

logger = logging.getLogger(__name__)

HEIAN = "Heian-Kyo"
OMINOUS = "Ominous Land"


@dataclass(frozen=True)
class Bondling:
    id: str
    name: str
    map: str
    slot: int


# Left to right on each map, as the game draws them.
BONDLINGS: Tuple[Bondling, ...] = (
    Bondling("tomb_guard", "Tomb Guard", HEIAN, 0),
    Bondling("azure_basan", "Azure Basan", HEIAN, 1),
    Bondling("snowball", "Snowball", HEIAN, 2),
    Bondling("kuro", "Kuro", HEIAN, 3),
    Bondling("seductress", "Seductress", OMINOUS, 0),
    Bondling("soul_edge", "Soul Edge", OMINOUS, 1),
    Bondling("lunar_lepus", "Lunar Lepus", OMINOUS, 2),
    Bondling("fox_fire", "Fox Fire", OMINOUS, 3),
)
BY_ID: Dict[str, Bondling] = {b.id: b for b in BONDLINGS}
BY_NAME: Dict[str, Bondling] = {b.name: b for b in BONDLINGS}

# --- Template images -------------------------------------------------------
TPL_MAP = template("Bondling", "fairyland.png")         # the map's title
TPL_SEARCH = template("Bondling", "search.png")
TPL_GO_HEIAN = template("Bondling", "goHeian.png")      # shown on Ominous Land
TPL_GO_OMINOUS = template("Bondling", "goOminous.png")  # shown on Heian-Kyo
TPL_PACT = template("Bondling", "pactForming.png")      # Pact-forming's title
TPL_CHALLENGE = template("Bondling", "challenge.png")
TPL_REMAINING = template("Bondling", "remaining.png")    # "Remaining:"
TPL_REMAINING_ZERO = template("Bondling", "remainingZero.png")
TPL_ECHO = template("Bondling", "echoPact.png")
TPL_TRY_AGAIN = template("Bondling", "tryAgain.png")
TPL_SETTINGS = template("Bondling", "discSettings.png")  # the disc panel
TPL_CARD = template("Bondling", "cardBonus.png")        # the caught one's card
TPL_READY = template("AreaBoss", "ready.png")
TPL_FAILED = template("AreaBoss", "failed.png")
TPL_SUPPLIES = template("AreaBoss", "supplies.png")     # the sushi shop
TPL_TAP_CONTINUE = template("SoulsDungeon", "tapContinue.png")
DIGITS_DIR = template("Bondling", "digits")

ACCURACY = 0.8

# --- Where each one is looked for (reference coordinates) ------------------
TITLE_REGION: Region = ((100, 0), (340, 70))
SEARCH_REGION: Region = bottom(((960, 490), (1122, 600)))
GO_HEIAN_REGION: Region = centre(((0, 220), (170, 320)))
GO_OMINOUS_REGION: Region = centre(((960, 230), (1122, 320)))
CHALLENGE_REGION: Region = bottom(((940, 490), (1122, 590)))
NAME_REGION: Region = geometry.left(centre(((180, 188), (330, 242))))
REMAINING_REGION: Region = bottom(((950, 583), (1122, 616)))
ECHO_REGION: Region = bottom(((440, 520), (700, 610)))
TRY_AGAIN_REGION: Region = bottom(((560, 500), (820, 600)))
SETTINGS_REGION: Region = centre(((440, 50), (690, 110)))
CARD_REGION: Region = ((600, 250), (780, 340))
READY_REGION: Region = ((940, 470), (1122, 633))
FAILED_REGION: Region = ((460, 335), (660, 395))
SUPPLIES_REGION: Region = ((380, 40), (860, 130))
PROMPT_REGION: Region = ((400, 590), (720, 633))

# The count under each of a map's four Bondlings, left to right. Pressing the
# count opens that Bondling.
SLOTS: Tuple[Point, ...] = ((211, 481), (395, 509), (613, 483), (836, 474))

# From the end of "Remaining:" to where its first digit is, and how far.
FIRST_DIGIT = (5, 20)
ZERO_ACCURACY = 0.88                            # a 9 scores 0.82

# --- Fixed places to press -------------------------------------------------
BACK: Point = geometry.left((35, 33))
ECHO_CLOSE: Point = (842, 66)
RESULT_TAP: Point = bottom((560, 612))
MISS_CANCEL: Point = bottom((432, 550))         # left of Try Again

# The disc panel, opened from Pact-forming.
SETTINGS_OPEN: Point = geometry.left(centre((83, 385)))
AUTO_SWITCH: Point = (692, 188)
AUTO_LIT: Point = (681, 188)                    # orange while the switch is on
BASIC_DISC, ONE_DISC, NO_BONDED = (470, 264), (637, 427), (637, 507)
SETTINGS_OK, SETTINGS_CANCEL = (640, 563), (482, 563)
TICK_HALF = 11
TICK_BLUE, TICK_SHARE = 40, 0.3                 # ticked 0.65+, empty 0.0
SWITCH_WARMTH = 100                             # red over blue: lit 170+

# --- Tuning ----------------------------------------------------------------
LOOP_LOG_EVERY = 30
POLL_SECONDS = 1.0
AFTER_CLICK_SECONDS = 1.5
AFTER_TAP_SECONDS = 1.5
AFTER_SEARCH_SECONDS = 3.0
AFTER_MAP_SWITCH_SECONDS = 3.0
CAPTURE_RETRY_SECONDS = 1.0
REPEAT_SECONDS = 3.0
# The game presses Try Again by itself two seconds after a miss when Auto
# pact-form is on. Left alone this long, it is not going to.
TRY_AGAIN_WAIT_SECONDS = 6.0
# Passes in a row the count may be hidden (a Bondling walking over it, a
# banner) before Search is pressed anyway, which needs no count.
UNREADABLE_LIMIT = 5
# Presses in a row that change nothing, after which it is not going to.
PRESS_LIMIT = 5
# The map's title still shows while Pact-forming loads, so a slow load costs a
# press or two of these.
OPEN_LIMIT = 8
# The same for the name of a Bondling the player opened.
NAME_LOOKS = 3
# Passes "Remaining" may go unread before the map is asked instead.
REMAINING_LOOKS = 3
# Presses on the disc panel: four things to set and OK, with some to spare.
SETTINGS_LIMIT = 10
# Passes in a row the count must read "+" before the captures are over: a pale
# creature crossing a "×1" must not send the run back to Search.
ZERO_PASSES = 2
# Map visits in a row showing a count whose digits do not read, while
# stocking, before the stock is taken as reached.
UNNAMED_SEARCHES = 5


class BondlingWorker(TaskWorker):
    """Stocks one Bondling by Search, then captures every one of them."""

    STALL_WARN_SECONDS = 5 * 60.0
    STALL_STOP_SECONDS = 15 * 60.0

    def __init__(
        self,
        hwnd: int,
        bondling: str = "lunar_lepus",
        stock: int = 10,
        captures: int = 0,
        cancel_on_miss: bool = False,
        accept_wanted_quest: bool = False,
        accuracy: float = ACCURACY,
        on_finished: Callback = None,
        on_error: Callback = None,
        control: Optional[GameControl] = None,
        digits: Optional[bondling_count.Digits] = None,
    ) -> None:
        super().__init__("BondlingWorker", hwnd, control, on_finished, on_error)
        self._target = BY_ID[bondling]
        # Seductress and Fox Fire have not been seen on Pact-forming yet.
        self._names = {b.id: path for b in BONDLINGS
                       for path in [template("Bondling", "names/%s.png" % b.id)]
                       if os.path.exists(path)}
        self._stock = max(1, min(bondling_count.MAX_COUNT, int(stock)))
        self._captures_wanted = max(0, int(captures))   # 0 = keep going
        self._cancel_on_miss = cancel_on_miss
        self._accept_wanted_quest = accept_wanted_quest
        self._accuracy = accuracy
        self._digits = (digits if digits is not None
                        else bondling_count.load_digits(DIGITS_DIR))

        self._captured = 0
        self._capturing = False          # stock reached: fighting until none
        self._opened = False             # the Pact-forming up is the target's
        self._check_remaining = False    # its "Remaining" to be read first
        self._unread_name = 0
        self._unread_remaining = 0
        self._settings_done = False
        self._cancelled = 0
        self._awaiting_catch = False     # Challenge pressed, no card yet
        self._count: Optional[int] = None
        self._count_at_open: Optional[int] = None
        self._zeros = 0
        self._unnamed = 0
        self._unreadable = 0
        self._presses: Dict[str, int] = {}
        self._try_again_since: Optional[float] = None
        self._pressed_at: Dict[str, float] = {}
        self._finish_message = ""

    @property
    def progress(self) -> int:
        """Bondlings this run captured."""
        return self._captured

    def run(self) -> None:
        logger.info("Bondling worker starting — %s, stock %d, captures %s — %s",
                    self._target.name, self._stock,
                    self._captures_wanted or "unlimited",
                    self._control.describe())
        if not self._geometry.is_reference_size:
            logger.warning(
                "Client area is %dx%d but templates were captured near %dx%d "
                "— detection accuracy will suffer",
                self._geometry.client_width, self._geometry.client_height,
                *geometry.REFERENCE_CLIENT_SIZE)
        self._begin_timing()
        try:
            finished = self._loop()
        except Exception as exc:  # noqa: BLE001 - surfaced to the UI below
            logger.exception("Bondling loop crashed")
            self._notify(self._on_error, str(exc))
            return
        finally:
            self._end_timing()
            self._control.close()

        logger.info("Bondling run over: %d captured. %s",
                    self._captured, self._finish_message)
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
                logger.info("loop iter=%d count=%s captured=%d capturing=%s",
                            self._iteration, self._count, self._captured,
                            self._capturing)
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
        """One decision pass. Returns True when the run is over.

        Overlays first: the Echo Pact and the result screens draw over a map
        or a Pact-forming whose title still matches through them.
        """
        if self._holding_for_the_cursor():
            return False

        invite = wanted_invite.find_reply(
            self._control, self._geometry, self._accept_wanted_quest)
        if invite is not None:
            self._press("invite", invite)
            return False
        if self._sees(TPL_SUPPLIES, SUPPLIES_REGION):
            return self._finish(
                tr("Hết sushi: game mở bảng mua. Tác vụ không mua gì, dừng sau "
                "%d con đã bắt.") % self._captured)
        if self._sees(TPL_ECHO, ECHO_REGION):
            return self._close_echo_pact()
        if self._sees(TPL_SETTINGS, SETTINGS_REGION):
            return self._on_settings()
        if self._on_result():
            return False
        if self._on_missed():
            return bool(self._finish_message)
        self._try_again_since = None
        self._presses.pop("cancel", None)

        ready = self._find(TPL_READY, READY_REGION)
        if ready is not None:
            self._press("ready", ready)
            return False
        challenge = self._find(TPL_CHALLENGE, CHALLENGE_REGION)
        if challenge is not None and self._sees(TPL_PACT, TITLE_REGION):
            return self._on_pact_forming(challenge)
        if self._sees(TPL_MAP, TITLE_REGION):
            return self._on_map()
        self._sleep(POLL_SECONDS)       # loading, or a battle playing itself
        return False

    # ---------- the screens over everything ----------

    def _close_echo_pact(self) -> bool:
        """Never its own button: that spends star stones."""
        presses = self._presses.get("echo", 0)
        if presses >= PRESS_LIMIT:
            return self._finish(tr("Màn Echo Pact không đóng được, dừng để không "
                                "tiêu Star Stone. Đã bắt %d con.") % self._captured)
        logger.warning("Echo Pact open — closing it, nothing bought")
        if self._press("echo", self._geometry.point(ECHO_CLOSE)):
            self._presses["echo"] = presses + 1
        return False

    def _on_result(self) -> bool:
        """The caught card, a battle's result, rewards: tap each away."""
        if self._sees(TPL_CARD, CARD_REGION):
            if self._awaiting_catch:
                self._awaiting_catch = False
                self._check_remaining = True
                self._captured += 1
                self._stall.moved_on("caught")
                logger.info("%s captured (%d this run)",
                            self._target.name, self._captured)
        elif not (self._sees(TPL_TAP_CONTINUE, PROMPT_REGION)
                  or self._sees(TPL_FAILED, FAILED_REGION)):
            return False
        self._stall.moved_on("result")
        self._press("result", self._geometry.point(RESULT_TAP),
                    wait=AFTER_TAP_SECONDS, repeat=0)
        return True

    def _on_missed(self) -> bool:
        """"Pact Not Formed": wait for the game's own retry, else press it."""
        again = self._find(TPL_TRY_AGAIN, TRY_AGAIN_REGION)
        if again is None:
            return False
        self._stall.moved_on("missed")
        if self._cancel_on_miss:
            self._cancel_miss()
            return True
        now = time.monotonic()
        if self._try_again_since is None:
            self._try_again_since = now
            logger.info("Pact not formed — the game may retry by itself")
        if now - self._try_again_since >= TRY_AGAIN_WAIT_SECONDS:
            self._press("try_again", again)
            self._try_again_since = None
        else:
            self._sleep(POLL_SECONDS)
        return True

    def _cancel_miss(self) -> None:
        """Take the rewards of a miss instead of throwing another disc."""
        presses = self._presses.get("cancel", 0)
        if presses >= PRESS_LIMIT:
            self._finish(tr("Bấm Cancel %d lần mà màn bắt hụt không đóng.")
                         % presses)
            return
        if not self._press("cancel", self._geometry.point(MISS_CANCEL)):
            return
        self._presses["cancel"] = presses + 1
        if presses == 0:
            self._cancelled += 1
            logger.info("Pact not formed — cancelled for its rewards (%d this run)",
                        self._cancelled)
        self._awaiting_catch = False

    # ---------- the disc panel ----------

    def _on_settings(self) -> bool:
        """Put the panel as ``cancel_on_miss`` needs it, one press a pass.

        One the player left open is closed with nothing changed.
        """
        presses = self._presses.get("settings", 0)
        if presses >= SETTINGS_LIMIT:
            return self._finish(tr("Không chỉnh được bảng Configuring "
                                   "Pact-forming, tác vụ dừng."))
        where = SETTINGS_CANCEL
        if self._cancel_on_miss:
            where = self._setting_to_change() or SETTINGS_OK
        if self._press("settings", self._geometry.point(centre(where)), repeat=0):
            self._presses["settings"] = presses + 1
            if where == SETTINGS_OK:
                logger.info("Disc settings: Basic Disc, one a battle, no Bonded")
                self._settings_done = True
        return False

    def _setting_to_change(self) -> Optional[Point]:
        frame = self._control.reference_shot(gray=False)

        def around(place: Point, half: int):
            x, y = place
            box = ((x - half, y - half), (x + half + 1, y + half + 1))
            return geometry.cut(frame, geometry.middle(centre(box))).astype(int)

        lit = around(AUTO_LIT, 2)
        if (lit[..., 2] - lit[..., 0]).mean() < SWITCH_WARMTH:
            return AUTO_SWITCH
        for option in (BASIC_DISC, ONE_DISC, NO_BONDED):
            tick = around(option, TICK_HALF)
            if ((tick[..., 0] - tick[..., 2]) > TICK_BLUE).mean() < TICK_SHARE:
                return option
        return None

    # ---------- Pact-forming ----------

    def _on_pact_forming(self, challenge: Point) -> bool:
        self._presses.pop("open", None)
        if self._reached_goal:
            return self._finish_goal()
        if not self._opened:                    # opened by the player
            is_target = self._shows_target()
            if is_target is None and self._unread_name < NAME_LOOKS:
                self._unread_name += 1          # a banner across the name
                self._sleep(POLL_SECONDS)
                return False
            self._unread_name = 0
            # A name with no picture to compare is taken at the player's word.
            self._opened = self._check_remaining = (
                is_target if is_target is not None
                else self._target.id not in self._names)
        if self._opened and self._check_remaining:
            left = self._any_remaining()
            if left is None and self._unread_remaining < REMAINING_LOOKS:
                self._unread_remaining += 1     # the screen still fading in
                self._sleep(POLL_SECONDS)
                return False
            self._unread_remaining = 0
            self._check_remaining = False
            self._opened = bool(left)
        if not self._opened:
            # Another Bondling, or none left: the map is where to go on from.
            self._press("back", self._geometry.point(BACK))
            return False
        if self._cancel_on_miss and not self._settings_done:
            return self._open_settings()
        self._presses.pop("settings", None)
        # No progress sign here: a press that leads nowhere would restart the
        # stall clock on every press. The battle's own screens say it moved.
        if self._press("challenge", challenge):
            self._awaiting_catch = True
        return False

    def _shows_target(self) -> Optional[bool]:
        """Whether the name on Pact-forming is the target's; None when it is
        none that is known."""
        for bondling_id, path in self._names.items():
            if self._sees(path, NAME_REGION):
                return bondling_id == self._target.id
        return None

    def _any_remaining(self) -> Optional[bool]:
        """Whether "Remaining: N/99" is above 0. None when it is not readable."""
        frame = self._control.reference_shot(gray=True)
        label, zero = (read_image(path, cv2.IMREAD_GRAYSCALE)
                       for path in (TPL_REMAINING, TPL_REMAINING_ZERO))
        strip = geometry.cut(frame, REMAINING_REGION)
        _, score, _, (x, y) = cv2.minMaxLoc(
            cv2.matchTemplate(strip, label, cv2.TM_CCOEFF_NORMED))
        if score < self._accuracy:
            return None
        end = x + label.shape[1]
        digit = strip[max(0, y - 2):y + label.shape[0] + 2,
                      end + FIRST_DIGIT[0]:end + FIRST_DIGIT[1]]
        if digit.shape[0] < zero.shape[0] or digit.shape[1] < zero.shape[1]:
            return None
        found = cv2.matchTemplate(digit, zero, cv2.TM_CCOEFF_NORMED).max()
        return bool(found < ZERO_ACCURACY)

    def _open_settings(self) -> bool:
        presses = self._presses.get("open settings", 0)
        if presses >= PRESS_LIMIT:
            return self._finish(tr("Không mở được bảng Setting On ở màn "
                                   "Pact-forming, tác vụ dừng."))
        if self._press("open settings", self._geometry.point(SETTINGS_OPEN)):
            self._presses["open settings"] = presses + 1
        return False

    # ---------- the map ----------

    def _on_map(self) -> bool:
        self._presses.pop("echo", None)
        self._opened = self._check_remaining = False
        if self._reached_goal:
            return self._finish_goal()
        if not self._switch_to_target_map():
            return bool(self._finish_message)

        patch = self._count_patch()
        count = bondling_count.read(patch, self._digits)
        if count is None and bondling_count.shows_count(patch):
            return self._on_unnamed_count()
        if count is None:
            self._unreadable += 1
            if self._capturing or self._unreadable < UNREADABLE_LIMIT:
                self._sleep(POLL_SECONDS)
                return False
            return self._search()
        self._unreadable = self._unnamed = 0
        self._credit_unseen_catch(count)
        if count != self._count:
            logger.info("%s: %d waiting", self._target.name, count)
            self._stall.moved_on("count %d" % count)
            self._count = count
            self._presses.pop("open", None)
        if self._reached_goal:
            return self._finish_goal()

        self._zeros = self._zeros + 1 if count == 0 else 0
        if self._capturing and count == 0:
            if self._zeros < ZERO_PASSES:
                self._sleep(POLL_SECONDS)    # "+" is never pressed: look again
                return False
            self._capturing = False
        elif not self._capturing and count >= self._stock:
            logger.info("%s stocked to %d — capturing", self._target.name, count)
            self._capturing = True
        if self._capturing:
            return self._open_target()
        return self._search()

    def _credit_unseen_catch(self, count: int) -> None:
        """A catch whose card went by unseen still took one off the count."""
        if (self._awaiting_catch and self._count_at_open is not None
                and count < self._count_at_open):
            self._captured += 1
            self._stall.moved_on("caught")
            logger.info("%s captured, its card unseen (%d this run)",
                        self._target.name, self._captured)
        self._awaiting_catch = False

    def _switch_to_target_map(self) -> bool:
        """True when the map on screen is the target's."""
        to_heian = self._find(TPL_GO_HEIAN, GO_HEIAN_REGION)
        to_ominous = self._find(TPL_GO_OMINOUS, GO_OMINOUS_REGION)
        if to_heian is not None:
            here, arrow = OMINOUS, to_heian
        elif to_ominous is not None:
            here, arrow = HEIAN, to_ominous
        else:
            self._sleep(POLL_SECONDS)   # the map still sliding in
            return False
        if here == self._target.map:
            self._presses.pop("switch", None)
            return True
        presses = self._presses.get("switch", 0)
        if presses >= PRESS_LIMIT:
            self._finish(tr("Không sang được bản đồ %s. Đã bắt %d con.")
                         % (self._target.map, self._captured))
            return False
        logger.info("On %s — going to %s", here, self._target.map)
        if self._press("switch", arrow, wait=AFTER_MAP_SWITCH_SECONDS):
            self._presses["switch"] = presses + 1
        return False

    def _count_patch(self):
        frame = self._control.reference_shot(gray=False)
        x, y = SLOTS[self._target.slot]
        hx, hy = bondling_count.HALF_SIZE
        return geometry.cut(frame, geometry.middle(centre(((x - hx, y - hy), (x + hx, y + hy)))))

    def _on_unnamed_count(self) -> bool:
        """"×N" with N not read: at least one is waiting, but how many is not
        known. Enough to capture on; while stocking, Search is pressed a few
        times in the hope the number turns into one that reads, and then the
        stock is taken as reached rather than searched for without end."""
        self._unreadable = self._zeros = 0
        self._unnamed += 1
        if self._unnamed == 1:
            logger.warning("%s: a count is shown but its digits are not known",
                           self._target.name)
        if not self._capturing and self._unnamed > UNNAMED_SEARCHES:
            logger.info("%s: count still unread — capturing anyway",
                        self._target.name)
            self._capturing = True
        if self._capturing:
            return self._open_target()
        return self._search()

    def _open_target(self) -> bool:
        presses = self._presses.get("open", 0)
        if presses >= OPEN_LIMIT:
            return self._finish(tr("Bấm vào %s %d lần mà không mở được màn "
                                "Pact-forming. Đã bắt %d con.")
                                % (self._target.name, presses, self._captured))
        if self._press("open", self._geometry.point(centre(
                SLOTS[self._target.slot]))):
            self._presses["open"] = presses + 1
            self._opened = True
            self._count_at_open = self._count
        return False

    def _search(self) -> bool:
        search = self._find(TPL_SEARCH, SEARCH_REGION)
        if search is None:
            self._sleep(POLL_SECONDS)
            return False
        self._press("search", search, wait=AFTER_SEARCH_SECONDS)
        return False

    # ---------- shared ----------

    @property
    def _reached_goal(self) -> bool:
        return bool(self._captures_wanted) and \
            self._captured >= self._captures_wanted

    def _finish_goal(self) -> bool:
        return self._finish(tr("Đã bắt đủ %d con %s.")
                            % (self._captured, self._target.name))

    def _finish(self, message: str) -> bool:
        self._finish_message = message
        return True

    def _find(self, template_path: str, region: Region) -> Optional[Point]:
        return self._control.find(template_path, threshold=self._accuracy,
                                  region=self._geometry.region(region))

    def _sees(self, template_path: str, region: Region) -> bool:
        return self._find(template_path, region) is not None

    def _press(self, name: str, where: Point, wait: Optional[float] = None,
               repeat: Optional[float] = None) -> bool:
        """Press, unless the same thing was pressed a moment ago.

        True only for a click that was really sent.
        """
        now = time.monotonic()
        last = self._pressed_at.get(name)
        if last is not None and now - last < (
                REPEAT_SECONDS if repeat is None else repeat):
            self._sleep(POLL_SECONDS)
            return False
        sent = self._control.click(where)
        if sent:
            self._pressed_at[name] = now
        self._sleep(AFTER_CLICK_SECONDS if wait is None else wait)
        return bool(sent)
