"""The souls dungeon loop.

Nothing here touches Windows: the capture and the clicks are stubbed, so these
run headless and never post input anywhere.

The two things worth pinning hardest:

* **Counting on the rising edge.** The result screen sits there for several
  seconds while the loop looks every second, so counting per pass would score
  one battle as four or five — and with a round limit, that ends the run early.
* **Not pressing a dead Fight button.** Three seconds after a battle the room is
  back but the teammate has not rejoined, so the button is grey. Shape alone
  cannot tell; the colour can.
"""
from __future__ import annotations

import threading
import time
from pathlib import Path

import cv2
import numpy as np
import pytest

import geometry
import souls_dungeon
from conftest import bare_control
from game_control import read_image
from souls_dungeon import SoulsDungeonWorker

REFERENCE = geometry.REFERENCE_CLIENT_SIZE
SETTLE = 0.4


class StubControl:
    """Returns whichever templates the test set up, and records clicks."""

    def __init__(self, hwnd, matches=None, saturation=200.0):
        self.client_width, self.client_height = REFERENCE
        self.clicks: list = []
        # False stands in for the real control refusing to click
        # because the player's own cursor is over the game window.
        self.clicking = True
        self.closed = False
        self.matches = dict(matches or {})
        self.saturation = saturation
        self.frames_begun = 0
        self.frames_ended = 0

    def describe(self):
        return "stub control"

    def find(self, template_path, threshold=0.9, region=None, gray=True, delay=0.1):
        time.sleep(0.001)  # keep the loop from spinning the CPU flat out
        return self.matches.get(template_path)

    def part_shot(self, region, gray=False):
        """A patch whose mean HSV saturation is exactly what the test asked for.

        Built in BGR directly rather than via cvtColor(HSV2BGR): that round trip
        is lossy by a unit or two, which is invisible against the real 4.5-vs-149
        gap but enough to flip a value sitting on the threshold.

        OpenCV defines saturation as (max - min) / max * 255. With max pinned at
        255, a channel minimum of 255 - s gives exactly s.
        """
        (x1, y1), (x2, y2) = region
        height, width = max(1, y2 - y1), max(1, x2 - x1)
        low = max(0, 255 - int(round(self.saturation)))
        patch = np.zeros((height, width, 3), dtype=np.uint8)
        patch[:, :, 0] = low     # blue
        patch[:, :, 1] = low     # green
        patch[:, :, 2] = 255     # red — the max channel
        return patch

    def withholding_clicks(self):
        """Whether the real control would refuse to click right now.

        `clicking = False` stands for the player's own cursor resting over the
        game window. The loops ask this before a pass, so a stub that cannot
        answer it makes every loop run passes the real one would skip.
        """
        return not self.clicking

    def click(self, point):
        self.clicks.append(tuple(point))

    def close(self):
        self.closed = True

    def begin_frame(self):
        self.frames_begun += 1

    def end_frame(self):
        self.frames_ended += 1

    def invalidate_frame(self):
        pass

    def last_frame(self):
        return None


@pytest.fixture
def worker(monkeypatch):
    """Builds workers backed by StubControl and tears them down afterwards."""
    created: list = []

    def build(matches=None, saturation=200.0, armed=True, **kwargs):
        control = StubControl(1, matches, saturation)
        made = SoulsDungeonWorker(hwnd=1, control=control, **kwargs)
        if armed:
            # Most tests here are about what happens *during* a run, so they
            # skip past the start-up guard and begin as a worker does once the
            # screen it started on has cleared. The guard itself is covered by
            # the two tests named for it, which pass armed=False.
            made._in_result = False
            made._quiet_passes = souls_dungeon.RESULT_CLEAR_PASSES
        created.append(made)
        return made

    # Keep the loop brisk: the real waits are seconds long.
    monkeypatch.setattr(souls_dungeon, "BATTLE_POLL_SECONDS", 0.01)
    monkeypatch.setattr(souls_dungeon, "AFTER_FIGHT_SECONDS", 0.01)
    monkeypatch.setattr(souls_dungeon, "AFTER_TAP_SECONDS", 0.01)
    monkeypatch.setattr(souls_dungeon, "POPUP_SETTLE_SECONDS", 0.01)
    yield build

    for made in created:
        made.stop()
        if made.ident is not None:
            made.join(3)


# ── configuration ───────────────────────────────────────────────────────────


def test_there_is_no_role_to_choose(worker):
    """Leader and member run the same loop; the Fight button decides."""
    with pytest.raises(TypeError):
        worker(role="member")


def test_rejects_a_negative_round_count(worker):
    with pytest.raises(ValueError):
        worker(rounds=-1)


# ── counting ────────────────────────────────────────────────────────────────


def test_a_result_screen_already_up_at_the_start_is_not_counted(worker):
    """It belongs to a battle this run did not fight.

    Starting the task moments after stopping it — with the last battle's screen
    still on display — used to score that screen immediately. A live log has
    both windows writing "Battle 1/9 finished" in the same second their workers
    started, before a single Fight press; the run went on to fight two battles
    and reported three.
    """
    made = worker(matches={souls_dungeon.TPL_TAP_CONTINUE: (561, 610)},
                  armed=False)

    made._step()
    made._step()

    assert made.progress == 0, "counted a battle it never fought"
    assert made._control.clicks, "it should still tap the leftover screen away"


def test_the_first_real_battle_after_that_start_is_counted(worker):
    """The guard must delay the count, not lose it."""
    made = worker(matches={souls_dungeon.TPL_TAP_CONTINUE: (561, 610)},
                  armed=False)

    made._step()                                   # the leftover screen
    made._control.matches.clear()                  # it clears; the room is back
    for _ in range(souls_dungeon.RESULT_CLEAR_PASSES):
        made._step()
    made._control.matches[souls_dungeon.TPL_TAP_CONTINUE] = (561, 610)
    made._step()                                   # a battle this run fought

    assert made.progress == 1


def test_a_result_screen_counts_once_however_long_it_lingers(worker):
    """It sits there for seconds; the loop looks every second."""
    made = worker(matches={souls_dungeon.TPL_TAP_CONTINUE: (561, 610)})
    made.start()
    time.sleep(SETTLE)
    made.stop()
    made.join(3)

    assert made._iteration > 3, "the loop barely ran; the test proves nothing"
    assert made.progress == 1, (
        "counted %d battles from one result screen over %d passes"
        % (made.progress, made._iteration)
    )


def test_one_quiet_pass_is_not_enough_to_count_again(worker):
    """A gap of one pass is the seam between a battle's two result screens."""
    made = worker(matches={souls_dungeon.TPL_TAP_CONTINUE: (561, 610)})

    made._step()                       # sees the result, counts 1
    assert made.progress == 1
    made._control.matches.clear()      # one pass with nothing matching
    made._step()
    assert made.progress == 1, "counted again while nothing was on screen"

    made._control.matches[souls_dungeon.TPL_TAP_CONTINUE] = (561, 610)
    made._step()
    assert made.progress == 1, "one quiet pass was taken as a new battle"


def test_both_result_screens_are_tapped_in_the_same_bare_spot(worker):
    """One spot serves both, and the point is which spot, not how many.

    They used to differ, and the reward screen's was the middle of the screen —
    where the loot and the line-up are drawn. Players reported runs sticking
    there: the tap opened a reward instead of dismissing the screen.
    """
    made = worker(matches={souls_dungeon.TPL_VICTORY: (840, 512)})
    made._step()
    assert made._control.clicks == [made._result_tap]

    made._control.clicks.clear()
    made._control.matches = {souls_dungeon.TPL_TAP_CONTINUE: (561, 610)}
    made._step()
    assert made._control.clicks == [made._result_tap], "the two screens diverged"


def test_the_result_tap_stays_off_the_loot_and_the_line_up(worker):
    """The avatars sit at (680, 320) and (790, 320) on a 1124x633 client."""
    made = worker()
    x, y = made._result_tap

    for avatar in ((680, 320), (790, 320)):
        assert abs(x - avatar[0]) > 120 or abs(y - avatar[1]) > 80, (
            "the tap at %s sits on the avatar at %s" % ((x, y), avatar))
    middle = (geometry.REFERENCE_CLIENT_SIZE[0] // 2,
              geometry.REFERENCE_CLIENT_SIZE[1] // 2)
    assert abs(x - middle[0]) > 200, "back in the middle, where the loot is"


def test_the_result_tap_does_not_land_on_the_fight_button(worker):
    """A tap arriving one pass late would otherwise press Fight blind.

    Fight is gated on the button being lit, because for a few seconds after a
    battle the room is back but the teammates are not. A tap that fell on the
    button would walk straight past that check.
    """
    made = worker()
    x, y = made._result_tap
    (bx1, by1), (bx2, by2) = made._fight_patch

    assert not (bx1 <= x <= bx2 and by1 <= y <= by2), "the tap is on the button"
    assert y < by1 - 20, "only %dpx above the Fight button" % (by1 - y)


def test_one_battle_showing_both_result_screens_counts_once(worker):
    """The gap between Victory and the reward screen used to reset the edge.

    A real run logged three battles in 44 seconds — two of them 6 and 16
    seconds apart, which no fight takes.
    """
    made = worker(matches={souls_dungeon.TPL_VICTORY: (840, 512)})

    made._step()                                   # Victory
    assert made.progress == 1
    made._control.matches.clear()                  # the gap between the two
    made._step()
    made._control.matches = {souls_dungeon.TPL_TAP_CONTINUE: (561, 610)}
    made._step()                                   # reward screen

    assert made.progress == 1, "the two screens of one battle counted twice"


def test_a_genuinely_new_battle_still_counts(worker):
    """The debounce must not swallow the next battle."""
    made = worker(matches={souls_dungeon.TPL_TAP_CONTINUE: (561, 610)})

    made._step()
    assert made.progress == 1
    made._control.matches.clear()
    for _ in range(souls_dungeon.RESULT_CLEAR_PASSES):
        made._step()
    made._control.matches = {souls_dungeon.TPL_TAP_CONTINUE: (561, 610)}
    made._step()

    assert made.progress == 2


def test_the_victory_banner_counts_as_the_same_battle(worker):
    """Victory then the reward screen is one battle, not two."""
    made = worker(matches={souls_dungeon.TPL_VICTORY: (840, 512)})

    made._step()
    assert made.progress == 1
    # The banner gives way to the reward screen without returning to the room.
    made._control.matches = {souls_dungeon.TPL_TAP_CONTINUE: (561, 610)}
    made._step()

    assert made.progress == 1, "the same battle was counted twice"


def test_the_run_ends_at_the_requested_round_count(worker):
    done = threading.Event()
    messages: list = []

    made = worker(
        matches={souls_dungeon.TPL_TAP_CONTINUE: (561, 610)},
        rounds=1,
        on_finished=lambda msg: (messages.append(msg), done.set()),
    )
    made.start()

    assert done.wait(3), "on_finished never fired"
    made.join(3)
    assert not made.is_alive()
    assert made.progress == 1
    assert "1 trận" in messages[0]


def test_zero_rounds_means_it_keeps_going(worker):
    done = threading.Event()
    made = worker(
        matches={souls_dungeon.TPL_TAP_CONTINUE: (561, 610)},
        rounds=0,
        on_finished=lambda _msg: done.set(),
    )
    made.start()

    assert not done.wait(1.0), "it stopped even though no limit was set"
    assert made.is_alive()
    # Still on the same result screen, so still one battle — the loop running on
    # is what "no limit" means, not the count climbing.
    assert made.progress == 1
    assert made._iteration > 3, "the loop stalled rather than kept going"


# ── the Fight button ────────────────────────────────────────────────────────


def test_a_lit_button_is_pressed(worker):
    made = worker(matches={souls_dungeon.TPL_FIGHT: (1072, 562)}, saturation=149)

    assert made._step() is False
    assert made._control.clicks == [made._fight_button]


def test_a_dead_button_is_left_alone(worker):
    """Right after a battle the room is back but the teammate is not."""
    made = worker(matches={souls_dungeon.TPL_FIGHT: (1072, 562)}, saturation=4.5)

    made._step()
    made._step()

    assert made._control.clicks == [], "it pressed a Fight button that was greyed out"


@pytest.mark.parametrize(
    "saturation, pressed",
    [(4.5, False), (40, False), (79, False), (81, True), (149, True), (200, True)],
)
def test_the_saturation_threshold(worker, saturation, pressed):
    """Measured on real frames: 4.5 when dead, 149 when lit."""
    made = worker(matches={souls_dungeon.TPL_FIGHT: (1072, 562)}, saturation=saturation)

    made._step()

    assert bool(made._control.clicks) is pressed


def test_every_window_presses_a_lit_fight_button(worker):
    """No roles any more: whichever window shows the button is the leader."""
    made = worker(matches={souls_dungeon.TPL_FIGHT: (1072, 562)}, saturation=200)

    made._step()

    assert made._control.clicks, "a window with a lit Fight button did not press it"


def test_a_window_without_the_button_presses_nothing(worker):
    """A member's screen has no Fight button, so it just waits for the result."""
    made = worker(matches={}, saturation=200)

    made._step()
    made._step()

    assert made._control.clicks == []


# ── the invite, which blocks every task ─────────────────────────────────────


def test_an_invite_is_answered_before_anything_else(worker, monkeypatch):
    """The modal swallows clicks underneath, so nothing else can progress."""
    monkeypatch.setattr(
        souls_dungeon.wanted_invite, "find_reply",
        lambda control, layout, accept: (500, 400),
    )
    made = worker(matches={souls_dungeon.TPL_FIGHT: (1072, 562)}, saturation=200)

    made._step()

    assert made._control.clicks == [(500, 400)], "it acted on the board under a modal"


def test_the_reply_follows_the_app_wide_setting(worker, monkeypatch):
    seen = []
    monkeypatch.setattr(
        souls_dungeon.wanted_invite, "find_reply",
        lambda control, layout, accept: seen.append(accept) or None,
    )
    made = worker(accept_wanted_quest=True)

    made._step()

    assert seen == [True]


# ── lifecycle ───────────────────────────────────────────────────────────────


def test_stop_ends_the_thread_promptly(worker):
    made = worker()
    made.start()
    time.sleep(SETTLE)
    assert made._iteration > 0, "the loop never ran"

    started = time.time()
    made.stop()
    made.join(3)

    assert not made.is_alive()
    assert time.time() - started < 1.0
    assert made._control.closed, "GDI handles were not released"


def test_pause_freezes_the_loop(worker):
    made = worker()
    made.start()
    time.sleep(SETTLE)
    made.pause()
    time.sleep(0.1)
    before = made._iteration
    time.sleep(SETTLE)

    assert made._iteration == before, "the loop kept running while paused"
    assert made.is_paused

    made.resume()
    time.sleep(SETTLE)
    assert made._iteration > before


def test_one_cached_frame_per_pass(worker):
    made = worker()
    made.start()
    time.sleep(SETTLE)
    made.stop()
    made.join(3)

    assert made._control.frames_begun == made._control.frames_ended
    assert made._control.frames_begun >= made._iteration - 1


# ── the player's cursor over the game ───────────────────────────────────────
#
# Clicks are withheld while the cursor rests on the game window, and the whole
# pass used to be skipped with them — so a battle whose result screen came and
# went under the player's mouse was never counted, and "Dừng sau 30 trận" ran
# past 30. Counting only looks; it is the clicking that has to wait.

RESULT = {souls_dungeon.TPL_TAP_CONTINUE: (561, 610)}


@pytest.fixture
def quick_hold(monkeypatch):
    import task_worker

    monkeypatch.setattr(task_worker, "CURSOR_HOLD_POLL_SECONDS", 0.01)


def test_a_result_under_the_cursor_is_still_counted(worker, quick_hold):
    made = worker(matches=dict(RESULT))
    made._control.clicking = False

    made._step()

    assert made.progress == 1, "the battle went uncounted because of the cursor"
    assert made._control.clicks == [], "clicked while the player had the mouse"


def test_a_result_lingering_under_the_cursor_counts_once(worker, quick_hold):
    made = worker(matches=dict(RESULT))
    made._control.clicking = False

    for _ in range(souls_dungeon.RESULT_CLEAR_PASSES * 3):
        made._step()

    assert made.progress == 1


def test_once_the_cursor_leaves_the_same_result_is_tapped_not_recounted(
        worker, quick_hold):
    made = worker(matches=dict(RESULT))
    made._control.clicking = False
    made._step()
    made._control.clicking = True

    made._step()

    assert made.progress == 1
    assert made._control.clicks, "the result screen was never tapped away"


def test_the_round_limit_is_reached_under_the_cursor_too(worker, quick_hold):
    made = worker(matches=dict(RESULT), rounds=1)
    made._control.clicking = False

    assert made._step() is True, "ran past the round limit"


def test_an_invite_over_the_result_does_not_count_it_twice(worker, monkeypatch):
    """The invite hides the result for a while; that is not the result ending."""
    made = worker(matches=dict(RESULT))
    made._step()                                         # counted: 1
    made._control.matches.clear()                        # result hidden ...
    monkeypatch.setattr(souls_dungeon.wanted_invite, "find_reply",
                        lambda control, layout, accept: (500, 400))
    for _ in range(souls_dungeon.RESULT_CLEAR_PASSES + 2):
        made._step()                                     # ... by an invite
    monkeypatch.setattr(souls_dungeon.wanted_invite, "find_reply",
                        lambda control, layout, accept: None)
    made._control.matches.update(RESULT)                 # still the same result
    made._step()

    assert made.progress == 1


# ── a Victory banner with something behind its icons ────────────────────────
#
# Reported 2026-10-11 from a two-window run: one window tapped its result, the
# other sat on Victory for twenty seconds. Its recording showed a teal leaf on
# the battlefield behind the stats icon, which the template carries, and the
# match fell to 0.86 under the usual 0.9.

# Reported again on 2026-12-26 with a dark red roof behind both icons: 0.74. The
# template is now the inside of the stats icon alone, with no battlefield in it.

VICTORY_FRAMES = [Path(__file__).parent / "fixtures" / "souls" / name
                  for name in ("victory_leaf.png", "victory_red_roof.png")]


class FrameControl(StubControl):
    """Matches the real templates against one saved frame, at the asked threshold."""

    def __init__(self, frame):
        super().__init__(1)
        self.frame = frame

    def find(self, template_path, threshold=0.9, region=None, gray=True, delay=0.1):
        template = read_image(template_path, cv2.IMREAD_GRAYSCALE)
        if template.shape[0] > self.frame.shape[0] or template.shape[1] > self.frame.shape[1]:
            return None
        scores = cv2.matchTemplate(self.frame, template, cv2.TM_CCOEFF_NORMED)
        _, best, _, (x, y) = cv2.minMaxLoc(scores)
        return (x, y) if best > threshold else None


@pytest.mark.parametrize("path", VICTORY_FRAMES, ids=lambda path: path.stem)
def test_a_victory_banner_is_seen_whatever_is_behind_its_icons(path):
    frame = read_image(str(path), cv2.IMREAD_GRAYSCALE)
    made = SoulsDungeonWorker(hwnd=1, control=FrameControl(frame))

    assert made._result_on_screen(), "sat on Victory without tapping it"


def test_the_victory_threshold_stays_clear_of_other_screens():
    """0.96 is the worst Victory; see souls_dungeon for every other screen."""
    assert 0.62 + 0.1 <= souls_dungeon.VICTORY_ACCURACY <= 0.96 - 0.1


def test_the_stats_icon_in_the_top_corner_is_not_victory():
    """It stands there while the last blow is still playing."""
    icon = read_image(souls_dungeon.TPL_VICTORY, cv2.IMREAD_COLOR)
    frame = np.zeros((633, 1122, 3), np.uint8)
    frame[43:43 + icon.shape[0], 55:55 + icon.shape[1]] = icon
    control = bare_control(client=(1122, 633))
    control._caching, control._frame_cache = True, {False: frame}
    made = SoulsDungeonWorker(hwnd=1, control=control)
    assert not made._result_on_screen()

    lower = np.zeros_like(frame)
    lower[499:499 + icon.shape[0], 854:854 + icon.shape[1]] = icon
    control._frame_cache = {False: lower}
    assert made._result_on_screen()


def test_a_result_screen_is_tapped_within_a_second_or_so():
    assert souls_dungeon.BATTLE_POLL_SECONDS <= 1.0


def test_the_gap_between_the_two_result_screens_is_still_twelve_seconds():
    assert souls_dungeon.BATTLE_POLL_SECONDS * souls_dungeon.RESULT_CLEAR_PASSES >= 12


# ── three players ───────────────────────────────────────────────────────────
#
# One teammate lights Fight, so the button cannot say whether the room is full.
# An empty guest seat shows a "+" ring; with the option on, Fight waits until
# neither seat shows it — and has shown none for FULL_PARTY_CONFIRM_SECONDS,
# because "Invitation sent." lays itself across an empty seat's ring for a
# moment and reads, to one look, like a taken seat.

ROOM = {souls_dungeon.TPL_FIGHT: (1072, 562)}
EMPTY_SEAT = {souls_dungeon.TPL_EMPTY_SLOT: (932, 223)}


@pytest.fixture
def quick_party(monkeypatch):
    monkeypatch.setattr(souls_dungeon, "FULL_PARTY_CONFIRM_SECONDS", 0.05)
    monkeypatch.setattr(souls_dungeon, "PARTY_POLL_SECONDS", 0.001)


def test_without_the_option_one_teammate_is_enough(worker):
    made = worker(matches={**ROOM, **EMPTY_SEAT}, saturation=149)

    made._step()

    assert made._control.clicks == [made._fight_button]


def test_with_the_option_an_empty_seat_holds_fight(worker, quick_party):
    made = worker(matches={**ROOM, **EMPTY_SEAT}, saturation=149, full_party=True)

    for _ in range(5):
        made._step()
    time.sleep(0.1)
    made._step()

    assert made._control.clicks == [], "started with a seat still empty"


def test_a_full_room_starts_once_it_has_stayed_full(worker, quick_party):
    made = worker(matches=dict(ROOM), saturation=149, full_party=True)

    made._step()
    assert made._control.clicks == [], "pressed on the first look at a full room"

    time.sleep(0.1)
    made._step()
    assert made._control.clicks == [made._fight_button]


def test_a_seat_that_shows_empty_again_restarts_the_wait(worker, quick_party):
    """The invitation banner: the ring is hidden, then back a second later."""
    made = worker(matches=dict(ROOM), saturation=149, full_party=True)
    made._step()                                   # looks full: banner over the ring
    time.sleep(0.1)
    made._control.matches.update(EMPTY_SEAT)       # banner gone, ring back
    made._step()
    del made._control.matches[souls_dungeon.TPL_EMPTY_SLOT]
    made._step()                                   # looks full again: wait anew

    assert made._control.clicks == []


def test_the_wait_starts_over_after_each_battle(worker, quick_party):
    made = worker(matches=dict(ROOM), saturation=149, full_party=True)
    made._step()
    time.sleep(0.1)
    made._step()
    assert len(made._control.clicks) == 1

    made._step()                                   # the next room, first look

    assert len(made._control.clicks) == 1, "the last room's wait carried over"


# The seats as the game draws them. Each fixture is the guest-seat band cut at
# the reference size: both seats empty (a live room), one taken (a recording),
# and one covered by "Invitation sent." with the other still empty.
SEATS = Path(__file__).parent / "fixtures" / "souls"


def seats_control(band):
    from conftest import bare_control

    made = bare_control(client=geometry.REFERENCE_CLIENT_SIZE)
    frame = np.zeros((633, 1122, 3), np.uint8)
    (x, y), _ = geometry.SOULS_GUEST_SLOTS
    frame[y:y + band.shape[0], x:x + band.shape[1]] = band
    made.full_shot = lambda gray=False: (
        cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if gray else frame)
    return made


def empty_seat_in(band):
    made = SoulsDungeonWorker(hwnd=1, control=seats_control(band), full_party=True)
    return made._find(souls_dungeon.TPL_EMPTY_SLOT, souls_dungeon.EMPTY_SLOT_ACCURACY,
                      region=made._guest_slots, delay=0)


def seats(name):
    image = read_image(str(SEATS / name))
    assert image is not None, name
    return image


@pytest.mark.parametrize("name", ["slots_both_empty.png", "slots_one_joined.png",
                                  "slots_toast.png"])
def test_a_room_with_an_empty_seat_is_seen_as_not_full(name):
    assert empty_seat_in(seats(name)) is not None


def test_a_room_with_both_seats_taken_is_seen_as_full():
    """No three-player room was recorded; the taken seat stands in for both."""
    band = seats("slots_one_joined.png").copy()
    band[:, 442:662] = band[:, 75:295]            # the taken seat, over the empty one

    assert empty_seat_in(band) is None


def test_the_option_is_off_unless_ticked_and_reaches_the_worker(monkeypatch):
    import tasks

    seen = []
    monkeypatch.setattr(souls_dungeon, "SoulsDungeonWorker",
                        lambda **kwargs: seen.append(kwargs))
    spec = tasks.get("souls")
    for stored, expected in ((None, False), ("true", True)):
        values = {} if stored is None else {"full_party": stored}
        config = tasks.merge_layers(tasks.app_defaults(), spec.coerce(values))
        spec.build(hwnd=1, control=None, config=config, on_finished=None, on_error=None)
        assert seen[-1]["full_party"] is expected


# ── "You have too many Souls" ───────────────────────────────────────────────
#
# Asked for on 2026-12-27: past the souls limit the game lays this question over
# the reward screen. "Tap to continue" still matches through the dimming, so the
# loop tapped behind the question for ever.

SOULS_FULL = {souls_dungeon.TPL_SOULS_FULL_CLEAR: (470, 418),
              souls_dungeon.TPL_SOULS_FULL_DISMISS: (648, 418)}


def test_the_souls_limit_question_is_dismissed(worker):
    made = worker(matches={**RESULT, **SOULS_FULL})

    made._step()

    assert made._control.clicks == [(648, 418)]


def test_a_battle_under_the_souls_limit_question_counts_once(worker):
    made = worker(matches={**RESULT, **SOULS_FULL}, rounds=5)
    made._step()                                     # question over the rewards
    for name in SOULS_FULL:
        del made._control.matches[name]
    made._step()                                     # the rewards are back

    assert made.progress == 1


def test_a_long_souls_limit_question_does_not_end_the_result(worker):
    """It may hide the result entirely; that is not the result ending."""
    made = worker(matches=dict(RESULT))
    made._step()
    made._control.matches = dict(SOULS_FULL)
    for _ in range(souls_dungeon.RESULT_CLEAR_PASSES + 2):
        made._step()
    made._control.matches = dict(RESULT)
    made._step()

    assert made.progress == 1


def test_a_question_already_up_is_answered_as_the_run_ends(worker):
    """The question is answered in the same pass that ends the run."""
    made = worker(matches={**RESULT, **SOULS_FULL}, rounds=1)

    assert made._step() is True
    assert made._control.clicks == [(648, 418)]


def test_the_souls_limit_question_waits_for_the_players_cursor(worker):
    made = worker(matches={**RESULT, **SOULS_FULL})
    made._control.clicking = False

    made._step()

    assert made._control.clicks == []


@pytest.mark.parametrize("seen", [
    {souls_dungeon.TPL_SOULS_FULL_DISMISS: (648, 418)},
    {souls_dungeon.TPL_SOULS_FULL_CLEAR: (470, 418)},
    {souls_dungeon.TPL_SOULS_FULL_CLEAR: (470, 418),
     souls_dungeon.TPL_SOULS_FULL_DISMISS: (648, 300)},
], ids=["dismiss alone", "clear alone", "not side by side"])
def test_only_both_buttons_side_by_side_are_the_souls_limit(worker, seen):
    made = worker(matches=seen)

    made._step()

    assert made._control.clicks == []


class ColourFrameControl(StubControl):
    """Matches the real templates against one saved frame, in colour."""

    def __init__(self, name):
        super().__init__(1)
        self.frame = read_image(
            str(Path(__file__).parent / "fixtures" / "souls" / name))

    def find(self, template_path, threshold=0.9, region=None, gray=True, delay=0.1):
        template = read_image(template_path)
        scores = cv2.matchTemplate(self.frame, template, cv2.TM_CCOEFF_NORMED)
        _, best, _, (x, y) = cv2.minMaxLoc(scores)
        height, width = template.shape[:2]
        return (x + width // 2, y + height // 2) if best > threshold else None


def test_the_souls_limit_question_is_read_from_a_real_screen():
    made = SoulsDungeonWorker(hwnd=1, control=ColourFrameControl("souls_full.jpg"))

    x, y = made._souls_full_target()

    # On the yellow button, not the red one that opens the souls storage.
    blue, green, red = made._control.frame[y - 16, x]
    assert green > 150 and red > 200 and blue < 130


def test_another_question_with_the_same_buttons_is_left_alone():
    """Same scroll, same red and yellow pair, other words: not ours to answer."""
    made = SoulsDungeonWorker(hwnd=1, control=ColourFrameControl("other_question.jpg"))

    assert made._souls_full_target() is None
