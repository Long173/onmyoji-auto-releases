"""The Exploration (Tham hiem chuong) loop.

Nothing here touches Windows: the capture, the clicks and the drags are stubbed,
so these run headless and never post input anywhere.

Four things are worth the space, and they are the four that cost something when
wrong:

* **A screen the loop does not recognise gets no input at all.** During a battle
  none of the ten templates match, and a loop that fell back to clicking a
  default point would be pressing into a fight — on a skill, on a shikigami,
  on whatever is under it. This is the one property that cannot be checked by
  looking at the app, because a stray click there usually does nothing visible.
* **An enemy badge is only clicked while the loop can see it is on the map.**
  The badge is small, plain artwork and it is exactly the kind of template that
  finds itself somewhere unrelated; the map check is what stops that mattering.
* **The sweep turns around.** A map that has run out of scroll in one direction
  looks identical to a map with nothing on it, and a loop that could not tell
  would sweep one way forever.
* **The templates still say what they were measured to say.** The truth table
  below is measured, not asserted from a reading of the artwork, and it is what
  every threshold in the module rests on.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

import exploration
import geometry
from exploration import ExplorationWorker

REFERENCE = geometry.REFERENCE_CLIENT_SIZE
RECORDINGS = Path(__file__).resolve().parents[1] / "recordings" / "map"
LIVE = Path(__file__).resolve().parents[1] / "recordings" / "map_live"

# Where the chapter list rests: the last three chapters, 28 at the bottom. The
# reader is replaced by FakeChapters in these tests; reading the real list is
# test_chapter_list.py's job.
CH26, CH27, CH28 = (990, 229), (990, 323), (990, 417)
LIST_AT_THE_END = [(26, CH26), (27, CH27), (28, CH28)]


class FakeChapters:
    """Hands out list readings in turn; the last one repeats."""

    def __init__(self, *readings):
        self.readings = list(readings) or [LIST_AT_THE_END]

    def read(self):
        return self.readings.pop(0) if len(self.readings) > 1 else self.readings[0]


class StubControl:
    """Answers ``find`` from a table the test sets up; records what it is told to do."""

    client = ""

    def __init__(self, size=REFERENCE, seen=None, shots=None, gone_after=None,
                 appears_after=None):
        self.client_width, self.client_height = size
        self.seen = dict(seen or {})
        self.clicks: list = []
        # False stands in for the real control refusing to click
        # because the player's own cursor is over the game window.
        self.clicking = True
        self.drags: list = []
        self.dragging = True
        self.closed = False
        # Successive ``part_shot`` answers, so a test can say whether the view
        # moved. Exhausted, it repeats the last one — which reads as "static".
        self.shots = list(shots or [])
        self._shot_index = 0
        self.looked: list = []
        # ``{template: n}`` — stops answering for that template after n looks,
        # which is how a test says "the screen changed".
        self.gone_after = dict(gone_after or {})
        # The other direction: silent for the first n looks, then present. For a
        # screen the loop has to press something to arrive at.
        self.appears_after = dict(appears_after or {})

    hwnd = 1

    def describe(self):
        return "stub control"

    def find(self, template_path, threshold=0.9, region=None, gray=True, delay=0.1,
             scales=(1.0,)):
        self.looked.append(template_path)
        looks = self.looked.count(template_path)
        gone = self.gone_after.get(template_path)
        if gone is not None and looks > gone:
            return None
        if looks <= self.appears_after.get(template_path, 0):
            return None
        return self.seen.get(template_path)

    def find_all(self, template_path, threshold=0.9, **kwargs):
        """Every copy of a template: here, the one ``find`` would report.

        The loop asks for every nest so it can pick out a glowing one first.
        Answering with the nest the test placed keeps that path running for
        real; the blank frame below never shows a glow, so it falls through to
        the ordinary nest exactly as before.
        """
        point = self.find(template_path, threshold)
        return [point] if point is not None else []

    def full_shot(self, gray=False):
        width, height = self.client_width, self.client_height
        return np.zeros((height, width) if gray else (height, width, 3), np.uint8)

    def withholding_clicks(self):
        """Whether the real control would refuse to click right now.

        `clicking = False` stands for the player's own cursor resting over the
        game window. The loops ask this before a pass, so a stub that cannot
        answer it makes every loop run passes the real one would skip.
        """
        return not self.clicking

    def click(self, point):
        self.clicks.append(tuple(point))

    def drag(self, start, end, **kwargs):
        # False stands for the real control withholding it while the player's
        # cursor is over the game window.
        if not self.dragging:
            return False
        self.drags.append((tuple(start), tuple(end)))
        return True

    def part_shot(self, region, gray=False):
        if not self.shots:
            return np.zeros((8, 8), dtype=np.uint8)
        index = min(self._shot_index, len(self.shots) - 1)
        self._shot_index += 1
        return self.shots[index]

    def close(self):
        self.closed = True

    def begin_frame(self):
        pass

    def end_frame(self):
        pass

    def invalidate_frame(self):
        pass

    def last_frame(self):
        return None


@pytest.fixture
def build(monkeypatch):
    """Builds workers whose waits are recorded instead of slept."""

    def make(seen=None, shots=None, size=REFERENCE, gone_after=None,
             appears_after=None, **kwargs):
        control = StubControl(size, seen, shots, gone_after, appears_after)
        worker = ExplorationWorker(hwnd=1, control=control, **kwargs)
        worker._chapters = FakeChapters()
        worker.waits = []
        monkeypatch.setattr(worker, "_sleep", lambda s: worker.waits.append(s))
        worker.control = control
        return worker

    return make


def frame_moved():
    """Two captures that a phase correlation reads as a real sideways shift."""
    rng = np.random.default_rng(3)
    first = rng.integers(0, 255, (120, 200), dtype=np.uint8)
    # Rolling by 30 px is inside the 40-184 px range the recording showed, and
    # well past the 8 px the module calls movement.
    return [first, np.roll(first, 30, axis=1)]


def frame_static():
    rng = np.random.default_rng(3)
    same = rng.integers(0, 255, (120, 200), dtype=np.uint8)
    return [same, same.copy()]


# ── the screens, one branch each ────────────────────────────────────────────


def test_a_badge_in_view_is_clicked(build):
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600),
                         exploration.TPL_ENEMY: (440, 365)},
                   gone_after={exploration.TPL_ON_MAP: 1})

    worker._step()

    assert worker.control.clicks == [(440, 365)]
    assert worker.progress == 1


def test_a_press_that_never_starts_a_fight_is_not_counted(build):
    """Some presses miss. Counting the press reported five nests for four fights."""
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600),
                         exploration.TPL_ENEMY: (1040, 259)})

    worker._step()

    assert worker.control.clicks == [(1040, 259)], "it did press"
    assert worker.progress == 0, "counted a fight that never started"


def test_the_claim_panel_is_closed_from_outside_itself(build):
    """A modal that leaves the map's furniture visible behind it.

    ``onMap`` still matches while it is up, so without this the loop decides it
    is on an empty map and drags — which a modal blocks. It cost a live run 110
    seconds of flipping direction before it was found.
    """
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600),
                         exploration.TPL_CLAIM_REWARD: (560, 195)},
                   shots=frame_static())

    worker._step()

    assert worker.control.clicks == [geometry.EXPLORATION_CLAIM_DISMISS_POINT]
    assert worker.control.drags == [], "dragged behind a modal"


def test_the_claim_panel_is_not_tapped_on_its_own_title(build):
    """Tapping the panel leaves it open; tapping outside closes it. Measured."""
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600),
                         exploration.TPL_CLAIM_REWARD: (560, 195)})

    worker._step()

    assert worker.control.clicks != [(560, 195)]


def test_sweeps_that_never_move_anything_are_reported(build, caplog):
    """Both ends of a map cannot both be the edge — say so instead of spinning."""
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600)}, shots=frame_static())

    with caplog.at_level("WARNING"):
        for _ in range(exploration.STUCK_SWEEPS):
            worker._step()

    assert any("covering the map" in r.message for r in caplog.records)


def test_a_real_edge_is_not_reported_as_stuck(build, caplog):
    """One flip then movement is the ordinary way a sweep reaches an end."""
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600)},
                   shots=frame_static() + frame_moved())

    with caplog.at_level("WARNING"):
        worker._step()
        worker._step()

    assert not [r for r in caplog.records if r.levelname == "WARNING"]
    assert worker._still_sweeps == 0, "a sweep that moved did not clear the count"


def test_a_reward_left_on_the_map_is_collected(build):
    """Beating the boss can leave the chapter's reward standing on the map."""
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600),
                         exploration.TPL_MAP_REWARD: (456, 426)})

    worker._step()

    assert worker.control.clicks == [(456, 426)]
    assert worker._rewards == 1
    assert worker.progress == 0, "a gift is not a battle"


def test_a_reward_is_collected_before_any_fight(build):
    """It is free, and it is what the lap was for."""
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600),
                         exploration.TPL_MAP_REWARD: (456, 426),
                         exploration.TPL_BOSS: (245, 248),
                         exploration.TPL_ENEMY: (440, 365)})

    worker._step()

    assert worker.control.clicks == [(456, 426)]


def test_a_map_holding_only_a_reward_is_not_swept(build):
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600),
                         exploration.TPL_MAP_REWARD: (456, 426)},
                   shots=frame_static())

    worker._step()

    assert worker.control.drags == []


def test_the_boss_badge_is_fought_once_the_nests_are_gone(build):
    """It is a template of its own; see the module docstring for why."""
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600),
                         exploration.TPL_BOSS: (245, 248)},
                   gone_after={exploration.TPL_ON_MAP: 1})

    worker._step()

    assert worker.control.clicks == [(245, 248)]
    assert worker.progress == 1


def test_the_boss_is_taken_ahead_of_any_nest_still_standing(build):
    """The boss ends the chapter, and the chapter is what the lap is for.

    Both badges are on screen here, which is a state the recording really shows —
    the banner fires when the boss spawns, not once the map is clear. Clearing
    the leftover nests first would spend sushi and minutes on the way to the same
    reward, so the boss wins.
    """
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600),
                         exploration.TPL_BOSS_FOUND: (496, 198),
                         exploration.TPL_BOSS: (245, 248),
                         exploration.TPL_ENEMY: (440, 365)})

    worker._step()

    assert worker.control.clicks == [(245, 248)]


def test_a_map_holding_only_the_boss_is_not_swept(build):
    """The bug this template exists for: nests cleared, then dragging forever."""
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600),
                         exploration.TPL_BOSS: (245, 248)},
                   shots=frame_static())

    worker._step()

    assert worker.control.drags == []


def test_pressing_a_badge_waits_for_the_map_to_go(build):
    """One press, one battle, one count — see HANDOVER_SECONDS for the bug."""
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600),
                         exploration.TPL_ENEMY: (440, 365)},
                   gone_after={exploration.TPL_ON_MAP: 3})

    worker._step()

    assert worker.control.clicks == [(440, 365)]
    assert worker.progress == 1
    # Four looks: one is the gate in _work_the_map that decides the loop is on
    # the map at all, then the handover polls until the third of those finds it
    # gone. The point is that it stopped there rather than sitting out the whole
    # budget.
    assert worker.control.looked.count(exploration.TPL_ON_MAP) == 4
    assert sum(worker.waits) < exploration.HANDOVER_SECONDS


def test_a_map_that_never_goes_away_does_not_hang_the_loop(build):
    """A press that missed. The next pass will see the badge and press again."""
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600),
                         exploration.TPL_ENEMY: (440, 365)})

    worker._step()

    assert sum(worker.waits) == pytest.approx(exploration.HANDOVER_SECONDS, abs=1.0)


def test_the_chapter_panel_is_entered(build):
    worker = build(seen={exploration.TPL_EXPLORE: (1005, 550)})

    worker._step()

    assert worker.control.clicks == [(1005, 550)]


def test_entries_are_counted_where_the_chapter_is_actually_entered(build):
    """Not on returns to the world map: a finished chapter sometimes drops back
    to the chapter panel instead, and counting only the world map reported
    twelve nests over "0 laps" in a live run.
    """
    worker = build(seen={exploration.TPL_EXPLORE: (1005, 550)})

    worker._step()
    worker._step()

    assert worker._entries == 2


def test_a_reward_screen_is_tapped(build):
    worker = build(seen={exploration.TPL_TAP_CONTINUE: (561, 612)})

    worker._step()

    assert worker.control.clicks == [(561, 612)]


def test_the_world_map_opens_the_chapter_again(build):
    worker = build(seen={exploration.TPL_WORLD_MAP: (990, 417)})

    worker._step()

    assert worker.control.clicks == [CH28]


def test_another_chapter_in_view_is_opened_by_its_number(build):
    """Farming a different chapter is a number, not a point to pick."""
    worker = build(seen={exploration.TPL_WORLD_MAP: (990, 417)}, chapter=27)

    worker._step()

    assert worker.control.clicks == [CH27]


def test_a_lower_chapter_scrolls_the_list_towards_the_top(build):
    worker = build(seen={exploration.TPL_WORLD_MAP: (990, 417)}, chapter=13)
    worker._chapters = FakeChapters(LIST_AT_THE_END, [(13, (990, 300))])

    worker._step()
    assert worker.control.clicks == []
    assert worker.control.drags == [(geometry.EXPLORATION_CHAPTER_DRAG_TOP,
                                     geometry.EXPLORATION_CHAPTER_DRAG_BOTTOM)]

    worker._step()
    assert worker.control.clicks == [(990, 300)]


def test_a_higher_chapter_scrolls_the_list_towards_the_bottom(build):
    worker = build(seen={exploration.TPL_WORLD_MAP: (990, 417)}, chapter=28)
    worker._chapters = FakeChapters([(1, (990, 200)), (2, (990, 290)), (3, (990, 380))])

    worker._step()

    assert worker.control.drags == [(geometry.EXPLORATION_CHAPTER_DRAG_BOTTOM,
                                     geometry.EXPLORATION_CHAPTER_DRAG_TOP)]


def test_an_unreadable_list_gets_the_main_tab_pressed(build):
    """The Gameplay tab lists something else; nothing there reads as a chapter."""
    worker = build(seen={exploration.TPL_WORLD_MAP: (990, 417)})
    worker._chapters = FakeChapters([])

    worker._step()

    assert worker.control.clicks == [geometry.EXPLORATION_MAIN_TAB]


END_AT_21 = [(19, (990, 300)), (20, (990, 400)), (21, (990, 500))]


def test_a_chapter_the_account_has_not_opened_stops_the_run_at_once(build):
    """Chapter 28 asked for, the account is at 21: the list ends at 19-21.

    The run ends as soon as two drags have left the list where it was, with
    the reason in words — not after dragging the length of the search.
    """
    worker = build(seen={exploration.TPL_WORLD_MAP: (990, 417)}, chapter=28)
    worker._chapters = FakeChapters(END_AT_21)

    with pytest.raises(RuntimeError, match="Chương 28 chưa mở.*Chương 21"):
        for _ in range(exploration.CHAPTER_SEARCH_MOVES):
            worker._step()
    assert len(worker.control.drags) == exploration.END_OF_LIST_DRAGS
    assert worker.control.clicks == []


def test_one_drag_the_game_did_not_take_is_not_the_end(build):
    worker = build(seen={exploration.TPL_WORLD_MAP: (990, 417)}, chapter=24)
    worker._chapters = FakeChapters(END_AT_21, END_AT_21,
                                    [(22, (990, 300)), (23, (990, 400)), (24, (990, 500))])

    for _ in range(3):
        worker._step()

    assert worker.control.clicks == [(990, 500)]


def test_drags_withheld_for_the_cursor_do_not_count_as_the_end(build):
    worker = build(seen={exploration.TPL_WORLD_MAP: (990, 417)}, chapter=28)
    worker._chapters = FakeChapters(END_AT_21)
    worker.control.dragging = False

    for _ in range(5):
        worker._step()

    assert worker._still_drags == 0


def test_a_chapter_never_found_ends_the_run_with_a_reason(build):
    """A list that keeps moving and never shows it still has to end."""
    worker = build(seen={exploration.TPL_WORLD_MAP: (990, 417)}, chapter=28)
    views = [[(1, (990, 200)), (2, (990, 290))], [(3, (990, 200)), (4, (990, 290))]]
    worker._chapters.read = lambda: views.append(views.pop(0)) or views[-1]

    with pytest.raises(RuntimeError, match="Chương 28"):
        for _ in range(exploration.CHAPTER_SEARCH_MOVES + 1):
            worker._step()
    assert len(worker.control.drags) == exploration.CHAPTER_SEARCH_MOVES


def test_finding_the_chapter_resets_the_search(build):
    worker = build(seen={exploration.TPL_WORLD_MAP: (990, 417)})
    worker._list_moves = exploration.CHAPTER_SEARCH_MOVES - 1

    worker._step()

    assert worker._list_moves == 0


# ── the screen with no branch ───────────────────────────────────────────────


def test_an_unrecognised_screen_gets_no_input_at_all(build):
    """A battle in progress. Anything clicked here lands on the fight."""
    worker = build(seen={})

    worker._step()

    assert worker.control.clicks == []
    assert worker.control.drags == []
    assert worker.waits == [exploration.IDLE_SECONDS]


def test_a_long_unrecognised_stretch_is_logged(build, caplog):
    """Out of sushi looks exactly like this, and the log is all there is."""
    worker = build(seen={})

    with caplog.at_level("WARNING"):
        for _ in range(exploration.STALL_PASSES):
            worker._step()

    assert any("nothing to act on" in r.message for r in caplog.records)


def test_a_badge_off_the_map_is_left_alone(build):
    """The badge is small plain artwork; the map check is what contains it."""
    worker = build(seen={exploration.TPL_ENEMY: (440, 365)})

    worker._step()

    assert worker.control.clicks == []
    assert worker.progress == 0


# ── precedence ──────────────────────────────────────────────────────────────


def test_an_invite_wins_over_everything_underneath(build, monkeypatch):
    """It covers the screen and swallows every click, so nothing else can work."""
    monkeypatch.setattr(exploration.wanted_invite, "find_reply",
                        lambda *a, **k: (700, 400))
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600),
                         exploration.TPL_ENEMY: (440, 365)})

    worker._step()

    assert worker.control.clicks == [(700, 400)]
    assert worker.progress == 0, "counted a nest it never entered"


def test_a_reward_screen_is_cleared_before_the_map_is_read(build):
    """Both can match while a reward panel sits over the map."""
    worker = build(seen={exploration.TPL_TAP_CONTINUE: (561, 612),
                         exploration.TPL_ON_MAP: (100, 600),
                         exploration.TPL_ENEMY: (440, 365)})

    worker._step()

    assert worker.control.clicks == [(561, 612)]


# ── sweeping ────────────────────────────────────────────────────────────────


def test_an_empty_map_is_swept(build):
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600)}, shots=frame_moved())

    worker._step()

    assert worker.control.drags == [
        (geometry.EXPLORATION_DRAG_RIGHT, geometry.EXPLORATION_DRAG_LEFT)
    ]
    assert worker.control.clicks == []


def test_a_sweep_that_moved_the_view_keeps_going_the_same_way(build):
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600)},
                   shots=frame_moved() + frame_moved())

    worker._step()
    worker._step()

    assert worker.control.drags[0] == worker.control.drags[1]


def test_reaching_the_edge_turns_the_sweep_around(build):
    """A map out of scroll looks the same as a map with nothing left on it."""
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600)}, shots=frame_static())

    worker._step()
    worker._step()

    first, second = worker.control.drags
    assert first == (geometry.EXPLORATION_DRAG_RIGHT, geometry.EXPLORATION_DRAG_LEFT)
    assert second == (geometry.EXPLORATION_DRAG_LEFT, geometry.EXPLORATION_DRAG_RIGHT)


def test_a_resize_mid_drag_is_not_read_as_an_edge(build):
    """Two captures of different sizes cannot be compared; assume it moved."""
    odd = [np.zeros((120, 200), dtype=np.uint8), np.zeros((90, 150), dtype=np.uint8)]
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600)}, shots=odd)

    worker._step()

    assert worker._direction == 1, "turned around on a comparison it could not make"


def test_the_shift_is_measured_in_pixels():
    """The numbers the module's threshold was chosen against."""
    before, after = frame_moved()

    assert exploration.ExplorationWorker._shift(before, after) == pytest.approx(30, abs=1)
    assert exploration.ExplorationWorker._shift(before, before) < 1.0


PARALLAX = Path(__file__).parent / "fixtures" / "exploration"


def test_a_drag_across_a_parallax_map_counts_as_movement():
    """Reported on 3.28: the view rocked over one stretch and never swept on.

    Two captures of the compared patch, 1.3 s apart across one drag, from the
    player's recording. The far layer barely moves and the ground is flat, so
    without a window the patch's own borders won the correlation and this read
    0.1 px — an edge, every time.
    """
    def read(name):
        image = cv2.imdecode(np.fromfile(str(PARALLAX / name), np.uint8),
                             cv2.IMREAD_GRAYSCALE)
        assert image is not None, name
        return image

    before, after = read("parallax_before.png"), read("parallax_after.png")

    assert exploration.ExplorationWorker._shift(before, after) >= exploration.MOVED_PIXELS
    assert exploration.ExplorationWorker._shift(before, before) < 1.0


# ── the points ──────────────────────────────────────────────────────────────


def test_the_drag_stays_clear_of_the_fixed_furniture():
    """The sweep must not start or end on the UI strips it drags past."""
    (x1, y1), (x2, y2) = geometry.EXPLORATION_MAP_AREA
    for point in (geometry.EXPLORATION_DRAG_LEFT, geometry.EXPLORATION_DRAG_RIGHT):
        assert x1 < point[0] < x2, "%s is outside the map area" % (point,)
        assert y1 < point[1] < y2, "%s is outside the map area" % (point,)


# ── breaking off to raid ────────────────────────────────────────────────────


@pytest.fixture
def raider(monkeypatch):
    """Stands in for the raid loop, and records how it was set up and run."""
    import realm_raid

    calls = {"built": None, "ran": 0, "signals": None}

    class FakeRaider:
        def __init__(self, **kwargs):
            calls["built"] = kwargs
            self._stop_event = None
            self._resume_event = None

        def set_notice(self, callback):
            pass

        def raid_until_out_of_tickets(self):
            calls["ran"] += 1
            calls["signals"] = (self._stop_event, self._resume_event)
            return True

    monkeypatch.setattr(realm_raid, "RealmRaidWorker", FakeRaider)
    return calls


def full(value):
    """A ticket reader that answers ``value`` — True, False or None."""
    class Reader:
        def __init__(self):
            self.reads = 0

        def is_full(self):
            self.reads += 1
            return value

    return Reader()


def test_the_counter_is_never_read_while_the_option_is_off(build):
    """It costs a capture and three template loads; off means off."""
    worker = build(seen={exploration.TPL_EXPLORE: (1005, 550)})

    assert worker._tickets is None

    worker._step()

    assert worker.control.clicks == [(1005, 550)], "it should just enter the chapter"


def on_the_way_to_the_board():
    """A stub set up so the walk to the raid board succeeds.

    The chapter panel is up, the world map is behind it, and the Realm Raid
    button stops answering after the press that opens the board — which is the
    only confirmation the walk has that it worked.
    """
    return dict(
        seen={exploration.TPL_EXPLORE: (1005, 550),
              exploration.TPL_WORLD_MAP: (1026, 165),
              exploration.TPL_RAID_ENTRY: (248, 584)},
        gone_after={exploration.TPL_RAID_ENTRY: 1},
        # The board covers the world map while the raid runs, so the tab strip
        # only answers once the board has been closed again.
        appears_after={exploration.TPL_WORLD_MAP: 1},
    )


def test_a_full_counter_on_the_chapter_panel_starts_a_raid(build, raider):
    worker = build(raid_relay=True, **on_the_way_to_the_board())
    worker._tickets = full(True)

    worker._step()

    assert raider["ran"] == 1
    assert worker._raids == 1


def test_the_walk_to_the_board_leaves_the_panel_then_presses_realm_raid(build, raider):
    """The step that was missing: the raid loop cannot reach the board itself."""
    worker = build(raid_relay=True, **on_the_way_to_the_board())
    worker._tickets = full(True)

    worker._step()

    assert worker.control.clicks[:2] == [
        geometry.EXPLORATION_BACK_ARROW, (248, 584)
    ], worker.control.clicks


def test_the_board_is_closed_with_its_own_x_not_the_back_arrow(build, raider):
    """The board ignores the top-left arrow entirely. Measured on the game."""
    worker = build(raid_relay=True, **on_the_way_to_the_board())
    worker._tickets = full(True)

    worker._step()

    assert worker.control.clicks[-1] == geometry.RAID_CLOSE_POINT
    assert worker.control.clicks.count(geometry.EXPLORATION_BACK_ARROW) == 1


def test_the_back_arrow_is_not_pressed_without_the_panel_in_front_of_it(build, raider):
    """One screen further back it is the player's portrait, and it opens Settings."""
    worker = build(seen={exploration.TPL_WORLD_MAP: (1026, 165),
                         exploration.TPL_RAID_ENTRY: (248, 584)},
                   raid_relay=True)
    worker._tickets = full(True)

    worker._raid()

    assert geometry.EXPLORATION_BACK_ARROW not in worker.control.clicks
    assert raider["ran"] == 0
    assert worker._raids == 0, "counted a raid it never reached"


def test_a_walk_that_never_finds_the_world_map_goes_back_to_farming(build, raider, caplog):
    """Better a wasted check than a loop stranded on an unknown screen."""
    worker = build(seen={exploration.TPL_EXPLORE: (1005, 550)}, raid_relay=True)
    worker._tickets = full(True)

    with caplog.at_level("WARNING"):
        worker._raid()

    assert raider["ran"] == 0
    assert worker._raids == 0
    assert any("Could not reach the raid board" in r.message for r in caplog.records)


def test_realm_raid_is_pressed_wherever_the_player_put_it(build, raider):
    """Players reorder the strip. A remembered slot presses another feature."""
    walk = on_the_way_to_the_board()
    walk["seen"][exploration.TPL_RAID_ENTRY] = (585, 584)
    worker = build(raid_relay=True, **walk)
    worker._tickets = full(True)

    worker._step()

    assert worker.control.clicks[:2] == [
        geometry.EXPLORATION_BACK_ARROW, (585, 584)
    ], worker.control.clicks
    assert raider["ran"] == 1


def test_a_world_map_without_realm_raid_on_it_presses_nothing(build, raider, caplog):
    """Taken off the strip: no guessing at where it used to be."""
    worker = build(seen={exploration.TPL_EXPLORE: (1005, 550),
                         exploration.TPL_WORLD_MAP: (1026, 165)},
                   raid_relay=True)
    worker._tickets = full(True)

    with caplog.at_level("WARNING"):
        worker._raid()

    assert worker.control.clicks == [geometry.EXPLORATION_BACK_ARROW]
    assert raider["ran"] == 0
    assert any("not on its bottom strip" in r.message for r in caplog.records)


def test_a_world_map_without_realm_raid_goes_on_farming_instead(build, raider):
    """Otherwise every lap walks back to the strip and the map is never farmed."""
    worker = build(seen={exploration.TPL_EXPLORE: (1005, 550),
                         exploration.TPL_WORLD_MAP: (1026, 165)},
                   raid_relay=True)
    worker._tickets = full(True)

    worker._step()
    worker.control.clicks.clear()
    worker._step()

    assert worker._tickets is None, "kept trying to raid"
    assert worker.control.clicks == [(1005, 550)], "it should enter the chapter"


def test_the_raid_holds_still_when_this_worker_is_paused(build, raider):
    """Pause is shared outright, so it reaches whichever loop is running."""
    worker = build(raid_relay=True, **on_the_way_to_the_board())
    worker._tickets = full(True)

    worker._step()

    _stop, resume = raider["signals"]
    assert resume is worker._resume_event


def test_the_raid_gets_its_own_stop_signal_not_this_workers(build, raider):
    """So an overrunning raid can be cut short without ending the map farm.

    Sharing the event outright would mean the only way to take the window back
    from a raid that had stopped making progress was to stop everything.
    """
    worker = build(raid_relay=True, **on_the_way_to_the_board())
    worker._tickets = full(True)

    worker._step()

    stop, _resume = raider["signals"]
    assert stop is not worker._stop_event


def test_stopping_this_worker_stops_the_raid_it_borrowed(build):
    """The property that matters: one press of Stop ends whatever is running."""
    import threading

    worker = build(raid_relay=True)
    guard = threading.Event()
    watcher = threading.Thread(
        target=worker._watch_raid, args=(guard, float("inf")), daemon=True
    )
    watcher.start()
    try:
        worker._stop_event.set()

        assert guard.wait(3.0), "Stop never reached the borrowed loop"
    finally:
        guard.set()
        watcher.join(timeout=2.0)


def test_a_raid_that_never_ends_gives_the_window_back(build, caplog):
    """A loop that cannot end is not hypothetical here — see RAID_BUDGET_SECONDS."""
    import threading

    worker = build(raid_relay=True)
    guard = threading.Event()
    watcher = threading.Thread(
        target=worker._watch_raid, args=(guard, 0.0), daemon=True  # already overdue
    )
    with caplog.at_level("WARNING"):
        watcher.start()

        assert guard.wait(3.0), "the raid was left running past its budget"
    watcher.join(timeout=2.0)
    assert any("taking the window back" in r.message for r in caplog.records)


def test_the_raid_borrows_this_workers_own_window(build, raider):
    """No target slot is handed over any more: the raid has none to take.

    What still matters is the capture — a second one on the same window means
    two sets of device contexts competing over one handle.
    """
    worker = build(raid_relay=True, **on_the_way_to_the_board())
    worker._tickets = full(True)

    worker._step()

    assert "slot" not in raider["built"], "a deployment slot came back"
    assert raider["built"]["control"] is worker.control, "it opened a second capture"
    assert raider["built"]["stop_when_out_of_tickets"] is True, "it would never come back"


def test_a_counter_that_is_not_full_just_carries_on(build, raider):
    worker = build(seen={exploration.TPL_EXPLORE: (1005, 550)}, raid_relay=True)
    worker._tickets = full(False)

    worker._step()

    assert raider["ran"] == 0
    assert worker.control.clicks == [(1005, 550)], "it should enter the chapter"


def test_an_unreadable_counter_carries_on_farming(build, raider):
    """Unreadable is not full. Treating it as full raids with no tickets."""
    worker = build(seen={exploration.TPL_EXPLORE: (1005, 550)}, raid_relay=True)
    worker._tickets = full(None)

    worker._step()

    assert raider["ran"] == 0
    assert worker.control.clicks == [(1005, 550)]


def test_the_counter_is_only_read_where_it_exists(build, raider):
    """It lives on the chapter panel. On the map there is no counter to read."""
    worker = build(seen={exploration.TPL_ON_MAP: (100, 600),
                         exploration.TPL_ENEMY: (440, 365)},
                   gone_after={exploration.TPL_ON_MAP: 1},
                   raid_relay=True)
    worker._tickets = full(True)

    worker._step()

    assert worker._tickets.reads == 0, "read the counter off a screen without one"
    assert raider["ran"] == 0
    assert worker.progress == 1, "it should have fought the nest"


def test_a_reward_panel_is_cleared_before_the_counter_is_read(build, raider):
    """A modal over the chapter panel could sit over the counter too."""
    worker = build(seen={exploration.TPL_EXPLORE: (1005, 550),
                         exploration.TPL_CLAIM_REWARD: (560, 195)},
                   raid_relay=True)
    worker._tickets = full(True)

    worker._step()

    assert worker._tickets.reads == 0
    assert worker.control.clicks == [geometry.EXPLORATION_CLAIM_DISMISS_POINT]


def test_the_world_map_is_recognised_by_either_signal(build):
    """The tab strip is half-transparent and sinks to 0.710 over a pale map.

    Losing that signal used to mean the loop sat on a world map it could not
    see, doing nothing, once a chapter finished. The Realm Raid icon is opaque
    and carries it.
    """
    by_icon = build(seen={exploration.TPL_RAID_ENTRY: (248, 584)})
    by_tabs = build(seen={exploration.TPL_WORLD_MAP: (1026, 165)})

    by_icon._step()
    by_tabs._step()

    assert by_icon.control.clicks == [CH28]
    assert by_tabs.control.clicks == [CH28]


# ── the Realm Raid button, on real strips ───────────────────────────────────

# Bottom strips cut from live world maps: icons only, nothing of the player's.
# The BlueStacks one has a map label drawn behind the button, which sank the
# first cut of the template to 0.849 and sent the press to a fixed spot.
STRIPS = Path(__file__).resolve().parent / "fixtures" / "exploration"
STRIP_TOP = 530             # where the strips were cut, in reference pixels
SLOTS = {"realm_raid": 209, "area_boss": 545}
SLOT_WIDTH = 80


def strip(name):
    image = cv2.imdecode(np.fromfile(str(STRIPS / name), np.uint8), cv2.IMREAD_GRAYSCALE)
    assert image is not None, "unreadable strip %s" % name
    return image


def swapped(image):
    """The same strip with Realm Raid and Area Boss traded places."""
    out = image.copy()
    raid, boss = SLOTS["realm_raid"], SLOTS["area_boss"]
    out[:, raid:raid + SLOT_WIDTH] = image[:, boss:boss + SLOT_WIDTH]
    out[:, boss:boss + SLOT_WIDTH] = image[:, raid:raid + SLOT_WIDTH]
    return out


def raid_button(image):
    tpl = cv2.imdecode(np.fromfile(exploration.TPL_RAID_ENTRY, np.uint8),
                       cv2.IMREAD_GRAYSCALE)
    result = cv2.matchTemplate(image, tpl, cv2.TM_CCOEFF_NORMED)
    _, score, _, where = cv2.minMaxLoc(result)
    return score, where[0] + tpl.shape[1] // 2


@pytest.mark.parametrize("name", ["bar_bluestacks.png", "bar_pc.png"])
def test_realm_raid_is_found_on_a_live_strip(name):
    score, x = raid_button(strip(name))

    assert score > exploration.RAID_ENTRY_THRESHOLD, score
    assert SLOTS["realm_raid"] < x < SLOTS["realm_raid"] + SLOT_WIDTH


@pytest.mark.parametrize("name", ["bar_bluestacks.png", "bar_pc.png"])
def test_realm_raid_is_found_after_the_strip_is_reordered(name):
    score, x = raid_button(swapped(strip(name)))

    assert score > exploration.RAID_ENTRY_THRESHOLD, score
    assert SLOTS["area_boss"] < x < SLOTS["area_boss"] + SLOT_WIDTH


@pytest.mark.parametrize("name", ["bar_bluestacks.png", "bar_pc.png"])
def test_a_strip_without_realm_raid_does_not_match_it(name):
    """The other icons — "Six Realms" among them — must not stand in for it."""
    image = strip(name)
    raid = SLOTS["realm_raid"]
    image[:, raid:raid + SLOT_WIDTH] = 0

    score, _ = raid_button(image)

    assert score < exploration.RAID_ENTRY_THRESHOLD - 0.2, score


# ── the templates, against the frames they were measured on ─────────────────

# Measured over the recorded lap: for each frame, every template that scores
# above threshold. Everything absent from a row scored 0.697 or less, so each of
# these states is separated from the others by a fifth of the whole scale.
#
# The rows carry their reason, because that is what makes a failure here
# readable: a template that stops matching its own state has been replaced or
# re-cut, and one that starts matching a state it is not in is the more
# dangerous half.
TRUTH = (
    ("01_0000.0s.png", "world map", {"worldMap", "raidEntry", "chapterWord"}),
    ("02_0017.6s.png", "chapter panel", {"explore"}),
    ("06_0022.9s.png", "map with a nest in view", {"onMap", "enemy"}),
    ("14_0031.7s.png", "victory, tap to continue", {"tapContinue"}),
    ("42_0063.5s.png", "boss found, on the map",
     {"bossFound", "onMap", "enemy", "boss"}),
    ("43_0064.5s.png", "the boss badge on the map",
     {"bossFound", "onMap", "enemy", "boss"}),
    ("55_0077.4s.png", "a reward left on the map", {"mapReward", "onMap"}),
    ("59_0083.4s.png", "back on the world map",
     {"worldMap", "raidEntry", "chapterWord"}),
    # The frame that matters most: mid-battle, nothing to act on.
    ("21_0039.4s.png", "mid-battle", set()),
    ("62_0087.6s.png", "chapter panel again", {"explore"}),
)


@pytest.fixture(scope="module")
def templates():
    folder = Path(exploration.TPL_ENEMY).parent
    found = {}
    for path in sorted(folder.glob("*.png")):
        image = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_GRAYSCALE)
        assert image is not None, "unreadable template %s" % path
        found[path.stem] = image
    return found


def test_every_template_ships(templates):
    assert set(templates) == {"boss", "bossFound", "chapterWord", "claimReward", "treasure", "treasureMap", "enemy",
                              "explore", "mapReward", "onMap", "raidEntry",
                              "tapContinue", "worldMap"}


# The three live captures where the first cut of ``onMap`` fell under threshold,
# with the score it managed on each. Only the pill and a margin round it is kept,
# which is all the template needs and 48 KB instead of 4 MB.
#
# These are the evidence for cutting the words out of the pill rather than the
# pill itself: recorded frames alone said 0.99-1.00 and would have shipped the
# fault. Anything that re-cuts this template has to clear them.
LIVE_PILLS = (("pill_map.png", 0.918), ("pill_boss.png", 0.879),
              ("pill_reward.png", 0.945))


@pytest.mark.skipif(not LIVE.is_dir(), reason="the live crops are not present")
@pytest.mark.parametrize("crop,old_score", LIVE_PILLS)
def test_the_map_is_recognised_on_the_live_captures_that_used_to_fail(templates, crop, old_score):
    """The animated icon is out of the template, so a moving part cannot sink it."""
    image = cv2.imdecode(np.fromfile(str(LIVE / crop), np.uint8), cv2.IMREAD_GRAYSCALE)
    assert image is not None, "unreadable crop %s" % crop

    score = float(cv2.minMaxLoc(
        cv2.matchTemplate(image, templates["onMap"], cv2.TM_CCOEFF_NORMED))[1])

    assert score > exploration.THRESHOLD, (
        "%s scores %.3f — the cut before this one managed %.3f here, which is "
        "under threshold and leaves the whole map branch dead"
        % (crop, score, old_score)
    )


@pytest.mark.skipif(not RECORDINGS.is_dir(), reason="the recorded lap is not present")
@pytest.mark.parametrize("frame,state,expected", TRUTH,
                         ids=[row[1].replace(" ", "-") for row in TRUTH])
def test_each_recorded_screen_is_recognised_for_what_it_is(templates, frame, state, expected):
    raw = cv2.imdecode(np.fromfile(str(RECORDINGS / frame), np.uint8),
                       cv2.IMREAD_GRAYSCALE)
    assert raw is not None, "unreadable frame %s" % frame
    # The same normalisation the matcher does before comparing anything.
    image = cv2.resize(raw, tuple(REFERENCE), interpolation=cv2.INTER_CUBIC)

    scores = {
        name: float(cv2.minMaxLoc(cv2.matchTemplate(image, tpl, cv2.TM_CCOEFF_NORMED))[1])
        for name, tpl in templates.items()
    }
    threshold = {"worldMap": exploration.WORLD_MAP_THRESHOLD,
                 "boss": exploration.BOSS_THRESHOLD,
                 "mapReward": exploration.REWARD_THRESHOLD,
                 "raidEntry": exploration.RAID_ENTRY_THRESHOLD}
    matched = {n for n, s in scores.items()
               if s > threshold.get(n, exploration.THRESHOLD)}

    assert matched == expected, "%s (%s): %s" % (
        frame, state, ", ".join("%s=%.3f" % kv for kv in sorted(scores.items()))
    )


def test_a_withheld_drag_does_not_turn_the_sweep_around(build):
    """The map standing still means "edge reached" only if it was pushed.

    Clicks and drags are withheld while the player's cursor is over the game.
    A drag that never left the app moves nothing, and reading that as an edge
    would reverse the sweep for no reason — and keep reversing it.
    """
    worker = build(**on_the_way_to_the_board())
    worker._control.dragging = False
    facing = worker._direction

    worker._sweep()

    assert worker._direction == facing, "turned around on a drag never sent"
    assert worker._control.drags == []


# ── starting on the raid board ──────────────────────────────────────────────
#
# Reported: with "đủ 30/30 vé thì đi phá kết giới" on, a player who pressed
# Start while the game sat on the Realm Raid board — tickets at 0/30 — got a map
# farm that did nothing at all. No step recognised the board, so the loop waited
# it out forever. The board has its own way out, and this task already uses it
# after a relay raid.


def test_starting_on_the_raid_board_closes_it_to_go_farm(build, raider):
    worker = build(seen={exploration.TPL_RAID_BOARD_CLOSE: (1058, 118),
                         exploration.TPL_WORLD_MAP: (990, 417)},
                   appears_after={exploration.TPL_WORLD_MAP: 1},
                   gone_after={exploration.TPL_RAID_BOARD_CLOSE: 1},
                   raid_relay=True)

    worker._step()

    assert worker.control.clicks[0] == geometry.RAID_CLOSE_POINT
    assert raider["ran"] == 0, "raided from a board it was only meant to leave"


def test_the_board_is_left_whether_or_not_the_relay_is_on(build):
    worker = build(seen={exploration.TPL_RAID_BOARD_CLOSE: (1058, 118),
                         exploration.TPL_WORLD_MAP: (990, 417)},
                   appears_after={exploration.TPL_WORLD_MAP: 1},
                   gone_after={exploration.TPL_RAID_BOARD_CLOSE: 1})

    worker._step()

    assert worker.control.clicks == [geometry.RAID_CLOSE_POINT]


def test_a_dialog_over_the_board_is_answered_before_the_x_is_pressed(build):
    """Reported: the relay raid pressed Refresh, the game asked "Raid log
    progress will be reset if you refresh. Continue?", and nothing answered it.
    Leaving the board pressed the X underneath the dialog for three hours. OK is
    what the raid was asking for anyway, and it is the only way through."""
    worker = build(seen={exploration.TPL_RAID_BOARD_CLOSE: (1058, 118),
                         exploration.TPL_RAID_CONFIRM_OK: (660, 383),
                         exploration.TPL_WORLD_MAP: (990, 417)},
                   appears_after={exploration.TPL_WORLD_MAP: 2},
                   gone_after={exploration.TPL_RAID_CONFIRM_OK: 1})

    worker._leave_the_raid_board()

    assert worker.control.clicks == [(660, 383), geometry.RAID_CLOSE_POINT]


def test_after_leaving_the_board_the_chapter_is_opened(build):
    worker = build(seen={exploration.TPL_RAID_BOARD_CLOSE: (1058, 118),
                         exploration.TPL_WORLD_MAP: (990, 417)},
                   appears_after={exploration.TPL_WORLD_MAP: 1},
                   gone_after={exploration.TPL_RAID_BOARD_CLOSE: 1})

    worker._step()
    worker._step()

    assert worker.control.clicks == [geometry.RAID_CLOSE_POINT,
                                     CH28]


@pytest.mark.parametrize("name, on_board", [
    ("guild.png", True),
    ("individual.png", True),
    # The highest any non-board frame scored in that spot, out of 437 frames
    # of the exploration map and its panels.
    ("map-closest.png", False),
])
def test_the_board_x_is_told_apart_on_real_captures(name, on_board):
    """Cut from live frames at RAID_BOARD_CLOSE_REGION, so a match here is a
    match where the step looks."""
    import cv2

    folder = Path(__file__).parent / "fixtures" / "raid_board"
    crop = cv2.imdecode(np.fromfile(str(folder / name), np.uint8), cv2.IMREAD_GRAYSCALE)
    tpl = cv2.imdecode(np.fromfile(exploration.TPL_RAID_BOARD_CLOSE, np.uint8),
                       cv2.IMREAD_GRAYSCALE)
    (x1, y1), (x2, y2) = exploration.RAID_BOARD_CLOSE_REGION
    assert crop.shape == (y2 - y1, x2 - x1)

    score = float(cv2.matchTemplate(crop, tpl, cv2.TM_CCOEFF_NORMED).max())

    assert (score > exploration.RAID_BOARD_THRESHOLD) is on_board, score


# ── the treasure chest on the world map ─────────────────────────────────────
#
# Asked for with a video: a chapter sometimes leaves a red chest on the world
# map for five minutes, and the loop went straight back in past it.

CHEST = (47, 277)


def test_a_treasure_chest_is_opened_before_the_next_chapter(build):
    worker = build(seen={exploration.TPL_WORLD_MAP: (990, 417),
                         exploration.TPL_TREASURE: CHEST,
                         exploration.TPL_REWARD_BAG: (560, 490)},
                   appears_after={exploration.TPL_REWARD_BAG: 2},
                   gone_after={exploration.TPL_REWARD_BAG: 4})

    worker._step()

    assert worker.control.clicks == [CHEST, worker._bag_tap]
    assert worker._rewards == 1


def test_a_chest_that_never_opens_does_not_hold_up_the_farm(build):
    worker = build(seen={exploration.TPL_WORLD_MAP: (990, 417),
                         exploration.TPL_TREASURE: CHEST})

    for _ in range(exploration.TREASURE_ATTEMPTS + 1):
        worker._step()

    assert worker.control.clicks == [CHEST] * exploration.TREASURE_ATTEMPTS + [CH28]
    assert worker._rewards == 0


def test_a_chest_is_only_pressed_on_the_world_map(build):
    worker = build(seen={exploration.TPL_TREASURE: CHEST})

    worker._step()

    assert worker.control.clicks == []


@pytest.mark.parametrize("name, chest, bag", [
    ("treasure_waiting", True, False),
    ("treasure_opened", False, True),
    ("treasure_gone", False, False),
])
def test_the_chest_and_its_reward_are_told_apart_on_real_frames(name, chest, bag):
    from conftest import bare_control

    path = Path(__file__).parent / "fixtures" / "exploration" / (name + ".png")
    colour = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
    grey = cv2.cvtColor(colour, cv2.COLOR_BGR2GRAY)
    control = bare_control(client=REFERENCE)
    control._grab = lambda gray: grey if gray else colour
    worker = ExplorationWorker(hwnd=1, control=control)

    found = control.find(exploration.TPL_TREASURE, exploration.TREASURE_THRESHOLD,
                         region=worker._treasure_region)
    assert (found is not None) == chest
    if chest:
        assert abs(found[0] - 47) < 6 and 200 < found[1] < 270
    assert worker._sees_the_bag() == bag
    assert worker._on_world_map()


def test_a_chest_still_fading_in_is_not_missed(build):
    """The left column fades in after the map: seen on a live run."""
    worker = build(seen={exploration.TPL_WORLD_MAP: (990, 417),
                         exploration.TPL_TREASURE: CHEST},
                   appears_after={exploration.TPL_TREASURE: 1})

    worker._step()

    assert worker.control.clicks == [CHEST]


def test_the_wait_for_a_chest_is_spent_once_a_visit(build):
    worker = build(seen={exploration.TPL_WORLD_MAP: (990, 417)})

    worker._step()
    worker._step()

    assert (worker.waits.count(exploration.TREASURE_FADE_SECONDS)
            == exploration.TREASURE_FADE_LOOKS)


def test_a_chest_pushed_out_of_the_left_column_is_pressed_on_the_map(build):
    """Two other finds filled the column on a live run and the chest was missed."""
    worker = build(seen={exploration.TPL_WORLD_MAP: (990, 417),
                         exploration.TPL_TREASURE_ON_MAP: (470, 295)},
                   appears_after={exploration.TPL_TREASURE_ON_MAP: 2})

    worker._step()

    assert worker.control.clicks == [(470, 295)]


def test_the_chest_on_the_map_is_found_while_the_column_is_still_fading_in():
    from conftest import bare_control

    path = Path(__file__).parent / "fixtures" / "exploration" / "treasure_on_map.png"
    colour = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
    grey = cv2.cvtColor(colour, cv2.COLOR_BGR2GRAY)
    control = bare_control(client=REFERENCE)
    control._grab = lambda gray: grey if gray else colour
    worker = ExplorationWorker(hwnd=1, control=control)

    x, y = worker._find_treasure()

    assert abs(x - 470) < 6 and abs(y - 295) < 6
