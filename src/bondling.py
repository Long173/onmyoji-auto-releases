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

**One capture per visit to Pact-forming.** After a catch the task goes back to
the map and reads the count again, rather than reading "Remaining" — one more
reader for a number the map already shows.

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
import time
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import bondling_count
import geometry
import wanted_invite
from game_control import CaptureError, GameControl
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
TPL_ECHO = template("Bondling", "echoPact.png")
TPL_TRY_AGAIN = template("Bondling", "tryAgain.png")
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
ECHO_REGION: Region = bottom(((440, 520), (700, 610)))
TRY_AGAIN_REGION: Region = bottom(((560, 500), (820, 600)))
CARD_REGION: Region = ((600, 250), (780, 340))
READY_REGION: Region = ((940, 470), (1122, 633))
FAILED_REGION: Region = ((460, 335), (660, 395))
SUPPLIES_REGION: Region = ((380, 40), (860, 130))
PROMPT_REGION: Region = ((400, 590), (720, 633))

# The count under each of a map's four Bondlings, left to right. Pressing the
# count opens that Bondling.
SLOTS: Tuple[Point, ...] = ((211, 481), (395, 509), (613, 483), (836, 474))

# --- Fixed places to press -------------------------------------------------
BACK: Point = geometry.left((35, 33))
ECHO_CLOSE: Point = (842, 66)
RESULT_TAP: Point = bottom((560, 612))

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
        accept_wanted_quest: bool = False,
        accuracy: float = ACCURACY,
        on_finished: Callback = None,
        on_error: Callback = None,
        control: Optional[GameControl] = None,
        digits: Optional[bondling_count.Digits] = None,
    ) -> None:
        super().__init__("BondlingWorker", hwnd, control, on_finished, on_error)
        self._target = BY_ID[bondling]
        self._stock = max(1, min(bondling_count.MAX_COUNT, int(stock)))
        self._captures_wanted = max(0, int(captures))   # 0 = keep going
        self._accept_wanted_quest = accept_wanted_quest
        self._accuracy = accuracy
        self._digits = (digits if digits is not None
                        else bondling_count.load_digits(DIGITS_DIR))

        self._captured = 0
        self._capturing = False          # stock reached: fighting until none
        self._opened = False             # this run opened the Pact-forming up
        self._caught_here = False        # ...and caught one there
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
        if self._on_result():
            return False
        if self._on_missed():
            return False
        self._try_again_since = None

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
                self._caught_here = True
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

    # ---------- Pact-forming ----------

    def _on_pact_forming(self, challenge: Point) -> bool:
        self._presses.pop("open", None)
        if self._reached_goal:
            return self._finish_goal()
        if not self._opened or self._caught_here:
            # One the player opened may be another Bondling; after a catch the
            # map's count is what says whether to come back.
            self._opened = self._caught_here = False
            self._press("back", self._geometry.point(BACK))
            return False
        # No progress sign here: a press that leads nowhere would restart the
        # stall clock on every press. The battle's own screens say it moved.
        if self._press("challenge", challenge):
            self._awaiting_catch = True
        return False

    # ---------- the map ----------

    def _on_map(self) -> bool:
        self._presses.pop("echo", None)
        self._opened = self._caught_here = False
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
