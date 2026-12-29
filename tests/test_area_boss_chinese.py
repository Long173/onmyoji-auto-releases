"""The Area Boss loop on the mainland Chinese client, against its own screens.

Frames of a live run on 2026-12-29, greyed and blacked out like the Global ones
in test_area_boss.py. That file pins how the loop behaves; this one pins that
the Chinese pictures lead it down the same way.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

import area_boss
import game_client
from area_boss import AreaBossWorker
from test_area_boss import Screen, near, no_waiting, step  # noqa: F401 - autouse fixture

FIXTURES = Path(__file__).parent / "fixtures" / "area_boss_cn"

ENTRY = (584, 584)
FILTER = (993, 47)
ROW = (977, 230)
CHALLENGE = (1012, 484)
READY = (1031, 516)


def build(name: str, opened: bool = False):
    """A worker looking at one screen; ``opened`` when it chose that boss."""
    picture = cv2.imdecode(np.fromfile(str(FIXTURES / (name + ".png")), np.uint8),
                           cv2.IMREAD_GRAYSCALE)
    shown = Screen(picture)
    shown.control.client = game_client.CHINA
    made = AreaBossWorker(hwnd=1, control=shown.control)
    if opened:
        made._current = 0
    return made, shown


@pytest.mark.parametrize("name, target", [
    ("exploration_map", ENTRY),
    ("map", FILTER),
    ("list_add", ROW),
    ("list_popular", (1058, 566)),
])
def test_the_way_to_the_first_boss(name, target):
    made, shown = build(name)
    assert step(made) is False
    assert len(shown.clicks) == 1 and near(shown.clicks[0], target), shown.clicks


def test_an_unbeaten_boss_is_challenged():
    made, shown = build("panel_unbeaten", opened=True)
    for _ in range(area_boss.NO_BUTTON_PASSES):
        step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], CHALLENGE), shown.clicks


def test_a_beaten_boss_is_not_fought_again():
    """"100" ends in the same 0: with the word in the picture it scored 0.89,
    and the run would have fought one boss for ever."""
    made, shown = build("panel_beaten", opened=True)
    for _ in range(area_boss.NO_BUTTON_PASSES + area_boss.BEATEN_PASSES):
        step(made)
        if made._done:
            break
    assert made._done == {0}
    assert all(not near(click, CHALLENGE, within=40) for click in shown.clicks)


@pytest.mark.parametrize("name", ["lineup_hint", "lineup"])
def test_ready_is_pressed_even_under_the_bosss_first_hint(name):
    """The hint goes away at any press, so pressing Ready through it is enough."""
    made, shown = build(name, opened=True)
    made._fought = True
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], READY), shown.clicks


def test_a_victory_counts_once_and_a_defeat_does_not():
    won, _ = build("victory", opened=True)
    step(won)
    step(won)
    lost, _ = build("defeat", opened=True)
    step(lost)
    step(lost)
    assert (won.progress, won._defeats) == (1, 0)
    assert (lost.progress, lost._defeats) == (0, 1)


@pytest.mark.parametrize("name", ["victory", "reward", "defeat"])
def test_a_result_is_tapped_away_beside_share(name):
    made, shown = build(name, opened=True)
    step(made)
    assert shown.clicks == [(560, 612)]


def test_the_sushi_shop_ends_the_run_and_is_never_touched():
    made, shown = build("shop", opened=True)
    assert step(made) is True
    assert not shown.clicks
