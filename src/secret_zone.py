"""Secret Zone (Phó bản bí mật) loop: clear the week's ten floors, then stop.

Built from one hand-played session on MuMu (recordings/sz_floor1, 79 frames:
floors 1 and 2 cleared) plus frames of the floor list scrolled and picked by
hand, and one PC frame of a week already finished.

    floor list ── challenge ──> (Ready) ──> battle ──> Victory / Defeat
        ^                                                   │ tap
        └───────────── loading, next floor picked ──────────┘

The task aims at the weekly rewards, not the speed ranking: floors already
cleared are passed over, a defeat is fought again with no cap, and the run ends
when the week's ten are done. The lineup is left as the player set it. A locked
lineup goes straight into battle; an unlocked one stops on Ready, which is
pressed.

**The floor to fight is the one that reads "Not cleared".** Floors below it
read "Locked", floors above show their clear time. After a win the game picks
the next floor by itself. A player who picks a cleared floor leaves "Not
cleared" on a grey, unpicked row; the picked row is the gold one, told apart by
its colour (saturation ~83 against ~10), since the text matches either way.

**The week is done when floor 10 is in sight and nothing reads "Not cleared"
or "Locked".** Floors open one after another, so floor 10 cleared means all ten
are. The list says it no other way that holds for every zone: some zones show
no clear times at all, so nothing here reads a time.

Templates were scored on every frame; worst on its own screen / best on any
other:

    zone         0.98 / 0.34     notCleared      0.96 / 0.52 (both row colours)
    challenge    0.97 / 0.46     locked          0.89 / 0.57 (a row cut in half)
    ten ("10.")  0.93 / 0.70     lineupUsed      0.98 / 0.34
    ready        0.90 / 0.41 (Area Boss's)       manual  0.93 / 0.41 (Duel's)

A zone without the speed ranking (seen on PC, 2026-12-21) ends a win on the
game's usual reward bag instead, with no "Lineup used". The bag (the red 祝 one)
is the same after Bondling, Exploration, Area Boss and Duel: on 3,665 recorded
frames it scores 0.94 or more only on reward screens (some with "Tap to
continue" still fading in) and at most 0.79 elsewhere, so it counts the floor.
Nothing here reads a time, since some zones show none. "Tap to continue" on its
own is only tapped away.

The defeat screen was not recorded. It is taken to be the game's usual one, as
in Area Boss and Realm Raid: "Get stronger via:" and the cracked drum. The
drum is matched in colour: in grey the victory drum scores 0.89 as the cracked
one, in colour at most 0.71 against 0.97 on real defeats (Realm Raid's).
"""
from __future__ import annotations

import logging
import time
from typing import Dict, Optional

import cv2
import numpy as np

import geometry
import wanted_invite
from game_control import CaptureError, GameControl
from geometry import Point, Region, bottom, centre
from paths import template
from task_worker import Callback, TaskWorker
from i18n import tr

logger = logging.getLogger(__name__)

# --- Template images -------------------------------------------------------
TPL_ZONE = template("SecretZone", "zone.png")                # list heading
TPL_CHALLENGE = template("SecretZone", "challenge.png")
TPL_NOT_CLEARED = template("SecretZone", "notCleared.png")   # gold, picked row
TPL_NOT_CLEARED_GREY = template("SecretZone", "notClearedGray.png")
TPL_LOCKED = template("SecretZone", "locked.png")
TPL_TEN = template("SecretZone", "ten.png")                  # floor 10's label
TPL_VICTORY = template("SecretZone", "lineupUsed.png")
TPL_REWARD_BAG = template("SecretZone", "rewardBag.png")      # the game's usual
TPL_TAP_CONTINUE = template("SoulsDungeon", "tapContinue.png")
TPL_READY = template("AreaBoss", "ready.png")
TPL_FAILED = template("AreaBoss", "failed.png")              # "Get stronger via:"
TPL_FAILED_DRUM = template("RealmRaid", "failed.png")
TPL_SUPPLIES = template("AreaBoss", "supplies.png")          # the AP shop
TPL_MANUAL = template("Duel", "manual.png")

ACCURACY = 0.8
# The bag: 0.94+ on every reward screen, at most 0.79 on anything else.
REWARD_BAG_ACCURACY = 0.9

# --- Where each one is looked for (reference coordinates) ------------------
ZONE_REGION: Region = ((60, 10), (260, 70))
CHALLENGE_REGION: Region = ((940, 470), (1100, 560))
LIST_REGION: Region = ((170, 115), (490, 555))
VICTORY_REGION: Region = ((520, 150), (720, 220))
REWARD_BAG_REGION: Region = ((380, 330), (740, 600))
PROMPT_REGION: Region = ((400, 590), (720, 633))
READY_REGION: Region = ((940, 470), (1122, 633))
FAILED_REGION: Region = ((460, 335), (660, 395))
DRUM_REGION: Region = ((300, 0), (820, 360))
SUPPLIES_REGION: Region = ((380, 40), (860, 130))
MANUAL_REGION: Region = ((0, 520), (170, 633))

# --- Fixed places to press -------------------------------------------------
# Below both result panels, clear of the victory's Share button.
RESULT_TAP: Point = bottom((560, 620))
# One drag moves the list about three rows. Up the screen shows later floors.
LIST_TOP: Point = geometry.left(centre((420, 140)))
LIST_BOTTOM: Point = geometry.left(centre((420, 500)))

# Half the size of the patch whose colour tells a picked row from the others,
# around the centre of its "Not cleared". The text is thin; the median is the
# row's own colour.
PATCH_HALF = (40, 8)
# A picked row is gold (saturation ~83), the others grey (~10).
PICKED_SATURATION = 40

# --- Tuning ----------------------------------------------------------------
FLOORS = 10
LOOP_LOG_EVERY = 30
POLL_SECONDS = 1.0
AFTER_CLICK_SECONDS = 1.5
AFTER_TAP_SECONDS = 1.5
AFTER_CHALLENGE_SECONDS = 3.0
AFTER_SCROLL_SECONDS = 1.0
CAPTURE_RETRY_SECONDS = 1.0
# The same thing is pressed at most once per this long.
REPEAT_SECONDS = 3.0
# Passes in a row the list must look finished before the week is called done:
# a list still fading in, or redrawn after a floor, can lack a row's text for
# a pass or two.
DONE_PASSES = 5
# The game turns Auto on by itself a moment into a battle. Only a Manual that
# stays this many passes is pressed.
MANUAL_PASSES = 3
# Presses in a row that change nothing, after which it is not going to.
CHALLENGE_LIMIT = 5
READY_LIMIT = 5
PICK_LIMIT = 4
SCROLL_LIMIT = 6


class SecretZoneWorker(TaskWorker):
    """Clears the Secret Zone's floors in order, until the week's ten are done."""

    def __init__(
        self,
        hwnd: int,
        accept_wanted_quest: bool = False,
        accuracy: float = ACCURACY,
        on_finished: Callback = None,
        on_error: Callback = None,
        control: Optional[GameControl] = None,
    ) -> None:
        super().__init__("SecretZoneWorker", hwnd, control, on_finished, on_error)
        self._accept_wanted_quest = accept_wanted_quest
        self._accuracy = accuracy

        self._wins = 0
        self._defeats = 0
        self._result_counted = False

        # Runs of passes or presses that led nowhere; see the limits above.
        self._challenges = 0
        self._readies = 0
        self._picks = 0
        self._scrolls = 0
        self._done_passes = 0
        self._manual_passes = 0

        self._pressed_at: Dict[str, float] = {}
        self._finish_message = ""

    @property
    def progress(self) -> int:
        """Floors this run cleared."""
        return self._wins

    def run(self) -> None:
        logger.info("Secret Zone worker starting — %s", self._control.describe())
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
            logger.exception("Secret Zone loop crashed")
            self._notify(self._on_error, str(exc))
            return
        finally:
            self._end_timing()
            self._control.close()

        logger.info("Secret Zone run over: %d floors cleared, %d defeats. %s",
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
                logger.info("loop iter=%d cleared=%d defeats=%d",
                            self._iteration, self._wins, self._defeats)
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
                "%d tầng đã qua.") % self._wins)
        if on_result:
            self._leave_list()
            self._stall.moved_on("result")
            self._press("result", self._geometry.point(RESULT_TAP),
                        wait=AFTER_TAP_SECONDS, repeat=0)
            return False

        if self._sees(TPL_ZONE, ZONE_REGION):
            challenge = self._find(TPL_CHALLENGE, CHALLENGE_REGION)
            if challenge is not None:
                return self._on_list(challenge)
        self._done_passes = 0

        ready = self._find(TPL_READY, READY_REGION)
        if ready is not None:
            return self._on_ready(ready)
        self._readies = 0
        self._leave_list()
        self._mind_auto()
        self._sleep(POLL_SECONDS)      # loading, or a battle playing itself
        return False

    # ---------- the result ----------

    def _read_result(self) -> bool:
        """Count a result on screen. True when there is one to tap away."""
        if (self._sees(TPL_VICTORY, VICTORY_REGION)
                or self._sees(TPL_REWARD_BAG, REWARD_BAG_REGION,
                              REWARD_BAG_ACCURACY)):
            if not self._result_counted:
                self._result_counted = True
                self._wins += 1
                logger.info("Floor cleared (%d this run)", self._wins)
            return True
        if (self._sees(TPL_FAILED, FAILED_REGION)
                or self._sees(TPL_FAILED_DRUM, DRUM_REGION, gray=False)):
            if not self._result_counted:
                self._result_counted = True
                self._defeats += 1
                logger.info("Defeat %d — fighting the same floor again",
                            self._defeats)
            return True
        if self._sees(TPL_TAP_CONTINUE, PROMPT_REGION):
            return True                 # leave the count as it is
        self._result_counted = False
        return False

    # ---------- the floor list ----------

    def _on_list(self, challenge: Point) -> bool:
        self._manual_passes = 0
        floor = self._not_cleared()
        if floor is not None:
            self._done_passes = self._scrolls = 0
            if self._is_picked(floor):
                return self._challenge(challenge)
            return self._pick(floor)

        locked = self._sees(TPL_LOCKED, LIST_REGION)
        if not locked and self._sees(TPL_TEN, LIST_REGION):
            return self._looks_finished()
        self._done_passes = 0
        return self._look_for_the_floor(locked)

    def _looks_finished(self) -> bool:
        """Floor 10 in sight, cleared: the week is done, once it holds."""
        self._done_passes += 1
        if self._done_passes < DONE_PASSES:
            self._sleep(POLL_SECONDS)
            return False
        if not self._wins:
            return self._finish(tr("Secret Zone tuần này đã qua đủ %d tầng từ trước, "
                                "tác vụ không đánh gì thêm.") % FLOORS)
        return self._finish(tr("Đã qua đủ %d tầng Secret Zone tuần này (lượt này "
                            "qua %d tầng).") % (FLOORS, self._wins))

    def _not_cleared(self) -> Optional[Point]:
        """Where the floor still to clear reads "Not cleared", picked or not."""
        return (self._find(TPL_NOT_CLEARED, LIST_REGION)
                or self._find(TPL_NOT_CLEARED_GREY, LIST_REGION))

    def _is_picked(self, floor: Point) -> bool:
        """Whether the row at ``floor`` is the gold one, the floor picked."""
        frame = self._control.full_shot()
        half_x, half_y = self._geometry.size(PATCH_HALF)
        x, y = floor
        patch = frame[max(0, y - half_y):y + half_y, max(0, x - half_x):x + half_x]
        if patch.size == 0:
            return False
        colour = np.median(patch.reshape(-1, 3), axis=0).astype(np.uint8)
        saturation = int(cv2.cvtColor(colour.reshape(1, 1, 3),
                                      cv2.COLOR_BGR2HSV)[0, 0, 1])
        return saturation >= PICKED_SATURATION

    def _challenge(self, challenge: Point) -> bool:
        self._picks = 0
        if self._challenges >= CHALLENGE_LIMIT:
            return self._finish(
                tr("Bấm challenge %d lần mà game không vào trận. Lượt này qua %d "
                "tầng.") % (CHALLENGE_LIMIT, self._wins))
        if self._press("challenge", challenge, wait=AFTER_CHALLENGE_SECONDS):
            logger.info("Challenging the floor not cleared yet")
            self._challenges += 1
            self._stall.moved_on("challenge")
        return False

    def _pick(self, floor: Point) -> bool:
        """The player left a cleared floor picked: pick the one to clear."""
        if self._picks >= PICK_LIMIT:
            return self._finish(tr("Không chọn được tầng chưa đánh. Bạn bấm vào "
                                "tầng ghi Not cleared rồi bấm Bắt đầu lại."))
        if self._press("pick", floor):
            logger.info("Picking the floor not cleared yet")
            self._picks += 1
        return False

    def _look_for_the_floor(self, locked: bool) -> bool:
        """No "Not cleared" in sight: scroll towards it.

        Locked floors come after it, so with one in sight it is further up;
        otherwise every row shown is cleared and it, or floor 10, is further
        down.
        """
        if self._scrolls >= SCROLL_LIMIT:
            return self._finish(tr("Không tìm thấy tầng nào ghi Not cleared trong "
                                "danh sách. Lượt này qua %d tầng.") % self._wins)
        if locked:
            start, end = LIST_TOP, LIST_BOTTOM
        else:
            start, end = LIST_BOTTOM, LIST_TOP
        if self._control.drag(self._geometry.point(start),
                              self._geometry.point(end)):
            self._scrolls += 1
        self._sleep(AFTER_SCROLL_SECONDS)
        return False

    def _leave_list(self) -> None:
        """Off the list: whatever was pressed there did something."""
        self._challenges = self._picks = self._scrolls = 0

    # ---------- before and during a battle ----------

    def _on_ready(self, ready: Point) -> bool:
        """An unlocked lineup waits on Ready. One that never takes it has a
        lineup the floor refuses."""
        self._leave_list()
        if self._readies >= READY_LIMIT:
            return self._finish(tr("Bấm Ready %d lần mà trận không bắt đầu: đội "
                                "hình chưa hợp lệ. Sửa đội hình rồi bấm Bắt đầu "
                                "lại.") % READY_LIMIT)
        if self._press("ready", ready):
            self._readies += 1
            self._stall.moved_on("ready")
        return False

    def _mind_auto(self) -> None:
        """Turn Auto on if the battle stays on Manual."""
        manual = self._find(TPL_MANUAL, MANUAL_REGION)
        if manual is None:
            self._manual_passes = 0
            return
        self._manual_passes += 1
        if self._manual_passes >= MANUAL_PASSES and self._press("manual", manual):
            logger.info("Battle left on Manual — switching to Auto")
            self._manual_passes = 0

    # ---------- shared ----------

    def _finish(self, message: str) -> bool:
        self._finish_message = message
        return True

    def _find(self, template_path: str, region: Region,
              accuracy: Optional[float] = None, gray: bool = True) -> Optional[Point]:
        return self._control.find(
            template_path, threshold=self._accuracy if accuracy is None else accuracy,
            region=self._geometry.region(region), gray=gray)

    def _sees(self, template_path: str, region: Region,
              accuracy: Optional[float] = None, gray: bool = True) -> bool:
        return self._find(template_path, region, accuracy, gray) is not None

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
