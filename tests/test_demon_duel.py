"""The Demon Duel loop, against screens of a match played by hand.

The fixtures are frames of recordings/demon_duel, in colour, with every other
player's name blacked out. Nothing here posts input: the control is a real
GameControl, so the real matching runs, but its capture is a fixture and its
clicks and drags are a list.

The things pinned hardest:

* **Nothing is touched outside Prep**, nor in the "Prep" the clock shows while
  the last battle is still being fought.
* **A number that does not read spends nothing.**
* **Every retry ends**: a press the game does not take ends the run with a
  message, or the round.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

import demon_duel
import demon_duel_screen as screen
import game_control
import geometry
import tasks
from conftest import bare_control
from demon_duel import DemonDuelWorker
from demon_duel_plan import Unit
from demon_duel_screen import FRONT, REAR, SHIKIGAMI, SOUL, HandCard, TableReader

FIXTURES = Path(__file__).parent / "fixtures" / "demon_duel"
READER = TableReader()
BOARD_SCREENS = ("room", "full_hand")


def load(name: str) -> np.ndarray:
    image = cv2.imdecode(np.fromfile(str(FIXTURES / (name + ".webp")), np.uint8),
                         cv2.IMREAD_COLOR)
    assert image is not None, name
    return image


def near(point, target, within=15) -> bool:
    return abs(point[0] - target[0]) <= within and abs(point[1] - target[1]) <= within


class Screen:
    """A window showing one fixture, keeping what was clicked and dragged.

    ``after`` maps a number of actions to the fixture shown from then on.
    """

    def __init__(self, shown):
        self.control = bare_control(client=geometry.REFERENCE_CLIENT_SIZE)
        self.clicks, self.drags, self.after = [], [], {}
        self.holding = False
        self.control.click = self._click
        self.control.drag = self._drag
        self.control.withholding_clicks = lambda: self.holding
        self.control.close = lambda: None
        self.control.describe = lambda: "fixture"
        self.show(shown)

    def show(self, shown):
        colour = shown if isinstance(shown, np.ndarray) else load(shown)
        grey = cv2.cvtColor(colour, cv2.COLOR_BGR2GRAY)
        self.control._grab = lambda gray: grey if gray else colour

    def _acted(self):
        shown = self.after.get(len(self.clicks) + len(self.drags))
        if shown is not None:
            self.show(shown)
        self.control.invalidate_frame()
        return True

    def _click(self, point):
        self.clicks.append(tuple(point))
        return self._acted()

    def _drag(self, start, end, *args, **kwargs):
        self.drags.append((tuple(start), tuple(end)))
        return self._acted()


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    for name in ("POLL_SECONDS", "AFTER_CLICK_SECONDS", "AFTER_DRAG_SECONDS",
                 "AFTER_SCREEN_SECONDS", "REPEAT_SECONDS", "CAPTURE_RETRY_SECONDS",
                 "PARADE_THROW_EVERY"):
        monkeypatch.setattr(demon_duel, name, 0)
    monkeypatch.setattr(game_control.time, "sleep", lambda seconds: None)


def build(shown, **more):
    window = Screen(shown)
    return DemonDuelWorker(hwnd=1, control=window.control, reader=READER, **more), window


def step(made) -> bool:
    made._control.begin_frame()
    try:
        return made._step()
    finally:
        made._control.end_frame()


def in_round(shown, units=None, **more):
    """A worker in the middle of a match, its lineup already in use."""
    made, window = build(shown, **more)
    made._lineup_ready = True
    made._units = dict(units or {})
    return made, window


# ── reading the table ───────────────────────────────────────────────────────

@pytest.mark.parametrize("name, coins, level", [
    ("shop", 53, 9), ("full_hand", 53, 7), ("waiting", 19, 3), ("battle", 4, 2)])
def test_coins_and_level(name, coins, level):
    frame = load(name)
    assert READER.coins(frame) == coins and READER.level(frame) == level


def test_own_hp_is_the_row_with_the_gold_ring():
    assert READER.hp(load("full_hand")) == 92       # second row
    assert READER.hp(load("room")) == 100
    assert READER.hp(load("shop")) is None           # covered


def test_the_weeks_itachi():
    assert READER.itachi(load("lobby_new")) == (0, 600)
    assert READER.itachi(load("lobby")) == (150, 600)
    assert READER.itachi(load("lobby_588")) == (588, 600)
    assert READER.itachi(load("battle")) is None


@pytest.mark.parametrize("count, have", [
    ("itachi_swirl", 150),
    ("itachi_420", 420),        # rebuilt from a player's enlarged screenshot
])
def test_the_weeks_itachi_are_read_while_the_swirl_touches_the_last_0(count, have):
    """At no single level of light do both halves of the count read."""
    assert READER.itachi(load(count)) == (have, 600)


def test_the_weeks_itachi_are_whole_while_the_panel_slides_in():
    """Once read as 44, its first 4 being outside the box."""
    assert READER.itachi(load("itachi_sliding")) == (444, 600)


def test_a_count_without_its_first_digit_is_not_read():
    """A 600 read as 00 would be played past for ever."""
    frame = load("lobby_588")
    left, top = screen.ITACHI_BOX[0]
    frame[top:top + 17, 381:391] = frame[top, 380]
    assert READER.itachi(frame) is None


def test_digits_a_phone_draws_between_two_pixels_are_read():
    """Shrunk from 1600x900, the middle 0 of 600 has a faint line on three sides."""
    assert READER.itachi(load("lobby_phone")) == (0, 600)


def test_the_coins_rim_on_a_phone_does_not_hide_a_single_digit():
    assert READER.coins(load("coins_phone")) == 8


def test_the_tutorials_offered_to_a_new_player_are_skipped():
    made, window = build("tutorials")
    assert step(made) is False
    assert len(window.clicks) == 1 and near(window.clicks[0], (462, 386))


def test_a_smudged_number_is_not_guessed():
    frame = load("shop")
    frame[575:580, 1050:1084] = 0
    assert READER.coins(frame) is None


def test_the_shop():
    cards = READER.shop(load("shop"))
    assert [(c.slot, c.price) for c in cards] == [(0, 1), (1, 2), (2, 4), (3, 4), (4, 5)]
    assert [c.slot for c in cards if c.suggested] == [3]
    assert READER.shop(load("room")) == ()


def test_the_hand():
    kinds = [card.kind for card in READER.hand(load("full_hand"))]
    assert kinds == [SOUL] + [SHIKIGAMI] * 4
    assert len(READER.hand(load("room"))) == 5
    assert READER.hand(load("searching")) == ()


def test_a_hand_of_ten_with_its_emblem_and_every_tag():
    hand = READER.hand(load("crowded_hand"))
    assert [card.kind for card in hand] == [SOUL] * 3 + [SHIKIGAMI] * 7
    assert all(card.suggested for card in hand[3:])


@pytest.mark.parametrize("name, y, size", [
    ("presets", 100, 8), ("presets_in_use", 106, 8), ("presets_nine", 103, 9)])
def test_the_size_of_the_first_lineup(name, y, size):
    assert READER.lineup_size(load(name), y) == size


def test_the_board():
    room, full = load("room"), load("full_hand")
    assert READER.has_room(room) and not READER.has_room(full)
    assert {(REAR, i) for i in range(6)} <= set(READER.board(room)[1])
    assert (FRONT, 0) not in READER.board(room)[1]
    assert READER.others_fighting(load("waiting"))
    assert not READER.others_fighting(room)


def test_walking_figures_are_found():
    figures = READER.parade_figures(load("parade"))
    assert figures and all(40 <= x <= 935 for x in figures)


# ── outside Prep nothing is touched ─────────────────────────────────────────

@pytest.mark.parametrize("name", ["searching", "parade", "grading"])
def test_a_screen_that_is_not_ours_to_play_is_left_alone(name):
    made, window = in_round(name)
    for _ in range(5):
        assert not step(made)
    assert window.clicks == [] and window.drags == []


@pytest.mark.parametrize("name", ["battle", "waiting"])
def test_nothing_is_moved_on_the_board_during_a_battle(name):
    made, window = in_round(name)
    for _ in range(5):
        assert not step(made)
    assert window.drags == []
    assert all(near(click, demon_duel.COIN_BAG) for click in window.clicks)


def test_a_panel_a_tall_unit_keeps_opening_is_closed_from_elsewhere(monkeypatch):
    made, window = in_round("room")
    monkeypatch.setattr(made, "_panel_open", lambda: not window.clicks or not near(
        window.clicks[-1], demon_duel.EMPTY_FLOORS[1]))
    assert made._close_panel() and len(window.clicks) == 2
    window.clicks.clear()
    made._close_panel()
    assert len(window.clicks) == 1          # the place that worked is kept to


def test_nothing_is_pressed_while_the_cursor_is_over_the_window():
    made, window = in_round("shop")
    window.holding = True
    assert not step(made)
    assert window.clicks == []


def test_the_last_seconds_of_prep_are_left_alone(monkeypatch):
    made, window = in_round("room")
    monkeypatch.setattr(READER, "seconds_left",
                        lambda *a: demon_duel.MIN_SECONDS_LEFT - 1, raising=False)
    step(made)
    assert window.clicks == [] and window.drags == []


# ── between matches ─────────────────────────────────────────────────────────

def test_the_lobby_starts_a_match_while_the_week_is_not_full():
    made, window = build("lobby")
    assert not step(made)
    assert len(window.clicks) == 1 and near(window.clicks[0], (1045, 557))


def test_a_full_week_ends_the_run(monkeypatch):
    monkeypatch.setattr(READER, "itachi", lambda frame: (600, 600), raising=False)
    made, window = build("lobby")
    assert step(made)
    assert window.clicks == [] and "600/600" in made._finish_message


def test_a_full_week_is_ignored_when_the_toggle_is_off(monkeypatch):
    monkeypatch.setattr(READER, "itachi", lambda frame: (600, 600), raising=False)
    made, window = build("lobby", stop_at_weekly_itachi=False)
    assert not step(made)
    assert len(window.clicks) == 1


def test_an_unreadable_week_ends_the_run_instead_of_playing_on(monkeypatch):
    frame = load("lobby")
    frame[584:601, 380:456] = 0
    made, window = build(frame)
    kept = []
    monkeypatch.setattr(demon_duel.stall, "save_shot",
                        lambda shot, who: kept.append(who) or "shot.png")
    for _ in range(demon_duel.ITACHI_PASSES - 1):
        assert not step(made)
    assert kept == []
    assert step(made)
    assert window.clicks == [] and len(kept) == 1
    assert "logs/ket" in made._finish_message


def test_a_battle_button_that_does_nothing_ends_the_run():
    made, window = build("lobby")
    for _ in range(demon_duel.BATTLE_LIMIT):
        assert not step(made)
    assert step(made)
    assert len(window.clicks) == demon_duel.BATTLE_LIMIT


def test_the_lobby_shown_on_the_way_to_the_result_is_not_pressed():
    """Its Battle lies where the result, half a second later, has Share."""
    made, window = in_round("rank")
    step(made)
    window.clicks.clear()
    window.show("lobby")
    for _ in range(3):
        assert not step(made)
    assert window.clicks == []
    window.show("result")
    step(made)
    assert window.clicks == [demon_duel.RESULT_TAP]
    window.show("ranking")
    step(made)
    assert made._matches == 1


def test_a_match_without_a_leave_button_does_not_press_the_passing_lobby_either():
    made, window = in_round("lobby")
    made._rounds = 20
    step(made)
    assert window.clicks == []


def test_a_lobby_that_stays_after_a_match_is_played_from(monkeypatch):
    made, window = in_round("rank")
    step(made)
    window.clicks.clear()
    window.show("lobby")
    step(made)
    monkeypatch.setattr(demon_duel, "LOBBY_SETTLE_SECONDS", 0)
    step(made)
    assert len(window.clicks) == 1 and near(window.clicks[0], (1045, 557))


def test_one_vote_is_cast():
    made, window = build("vote")
    for _ in range(4):
        step(made)
    assert len(window.clicks) == 1 and window.clicks[0] in demon_duel.REALMS


def test_the_end_of_a_match_is_tapped_through_a_fixed_number_of_times():
    made, window = in_round("rank")
    step(made)
    assert near(window.clicks[-1], (560, 541))
    window.show("result")
    step(made)
    assert near(window.clicks[-1], demon_duel.RESULT_TAP)
    window.show("grading")                       # no prompt of its own
    for _ in range(demon_duel.RESULT_TAPS * 2):
        step(made)
    assert len(window.clicks) == 1 + demon_duel.RESULT_TAPS


@pytest.mark.parametrize("stop, x", [(True, 118), (False, 1016)])
def test_the_ranking_counts_once_and_goes_on(stop, x):
    made, window = in_round("ranking", stop_at_weekly_itachi=stop)
    for _ in range(3):
        assert not step(made)
    assert made.progress == 1
    assert all(near(click, (x, 591)) for click in window.clicks)


def test_another_round_that_does_nothing_falls_back_to_the_lobby():
    made, window = in_round("ranking", stop_at_weekly_itachi=False)
    for _ in range(demon_duel.ANOTHER_LIMIT + 1):
        step(made)
    assert window.clicks[-1][0] < 200


# ── the lineup ──────────────────────────────────────────────────────────────

def test_the_first_prep_opens_the_lineup():
    made, window = build("room")
    step(made)
    assert len(window.clicks) == 1 and near(window.clicks[0], demon_duel.LINEUP_BUTTON)


def test_the_first_row_is_used():
    made, window = build("presets")
    step(made)
    assert len(window.clicks) == 1 and near(window.clicks[0], (979, 100))
    assert made._lineup_size == 8


def test_a_lineup_already_in_use_is_not_cancelled():
    made, window = build("presets_in_use")
    for _ in range(demon_duel.IN_USE_PASSES):
        assert not step(made)
    assert len(window.clicks) == 1 and near(window.clicks[0], demon_duel.PRESETS_BACK)


def test_an_empty_first_row_ends_the_run_with_a_message():
    frame = load("presets")
    frame[70:240] = 30
    made, window = build(frame)
    for _ in range(demon_duel.EMPTY_PRESET_PASSES - 1):
        assert not step(made)
    assert step(made)
    assert window.clicks == [] and "My Presets" in made._finish_message


def test_a_lineup_the_game_never_takes_ends_the_run():
    made, _ = build("presets")
    for _ in range(demon_duel.USE_LIMIT):
        assert not step(made)
    assert step(made)


# ── amulet and parade ───────────────────────────────────────────────────────

def test_an_amulet_is_picked():
    made, window = in_round("amulet")
    step(made)
    assert window.clicks[0] in demon_duel.AMULETS


@pytest.mark.parametrize("shown", ["emblem_choice", "soul_choice"])
def test_one_of_the_three_found_is_picked(shown):
    """"Soul found" was not known: it lay over the table and the run stood still
    behind it, round after round."""
    made, window = in_round(shown)
    step(made)
    assert len(window.clicks) == 1 and window.clicks[0] in demon_duel.FOUND


@pytest.mark.parametrize("name", sorted(
    path.stem for path in FIXTURES.glob("*.webp") if not path.stem.endswith("_choice")))
def test_no_other_screen_is_taken_for_a_choice_of_three(name):
    made, _ = in_round(name)
    assert not made._sees(demon_duel.TPL_FOUND_CHOICE)


def test_an_emblem_card_is_opened_with_its_use_button():
    made, window = in_round("crowded_hand", {(FRONT, 1): Unit(True)})
    window.after[1] = "emblem_use"
    made._equip(HandCard(209, SOUL), (HandCard(209, SOUL),))
    assert near(window.clicks[-1], (953, 146)) and window.drags == []


def test_the_emblem_panel_is_seen_as_open_and_closed():
    """It hides the hand, which then read as empty: the emblem counted as given
    and nothing else was."""
    made, window = in_round("emblem_panel")
    window.after[1] = "room"
    assert made._panel_open()
    made._close_panel()
    assert window.clicks and not made._panel_open()


def test_a_refused_card_lets_the_next_one_have_its_turn(monkeypatch):
    made, window = in_round("full_hand", {(FRONT, 1): Unit(main=False)})
    monkeypatch.setattr(READER, "hand", lambda f: (HandCard(529, SOUL), HandCard(617, SOUL)),
                        raising=False)
    tried = []
    def refuse(soul, hand):
        tried.append(soul.x)
        made._round.soul_failures += 1
    monkeypatch.setattr(made, "_equip", refuse)
    for _ in range(3):
        step(made)
    assert tried == [529, 617, 529]


def test_an_emblem_refused_by_one_goes_to_another_who_can_still_take_souls():
    board = {(FRONT, 1): Unit(True), (REAR, 1): Unit(True)}
    made, window = in_round("crowded_hand", board)
    card = HandCard(209, SOUL)
    for _ in range(2):
        made._equip(card, (card,))
    assert {end for _, end in window.drags} == {screen.slot_point(s) for s in board}
    assert made._units == board


def test_a_figure_is_aimed_at_only_after_its_your_turn():
    made, window = in_round("parade")
    step(made)
    assert window.clicks == []
    window.show("parade_turn")
    step(made)
    window.clicks.clear()
    window.show("parade")
    step(made)
    last = READER.parade_figures(load("parade"))[-1]
    assert window.clicks == [(last - demon_duel.PARADE_LEAD, demon_duel.PARADE_THROW_Y)]


# ── a round ─────────────────────────────────────────────────────────────────

def test_the_open_shop_is_put_away_for_the_board_first():
    made, window = in_round("shop")
    step(made)
    assert window.clicks == [demon_duel.COIN_BAG]


def test_a_suggested_card_is_bought_at_the_shop():
    made, window = in_round("shop")
    made._round.board_done = made._rounds = True
    made._prep_seen_at, made._clock = demon_duel.time.monotonic(), 16
    step(made)
    assert window.clicks == [screen.shop_point(3)]


def test_coins_that_do_not_read_spend_nothing_and_end_the_round():
    frame = load("shop")
    frame[566:592, 1051:1084] = 0
    made, window = in_round(frame)
    made._prep_seen_at, made._clock = demon_duel.time.monotonic(), 16
    made._round.board_done = True
    for _ in range(demon_duel.UNREAD_LIMIT + 3):
        step(made)
    assert made._round.done and window.clicks == []


def test_a_card_is_placed_in_the_row_its_badge_names(monkeypatch):
    made, window = in_round("room")
    monkeypatch.setattr(made, "_row_of", lambda card: REAR)
    hands = [READER.hand(load("room")), READER.hand(load("room"))[1:]]
    monkeypatch.setattr(READER, "hand", lambda f: hands.pop(0) if len(hands) > 1
                        else hands[0], raising=False)
    step(made)
    (start, end), = window.drags
    assert start[1] == screen.HAND_Y and end == screen.slot_point((REAR, 0))
    assert made._units[(REAR, 0)] == Unit(main=False)


def test_a_card_the_board_refuses_is_not_tried_for_ever(monkeypatch):
    made, window = in_round("room")
    monkeypatch.setattr(made, "_row_of", lambda card: FRONT)
    for _ in range(demon_duel.CARD_FAILURES + 3):
        step(made)
    assert len(window.drags) == demon_duel.CARD_FAILURES
    assert (FRONT, 2) not in made._units


def test_the_boss_floor_has_its_slots_elsewhere():
    arena, free = READER.board(load("boss_floor"))
    assert arena is screen.BOSS
    assert set(demon_duel.ALL_SLOTS) - set(free) == {
        (FRONT, 4), (FRONT, 5), (REAR, 2), (REAR, 3)}
    assert screen.slot_point((REAR, 0), arena) != screen.slot_point((REAR, 0))
    assert READER.board(load("room"))[0] is screen.HOME


def test_units_the_game_put_down_itself_count_as_fillers(monkeypatch):
    made, _ = in_round("room")
    monkeypatch.setattr(made, "_row_of", lambda card: FRONT)
    step(made)
    free = READER.board(load("room"))[1]
    assert made._units and not set(made._units) & set(free)
    assert all(not unit.main for unit in made._units.values())


@pytest.mark.parametrize("panel, row", [("rear_panel", REAR), ("battle", None)])
def test_the_badge_is_read_off_the_panel(panel, row):
    made, window = in_round("room")
    window.after[1] = panel
    assert made._row_of(HandCard(400, SHIKIGAMI)) == row


def test_a_lineup_card_takes_a_fillers_place_and_the_filler_is_sold(monkeypatch):
    board = {(REAR, 1): Unit(main=False), (FRONT, 1): Unit(main=True)}
    made, window = in_round("full_hand", board)
    monkeypatch.setattr(made, "_row_of", lambda card: REAR)
    before = (HandCard(400, SHIKIGAMI, True),)
    swapped = (HandCard(400, SHIKIGAMI, False),)
    monkeypatch.setattr(READER, "hand",
                        lambda f: [before, swapped, ()][min(len(window.drags), 2)],
                        raising=False)
    step(made)
    assert window.drags[0][1] == screen.slot_point((REAR, 1))
    assert made._units[(REAR, 1)] == Unit(main=True)
    step(made)
    assert window.drags[1][1] == demon_duel.SELL_ZONE


def test_a_lineup_card_that_comes_back_is_kept_and_its_slot_is_known(monkeypatch):
    """Put down before the run started, so it was taken for a filler."""
    board = {(REAR, 1): Unit(main=False), (FRONT, 1): Unit(main=False)}
    made, window = in_round("full_hand", board)
    monkeypatch.setattr(made, "_row_of", lambda card: REAR)
    hands = [(HandCard(400, SHIKIGAMI, True, 4),), (HandCard(400, SHIKIGAMI, True, 3),)]
    monkeypatch.setattr(READER, "hand", lambda f: hands[min(len(window.drags), 1)],
                        raising=False)
    step(made)
    assert made._units[(REAR, 1)] == Unit(main=True, price=4)
    assert made._round.card_failures == 0


@pytest.mark.parametrize("swapped", [True, False])
def test_two_equal_lineup_cards_are_not_swapped_back_and_forth(monkeypatch, swapped):
    """Same mark, same price: the hand reads the same after a swap that worked."""
    board = {(REAR, 1): Unit(main=False)}
    made, window = in_round("full_hand", board)
    monkeypatch.setattr(made, "_row_of", lambda card: REAR)
    monkeypatch.setattr(READER, "hand", lambda f: (HandCard(400, SHIKIGAMI, True, 4),),
                        raising=False)
    monkeypatch.setattr(screen, "same_faces", lambda *a: not swapped)
    for _ in range(6):
        step(made)
    onto_the_slot = [d for d in window.drags if d[1] == screen.slot_point((REAR, 1))]
    assert len(onto_the_slot) == 1
    assert made._units[(REAR, 1)].main is swapped


def test_a_unit_that_cannot_be_swapped_is_left_alone_in_later_rounds(monkeypatch):
    """A creature a shikigami brought along holds a slot, but the game counts no
    unit there: a card dropped on it comes back with "Max shikigami deployed"."""
    slot = (REAR, 1)
    made, window = in_round("full_hand", {slot: Unit(main=False)})
    monkeypatch.setattr(made, "_row_of", lambda card: REAR)
    monkeypatch.setattr(READER, "hand", lambda f: (HandCard(400, SHIKIGAMI, True, 4),),
                        raising=False)
    monkeypatch.setattr(screen, "same_faces", lambda *a: True)
    for _ in range(demon_duel.REFUSALS + 2):
        made._round.tried_slots.clear()         # as each new round does
        made._round.card_failures = 0
        step(made)
    onto_it = [d for d in window.drags if d[1] == screen.slot_point(slot)]
    assert len(onto_it) == demon_duel.REFUSALS


def test_a_shikigami_already_on_the_board_is_not_put_in_again(monkeypatch):
    board = {(REAR, 1): Unit(main=False), (FRONT, 1): Unit(main=True)}
    made, window = in_round("full_hand", board)
    monkeypatch.setattr(made, "_row_of", lambda card: REAR)
    twin = HandCard(400, SHIKIGAMI, True)
    monkeypatch.setattr(READER, "hand", lambda f: (twin,), raising=False)
    made._faces = {(FRONT, 1): screen.face(load("full_hand"), twin)}
    for _ in range(4):
        step(made)
    assert window.drags == []


@pytest.mark.parametrize("hand, sold, given", [
    ((HandCard(300, SOUL), HandCard(400, SHIKIGAMI, True)), None, 300),
    ((HandCard(350, SHIKIGAMI, False, 5), HandCard(400, SHIKIGAMI, False, 1)), 400, None),
])
def test_a_full_hand_is_cleared_before_any_swap(monkeypatch, hand, sold, given):
    board = {(REAR, 1): Unit(main=False)}
    made, window = in_round("hand_full", board)
    assert made._sees(demon_duel.TPL_HAND_FULL)
    gone = lambda f: hand if not (window.drags or used) else ()
    used = []
    monkeypatch.setattr(READER, "hand", gone, raising=False)
    monkeypatch.setattr(made, "_equip", lambda soul, h: used.append(soul.x))
    step(made)
    assert used == ([given] if given else [])
    assert [(d[0][0], d[1]) for d in window.drags] == (
        [(sold, demon_duel.SELL_ZONE)] if sold else [])


def test_coins_hidden_by_skills_do_not_end_the_shopping(monkeypatch):
    made, window = in_round("battle")
    monkeypatch.setattr(made, "_sees", lambda t: t in (demon_duel.TPL_SHOP,
                                                       demon_duel.TPL_LINEUP))
    monkeypatch.setattr(READER, "coins", lambda f: None, raising=False)
    for _ in range(demon_duel.UNREAD_LIMIT + 3):
        step(made)
    assert made._round.fighting and not made._round.done


def test_a_changed_card_is_told_by_its_face():
    frame = load("full_hand")
    hand = READER.hand(frame)
    other = frame.copy()
    x, y = int(hand[0].x), int(hand[-1].x)
    other[494:570, x - 30:x + 35] = frame[494:570, y - 30:y + 35]
    assert screen.same_faces(frame, frame.copy(), hand)
    assert not screen.same_faces(frame, other, hand)


@pytest.mark.parametrize("price, swaps", [(3, 0), (4, 1)])
def test_a_unit_of_unknown_worth_only_yields_to_a_clearly_better_card(
        monkeypatch, price, swaps):
    made, window = in_round("full_hand")
    monkeypatch.setattr(made, "_row_of", lambda card: REAR)
    monkeypatch.setattr(READER, "hand",
                        lambda f: (HandCard(400, SHIKIGAMI, False, price),),
                        raising=False)
    step(made)
    onto_units = [d for d in window.drags if d[1] != demon_duel.SELL_ZONE]
    assert len(onto_units) == swaps


def test_a_dearer_card_takes_a_cheap_fillers_place(monkeypatch):
    board = {(REAR, 1): Unit(main=False), (FRONT, 1): Unit(main=False, price=5)}
    made, window = in_round("full_hand", board)
    monkeypatch.setattr(made, "_row_of", lambda card: REAR)
    hands = [(HandCard(400, SHIKIGAMI, False, 5),), (HandCard(400, SHIKIGAMI, False, 1),)]
    monkeypatch.setattr(READER, "hand", lambda f: hands[min(len(window.drags), 1)],
                        raising=False)
    step(made)
    assert made._units[(REAR, 1)] == Unit(main=False, price=5)


def test_a_new_shop_is_not_judged_until_its_cards_lie_still(monkeypatch):
    """It was refreshed away three lineup cards at a time, live on 2026-12-23."""
    made, window = in_round("shop")
    step(made)                              # the round is noted
    window.clicks.clear()
    made._lineup_size = made._level = 8
    made._round.board_done = True
    plain = tuple(screen.ShopCard(slot, 3) for slot in range(5))
    lineup = plain[:4] + (screen.ShopCard(4, 4, suggested=True),)
    shops = [plain, (), plain[:4], lineup, lineup, lineup]
    monkeypatch.setattr(READER, "shop",
                        lambda f: shops.pop(0) if len(shops) > 1 else shops[0],
                        raising=False)
    monkeypatch.setattr(READER, "coins", lambda f: 60, raising=False)
    monkeypatch.setattr(READER, "level", lambda f: 8, raising=False)
    for _ in range(5):
        step(made)
    assert [near(c, demon_duel.REFRESH_BUTTON) for c in window.clicks] == [True, False]
    assert near(window.clicks[1], screen.shop_point(4))


def test_the_shop_is_worked_during_the_battle_too(monkeypatch):
    made, window = in_round("battle")
    monkeypatch.setattr(READER, "coins", lambda f: 60, raising=False)
    monkeypatch.setattr(READER, "level", lambda f: 3, raising=False)
    for _ in range(demon_duel.BATTLE_SHOP_LOOKS):
        assert window.clicks == []          # it may only be hidden by a skill
        step(made)
    assert len(window.clicks) == 1 and near(window.clicks[0], demon_duel.COIN_BAG)
    monkeypatch.setattr(made, "_sees", lambda t: t in (demon_duel.TPL_SHOP,
                                                       demon_duel.TPL_LINEUP))
    monkeypatch.setattr(READER, "shop", lambda f: (), raising=False)
    made._on_battle()
    assert near(window.clicks[1], demon_duel.EXP_BUTTON)
    monkeypatch.setattr(READER, "coins", lambda f: 52, raising=False)
    made._on_battle()
    assert made._round.done and len(window.clicks) == 2
    monkeypatch.setattr(READER, "coins", lambda f: 67, raising=False)
    made._on_battle()                        # the battle's yield has come in
    assert len(window.clicks) == 3 and near(window.clicks[2], demon_duel.EXP_BUTTON)


def test_a_moment_without_prep_is_not_a_battle():
    made, window = in_round("battle")
    made._prep_seen_at = demon_duel.time.monotonic()
    step(made)
    assert window.clicks == []


def test_a_hand_cards_price_is_read_off_its_frame():
    prices = [card.price for card in READER.hand(load("full_hand"))
              if card.kind == SHIKIGAMI]
    assert prices and set(prices) <= {1, 2, 3, 4, 5}


@pytest.mark.parametrize("panel, slot", [("soul_front", (FRONT, 1)),
                                         ("soul_rear", (REAR, 1))])
def test_a_soul_goes_to_the_row_it_is_best_for(monkeypatch, panel, slot):
    made, window = in_round("full_hand", {(FRONT, 1): Unit(True), (REAR, 1): Unit(True)})
    window.after[1] = panel
    monkeypatch.setattr(READER, "hand",
                        lambda f: () if window.drags else (HandCard(398, SOUL),),
                        raising=False)
    step(made)
    assert [end for _, end in window.drags] == [screen.slot_point(slot)]
    assert made._units[slot] == Unit(True, 1)


@pytest.mark.parametrize("name", BOARD_SCREENS)
def test_a_round_where_nothing_works_still_ends(name):
    """The screen never changes, whatever is pressed."""
    made, window = in_round(name)
    for _ in range(demon_duel.ROUND_ACTIONS * 2):
        assert not step(made)
    done = len(window.clicks) + len(window.drags)
    step(made)
    assert len(window.clicks) + len(window.drags) == done


def test_a_clock_that_goes_back_up_is_a_new_round(monkeypatch):
    made, _ = in_round("room")
    made._note_round(10)
    first = made._round
    made._note_round(9)
    assert made._round is first
    made._note_round(30)
    assert made._round is not first and made._rounds == 2


# ── the registry ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("ticked", [True, False])
def test_the_toggle_reaches_the_worker(ticked):
    spec = tasks.get("demon_duel")
    made = spec.build(1, Screen("lobby").control,
                      {"stop_at_weekly_itachi": ticked, "wanted_invite": tasks.ACCEPT},
                      None, None)
    assert made._stop_at_weekly_itachi is ticked and made._accept_wanted_quest


def test_the_run_reports_what_ended_it(monkeypatch):
    monkeypatch.setattr(READER, "itachi", lambda frame: (600, 600), raising=False)
    heard = []
    made, _ = build("lobby", on_finished=lambda message: heard.append(message))
    made.run()
    assert len(heard) == 1 and "600/600" in heard[0]


def test_the_third_of_a_kind_is_marked_in_the_shop():
    assert [c.upgrades for c in READER.shop(load("shop_upgrade"))] == [False] * 4 + [True]
    assert not any(c.upgrades for c in READER.shop(load("shop")))


@pytest.mark.parametrize("lost, drags", [(0, 1), (1, 2), (99, demon_duel.MOVE_TRIES)])
def test_a_unit_in_the_wrong_row_is_moved_until_it_is_seen_there(monkeypatch, lost, drags):
    made, window = in_round("room", {(FRONT, 0): Unit(main=True, price=4)})
    made._rows = {(FRONT, 0): REAR}
    monkeypatch.setattr(READER, "hand", lambda f: (), raising=False)
    monkeypatch.setattr(READER, "has_room", lambda f: False, raising=False)
    every = set(demon_duel.ALL_SLOTS)
    monkeypatch.setattr(READER, "board", lambda f: (screen.HOME, tuple(sorted(
        every - {(REAR, 0) if len(window.drags) > lost else (FRONT, 0)}))), raising=False)
    for _ in range(6):
        step(made)
    assert window.drags == [(screen.slot_point((FRONT, 0)),
                             screen.slot_point((REAR, 0)))] * drags
    if lost < 99:
        assert made._units == {(REAR, 0): Unit(main=True, price=4)}
        assert made._rows == {(REAR, 0): REAR}


def test_the_board_is_worked_on_while_others_still_fight(monkeypatch):
    made, window = in_round("waiting")
    monkeypatch.setattr(demon_duel, "WAITING_SETTLE_SECONDS", 0)
    worked = []
    monkeypatch.setattr(made, "_work_on_board", lambda: worked.append(1) or len(worked) < 3)
    for _ in range(4):
        step(made)
    assert len(worked) == 3 and made._round.waiting


def test_two_of_a_kind_on_the_board_are_found_and_one_is_replaced(monkeypatch):
    """Put down by the game itself, so only their panels tell who they are."""
    units = {slot: Unit(main=False, price=3) for slot in ((FRONT, 1), (REAR, 2), (REAR, 5))}
    made, window = in_round("room", units)
    taken = set(units)
    monkeypatch.setattr(READER, "has_room", lambda f: False, raising=False)
    monkeypatch.setattr(READER, "board", lambda f: (screen.HOME, tuple(
        slot for slot in demon_duel.ALL_SLOTS if slot not in taken)), raising=False)
    monkeypatch.setattr(READER, "hand", lambda f: (), raising=False)
    looks = {(FRONT, 1): 20, (REAR, 2): 200, (REAR, 5): 200}

    def look_up(where):
        slot = next(s for s in units if screen.slot_point(s) == where)
        made._panel_face = np.full((48, 48, 3), looks[slot], np.uint8)
        return slot[0]
    monkeypatch.setattr(made, "_look_up", look_up)
    for _ in range(3):
        made._work_on_board()
    assert made._twins() == {(REAR, 5)} and made._wants_other(())
    assert not made._work_on_board()            # each is looked up once
    assert made._slot_to_take(HandCard(400, SHIKIGAMI, False, 2), FRONT) == (REAR, 5)


def test_a_card_whose_like_is_on_the_board_is_not_put_beside_it(monkeypatch):
    units = {(FRONT, 1): Unit(main=False, price=3), (REAR, 2): Unit(main=False, price=1)}
    made, window = in_round("full_hand", units)
    face = np.full((48, 48, 3), 90, np.uint8)
    made._who = {(FRONT, 1): face}

    def look_up(where):
        made._panel_face = face
        return REAR
    monkeypatch.setattr(made, "_look_up", look_up)
    card = HandCard(400, SHIKIGAMI, False, 4)
    made._replace_filler(card, (card,), ())
    assert window.drags == [] and made._stands(card, made._frame())


@pytest.mark.parametrize("x, y", [(400, screen.HAND_Y), (883, screen.HAND_FOOT_Y)])
def test_a_card_under_its_own_panel_is_dragged_by_the_foot(x, y):
    """Dragged by the middle, the panel was dragged and the card never moved."""
    made, window = in_round("room")
    made._drag_card(HandCard(x, SHIKIGAMI, True, 2), (500, 448))
    assert window.drags == [((x, y), (500, 448))]


def test_a_board_with_no_free_slot_in_sight_is_known_by_its_lanterns():
    assert READER.board(load("full_home")) == (screen.HOME, ())


def test_free_slots_on_the_skeletons_floor_are_seen():
    """Taken for the snake's floor, this board passed for one without any."""
    assert READER.board(load("full_boss")) == (screen.SKELETON, (
        (FRONT, 1), (FRONT, 3), (FRONT, 4), (REAR, 4)))


@pytest.mark.parametrize("name, arena", [("boss_floor", screen.BOSS),
                                         ("full_boss", screen.SKELETON)])
def test_a_full_boss_floor_is_told_by_its_colour(name, arena, monkeypatch):
    monkeypatch.setattr(TableReader, "_free_on", lambda self, gray, arena: ())
    assert READER.board(load(name))[0] is arena


def test_nobody_is_replaced_where_the_look_up_found_nobody():
    made, _ = in_round("room", {(FRONT, 4): Unit(main=False, price=3)})
    card = HandCard(400, SHIKIGAMI, True, 4)
    assert made._slot_to_take(card, FRONT) == (FRONT, 4)
    made._who = {(FRONT, 4): None}
    assert made._slot_to_take(card, FRONT) is None


def test_a_mark_beside_two_digits_makes_no_third():
    """49 coins read as 490, enough to buy a level with the savings."""
    assert READER.coins(load("coins_marked")) is None


def test_the_unit_behind_an_emptied_slot_is_not_dragged(monkeypatch):
    """A tall unit hid the free slot in front of it and was moved in its stead."""
    made, window = in_round("room", {(FRONT, 5): Unit(main=True), (REAR, 5): Unit(main=True)})
    mine, other = (np.full((48, 48, 3), shade, np.uint8) for shade in (20, 200))
    made._rows, made._who = {(FRONT, 5): REAR}, {(FRONT, 5): mine, (REAR, 5): other}

    def look_up(where):
        made._panel_face = other
        return REAR
    monkeypatch.setattr(made, "_look_up", look_up)
    assert made._move_to_own_row(((REAR, 2),))
    assert window.drags == [] and made._who == {(FRONT, 5): None, (REAR, 5): other}
    assert not made._move_to_own_row(((REAR, 2),))
    assert list(made._present()) == [(REAR, 5)]
