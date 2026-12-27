"""The Japanese client's counters, chapter list and labels, off real captures.

The fixtures are strips of live frames, named after what they show and the
corner they were cut at, with no player's name in any of them.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

import chapter_list
import demon_parade
import game_client
import geometry
import parade_boss
import raid_tickets
import realm_raid
from conftest import bare_control
from duel_score import ScoreReader

FIXTURES = Path(__file__).parent / "fixtures" / "jp"


def frame(name: str, gray: bool = True) -> np.ndarray:
    """The strip laid back where it was cut, on an otherwise black screen."""
    path = next(FIXTURES.glob(name + "-*-*.png"))
    x, y = (int(part) for part in path.stem.split("-")[-2:])
    strip = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
    screen = np.zeros((633, 1122, 3), np.uint8)
    screen[y:y + strip.shape[0], x:x + strip.shape[1]] = strip
    return cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY) if gray else screen


class Showing:
    client = game_client.JAPAN

    def __init__(self, picture: np.ndarray) -> None:
        self._picture = picture

    def reference_shot(self, gray: bool = True) -> np.ndarray:
        return self._picture


@pytest.mark.parametrize("name, chapters", [
    ("chapters-1-4", [1, 2, 3, 4]),
    ("chapters-6-8", [6, 7, 8]),
    ("chapters-10-12", [10, 11, 12]),
])
def test_the_chapter_list_is_read_in_kanji(name, chapters):
    control = Showing(frame(name))
    reader = chapter_list.ChapterList(control, geometry.Geometry(1122, 633))
    assert [number for number, _ in reader.read()] == chapters


def test_every_chapter_number_differs_from_every_other():
    folder = Path(game_client.localised(chapter_list.CHAPTER_DIR, game_client.JAPAN))
    assert folder.parent.parent.name == game_client.JAPAN
    numbers = {n: cv2.imdecode(np.fromfile(str(folder / ("%02d.png" % n)), np.uint8), 0)
               for n in range(1, chapter_list.CHAPTERS + 1)}
    for n, picture in numbers.items():
        padded = np.full((24, 80), int(np.median(picture)), np.uint8)
        padded[2:2 + picture.shape[0], 2:2 + picture.shape[1]] = picture
        assert chapter_list._best_number(padded, numbers) == n


@pytest.mark.parametrize("name", ["tickets-0", "tickets-4", "tickets-10", "tickets-14"])
def test_a_counter_short_of_full_is_read_as_not_full(name):
    reader = raid_tickets.TicketReader(Showing(frame(name)), game_client.JAPAN)
    assert reader.is_full() is False


def with_tens(digit_from: str, column: int) -> np.ndarray:
    """"0/30" with another counter's digit drawn in the tens place."""
    picture = frame("tickets-0")
    (x, top), (_, bottom) = geometry.RAID_TICKET_BOX
    digit = frame(digit_from)[top:bottom, x + column:x + column + 10]
    place = picture[top:bottom, x + 8:x + 18]
    picture[top:bottom, x + 8:x + 18] = np.maximum(place * 0.6, digit).astype(np.uint8)
    return picture


def test_a_full_counter_is_read_though_its_first_digit_touches_the_icon():
    # The denominator's own "3" stands 42 columns into the box.
    reader = raid_tickets.TicketReader(
        Showing(with_tens("tickets-0", 42)), game_client.JAPAN)
    assert reader.is_full() is True


def test_another_digit_against_the_icon_is_not_full():
    reader = raid_tickets.TicketReader(
        Showing(with_tens("tickets-4", 19)), game_client.JAPAN)
    assert reader.is_full() is False


def test_the_duel_score_is_read_off_the_lobby():
    assert ScoreReader(client=game_client.JAPAN).read(frame("duel-score")) == (1000, 1200)


@pytest.mark.parametrize("name, kind", [("assist-up", "assist"), ("chance-up", "chance"),
                                        ("got-beans", "beans")])
def test_each_flier_label_names_only_itself(name, kind):
    found = parade_boss.helpers(frame(name, gray=False), game_client.JAPAN)
    assert [seen for seen, _ in found] == [kind]


def test_the_boss_is_found_by_its_japanese_badge():
    x, y, _ = parade_boss.badge_at(frame("picked-badge", gray=False), game_client.JAPAN)
    assert abs(x - 405) < 6 and abs(y - 408) < 6


def test_a_parade_without_the_boss_has_no_badge():
    assert parade_boss.badge_at(frame("no-boss", gray=False), game_client.JAPAN) is None


def test_shards_are_not_reported_on_the_japanese_scroll(monkeypatch):
    """Its cards are laid out differently; reading them said "no shards"."""
    control = bare_control(client=(1122, 633))
    control.client = game_client.JAPAN
    worker = demon_parade.DemonParadeWorker(hwnd=0, control=control)
    monkeypatch.setattr(worker, "_result_scroll",
                        lambda: pytest.fail("the scroll was read"))
    worker._read_shards()
    assert worker.shard_summary() == ""


@pytest.mark.parametrize("name, won", [("won-with-exp", True), ("lost", False)])
def test_the_smaller_victory_drum_is_a_win_and_a_defeat_is_not(name, won):
    control = bare_control(client=(1122, 633))
    control._caching = True
    control._frame_cache = {False: frame(name, gray=False)}
    seen = control.find(realm_raid.TPL_FINISHED_BATTLE, gray=False,
                        scales=realm_raid.VICTORY_DRUM_SCALES)
    assert (seen is not None) is won
