"""Demon Duel on screens of other shapes: a 20:9 phone and a 16:10 tablet.

The pictures were taken in a match on an emulator set to 2688x1216 and to
1600x1000, and shrunk to template scale. Names in the list are painted over.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

import demon_duel
import demon_duel_screen as screen
from conftest import bare_control
from demon_duel import DemonDuelWorker
from demon_duel_plan import Buy
from demon_duel_screen import SHIKIGAMI, TableReader
from demon_duel_view import View, bridge_point, scene_point
from geometry import REFERENCE_CLIENT_SIZE, Geometry

FIXTURES = Path(__file__).parent / "fixtures" / "demon_duel"
READER = TableReader()
WIDE, TALL = (2688, 1216), (1600, 1000)
SHAPES = {"wide": WIDE, "tall": TALL}


def view(name: str) -> View:
    image = cv2.imdecode(np.fromfile(str(FIXTURES / (name + ".webp")), np.uint8),
                         cv2.IMREAD_COLOR)
    return View(image, Geometry(*SHAPES[name.split("_")[0]]))


def near(point, target, within=8) -> bool:
    return all(abs(a - b) <= within for a, b in zip(point, target))


@pytest.mark.parametrize("name, coins, level, hp", [
    ("wide_board", 44, 3, 95), ("tall_board", 51, 8, 50), ("tall_boss", 72, 7, 61)])
def test_the_numbers_are_read_where_each_edge_keeps_them(name, coins, level, hp):
    seen = view(name)
    assert READER.coins(seen.bag) == coins
    assert READER.level(seen.level) == level
    assert READER.hp(seen.players) == hp


@pytest.mark.parametrize("name, floor, free", [
    ("wide_board", screen.HOME, 9), ("tall_board", screen.HOME, 5),
    ("tall_boss", screen.BOSS, 6)])
def test_the_floor_and_its_free_slots(name, floor, free):
    seen = view(name)
    arena, slots = READER.board(seen.scene)
    assert arena is floor and len(slots) == free
    assert READER.has_room(seen.scene)


@pytest.mark.parametrize("name, xs", [("wide_board", (573, 664)),
                                      ("tall_board", (442, 530, 618, 705, 795))])
def test_the_hand(name, xs):
    cards = READER.hand(view(name).hand)
    assert len(cards) == len(xs)
    assert all(abs(card.x - x) <= 3 for card, x in zip(cards, xs))
    assert cards[-1].kind == SHIKIGAMI


@pytest.mark.parametrize("name, prices", [("wide_shop", [1, 1, 1, 1, 2]),
                                          ("tall_shop", [1, 1, 1, 2, 2])])
def test_the_shop(name, prices):
    assert [card.price for card in READER.shop(view(name).shop)] == prices


def test_the_same_shikigami_has_the_same_portrait_on_both():
    assert screen.same_face(screen.portrait(view("wide_panel").panel),
                            screen.portrait(view("tall_panel").panel))


@pytest.mark.parametrize("name", ["wide_presets", "tall_presets"])
def test_the_lineup_is_counted(name):
    assert READER.lineup_size(view(name).page, 116) == 8


def test_the_skeletons_floor_has_its_slots_elsewhere():
    """Taken for the snake's, every card dropped on it missed its slot."""
    image = cv2.imdecode(np.fromfile(str(FIXTURES / "skeleton_floor.webp"), np.uint8),
                         cv2.IMREAD_COLOR)
    arena, free = READER.board(image)
    assert arena is screen.SKELETON and len(free) == 3
    assert READER.board(view("tall_skeleton").scene)[0] is screen.SKELETON


def test_the_bridge_is_further_away_on_a_tall_screen():
    """Looked for where the board's camera would have it, figures stood where
    nobody was, and a bean was thrown at the railing."""
    figures = READER.parade_figures(view("tall_parade").bridge)
    assert len(figures) == 2 and near(figures, (752, 903), within=12)
    assert near(bridge_point(Geometry(*TALL), (570, 160)), (812, 373))      # the tower
    assert bridge_point(Geometry(*REFERENCE_CLIENT_SIZE), (570, 160)) == (570, 160)


def worker_on(name: str):
    """A worker in the middle of a round, looking at one picture."""
    client = SHAPES[name.split("_")[0]]
    control = bare_control(client=client)
    image = cv2.imdecode(np.fromfile(str(FIXTURES / (name + ".webp")), np.uint8),
                         cv2.IMREAD_COLOR)
    clicks, drags = [], []
    control.full_shot = lambda gray=True: cv2.resize(
        cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if gray else image, client,
        interpolation=cv2.INTER_CUBIC)
    control.click = lambda where: clicks.append(tuple(where)) or True
    control.drag = lambda start, end: drags.append((tuple(start), tuple(end))) or True
    made = DemonDuelWorker(1, control=control)
    made._sleep = lambda seconds: None
    made._geometry = Geometry(*client)
    made._lineup_ready = True
    return made, clicks, drags


@pytest.mark.parametrize("name, seconds", [("wide_board", 16), ("tall_board", 27)])
def test_the_worker_reads_the_clock_and_its_hp(name, seconds):
    made, _, _ = worker_on(name)
    assert made._prep_clock() == seconds
    made._work_on_board()
    assert made._hp in (95, 50) and made._has_room


@pytest.mark.parametrize("name, size", [("wide_presets", 8), ("tall_presets", 8)])
def test_the_worker_counts_the_lineup_beside_its_button(name, size):
    made, _, _ = worker_on(name)
    button = made._find(demon_duel.TPL_IN_USE)
    assert button is not None
    made._note_lineup_size(button)
    assert made._lineup_size == size


@pytest.mark.parametrize("name, slots", [
    ("wide_shop", [(1261 + 315 * n, 278) for n in range(5)]),
    ("tall_shop", [(539 + 234 * n, 207) for n in range(5)])])
def test_the_worker_buys_what_it_sees_in_the_shop(name, slots, monkeypatch):
    made, clicks, _ = worker_on(name)
    bought = {}

    def next_spend(cards, coins, *rest, **more):
        bought.update(cards=cards, coins=coins)
        return Buy(cards[-1])
    monkeypatch.setattr(demon_duel.plan, "next_spend", next_spend)
    made._work_in_shop()
    assert len(bought["cards"]) == 5 and bought["coins"] in (44, 53)
    assert len(clicks) == 1 and near(clicks[0], slots[4], within=12)


def test_an_emblem_is_picked_where_its_buttons_are_on_a_tall_screen():
    """They hang from the top edge, not from the middle like an amulet."""
    made, clicks, _ = worker_on("tall_emblem_choice")
    made._step()
    assert len(clicks) == 1
    assert any(near(clicks[0], (x, 434), within=12) for x in (531, 801, 1072))


def test_a_slot_is_where_it_was_seen_on_each_screen():
    """The doll's own place, measured on the frame in this client's pixels."""
    front = (418, 352)                                  # front 1 on a PC
    assert near(scene_point(Geometry(*WIDE), front), (1068, 676))
    assert near(scene_point(Geometry(*TALL), front), (575, 556))
    assert scene_point(Geometry(*REFERENCE_CLIENT_SIZE), front) == front


@pytest.mark.parametrize("client, bag, exp, card", [
    (WIDE, (2540, 1118), (150, 1091), (1342, 1047)),
    (TALL, (1490, 927), (111, 907), (799, 874))])
def test_buttons_are_pressed_at_the_edge_they_keep_to(client, bag, exp, card):
    worker = DemonDuelWorker.__new__(DemonDuelWorker)
    worker._geometry = Geometry(*client)
    assert near(worker._point(demon_duel.COIN_BAG), bag)
    assert near(worker._point(demon_duel.EXP_BUTTON), exp)
    assert near(worker._hand_point(560), card)
