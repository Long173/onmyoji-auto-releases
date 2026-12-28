"""The mainland Chinese client's counters, lists and labels, off real captures.

The fixtures are strips of live frames, named after what they show and the
corner they were cut at, with no player's name in any of them.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

import chapter_list
import demon_duel
import demon_duel_screen
import demon_parade
import game_client
import geometry
import parade_boss
import raid_tickets
import realm_raid
from conftest import bare_control

FIXTURES = Path(__file__).parent / "fixtures" / "cn"


def frame(name: str, gray: bool = True) -> np.ndarray:
    """The strip laid back where it was cut, on an otherwise black screen."""
    path = next(FIXTURES.glob(name + "-*-*.png"))
    x, y = (int(part) for part in path.stem.split("-")[-2:])
    strip = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
    screen = np.zeros((633, 1122, 3), np.uint8)
    screen[y:y + strip.shape[0], x:x + strip.shape[1]] = strip
    return cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY) if gray else screen


class Showing:
    client = game_client.CHINA

    def __init__(self, picture: np.ndarray) -> None:
        self._picture = picture

    def reference_shot(self, gray: bool = True) -> np.ndarray:
        return self._picture


@pytest.mark.parametrize("name, chapters", [
    ("chapters-1-4", [1, 2, 3, 4]),
    ("chapters-5-7", [5, 6, 7]),
    ("chapters-8-10", [8, 9, 10]),
])
def test_the_chapter_list_is_read(name, chapters):
    reader = chapter_list.ChapterList(Showing(frame(name)),
                                      geometry.Geometry(1122, 633))
    assert [number for number, _ in reader.read()] == chapters


def test_every_chapter_number_differs_from_every_other():
    folder = Path(game_client.localised(chapter_list.CHAPTER_DIR, game_client.CHINA))
    assert folder.parent.parent.name == game_client.CHINA
    numbers = {n: cv2.imdecode(np.fromfile(str(folder / ("%02d.png" % n)), np.uint8), 0)
               for n in range(1, chapter_list.CHAPTERS + 1)}
    for n, picture in numbers.items():
        padded = np.full((24, 80), int(np.median(picture)), np.uint8)
        padded[2:2 + picture.shape[0], 2:2 + picture.shape[1]] = picture
        assert chapter_list._best_number(padded, numbers) == n


@pytest.mark.parametrize("name", ["tickets-9", "tickets-10"])
def test_a_counter_short_of_full_is_read_as_not_full(name):
    reader = raid_tickets.TicketReader(Showing(frame(name)), game_client.CHINA)
    assert reader.is_full() is False


def test_a_full_counter_is_read_though_its_first_digit_touches_the_icon():
    # "10/30" with its own denominator's "3" drawn over the "1".
    picture = frame("tickets-10")
    (x, top), (_, bottom) = geometry.RAID_TICKET_BOX
    three = picture[top:bottom, x + 42:x + 52].copy()
    picture[top:bottom, x + 8:x + 18] = three
    reader = raid_tickets.TicketReader(Showing(picture), game_client.CHINA)
    assert reader.is_full() is True


@pytest.mark.parametrize("name, kind", [("assist-up", "assist"), ("chance-up", "chance")])
def test_each_flier_label_names_only_itself(name, kind):
    found = parade_boss.helpers(frame(name, gray=False), game_client.CHINA)
    assert [seen for seen, _ in found] == [kind]


def test_the_boss_is_found_by_its_chinese_badge():
    x, y, _ = parade_boss.badge_at(frame("picked-badge", gray=False), game_client.CHINA)
    assert abs(x - 416) < 6 and abs(y - 383) < 6


def test_a_parade_without_the_boss_has_no_badge():
    assert parade_boss.badge_at(frame("no-boss", gray=False), game_client.CHINA) is None


def test_shards_are_not_reported_on_the_chinese_scroll(monkeypatch):
    """Its names run downwards beside smaller cards, as on the Japanese one."""
    control = bare_control(client=(1122, 633))
    control.client = game_client.CHINA
    worker = demon_parade.DemonParadeWorker(hwnd=0, control=control)
    monkeypatch.setattr(worker, "_result_scroll",
                        lambda: pytest.fail("the scroll was read"))
    worker._read_shards()
    assert worker.shard_summary() == ""


def test_the_ok_on_the_refresh_confirmation_is_found():
    """Unseen, the dialog swallowed every press on the Guild tab behind it."""
    control = bare_control(client=(1122, 633))
    control.client = game_client.CHINA
    control.full_shot = lambda gray=True: frame("refresh-confirm", gray=gray)
    x, y = control.find(realm_raid.TPL_OK, threshold=realm_raid.DEFAULT_ACCURACY, delay=0)
    assert abs(x - 660) < 5 and abs(y - 385) < 5


@pytest.mark.parametrize("left", [0, 3, 5, 6])
def test_the_guild_attempts_are_spent_only_at_zero(left, monkeypatch):
    """Its thin 0 scored 0.65 against the shared one, and a 6 scored 0.57: the
    run sat out one cooldown after another at 0/6."""
    control = bare_control(client=(1122, 633))
    control.client = game_client.CHINA
    screen = frame("guild-attempts-%d" % left, gray=True)
    control.part_shot = lambda region, gray=False: geometry.cut(screen, region)
    worker = realm_raid.RealmRaidWorker(hwnd=0, control=control)
    monkeypatch.setattr(worker, "_on_guild_board", lambda: True)

    assert worker._tickets_exhausted() is (left == 0)


def test_leaving_a_battle_is_cancelled_not_confirmed():
    """Its Confirm is the same button as Refresh's: with no picture of the
    question, a live run pressed it and lost the fight."""
    control = bare_control(client=(1122, 633))
    control.client = game_client.CHINA
    control.full_shot = lambda gray=True: frame("leave-battle", gray=gray)
    clicks = []
    control.click = lambda point: clicks.append(point) or True
    worker = realm_raid.RealmRaidWorker(hwnd=0, control=control)
    worker._sleep = lambda seconds: None

    assert worker._handle_leave_battle()

    (x, y), = clicks
    assert 385 < x < 540 and 360 < y < 412, "not on Cancel"


DUEL = demon_duel_screen.TableReader(game_client.CHINA)


def test_the_weekly_itachi_are_read_in_the_chinese_lobby():
    """The count starts further left there than on the global client."""
    assert DUEL.itachi(frame("duel-lobby", gray=False)) == (0, 600)


@pytest.mark.parametrize("level", [2, 3, 5, 6, 8])
def test_the_written_out_level_is_read(level):
    assert DUEL.level(frame("duel-level-%d" % level, gray=False)) == level


def test_a_level_past_the_pictures_is_one_higher_than_the_last_of_them():
    """Left unread, the tool would believe in level 8 and buy EXP for ever."""
    nine = frame("duel-level-8", gray=False)
    nine[602:620, 115:134] = nine[602:620, 134:153].copy()  # some other character
    assert DUEL.level(nine) == max(DUEL._level_words) + 1


def test_no_level_is_made_up_where_none_is_written():
    assert DUEL.level(frame("duel-lobby", gray=False)) is None


def test_every_level_word_differs_from_every_other():
    words = DUEL._level_words
    for level, word in words.items():
        others = [demon_duel_screen._score(word, other)
                  for n, other in words.items() if n != level]
        assert max(others) < 1 - demon_duel_screen.LEVEL_MARGIN


def test_the_shops_mark_tells_the_lineups_shikigami():
    cards = DUEL.shop(frame("duel-shop-mark", gray=False))
    assert [(card.slot, card.price) for card in cards if card.suggested] == [(1, 2)]


def test_the_mark_on_a_card_in_the_hand_is_seen():
    (marked,) = DUEL.hand(frame("duel-hand-mark", gray=False))
    assert marked.suggested and marked.price == 4
    assert not any(card.suggested for card in DUEL.hand(frame("duel-hand-plain", gray=False)))


def test_every_price_of_an_emulators_shop_is_read():
    """The 2 of the fourth card runs into its coin, the first card's 1 is thin."""
    cards = DUEL.shop(frame("duel-shop-plain", gray=False))
    assert [card.price for card in cards] == [1, 1, 2, 2, 3]
    assert not any(card.suggested for card in cards)


@pytest.mark.parametrize("coins", [17, 19])
def test_the_coins_of_an_emulator_are_read(coins):
    assert DUEL.coins(frame("duel-coins-%d" % coins, gray=False)) == coins


def test_the_clock_and_the_waiting_banner_are_read():
    screen = frame("duel-clock", gray=False)
    assert DUEL.seconds_left(screen, 632) == 89
    assert not DUEL.others_fighting(screen)
    assert DUEL.others_fighting(frame("duel-waiting", gray=False))


@pytest.mark.parametrize("name, seen", [
    ("duel-front", demon_duel.TPL_FRONT),
    ("duel-rear", demon_duel.TPL_REAR),
    ("duel-turn", demon_duel.TPL_YOUR_TURN),
    ("duel-presets", demon_duel.TPL_USE),
    ("duel-leave", demon_duel.TPL_LEAVE),
    ("duel-lineup-board", demon_duel.TPL_LINEUP),
    ("duel-lineup-orochi", demon_duel.TPL_LINEUP),   # another board behind it
    ("duel-continue", demon_duel.TPL_TAP_CONTINUE),
])
def test_each_demon_duel_word_is_found_and_only_that_one(name, seen):
    control = bare_control(client=(1122, 633))
    control.client = game_client.CHINA
    control.full_shot = lambda gray=True: frame(name, gray=gray)
    worker = demon_duel.DemonDuelWorker(hwnd=0, control=control)

    pairs = {demon_duel.TPL_FRONT, demon_duel.TPL_REAR, demon_duel.TPL_USE,
             demon_duel.TPL_IN_USE, demon_duel.TPL_YOUR_TURN,
             demon_duel.TPL_LINEUP, demon_duel.TPL_LEAVE, demon_duel.TPL_TAP_CONTINUE,
             demon_duel.TPL_ANOTHER, demon_duel.TPL_TO_LOBBY}
    assert {path for path in pairs if worker._sees(path)} == {seen}


@pytest.mark.parametrize("name, for_the_front", [
    ("duel-soul-front", True),
    ("duel-soul-rear", False),
])
def test_a_souls_label_tells_the_row_it_is_for(name, for_the_front):
    control = bare_control(client=(1122, 633))
    control.client = game_client.CHINA
    control.full_shot = lambda gray=True: frame(name, gray=gray)
    worker = demon_duel.DemonDuelWorker(hwnd=0, control=control)

    assert worker._sees(demon_duel.TPL_BEST_FOR)
    assert bool(worker._sees(demon_duel.TPL_SURVIVALIST)) is for_the_front


def test_the_ranking_leads_back_to_the_lobby_for_the_weeks_count():
    control = bare_control(client=(1122, 633))
    control.client = game_client.CHINA
    control.full_shot = lambda gray=True: frame("duel-ranking", gray=gray)
    clicks = []
    control.click = lambda pos, *args, **kwargs: clicks.append(pos) or True
    worker = demon_duel.DemonDuelWorker(hwnd=0, control=control)

    worker._on_ranking(worker._find(demon_duel.TPL_ANOTHER))

    (x, y), = clicks
    assert 25 < x < 212 and 557 < y < 616, "not on the lobby button"
