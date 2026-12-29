"""Area Boss (Địa vực) automation loop: beat the day's three from the Add list.

Built from one hand-played session (recordings/area_boss, 167 frames): three
bosses beaten, one of them after a defeat.

    exploration map ──> Area Boss map ── Filter ──> list, tab "Add"
                             ^                            │ a row's Challenge
                             └──── X ──── boss panel <────┘
                                             │ ^
                                   Challenge v │ tap (won or lost)
                                      Ready ─> battle ─> result

The game rewards three different bosses a day and lets each be tried as often
as it takes, so a defeat is simply tried again — the player asked for exactly
that, with no cap. The lineup and the level are left as the player set them.

**The difficulty button names the difficulty it switches to, not the one in
force.** Pressed until it reads "Normal", it announces "Switched to Ultra", and
the other way round. The templates are named after what they *say*
(``saysNormal``, ``saysUltra``); :meth:`AreaBossWorker._difficulty_ready` is the
one place that turns that into what is being fought.

**An account without the button is on Normal.** It has no Ultra to switch to.
But every panel opens without its button, which drops in up to a second later,
so its absence only counts once it has lasted (``NO_BUTTON_PASSES``).

**A beaten boss is told by its score.** The panel reads "Score 0" until the boss
falls and a number from then on, which is how a run started after the player
beat one or two by hand knows to pass them over. The list itself shows nothing:
its rows look the same before and after.

Templates were scored on all 167 frames; worst on its own screen / best on any
other:

    filter       0.95 / 0.47     challenge    0.99 / 0.63 (dimmed by the shop)
    tabs         0.97 / 0.58     saysUltra    1.00 / 0.59 in its region
    mine         0.87 / 0.45     saysNormal   1.00 / 0.63
    row          0.96 / 0.52     scoreZero    1.00 / 0.68 (a real score)
    ready        0.94 / 0.56     victory      0.98 / 0.51
    supplies     1.00 / 0.52     failed       1.00 / 0.55
    entry        0.92 / 0.48, over the world maps in recordings/map*
    noButton     0.97 / 0.62 once the button has dropped in
"""
from __future__ import annotations

import logging
import time
from typing import Dict, Optional, Set

import geometry
import wanted_invite
from game_control import CaptureError, GameControl
from geometry import Point, Region, bottom, centre
from paths import template
from task_worker import Callback, TaskWorker
from i18n import tr

logger = logging.getLogger(__name__)

# --- Template images -------------------------------------------------------
TPL_ENTRY = template("AreaBoss", "entry.png")              # exploration map icon
TPL_FILTER = template("AreaBoss", "filter.png")
TPL_TABS = template("AreaBoss", "tabs.png")                # list open, any tab
TPL_MINE = template("AreaBoss", "mine.png")                # ...on the Add tab
TPL_ROW = template("AreaBoss", "rowChallenge.png")
TPL_CHALLENGE = template("AreaBoss", "challenge.png")
TPL_SAYS_NORMAL = template("AreaBoss", "saysNormal.png")  # so it is on Ultra
TPL_SAYS_ULTRA = template("AreaBoss", "saysUltra.png")    # so it is on Normal
TPL_NO_BUTTON = template("AreaBoss", "noButton.png")      # the heading by itself
TPL_SCORE_ZERO = template("AreaBoss", "scoreZero.png")
TPL_READY = template("AreaBoss", "ready.png")
TPL_VICTORY = template("AreaBoss", "victory.png")
TPL_FAILED = template("AreaBoss", "failed.png")
TPL_SUPPLIES = template("AreaBoss", "supplies.png")        # the AP shop
TPL_TAP_CONTINUE = template("SoulsDungeon", "tapContinue.png")

ACCURACY = 0.8

# --- Where each one is looked for (reference coordinates) ------------------
ENTRY_REGION: Region = ((0, 530), (1122, 633))
FILTER_REGION: Region = ((950, 0), (1122, 85))
TABS_REGION: Region = ((1030, 80), (1100, 190))
MINE_REGION: Region = ((830, 95), (950, 150))
ROWS_REGION: Region = ((920, 180), (1040, 620))
# The Chinese label sits above the price, the Global one below it.
CHALLENGE_REGION: Region = ((960, 455), (1122, 575))
DIFFICULTY_REGION: Region = ((215, 85), (295, 155))
SCORE_REGION: Region = ((840, 375), (1040, 420))
READY_REGION: Region = ((940, 470), (1122, 633))
VICTORY_REGION: Region = ((640, 500), (820, 570))
FAILED_REGION: Region = ((460, 335), (660, 395))
SUPPLIES_REGION: Region = ((380, 40), (860, 130))
PROMPT_REGION: Region = ((400, 590), (720, 633))

# Where the first row's Challenge sits and how far down each next one is. A row
# is known by its place, not by counting: a button hidden for one pass by a
# passing banner would otherwise rename every boss below it.
FIRST_ROW_Y = 231
ROW_PITCH = 136

# --- Fixed places to press -------------------------------------------------
ADD_TAB: Point = geometry.right((1058, 566))
CLOSE_PANEL: Point = centre((1062, 37))
# On the "Tap to continue" line itself: under the "get stronger" shortcuts of a
# defeat and left of a victory's Share, either of which would leave the task on
# a screen it does not know.
RESULT_TAP: Point = bottom((560, 612))

# --- Tuning ----------------------------------------------------------------
DAILY_BOSSES = 3
LOOP_LOG_EVERY = 30
POLL_SECONDS = 1.0
AFTER_TAP_SECONDS = 1.5
AFTER_CLICK_SECONDS = 1.5
AFTER_CHALLENGE_SECONDS = 3.0
CAPTURE_RETRY_SECONDS = 1.0
# The same thing is pressed at most once per this long. The difficulty button
# is a switch, so a second press on a slow change would undo the first.
REPEAT_SECONDS = 3.0
# After a result the map shows for one to three seconds, and then the game opens
# the boss's panel again by itself. Filter is left alone for this long.
PANEL_BACK_SECONDS = 5.0
# Passes in a row a panel must show a score before its boss is called beaten.
BEATEN_PASSES = 3
# ...and lack the difficulty button before the account is taken to have none.
NO_BUTTON_PASSES = 4
# Presses in a row that change nothing, after which it is not going to.
CHALLENGE_LIMIT = 5
READY_LIMIT = 5
SWITCH_LIMIT = 5
OPEN_LIMIT = 4
# Passes in a row with nothing to go on: a panel fading in costs one or two.
UNREADABLE_LIMIT = 10
EMPTY_LIST_LIMIT = 5


class AreaBossWorker(TaskWorker):
    """Beats the bosses on the Add list, top down, until the day's three are in."""

    def __init__(
        self,
        hwnd: int,
        ultra: bool = False,
        accept_wanted_quest: bool = False,
        accuracy: float = ACCURACY,
        on_finished: Callback = None,
        on_error: Callback = None,
        control: Optional[GameControl] = None,
    ) -> None:
        super().__init__("AreaBossWorker", hwnd, control, on_finished, on_error)
        self._ultra = ultra
        self._accept_wanted_quest = accept_wanted_quest
        self._accuracy = accuracy

        # Rows of the Add list, counted from the top. The order does not change
        # when a boss is beaten, so a row is a boss for the whole run.
        self._current: Optional[int] = None   # the one this run opened
        self._done: Set[int] = set()          # beaten, or given up on
        self._wins = 0
        self._beaten_before = 0               # found with a score already
        self._given_up = 0
        self._defeats = 0
        self._fought = False                  # Challenge pressed on _current

        # Runs of passes or presses that led nowhere; see the limits above.
        self._opens = 0
        self._switches = 0
        self._challenges = 0
        self._readies = 0
        self._unreadable = 0
        self._no_button = 0
        self._scored = 0
        self._empty = 0

        self._defeat_counted = False
        self._ready_left = False              # told the player about Ready
        self._result_at: Optional[float] = None   # when a result was last up
        self._pressed_at: Dict[str, float] = {}
        self._finish_message = ""

    @property
    def progress(self) -> int:
        """Bosses this run beat."""
        return self._wins

    def run(self) -> None:
        logger.info("Area Boss worker starting — difficulty=%s — %s",
                    self._difficulty_name, self._control.describe())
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
            logger.exception("Area Boss loop crashed")
            self._notify(self._on_error, str(exc))
            return
        finally:
            self._end_timing()
            self._control.close()

        logger.info("Area Boss run over: %d beaten, %d defeats. %s",
                    self._wins, self._defeats, self._finish_message)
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
                logger.info("loop iter=%d boss=%s beaten=%d defeats=%d",
                            self._iteration, self._current, self._wins,
                            self._defeats)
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
        # Counting only looks, so it happens before the cursor check: a result
        # that comes and goes under the player's mouse still counts.
        holding = self._holding_for_the_cursor()
        on_result = self._read_result()
        if holding:
            return False

        invite = wanted_invite.find_reply(
            self._control, self._geometry, self._accept_wanted_quest)
        if invite is not None:
            logger.info("Wanted Quest invite: %s",
                        "chấp nhận" if self._accept_wanted_quest else "từ chối")
            self._press("invite", invite)
            return False

        if self._sees(TPL_SUPPLIES, SUPPLIES_REGION):
            return self._finish(
                tr("Hết sushi: game mở bảng mua AP. Tác vụ không mua gì, dừng sau "
                "%d boss đã hạ.") % self._wins)
        if on_result:
            self._result_at = time.monotonic()
            self._stall.moved_on("result")
            self._press("result", self._geometry.point(RESULT_TAP),
                        wait=AFTER_TAP_SECONDS, repeat=0)
            return False

        challenge = self._find(TPL_CHALLENGE, CHALLENGE_REGION)
        if challenge is not None:
            self._empty = 0
            return self._on_panel(challenge)
        # Off the panel: whatever was pressed there did something.
        self._challenges = self._unreadable = self._scored = 0

        if self._sees(TPL_TABS, TABS_REGION):
            return self._on_list()
        self._empty = 0
        return self._on_the_way()

    def _on_the_way(self) -> bool:
        """The screens with one thing to press, and the battle with none."""
        ready = self._find(TPL_READY, READY_REGION)
        if ready is not None:
            return self._on_ready(ready)
        bosses = self._find(TPL_FILTER, FILTER_REGION)
        if bosses is not None:
            if self._day_is_done:
                return self._finish_the_day()
            if self._panel_is_coming_back:
                self._sleep(POLL_SECONDS)
            else:
                self._press("filter", bosses)
            return False
        entry = self._find(TPL_ENTRY, ENTRY_REGION)
        if entry is not None:
            logger.info("Exploration map — opening Area Boss")
            self._press("entry", entry)
            return False
        self._sleep(POLL_SECONDS)      # loading, or a battle playing itself
        return False

    def _on_ready(self, ready: Point) -> bool:
        """Start the battle, if it is one this run opened.

        One the player opened has a difficulty nobody checked, so it is theirs
        to start. The task carries on from its result.

        Some bosses only take certain lineups ("Deploy at least 3 SSR shiki").
        Ready then says so and stays, however often it is pressed. The boss is
        one of the day's three from its Challenge on, so it cannot be swapped.
        """
        if self._fought:
            if self._readies >= READY_LIMIT:
                return self._finish(
                    tr("Không vào trận được ở boss %d trong mục Add: đội hình chưa "
                    "đạt điều kiện của boss (ví dụ cần ít nhất 3 SSR). Con này đã "
                    "tính vào 3 con hôm nay, không đổi sang con khác được: sửa "
                    "đội hình cho đạt rồi bấm Bắt đầu lại. Lượt này hạ %d boss.")
                    % ((self._current or 0) + 1, self._wins))
            if self._press("ready", ready):
                self._readies += 1
            return False
        if not self._ready_left:
            self._ready_left = True
            logger.info("Lineup screen this run did not open — leaving Ready")
            self._announce(tr("Trận này bạn mở sẵn, tác vụ không chắc đúng độ khó "
                           "nên không bấm Ready. Bạn bấm Ready hoặc thoát ra, "
                           "tác vụ sẽ chạy tiếp."))
        self._sleep(POLL_SECONDS)
        self._stall.restart()           # waiting on the player, who was told
        return False

    # ---------- the result ----------

    def _read_result(self) -> bool:
        """Count a result on screen. True when there is one to tap away."""
        if self._sees(TPL_VICTORY, VICTORY_REGION):
            self._mark_beaten()
            return True
        if self._sees(TPL_FAILED, FAILED_REGION):
            if not self._defeat_counted:
                self._defeat_counted = True
                self._defeats += 1
                logger.info("Defeat %d — trying the same boss again",
                            self._defeats)
            return True
        self._defeat_counted = False
        return self._sees(TPL_TAP_CONTINUE, PROMPT_REGION)

    def _mark_beaten(self) -> None:
        """This run's win, once per boss."""
        # A victory left over from before the run belongs to no row of it; the
        # score on that boss's panel will tell.
        if self._current is None or self._current in self._done:
            return
        self._done = self._done | {self._current}
        self._wins += 1
        logger.info("Boss %d of the list beaten (%d this run)",
                    self._current + 1, self._wins)

    # ---------- the list ----------

    def _on_list(self) -> bool:
        if self._day_is_done:
            return self._finish_the_day()
        if not self._sees(TPL_MINE, MINE_REGION):
            logger.info("List is on another tab — pressing Add")
            self._press("add", self._geometry.point(ADD_TAB))
            return False

        rows = self._rows()
        if self._opens >= OPEN_LIMIT and self._current is not None:
            logger.warning("Boss %d of the list will not open — skipping it",
                           self._current + 1)
            self._done = self._done | {self._current}
            self._given_up += 1
            self._opens = 0
        left = [row for row in sorted(rows) if row not in self._done]
        if not left:
            return self._nothing_left(len(rows))

        self._empty = 0
        if left[0] != self._current:
            self._current = left[0]
            self._fought = False
            self._opens = self._switches = 0
        if self._press("row", rows[self._current]):
            logger.info("Opening boss %d of the list", self._current + 1)
            self._opens += 1
            self._no_button = 0
        return False

    def _rows(self) -> Dict[int, Point]:
        """Each boss's Challenge on the list, by its place from the top."""
        (left, top), (right, bottom) = self._geometry.region(ROWS_REGION)
        found = self._control.find_all(TPL_ROW, threshold=self._accuracy)
        first = self._geometry.point((0, FIRST_ROW_Y))[1]
        pitch = self._geometry.size((0, ROW_PITCH))[1]
        return {round((y - first) / pitch): (x, y) for x, y in found
                if left <= x <= right and top <= y <= bottom}

    def _nothing_left(self, rows: int) -> bool:
        """Every row seen is done. Trusted once it holds for a few passes."""
        self._empty += 1
        if self._empty < EMPTY_LIST_LIMIT:
            self._sleep(POLL_SECONDS)
            return False
        if not rows:
            return self._finish(tr("Mục Add chưa có boss nào. Thêm boss trong game "
                                "rồi bấm Bắt đầu lại."))
        skipped = (tr(", bỏ qua %d con không mở được") % self._given_up
                   if self._given_up else "")
        return self._finish(tr("Đã đánh hết mục Add: lượt này hạ %d boss%s.")
                            % (self._wins, skipped))

    # ---------- the boss panel ----------

    def _on_panel(self, challenge: Point) -> bool:
        self._opens = 0
        if self._current is None or self._current in self._done:
            if self._day_is_done:
                return self._finish_the_day()
            self._close_panel()
            return False

        if not self._difficulty_ready():
            return bool(self._finish_message)

        if not self._sees(TPL_SCORE_ZERO, SCORE_REGION):
            self._on_a_score()
            return False
        self._scored = 0

        if self._challenges >= CHALLENGE_LIMIT:
            return self._finish(
                tr("Bấm Challenge %d lần mà game không vào trận (có thể hôm nay đã "
                "hết lượt). Lượt này hạ %d boss.") % (CHALLENGE_LIMIT, self._wins))
        if self._press("challenge", challenge, wait=AFTER_CHALLENGE_SECONDS):
            self._challenges += 1
            self._stall.moved_on("challenge")
            self._readies = self._no_button = 0
            self._fought = True
        return False

    def _difficulty_ready(self) -> bool:
        """True once the boss is on the difficulty asked for.

        False leaves the pass there — with a finish message set when it is not
        going to happen. Never guessed: a difficulty that cannot be read is not
        fought.
        """
        says_wanted, says_other = (
            (TPL_SAYS_NORMAL, TPL_SAYS_ULTRA) if self._ultra
            else (TPL_SAYS_ULTRA, TPL_SAYS_NORMAL))
        if self._sees(says_wanted, DIFFICULTY_REGION):
            self._unreadable = self._switches = self._no_button = 0
            return True

        switch = self._find(says_other, DIFFICULTY_REGION)
        if switch is None:
            return self._ready_without_a_button()

        self._unreadable = self._no_button = 0
        if self._switches >= SWITCH_LIMIT:
            self._finish(tr("Boss này không chuyển sang %s được. Lượt này hạ %d boss.")
                         % (self._difficulty_name, self._wins))
        elif self._press("difficulty", switch):
            logger.info("Switching difficulty to %s", self._difficulty_name)
            self._switches += 1
        return False

    def _ready_without_a_button(self) -> bool:
        """No button to read: an account that only has Normal, or no telling."""
        if self._sees(TPL_NO_BUTTON, DIFFICULTY_REGION):
            self._no_button += 1
            if self._no_button < NO_BUTTON_PASSES:
                self._sleep(POLL_SECONDS)
                return False
            self._unreadable = 0
            if self._ultra:
                self._finish(tr("Acc này chưa có nút chuyển sang Ultra. Chọn Normal "
                             "rồi bấm Bắt đầu lại. Lượt này hạ %d boss.")
                             % self._wins)
                return False
            return True

        self._no_button = 0
        self._unreadable += 1
        if self._unreadable >= UNREADABLE_LIMIT:
            self._finish(tr("Không đọc được độ khó của boss, nên dừng thay vì "
                         "đánh nhầm. Lượt này hạ %d boss.") % self._wins)
        else:
            self._sleep(POLL_SECONDS)
        return False

    def _on_a_score(self) -> None:
        """The panel does not read "Score 0": beaten, if it stays that way."""
        self._scored += 1
        if self._scored < BEATEN_PASSES:
            self._sleep(POLL_SECONDS)
            return
        self._scored = 0
        if self._fought:
            # Its victory screen went by unseen — tapped away by the player.
            self._mark_beaten()
        else:
            logger.info("Boss %d of the list was beaten already",
                        self._current + 1)
            self._done = self._done | {self._current}
            self._beaten_before += 1
        self._close_panel()

    def _close_panel(self) -> None:
        self._press("close", self._geometry.point(CLOSE_PANEL))

    # ---------- shared ----------

    @property
    def _difficulty_name(self) -> str:
        return "Ultra" if self._ultra else "Normal"

    @property
    def _day_is_done(self) -> bool:
        return self._wins + self._beaten_before >= DAILY_BOSSES

    @property
    def _panel_is_coming_back(self) -> bool:
        return (self._result_at is not None
                and time.monotonic() - self._result_at < PANEL_BACK_SECONDS)

    def _finish_the_day(self) -> bool:
        return self._finish(tr("Hôm nay đã hạ đủ %d boss (lượt này hạ %d).")
                            % (DAILY_BOSSES, self._wins))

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

        True only for a click that was really sent: one withheld for the
        player's cursor changed nothing on screen.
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
