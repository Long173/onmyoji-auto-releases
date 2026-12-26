"""The Secret Zone (Phó bản bí mật) loop, against screens from a real run.

The fixtures are frames of recordings/sz_floor1 (floors 1 and 2 cleared by hand
on MuMu), of the floor list scrolled and picked by hand, and one PC frame of a
week already finished. They are kept in colour, because a picked row is told
by its colour, with everything outside the areas the task looks at blacked out,
so no player's name is in them.

Nothing here posts input. The control is a real GameControl, so the real
matching runs, but its capture is a fixture and its clicks are a list.

The things pinned hardest:

* **The floor fought is the one that reads "Not cleared"**, and only once it is
  the picked one: a cleared floor the player picked is never fought again.
* **The run ends when floor 10 is in sight and cleared**, never on a clear time
  (some zones show none) nor on a count of wins.
* **A defeat is fought again**, and never counts as a floor cleared.
* **Sushi is never bought.** The AP shop ends the run; nothing in it is pressed.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

import game_control
import geometry
import secret_zone
import tasks
from conftest import bare_control
from paths import template
from secret_zone import SecretZoneWorker

FIXTURES = Path(__file__).parent / "fixtures" / "secret_zone"
REFERENCE = geometry.REFERENCE_CLIENT_SIZE

CHALLENGE = (1017, 512)
READY = (1031, 516)
NOT_CLEARED_UNPICKED = (426, 421)     # floor 3, while floor 2 is picked
RESULT_TAP = (560, 620)


def load(name: str) -> np.ndarray:
    image = cv2.imdecode(np.fromfile(str(FIXTURES / (name + ".png")), np.uint8),
                         cv2.IMREAD_COLOR)
    assert image is not None, name
    return image


def near(point, target, within=12) -> bool:
    return abs(point[0] - target[0]) <= within and abs(point[1] - target[1]) <= within


def paste(frame: np.ndarray, template_path: str, at) -> np.ndarray:
    """``frame`` with a template drawn in at ``at`` (its top left)."""
    image = cv2.imdecode(np.fromfile(template_path, np.uint8), cv2.IMREAD_COLOR)
    made = frame.copy()
    x, y = at
    made[y:y + image.shape[0], x:x + image.shape[1]] = image
    return made


class Screen:
    """A window showing one fixture, keeping what was clicked and dragged."""

    def __init__(self, name):
        self.control = bare_control(client=REFERENCE)
        self.clicks = []
        self.drags = []
        self.holding = False
        self.control.click = self._click
        self.control.drag = self._drag
        self.control.withholding_clicks = lambda: self.holding
        self.control.close = lambda: None
        self.control.describe = lambda: "fixture"
        self.show(name)

    def show(self, screen):
        colour = screen if isinstance(screen, np.ndarray) else load(screen)
        grey = cv2.cvtColor(colour, cv2.COLOR_BGR2GRAY)
        # The grab, not full_shot: the frame cache then works as it does live.
        self.control._grab = lambda gray: grey if gray else colour

    def _click(self, point):
        self.clicks.append(tuple(point))
        return True

    def _drag(self, start, end, *args, **kwargs):
        self.drags.append((tuple(start), tuple(end)))
        return True


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    for name in ("POLL_SECONDS", "AFTER_TAP_SECONDS", "AFTER_CLICK_SECONDS",
                 "AFTER_CHALLENGE_SECONDS", "AFTER_SCROLL_SECONDS",
                 "REPEAT_SECONDS", "CAPTURE_RETRY_SECONDS"):
        monkeypatch.setattr(secret_zone, name, 0)
    monkeypatch.setattr(game_control.time, "sleep", lambda seconds: None)


def build(screen):
    shown = screen if isinstance(screen, Screen) else Screen(screen)
    return SecretZoneWorker(hwnd=1, control=shown.control), shown


def step(made) -> bool:
    made._control.begin_frame()
    try:
        return made._step()
    finally:
        made._control.end_frame()


# ── the floor list ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("screen", ["list", "list_top"])
def test_the_picked_floor_not_cleared_is_challenged(screen):
    made, shown = build(screen)
    assert not step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], CHALLENGE)


def test_a_cleared_floor_left_picked_is_not_fought_again():
    """The player picked floor 2, already cleared: floor 3 is picked instead."""
    made, shown = build("list_cleared_picked")
    assert not step(made)
    assert len(shown.clicks) == 1
    assert near(shown.clicks[0], NOT_CLEARED_UNPICKED)


def test_only_the_gold_row_counts_as_picked():
    made, _ = build("list_cleared_picked")
    made._control.begin_frame()
    try:
        assert not made._is_picked(NOT_CLEARED_UNPICKED)
    finally:
        made._control.end_frame()
    made, _ = build("list")
    made._control.begin_frame()
    try:
        assert made._is_picked((426, 184))
    finally:
        made._control.end_frame()


def test_with_only_locked_floors_in_sight_the_list_scrolls_back_up():
    made, shown = build("list_bottom")
    assert not step(made)
    assert shown.clicks == []
    (start, end), = shown.drags
    assert end[1] > start[1]         # dragged down: earlier floors come in


def test_with_only_cleared_floors_in_sight_the_list_scrolls_on():
    frame = load("list_top")
    frame[355:555, 170:490] = 0      # floors 3 and 4 out of sight
    made, shown = build(frame)
    assert not step(made)
    assert shown.clicks == []
    (start, end), = shown.drags
    assert end[1] < start[1]         # dragged up: later floors come in


def test_a_list_that_never_shows_the_floor_ends_the_run():
    made, shown = build("list_bottom")
    for _ in range(secret_zone.SCROLL_LIMIT):
        assert not step(made)
    assert step(made)
    assert shown.clicks == []
    assert "Not cleared" in made._finish_message


def test_a_finished_week_ends_the_run_without_a_press():
    made, shown = build("list_week_done")
    for _ in range(secret_zone.DONE_PASSES - 1):
        assert not step(made)
    assert step(made)
    assert shown.clicks == [] and shown.drags == []
    assert "từ trước" in made._finish_message


def test_a_week_finished_by_this_run_says_how_many_it_cleared():
    made, shown = build("list_week_done")
    made._wins = 8
    for _ in range(secret_zone.DONE_PASSES):
        step(made)
    assert "lượt này qua 8 tầng" in made._finish_message


def test_a_finished_week_seen_from_the_top_scrolls_down_to_floor_ten():
    frame = load("list_top")
    frame[355:555, 170:490] = 0      # floors 3 and 4 out of sight
    made, shown = build(frame)
    step(made)
    shown.show("list_week_done")
    for _ in range(secret_zone.DONE_PASSES - 1):
        assert not step(made)
    assert step(made)
    assert len(shown.drags) == 1 and shown.clicks == []


def test_a_finished_list_must_hold_before_the_week_ends():
    made, shown = build("list_week_done")
    for _ in range(secret_zone.DONE_PASSES - 1):
        step(made)
    shown.show("battle")
    assert not step(made)
    shown.show("list_week_done")
    for _ in range(secret_zone.DONE_PASSES - 1):
        assert not step(made)


def test_the_week_is_told_without_reading_any_time():
    """Some zones show no clear times: blank every time and the total."""
    frame = load("list_week_done")
    frame[115:555, 375:490] = frame[130, 380]   # the time column, row colour
    frame[560:620, 200:450] = 0                 # "Total time"
    made, shown = build(frame)
    for _ in range(secret_zone.DONE_PASSES - 1):
        assert not step(made)
    assert step(made)
    assert shown.clicks == [] and shown.drags == []


def test_floor_ten_still_locked_is_not_a_finished_week():
    made, shown = build("list_bottom")
    assert not step(made)
    assert shown.drags and made._finish_message == ""


def test_a_challenge_that_never_leaves_the_list_ends_the_run():
    made, shown = build("list")
    for _ in range(secret_zone.CHALLENGE_LIMIT):
        assert not step(made)
    assert step(made)
    assert len(shown.clicks) == secret_zone.CHALLENGE_LIMIT


def test_leaving_the_list_forgives_the_challenges_pressed():
    made, shown = build("list")
    for _ in range(secret_zone.CHALLENGE_LIMIT * 2):
        shown.show("list")
        assert not step(made)
        shown.show("battle")
        assert not step(made)


# ── the battle ──────────────────────────────────────────────────────────────

def test_ready_is_pressed_for_an_unlocked_lineup():
    made, shown = build("ready")
    assert not step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], READY)


def test_a_ready_that_never_starts_the_battle_ends_the_run():
    made, shown = build("ready")
    for _ in range(secret_zone.READY_LIMIT):
        assert not step(made)
    assert step(made)
    assert "Ready" in made._finish_message


@pytest.mark.parametrize("screen", ["battle", "loading"])
def test_a_battle_or_a_loading_screen_is_left_alone(screen):
    made, shown = build(screen)
    for _ in range(5):
        assert not step(made)
    assert shown.clicks == [] and shown.drags == []


def test_manual_is_left_for_the_game_to_switch_a_moment():
    made, shown = build("battle_manual")
    for _ in range(secret_zone.MANUAL_PASSES - 1):
        assert not step(made)
    assert shown.clicks == []


def test_a_battle_that_stays_on_manual_is_switched_to_auto():
    made, shown = build("battle_manual")
    for _ in range(secret_zone.MANUAL_PASSES):
        step(made)
    assert len(shown.clicks) == 1 and shown.clicks[0][0] < 170


# ── the result ──────────────────────────────────────────────────────────────

def test_a_victory_counts_once_and_is_tapped_away():
    made, shown = build("victory")
    for _ in range(3):
        assert not step(made)
    assert made.progress == 1
    assert shown.clicks and all(near(c, RESULT_TAP) for c in shown.clicks)


def test_two_victories_apart_count_two():
    made, shown = build("victory")
    step(made)
    shown.show("loading")
    step(made)
    shown.show("victory")
    step(made)
    assert made.progress == 2


def test_the_victory_drum_is_not_a_defeat():
    """In grey it scored 0.89 as the cracked drum: a player's ten floors were
    logged as four cleared and five defeats. The drum shows before the reward
    bag in a zone without the speed ranking, with no "Lineup used" beside it."""
    made, shown = build("victory_drum")
    made._step()
    assert made._defeats == 0

    shown.show("reward")
    made._step()
    assert made.progress == 1 and made._defeats == 0


def test_the_cracked_drum_is_a_defeat():
    made, _ = build(paste(load("battle"), template("RealmRaid", "failed.png"), (450, 60)))
    made._step()
    assert made._defeats == 1 and made.progress == 0


def test_a_defeat_is_tapped_away_and_is_not_a_floor_cleared():
    frame = paste(load("battle"), template("AreaBoss", "failed.png"), (490, 350))
    made, shown = build(frame)
    step(made)
    assert made.progress == 0 and made._defeats == 1
    assert len(shown.clicks) == 1 and near(shown.clicks[0], RESULT_TAP)


def test_the_supplies_shop_ends_the_run_without_buying():
    frame = paste(load("list"), template("AreaBoss", "supplies.png"), (400, 60))
    made, shown = build(frame)
    assert step(made)
    assert shown.clicks == []
    assert "sushi" in made._finish_message


def test_nothing_is_pressed_while_the_cursor_is_over_the_window():
    made, shown = build("list")
    shown.holding = True
    assert not step(made)
    assert shown.clicks == []


# ── the registry ────────────────────────────────────────────────────────────

def test_the_task_is_registered_and_builds_its_worker():
    spec = tasks.get("secret_zone")
    assert spec is not None and spec.is_available
    worker = spec.build(1, bare_control(client=REFERENCE),
                        {"wanted_invite": tasks.ACCEPT}, None, None)
    assert isinstance(worker, SecretZoneWorker)
    assert worker._accept_wanted_quest


def test_the_reward_bag_of_a_zone_without_ranking_counts_and_is_tapped_away():
    """A plain zone ends a win on the game's usual reward bag, which has no
    "Lineup used": it stood there unread until the player tapped it."""
    made, shown = build("reward")
    for _ in range(3):
        assert not step(made)
    assert made.progress == 1 and made._defeats == 0
    assert shown.clicks and all(near(c, RESULT_TAP) for c in shown.clicks)


def test_tap_to_continue_alone_is_tapped_but_not_counted():
    frame = paste(load("battle"), template("SoulsDungeon", "tapContinue.png"), (477, 601))
    made, shown = build(frame)
    step(made)
    assert made.progress == 0 and made._defeats == 0
    assert len(shown.clicks) == 1 and near(shown.clicks[0], RESULT_TAP)


def test_the_reward_bag_counts_before_tap_to_continue_has_faded_in():
    frame = load("reward").copy()
    frame[590:, :] = 0                  # no "Tap to continue" yet
    made, shown = build(frame)
    step(made)
    assert made.progress == 1
    assert len(shown.clicks) == 1 and near(shown.clicks[0], RESULT_TAP)


def test_no_time_is_read_to_count_a_floor():
    """Some zones show no clear time; a floor is counted by the reward bag."""
    assert not any("time" in name.lower() for name in dir(secret_zone)
                   if name.startswith("TPL_"))
