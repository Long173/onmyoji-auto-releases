"""The Area Boss (Địa vực) loop, against screens from a real run.

The fixtures are frames of recordings/area_boss — three bosses beaten by hand,
one of them after a defeat — kept in grey, with everything outside the areas the
task looks at blacked out, so no player's name or chat line is in them.

Nothing here posts input. The control is a real GameControl, so the real
matching runs, but its capture is a fixture and its clicks are a list.

The things pinned hardest:

* **The difficulty button names the other difficulty.** Reading "Normal" means
  the boss is on Ultra. The game's own toast says so: pressed until it reads
  "Normal", it announces "Switched to Ultra".
* **A defeat is retried, for as long as it takes**, and never counts as a kill.
* **Jade is never spent.** The AP shop ends the run; nothing in it is pressed.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

import area_boss
import game_control
import geometry
from area_boss import AreaBossWorker
from conftest import bare_control

FIXTURES = Path(__file__).parent / "fixtures" / "area_boss"
REFERENCE = geometry.REFERENCE_CLIENT_SIZE

ROWS = [(978, 231), (978, 367), (978, 503)]
CHALLENGE = (1054, 538)
DIFFICULTY = (255, 120)
FILTER = (991, 44)


def load(name: str) -> np.ndarray:
    image = cv2.imdecode(np.fromfile(str(FIXTURES / (name + ".png")), np.uint8),
                         cv2.IMREAD_GRAYSCALE)
    assert image is not None, name
    return image


def near(point, target, within=8) -> bool:
    return abs(point[0] - target[0]) <= within and abs(point[1] - target[1]) <= within


class Screen:
    """A window showing one fixture, keeping what was clicked on it."""

    def __init__(self, name):
        self.control = bare_control(client=REFERENCE)
        self.clicks = []
        self.refusing = False
        self.holding = False
        self.control.click = self._click
        self.control.withholding_clicks = lambda: self.holding
        self.control.close = lambda: None
        self.control.describe = lambda: "fixture"
        self.show(name)

    def show(self, screen):
        frame = screen if isinstance(screen, np.ndarray) else load(screen)
        colour = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
        # The grab, not full_shot: the frame cache then works as it does live,
        # and only a pass's first match pays the settling delay.
        self.control._grab = lambda gray: frame if gray else colour

    def _click(self, point):
        if self.refusing:
            return False
        self.clicks.append(tuple(point))
        self.clicked(point)
        return True

    def clicked(self, point):
        """Nothing on a still screen."""


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    for name in ("POLL_SECONDS", "AFTER_TAP_SECONDS", "AFTER_CLICK_SECONDS",
                 "AFTER_CHALLENGE_SECONDS", "REPEAT_SECONDS", "PANEL_BACK_SECONDS",
                 "CAPTURE_RETRY_SECONDS"):
        monkeypatch.setattr(area_boss, name, 0)
    monkeypatch.setattr(game_control.time, "sleep", lambda seconds: None)


def build(screen, ultra=False):
    shown = screen if isinstance(screen, Screen) else Screen(screen)
    return AreaBossWorker(hwnd=1, ultra=ultra, control=shown.control), shown


def step(made) -> bool:
    made._control.begin_frame()
    try:
        return made._step()
    finally:
        made._control.end_frame()


def on_boss(screen, ultra=False, row=0):
    """A worker that opened the boss on screen itself, from row ``row``."""
    made, shown = build(screen, ultra)
    made._current = row
    return made, shown


# ── getting to a boss ───────────────────────────────────────────────────────

def test_the_exploration_map_opens_area_boss():
    made, shown = build("world_map")
    assert not step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], (585, 585))


def test_the_map_opens_the_filter():
    made, shown = build("map")
    assert not step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], FILTER)


@pytest.mark.parametrize("screen", ["list", "list_after_win"])
def test_the_list_opens_its_first_boss(screen):
    made, shown = build(screen)
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], ROWS[0])


def test_the_list_opens_the_next_boss_not_done_yet():
    made, shown = build("list_after_win")
    made._done = {0, 1}
    made._wins = 2
    step(made)
    assert near(shown.clicks[0], ROWS[2])


def test_a_row_hidden_for_a_moment_does_not_rename_the_others():
    """Counted instead of placed, the second boss would become the first —
    already done — and never be fought."""
    frame = load("list")
    frame[180:290, 920:1040] = 0
    made, shown = build(frame)
    made._done = {0}
    made._wins = 1
    step(made)
    assert made._current == 1 and near(shown.clicks[0], ROWS[1])


def test_empty_passes_do_not_add_up_across_visits_to_the_list():
    made, shown = build("list")
    made._done = {0, 1, 2}
    for _ in range(area_boss.EMPTY_LIST_LIMIT * 2):
        shown.show("list")
        assert not step(made)
        shown.show("battle")
        assert not step(made)


def test_a_defeat_leaves_the_score_at_zero():
    """What lets a score stand for a kill. The panel right after the defeat."""
    made, shown = on_boss("panel_after_defeat")
    made._fought = True
    for _ in range(area_boss.BEATEN_PASSES):
        step(made)
    assert made.progress == 0 and near(shown.clicks[0], CHALLENGE)


def test_another_tab_is_left_for_add():
    """Only the Add tab heads its list "Mine"."""
    frame = load("list")
    frame[95:150, 830:950] = 0
    made, shown = build(frame)
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], (1058, 566))


def test_a_list_with_every_boss_done_ends_the_run():
    made, shown = build("list")
    made._done = {0, 1, 2}
    made._wins = 2
    made._given_up = 1
    ended = [step(made) for _ in range(area_boss.EMPTY_LIST_LIMIT)]
    assert ended == [False] * (area_boss.EMPTY_LIST_LIMIT - 1) + [True]
    assert shown.clicks == []


def test_a_boss_that_will_not_open_is_given_up():
    made, shown = build("list")
    for _ in range(area_boss.OPEN_LIMIT + 1):
        step(made)
    assert near(shown.clicks[-1], ROWS[1])
    assert made.progress == 0


def test_a_boss_the_player_had_open_is_closed_first():
    """Which row of Add it is, or whether it is on Add at all, is not known."""
    made, shown = build("panel_says_ultra")
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], (1062, 37))


# ── difficulty: the button names the other one ──────────────────────────────

def test_the_button_reading_normal_means_ultra():
    made, shown = on_boss("panel_says_normal", ultra=True)
    step(made)
    assert near(shown.clicks[0], CHALLENGE)


def test_the_button_reading_ultra_means_normal():
    made, shown = on_boss("panel_says_ultra", ultra=False)
    step(made)
    assert near(shown.clicks[0], CHALLENGE)


@pytest.mark.parametrize("screen, ultra", [("panel_says_normal", False),
                                           ("panel_says_ultra", True)])
def test_the_wrong_difficulty_is_switched_before_anything_else(screen, ultra):
    made, shown = on_boss(screen, ultra)
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], DIFFICULTY)


def test_a_difficulty_that_will_not_switch_ends_the_run():
    made, shown = on_boss("panel_says_ultra", ultra=True)
    ended = [step(made) for _ in range(area_boss.SWITCH_LIMIT + 1)]
    assert ended[-1] and not any(ended[:-1])
    assert not any(near(click, CHALLENGE) for click in shown.clicks)
    assert "Ultra" in made._finish_message


def test_a_difficulty_that_cannot_be_read_is_never_fought():
    frame = load("panel_says_ultra")
    frame[85:155, 215:295] = 0
    made, shown = on_boss(frame)
    ended = [step(made) for _ in range(area_boss.UNREADABLE_LIMIT)]
    assert ended[-1] and shown.clicks == []


def test_a_panel_without_the_button_is_on_normal():
    made, shown = on_boss("panel_no_button", ultra=False)
    for _ in range(area_boss.NO_BUTTON_PASSES - 1):
        assert not step(made)
    assert shown.clicks == [], "the button may still be dropping in"
    assert not step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], CHALLENGE)


def test_ultra_is_refused_where_there_is_no_button():
    made, shown = on_boss("panel_no_button", ultra=True)
    ended = [step(made) for _ in range(area_boss.NO_BUTTON_PASSES)]
    assert ended[-1] and not any(ended[:-1])
    assert shown.clicks == [] and "Normal" in made._finish_message


def test_the_button_dropping_in_late_is_still_read():
    """A panel opens without its button; taken as Normal, Ultra gets fought."""
    made, shown = on_boss("panel_no_button", ultra=False)
    for _ in range(area_boss.NO_BUTTON_PASSES - 1):
        step(made)
    shown.show("panel_says_normal")
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], DIFFICULTY)


def test_every_panel_is_given_the_time_for_its_button():
    made, shown = on_boss("panel_no_button", ultra=False)
    for _ in range(area_boss.NO_BUTTON_PASSES):
        step(made)
    shown.clicks.clear()                        # Challenge went in; lost; back
    step(made)
    assert shown.clicks == []


# ── which bosses are already beaten ─────────────────────────────────────────

@pytest.mark.parametrize("screen", ["panel_beaten", "panel_beaten_other"])
def test_a_boss_with_a_score_is_passed_over(screen):
    made, shown = on_boss(screen)
    for _ in range(area_boss.BEATEN_PASSES):
        step(made)
    assert made._done == {0}
    assert made.progress == 0, "beaten by hand, so not this run's kill"
    assert len(shown.clicks) == 1 and near(shown.clicks[0], (1062, 37))


def test_a_panel_still_being_drawn_is_not_taken_for_a_beaten_boss():
    made, shown = on_boss("panel_opening")
    for _ in range(area_boss.BEATEN_PASSES):
        step(made)
    assert made._done == set() and shown.clicks == []


def test_a_win_nobody_saw_is_still_this_runs_win():
    """The player tapped the result away; the panel comes back with a score."""
    made, shown = on_boss("panel_says_ultra")
    step(made)
    shown.show("panel_beaten")
    for _ in range(area_boss.BEATEN_PASSES):
        step(made)
    assert made.progress == 1


# ── fighting ────────────────────────────────────────────────────────────────

def test_ready_is_pressed():
    made, shown = on_boss("ready")
    made._fought = True
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], (1031, 516))


def test_a_lineup_the_boss_does_not_allow_ends_the_run():
    """Lake Michigan wants three SSR; short of that, Ready only says so."""
    made, shown = on_boss("ready", row=1)
    made._fought = True
    ended = [step(made) for _ in range(area_boss.READY_LIMIT + 1)]
    assert ended[-1] and not any(ended[:-1])
    assert len(shown.clicks) == area_boss.READY_LIMIT
    assert "điều kiện" in made._finish_message and "boss 2" in made._finish_message


def test_ready_presses_do_not_add_up_across_battles():
    made, shown = on_boss("panel_says_ultra", ultra=False)
    made._readies = area_boss.READY_LIMIT
    step(made)                                  # Challenge: another battle
    shown.show("ready")
    assert not step(made)
    assert near(shown.clicks[-1], (1031, 516))


def test_ready_is_left_to_the_player_on_a_battle_they_opened():
    """Its difficulty was never checked. Said once, not every pass."""
    made, shown = build("ready")
    said = []
    made.set_notice(said.append)
    for _ in range(3):
        step(made)
    assert shown.clicks == [] and len(said) == 1


@pytest.mark.parametrize("screen", ["battle", "battle_round", "panel_opening"])
def test_nothing_is_pressed_while_a_battle_plays(screen):
    made, shown = on_boss(screen)
    for _ in range(5):
        assert not step(made)
    assert shown.clicks == []


@pytest.mark.parametrize("screen", ["victory", "result_over_battle"])
def test_a_victory_counts_once_however_long_it_stays(screen):
    made, shown = on_boss(screen)
    for _ in range(4):
        step(made)
    assert made.progress == 1 and made._done == {0}
    assert all(near(click, (560, 612)) for click in shown.clicks)


@pytest.mark.parametrize("screen", ["reward", "reward_open"])
def test_the_reward_is_tapped_away(screen):
    made, shown = on_boss(screen)
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], (560, 612))
    assert made.progress == 0


def test_a_defeat_is_not_a_kill():
    made, shown = on_boss("failed")
    step(made)
    assert made.progress == 0 and made._done == set()
    assert len(shown.clicks) == 1 and near(shown.clicks[0], (560, 612))


@pytest.mark.parametrize("result", ["failed", "reward"])
def test_the_map_is_left_alone_while_the_panel_comes_back(result, monkeypatch):
    """The map shows for a moment after a battle, then the game reopens the
    boss by itself. A press on Filter there would race it."""
    monkeypatch.setattr(area_boss, "PANEL_BACK_SECONDS", 60)
    made, shown = on_boss(result)
    step(made)
    shown.show("map")
    step(made)
    assert len(shown.clicks) == 1, "only the result was tapped"


def test_a_defeat_is_retried_without_end():
    made, shown = on_boss("panel_says_ultra")
    for _ in range(60):
        shown.show("panel_says_ultra")
        assert not step(made)
        shown.show("battle")
        assert not step(made)
        shown.show("failed")
        assert not step(made)
    assert sum(near(click, CHALLENGE) for click in shown.clicks) == 60


def test_a_challenge_the_game_ignores_ends_the_run():
    """The day's three already spent on bosses that are not on Add, say."""
    made, shown = on_boss("panel_says_ultra")
    ended = [step(made) for _ in range(area_boss.CHALLENGE_LIMIT + 1)]
    assert ended[-1] and not any(ended[:-1])
    assert len(shown.clicks) == area_boss.CHALLENGE_LIMIT


def test_the_shop_ends_the_run_and_is_never_touched():
    made, shown = on_boss("supplies")
    assert step(made)
    assert shown.clicks == []
    assert "sushi" in made._finish_message


# ── the player's cursor ─────────────────────────────────────────────────────

def test_a_victory_under_the_players_cursor_still_counts():
    made, shown = on_boss("victory")
    shown.holding = True
    step(made)
    assert made.progress == 1 and shown.clicks == []


def test_refused_clicks_do_not_count_as_ignored_challenges():
    made, shown = on_boss("panel_says_ultra")
    shown.refusing = True
    assert not any(step(made) for _ in range(area_boss.CHALLENGE_LIMIT * 3))


# ── whole runs ──────────────────────────────────────────────────────────────

class Game(Screen):
    """Enough of the game to play a run: which screen follows which press."""

    def __init__(self, start="world_map", beaten=(), losses=(0, 0, 0),
                 has_button=True):
        self.has_button = has_button
        self.beaten = set(beaten)
        self.losses = list(losses)
        self.boss = None
        self.ultra = False
        self.fought = []
        super().__init__(start)

    def show(self, screen):
        self.screen = screen
        super().show(screen)

    def panel(self):
        if self.boss in self.beaten:
            return self.show("panel_beaten")
        if not self.has_button:
            return self.show("panel_no_button")
        self.show("panel_says_normal" if self.ultra else "panel_says_ultra")

    def clicked(self, point):
        screen = self.screen
        if screen == "world_map":
            self.show("map")
        elif screen == "map":
            self.show("list")
        elif screen == "list":
            self.boss = next(i for i, row in enumerate(ROWS) if near(point, row))
            self.panel()
        elif screen.startswith("panel"):
            if near(point, DIFFICULTY):
                self.ultra = not self.ultra
                self.panel()
            elif near(point, CHALLENGE):
                self.fought.append((self.boss, self.ultra))
                self.show("ready")
            else:
                self.show("map")
        elif screen == "ready":
            if self.losses[self.boss]:
                self.losses[self.boss] -= 1
                self.show("failed")
            else:
                self.beaten.add(self.boss)
                self.show("victory")
        elif screen == "victory":
            self.show("reward")
        else:                                   # failed, reward
            self.panel()


def play(game, ultra=False):
    said = []
    made = AreaBossWorker(hwnd=1, ultra=ultra, control=game.control,
                          on_finished=said.append, on_error=said.append)
    made.run()
    assert len(said) == 1
    return made, said[0]


def test_a_whole_day_from_the_exploration_map():
    game = Game(losses=(0, 2, 0))
    made, said = play(game)
    assert game.fought == [(0, False), (1, False), (1, False), (1, False), (2, False)]
    assert made.progress == 3
    assert "3" in said


def test_a_whole_day_on_an_account_without_ultra():
    game = Game(losses=(0, 1, 0), has_button=False)
    made, said = play(game)
    assert made.progress == 3 and game.beaten == {0, 1, 2}


def test_a_whole_day_on_ultra():
    game = Game(start="list")
    made, _said = play(game, ultra=True)
    assert game.fought == [(0, True), (1, True), (2, True)]
    assert made.progress == 3


def test_a_day_already_started_by_hand():
    game = Game(start="map", beaten={0})
    made, _said = play(game)
    assert game.fought == [(1, False), (2, False)]
    assert made.progress == 2


def test_a_day_already_finished():
    game = Game(start="map", beaten={0, 1, 2})
    made, said = play(game)
    assert game.fought == [] and made.progress == 0
    assert "đã hạ" in said


# ── the registry ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("choice, ultra", [("Normal", False), ("Ultra", True)])
def test_the_difficulty_option_reaches_the_worker(choice, ultra):
    import tasks

    spec = tasks.BY_ID["area_boss"]
    config = {**tasks.app_defaults(), **spec.defaults(), "difficulty": choice}
    made = spec.build(1, Screen("map").control, config, None, None)
    assert made._ultra is ultra
