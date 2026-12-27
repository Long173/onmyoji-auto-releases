"""Souls dungeon (Phụ bản ngự hồn) automation loop.

There are no roles. Every window runs the same loop: press Fight when the
button is lit, tap through the result screens, repeat. Only the room's leader
ever has a Fight button, so a member's window simply never finds one and just
taps its results — which is all a member has to do. The game recreates the room
and re-invites on its own, so there is nothing else to drive.

This used to be a per-window setting, leader or member, and getting it wrong was
the one way to break a co-op run: two "leaders" was harmless, but a leader set
as "member" sat in a full room forever. The button already says who leads.

Deciding whether Fight can be pressed is deliberately *not* a template match.
The lit and dead buttons carry the same lettering, so a greyscale template
matches both at 0.94, and matching in colour separates them by only 0.04 —
TM_CCOEFF_NORMED subtracts the mean, which cancels a uniform colour shift. The
colour is measured directly instead: mean saturation over a patch inside the
button was 149 lit against 4.5 dead, a 33x gap. See :mod:`geometry`.

That check earns its place: three seconds after a battle the room is back on
screen but the teammate has not rejoined, so the button is dead. A bot matching
only the button's shape would click there every single round.
"""
from __future__ import annotations

import logging
import time
from typing import Optional

import cv2

import geometry
import wanted_invite
from geometry import Point
from game_control import CaptureError, GameControl
from paths import template
from task_worker import Callback, TaskWorker
from i18n import tr

logger = logging.getLogger(__name__)

# --- Template images -------------------------------------------------------
# Cut from a live co-op room at 1124x633. Measured separation on that recording:
# fight 1.000 against 0.32 elsewhere; tapContinue 0.951 against 0.43.
TPL_FIGHT = template("SoulsDungeon", "fight.png")
TPL_TAP_CONTINUE = template("SoulsDungeon", "tapContinue.png")
# The inside of the stats icon on the result screen, not the "Victory" lettering:
# the word has shikigami artwork behind it that changes every battle, and an
# animated shine over it. Realm Raid's own result templates were tried first and
# do not match this screen at all (0.48 and 0.63 against a 0.9 threshold).
TPL_VICTORY = template("SoulsDungeon", "victory.png")
# The "+" ring an empty guest seat shows, cut from a live room. It is how
# "three players" is read: the room is full once neither seat shows it. Over
# every recorded room it scored 0.985-1.000 on an empty seat and at most 0.51
# on a taken one; nothing outside a room reaches 0.71.
TPL_EMPTY_SLOT = template("SoulsDungeon", "emptySlot.png")
# "You have too many Souls and have exceeded the max storage amount": the words on
# its two buttons, without the buttons. Other questions come on the same scroll
# with the same red and yellow pair, and whole buttons matched one of them
# ("Cancel" / "Confirm") at 0.91 and 0.94.
TPL_SOULS_FULL_CLEAR = template("SoulsDungeon", "soulsFullClear.png")
TPL_SOULS_FULL_DISMISS = template("SoulsDungeon", "soulsFullDismiss.png")

# --- Tuning ----------------------------------------------------------------
DEFAULT_ACCURACY = 0.9
# The icon is cut inside its frame, so no battlefield shows through it. Cut with
# the gap between the two icons, as it was, a teal leaf (2026-10-11) brought it
# to 0.86 and a dark red roof (2026-12-26) to 0.74, and Victory went untapped
# until the game moved on. Inside alone, the worst result screen scores 0.96.
VICTORY_ACCURACY = 0.75
EMPTY_SLOT_ACCURACY = 0.8
# The words score 0.92 or more with the size off by 1.5%; the best of 1,267 other
# frames, that other question among them, is 0.53.
SOULS_FULL_ACCURACY = 0.75
# How far apart in height the two words may sit and still be one row of buttons.
SOULS_FULL_ROW_TOLERANCE = 12
# How long the room must read full before Fight is pressed, with the "three
# players" option on. A seat's "+" can be hidden without the seat being taken:
# the game lays "Invitation sent." across it, and that scored 0.55 — a taken
# seat, to a single look. The banner is gone within a second in every
# recording, so the room has to read full this long, looked at every
# PARTY_POLL_SECONDS, and one "+" in between starts the wait again.
FULL_PARTY_CONFIRM_SECONDS = 3.0
PARTY_POLL_SECONDS = 1.0
LOOP_LOG_EVERY = 30


# A result screen is tapped at most this long after it appears.
BATTLE_POLL_SECONDS = 1.0
AFTER_FIGHT_SECONDS = 3.0
AFTER_TAP_SECONDS = 1.5
POPUP_SETTLE_SECONDS = 1.0
# How many passes with no result screen before the loop believes the battle is
# really over. One battle shows two result screens — the Victory banner and the
# reward screen — with a gap between them; a single-pass gap must not read as
# "back in the room, ready to count again".
RESULT_CLEAR_PASSES = 12
CAPTURE_RETRY_SECONDS = 1.0


class SoulsDungeonWorker(TaskWorker):
    """Runs the souls loop until stopped, or until the round count is reached."""

    # Longer than the default: a member's window shows nothing this loop knows
    # while its leader takes a break, and that is people, not a stuck screen.
    STALL_WARN_SECONDS = 10 * 60.0
    STALL_STOP_SECONDS = 30 * 60.0

    def __init__(
        self,
        hwnd: int,
        rounds: int = 0,
        accept_wanted_quest: bool = False,
        full_party: bool = False,
        accuracy: float = DEFAULT_ACCURACY,
        on_finished: Callback = None,
        on_error: Callback = None,
        control: Optional[GameControl] = None,
    ) -> None:
        if rounds < 0:
            raise ValueError("Rounds cannot be negative")
        super().__init__("SoulsDungeonWorker", hwnd, control, on_finished, on_error)
        self._rounds = rounds            # 0 means keep going until stopped
        self._accuracy = accuracy
        self._accept_wanted_quest = accept_wanted_quest

        self._fight_button = self._geometry.point(geometry.SOULS_FIGHT_BUTTON)
        self._fight_patch = self._geometry.region(geometry.SOULS_FIGHT_PATCH)
        # The same stats icon stands top left as a battle ends, before Victory.
        width, height = self._geometry.client_width, self._geometry.client_height
        self._lower_half = ((0, height // 2), (width, height))
        self._result_tap = self._geometry.point(geometry.SOULS_RESULT_TAP)
        # Three players: wait for both guest seats, not just the one teammate
        # that lights the Fight button. See _party_is_full.
        self._full_party = full_party
        self._guest_slots = self._geometry.region(geometry.SOULS_GUEST_SLOTS)
        self._full_since: Optional[float] = None
        self._waiting_logged = False

        self._completed = 0
        # Counting happens on the rising edge. The result screen sits there for
        # several seconds and the loop looks every second, so counting per pass
        # would score one battle as four or five.
        #
        # It starts *inside* the result state rather than outside it, and that
        # is the difference between a count that holds and one that drifts. A
        # run is usually started moments after the last was stopped, with the
        # previous battle's screen still on display; treating that as a rising
        # edge scores a battle this run never fought. Measured on a live log:
        # both windows wrote "Battle 1/9 finished" in the very second their
        # workers started, before a single Fight press, and the run then
        # reported three battles for the two it actually ran.
        self._in_result = True
        self._quiet_passes = 0
        self._invites_handled = 0

    @property
    def progress(self) -> int:
        """Battles finished. Counted from what this loop itself did."""
        return self._completed

    def run(self) -> None:
        logger.info(
            "Souls worker starting — rounds=%s — %s",
            self._rounds or "không giới hạn",
            self._control.describe(),
        )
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
            logger.exception("Souls loop crashed")
            self._notify(self._on_error, str(exc))
            return
        finally:
            self._end_timing()
            self._control.close()

        if finished:
            logger.info("Souls run finished after %d battles", self._completed)
            self._notify(
                self._on_finished,
                tr("Xong %d trận phụ bản ngự hồn.") % self._completed,
            )
        else:
            logger.info("Souls worker stopped after %d battles", self._completed)

    # ---------- main loop ----------

    def _loop(self) -> bool:
        """Returns True when the requested number of battles was reached."""
        while not self._stop_event.is_set():
            self._wait_while_paused()
            if self._stop_event.is_set():
                break
            self._iteration += 1
            if self._iteration % LOOP_LOG_EVERY == 1:
                logger.info(
                    "loop iter=%d done=%d/%s in_result=%s",
                    self._iteration,
                    self._completed,
                    self._rounds or "∞",
                    self._in_result,
                )
            try:
                self._control.begin_frame()
                if self._step():
                    return True
                self._end_pass()
            except CaptureError:
                # Transient: window resized, minimised or being recreated.
                self._capture_failed(CAPTURE_RETRY_SECONDS)
            finally:
                self._control.end_frame()
        return False

    def _step(self) -> bool:
        """One decision pass. Returns True when the run is over."""
        # Looking comes before the cursor check, clicking after it. A result
        # screen that came and went while the player's mouse sat on the game
        # used to go uncounted — the whole pass was skipped — and a run told to
        # stop after 30 battles fought more. Counting only reads the screen.
        holding = self._holding_for_the_cursor()
        invite = self._invite_target()
        # An invite modal covers the result screen. Its passes say nothing
        # about whether the result has gone, so they are not counted as quiet —
        # otherwise a long invite would let the same result count twice.
        on_result = invite is None and self._result_on_screen()
        souls_full = self._souls_full_target() if invite is None else None
        # The souls limit is asked over the reward screen, dimmed but mostly
        # still readable: seen through it the result counts, unseen it says
        # nothing, as with an invite.
        if invite is None and (on_result or souls_full is None):
            self._track_result(on_result)
        done = self._rounds > 0 and self._completed >= self._rounds
        if holding:
            return done

        # First: an invite modal covers the screen and swallows every click
        # underneath, so nothing else can make progress until it is answered.
        if invite is not None:
            self._answer_invite(invite)
            return False

        # Ahead of the result, which still matches behind the question: tapping
        # there does nothing, and the loop used to do only that.
        if souls_full is not None:
            self._dismiss_souls_full(souls_full)
            return done

        if on_result:
            self._tap_result()
            return done

        if self._handle_fight_button():
            return False

        if self._seat_is_empty():
            self._stall.restart()       # a member, waiting for a third player
        self._sleep(BATTLE_POLL_SECONDS)
        return False

    # ---------- handlers ----------

    def _find(self, template_path: str, accuracy: Optional[float] = None, **kwargs):
        return self._control.find(
            template_path,
            threshold=self._accuracy if accuracy is None else accuracy,
            **kwargs,
        )

    def _invite_target(self):
        """Where to answer a co-op Wanted Quest invite, or None. Only looks."""
        return wanted_invite.find_reply(
            self._control, self._geometry, self._accept_wanted_quest
        )

    def _answer_invite(self, target) -> None:
        """Answer the invite. Shared with every other task."""
        self._invites_handled += 1
        logger.info(
            "Wanted Quest invite: %s at %s (tổng %d)",
            "chấp nhận" if self._accept_wanted_quest else "từ chối",
            target,
            self._invites_handled,
        )
        self._control.click(target)
        self._sleep(POPUP_SETTLE_SECONDS)

    def _souls_full_target(self) -> Optional[Point]:
        """"Dismiss" on the souls limit question, or None. Only looks.

        Both buttons, side by side: "Dismiss" alone could belong to anything.
        """
        dismiss = self._find(TPL_SOULS_FULL_DISMISS, SOULS_FULL_ACCURACY, gray=False)
        if dismiss is None:
            return None
        clear = self._find(TPL_SOULS_FULL_CLEAR, SOULS_FULL_ACCURACY, gray=False)
        if clear is None or clear[0] >= dismiss[0]:
            return None
        if abs(clear[1] - dismiss[1]) > SOULS_FULL_ROW_TOLERANCE:
            return None
        return dismiss

    def _dismiss_souls_full(self, target: Point) -> None:
        """Close the question. Which souls to part with is the player's choice."""
        logger.info("Too many souls: Dismiss at %s", target)
        self._control.click(target)
        self._sleep(POPUP_SETTLE_SECONDS)

    def _result_on_screen(self) -> bool:
        """Whether a battle's end is showing: the Victory banner or the rewards."""
        return (self._find(TPL_TAP_CONTINUE) is not None
                or self._find(TPL_VICTORY, VICTORY_ACCURACY,
                              region=self._lower_half) is not None)

    def _track_result(self, on_result: bool) -> None:
        """Count a battle on the rising edge of its result screen, once.

        The screen lingers for several passes, so counting per pass would score
        one battle as four or five. Leaving it is debounced too: one battle
        shows *two* result screens — the Victory banner, then the reward
        screen — and between them is a moment where neither template matches.
        Clearing on the first such pass made the reward screen count as a
        second battle: a real run logged three battles in 44 seconds, two of
        them 6 and 16 seconds apart, which no real fight takes.
        """
        if on_result:
            self._stall.moved_on("result")
            self._quiet_passes = 0
            if not self._in_result:
                self._in_result = True
                self._completed += 1
                logger.info(
                    "Battle %d/%s finished", self._completed, self._rounds or "∞"
                )
            return
        self._quiet_passes += 1
        if self._quiet_passes >= RESULT_CLEAR_PASSES:
            self._in_result = False

    def _tap_result(self) -> None:
        """Tap the result screen away.

        Every window does this; on a member's it is all that happens. The Victory
        banner is tapped as well as the reward screen: it advances on its own
        but slowly.
        """
        # One spot serves both, and it is nowhere near the middle. The middle
        # is where the loot and the line-up are drawn, and tapping there opens a
        # reward instead of dismissing the screen — which is what players
        # reported runs sticking on. See geometry.SOULS_RESULT_TAP.
        self._control.click(self._result_tap)
        self._sleep(AFTER_TAP_SECONDS)

    def _fight_is_lit(self) -> bool:
        """Whether the Fight button can actually be pressed.

        Measured, not matched: see the module docstring.
        """
        try:
            patch = self._control.part_shot(self._fight_patch)
        except CaptureError:
            return False
        if patch.size == 0:
            return False
        saturation = float(cv2.cvtColor(patch, cv2.COLOR_BGR2HSV)[:, :, 1].mean())
        lit = saturation >= geometry.SOULS_FIGHT_LIT_SATURATION
        if not lit:
            logger.debug("Fight button not lit (saturation %.1f)", saturation)
        return lit

    def _handle_fight_button(self) -> bool:
        """Start the next battle, but only once the room is actually ready."""
        if self._find(TPL_FIGHT) is None:
            return False
        if not self._fight_is_lit():
            # In the room, teammates not back yet. Wait rather than click.
            self._sleep(BATTLE_POLL_SECONDS)
            self._stall.restart()
            return True
        if self._full_party and not self._party_is_full():
            self._sleep(PARTY_POLL_SECONDS)
            self._stall.restart()
            return True
        logger.info("Starting battle %d", self._completed + 1)
        self._control.click(self._fight_button)
        self._full_since = None
        self._waiting_logged = False
        self._sleep(AFTER_FIGHT_SECONDS)
        return True

    def _seat_is_empty(self) -> bool:
        return self._find(TPL_EMPTY_SLOT, EMPTY_SLOT_ACCURACY,
                          region=self._guest_slots) is not None

    def _party_is_full(self) -> bool:
        """Whether both guest seats have been taken, and stayed taken.

        One teammate is enough to light Fight, so the button cannot say this.
        An empty seat can: it shows a "+" ring. No ring is not proof on its
        own, though — "Invitation sent." covers it for a moment — so the room
        must read full for FULL_PARTY_CONFIRM_SECONDS before it counts.
        """
        empty = self._find(TPL_EMPTY_SLOT, EMPTY_SLOT_ACCURACY,
                           region=self._guest_slots)
        if empty is not None:
            if self._full_since is not None or not self._waiting_logged:
                logger.info("A seat is still empty at %s — waiting for the "
                            "third player", empty)
            self._full_since = None
            self._waiting_logged = True
            return False
        now = time.monotonic()
        if self._full_since is None:
            self._full_since = now
            logger.info("Both seats look taken — making sure before Fight")
            return False
        return now - self._full_since >= FULL_PARTY_CONFIRM_SECONDS
