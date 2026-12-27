"""How a Demon Parade round spreads its beans."""
from __future__ import annotations

import pytest

import parade_pace
from parade_pace import Purse, seconds_to_next


@pytest.fixture
def readings(monkeypatch):
    """What the number on screen reads, one per look."""
    values = []
    monkeypatch.setattr(parade_pace.parade_purse, "beans_left", lambda frame: values.pop(0))
    return values


def _wait(beans, elapsed, awaiting_boss=False, per_throw=10):
    return seconds_to_next(beans, per_throw, elapsed, awaiting_boss, longest=3.0)


def test_the_number_on_screen_is_believed_over_the_count(readings):
    purse = Purse(10)
    readings.extend([250, 280])

    purse.look("frame")
    purse.threw(1.0)
    purse.look("frame")

    assert purse.left == 280, "a hit on Got Beans pays beans no count knows of"


def test_only_a_number_on_screen_says_the_purse_is_empty(readings):
    purse = Purse(10)
    for second in range(30):
        purse.threw(float(second))
    assert purse.left == 0 and not purse.is_empty

    readings.extend([0, 40])
    purse.look("frame")
    assert purse.is_empty

    purse.look("frame")
    assert not purse.is_empty, "a Got Beans hit was still in the air"


def test_the_game_takes_no_second_throw_for_a_moment():
    purse = Purse(10)
    assert purse.is_ready(0.0)

    purse.threw(5.0)
    purse.threw(5.3)        # dropped by the game, so it does not start the wait again

    assert not purse.is_ready(5.9)
    assert purse.is_ready(6.0)


def test_unread_the_beans_are_counted_down_from_a_full_purse(readings):
    purse = Purse(10)
    readings.append(None)

    purse.look("frame")
    purse.threw(1.0)
    purse.threw(3.0)

    assert purse.left == 230


def test_clicks_faster_than_the_game_throws_are_not_counted_as_throws():
    """The boss is clicked every 0.3 seconds and the game takes a throw every 0.97."""
    purse = Purse(10)

    for click in range(10):
        purse.threw(click * 0.33)

    assert purse.left == 250 - 4 * 10, "one click in three was a throw"


def test_a_reader_that_fails_does_not_stop_the_round(monkeypatch):
    def broken(frame):
        raise ValueError("no such frame")

    monkeypatch.setattr(parade_pace.parade_purse, "beans_left", broken)
    purse = Purse(5)

    purse.look("frame")

    assert purse.left == 250


def test_beans_are_spread_over_what_is_left_of_the_parade():
    early, late = _wait(250, 20), _wait(250, 40)

    assert late < early
    assert _wait(300, 20) < early, "beans gained are thrown, not kept to the end"


def test_the_wait_stays_between_the_games_pace_and_the_longest():
    assert _wait(250, 200) == parade_pace.GAME_THROW_SECONDS, "a click sooner is dropped"
    assert _wait(100, 0) == 3.0


def test_enough_is_kept_for_a_boss_still_to_come():
    kept = parade_pace.BOSS_RESERVE_THROWS * 10

    assert _wait(kept, 20, awaiting_boss=True) is None
    assert _wait(kept + 10, 20, awaiting_boss=True) is not None
    assert _wait(kept, 20, awaiting_boss=False) is not None


def test_no_more_is_kept_than_the_last_seconds_can_throw():
    assert _wait(parade_pace.END_RESERVE_THROWS * 10, 20) is None
    assert _wait(parade_pace.END_RESERVE_THROWS * 5, 20, per_throw=5) is None
    assert _wait(parade_pace.END_RESERVE_THROWS * 10, 20, per_throw=5) is not None
