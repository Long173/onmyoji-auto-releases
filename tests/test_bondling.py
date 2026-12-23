"""The Bondling Fairyland loop, against screens from a real run.

The fixtures are frames of a live session (2026-12-18) in colour — the count
under a Bondling is read by colour — with everything outside the areas the task
looks at blacked out, so no player's name or chat line is in them.

Nothing here posts input. The control is a real GameControl, so the real
matching runs, but its capture is a fixture and its clicks are a list.

The things pinned hardest:

* **"+" is never pressed**: it opens the Echo Pact, which spends star stones.
  An Echo Pact on screen is closed with its X and its own button never touched.
* **Search runs until the stock is reached**, and only then is the Bondling
  fought for, one capture per visit, until none is left.
* **Sushi is never bought.** The shop ends the run.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

import bondling
import bondling_count
import game_control
import geometry
from bondling import BondlingWorker
from conftest import bare_control

FIXTURES = Path(__file__).parent / "fixtures" / "bondling"
REFERENCE = geometry.REFERENCE_CLIENT_SIZE

SEARCH = (1046, 536)
GO_OMINOUS = (1042, 272)
GO_HEIAN = (79, 265)
CHALLENGE = (1043, 536)
BACK = bondling.BACK
ECHO_CLOSE = bondling.ECHO_CLOSE
ECHO_BUTTON = (577, 564)
RESULT_TAP = (560, 612)


def load(name: str) -> np.ndarray:
    image = cv2.imdecode(np.fromfile(str(FIXTURES / (name + ".png")), np.uint8),
                         cv2.IMREAD_COLOR)
    assert image is not None, name
    return image


def near(point, target, within=12) -> bool:
    return abs(point[0] - target[0]) <= within and abs(point[1] - target[1]) <= within


def cut_slot(frame, slot):
    x, y = bondling.SLOTS[slot]
    hx, hy = bondling_count.HALF_SIZE
    return frame[y - hy:y + hy, x - hx:x + hx]


class Screen:
    """A window showing one fixture, keeping what was clicked on it."""

    def __init__(self, name):
        self.control = bare_control(client=REFERENCE)
        self.clicks = []
        self.control.click = self._click
        self.control.withholding_clicks = lambda: False
        self.control.close = lambda: None
        self.control.describe = lambda: "fixture"
        self.show(name)

    def show(self, screen):
        colour = screen if isinstance(screen, np.ndarray) else load(screen)
        grey = cv2.cvtColor(colour, cv2.COLOR_BGR2GRAY)
        self.control._grab = lambda gray: grey if gray else colour

    def _click(self, point):
        self.clicks.append(tuple(point))
        return True


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    for name in ("POLL_SECONDS", "AFTER_CLICK_SECONDS", "AFTER_TAP_SECONDS",
                 "AFTER_SEARCH_SECONDS", "AFTER_MAP_SWITCH_SECONDS",
                 "REPEAT_SECONDS", "CAPTURE_RETRY_SECONDS",
                 "TRY_AGAIN_WAIT_SECONDS"):
        monkeypatch.setattr(bondling, name, 0)
    monkeypatch.setattr(game_control.time, "sleep", lambda seconds: None)


def build(screen, **options):
    shown = screen if isinstance(screen, Screen) else Screen(screen)
    options.setdefault("bondling", "lunar_lepus")
    return BondlingWorker(hwnd=1, control=shown.control, **options), shown


def step(made) -> bool:
    made._control.begin_frame()
    try:
        return made._step()
    finally:
        made._control.end_frame()


# ── reading the counts ──────────────────────────────────────────────────────

DIGITS = bondling_count.load_digits(bondling.DIGITS_DIR)


@pytest.mark.parametrize("screen, counts", [
    ("map_heian", [0, 4, 5, 3]),
    ("map_ominous_10", [0, 0, 10, 0]),
    ("map_ominous_9", [0, 0, 9, 0]),
    ("map_ominous_8", [0, 0, 8, 0]),
    ("map_ominous_4", [0, 0, 4, 0]),
    ("map_ominous_1", [1, 1, 1, 0]),
])
def test_every_count_on_a_map_is_read(screen, counts):
    """Ominous Land's pale sky is what broke Otsu, so both maps are here."""
    frame = load(screen)
    read = [bondling_count.read(cut_slot(frame, slot), DIGITS)
            for slot in range(len(bondling.SLOTS))]
    assert read == counts


@pytest.mark.parametrize("screen", ["pact", "echo", "card", "discs"])
def test_a_screen_that_is_not_the_map_reads_no_number(screen):
    """Never a made-up count: at worst "+" (0), which is never pressed."""
    frame = load(screen)
    for slot in range(len(bondling.SLOTS)):
        assert bondling_count.read(cut_slot(frame, slot), DIGITS) in (None, 0)


def test_a_mark_with_no_digits_known_is_not_read():
    assert bondling_count.read(cut_slot(load("map_ominous_10"), 2), {}) is None


def test_a_digit_with_no_stored_window_is_not_read_as_another():
    """An 8 scored 0.80 against the 3 before the 8 was stored."""
    others = {k: v for k, v in DIGITS.items() if k != 8}
    patch = cut_slot(load("map_ominous_8"), 2)
    assert bondling_count.read(patch, others) is None
    assert bondling_count.shows_count(patch)


def test_a_plus_is_not_a_count():
    patch = cut_slot(load("map_heian"), 0)
    assert bondling_count.shows_plus(patch)
    assert not bondling_count.shows_count(patch)


def without_digit(value):
    return {k: v for k, v in DIGITS.items() if k != value}


def test_an_unread_count_is_still_captured_on():
    """"×N" means at least one: enough to open it while capturing."""
    made, shown = build("map_ominous_8", digits=without_digit(8))
    made._capturing = True
    step(made)
    assert near(shown.clicks[0], bondling.SLOTS[2])


def test_an_unread_count_while_stocking_searches_then_captures():
    made, shown = build("map_ominous_8", stock=50, digits=without_digit(8))
    for _ in range(bondling.UNNAMED_SEARCHES):
        step(made)
    assert all(near(c, SEARCH) for c in shown.clicks)
    step(made)
    assert made._capturing and near(shown.clicks[-1], bondling.SLOTS[2])


def test_a_blank_patch_is_not_read():
    assert bondling_count.read(np.zeros((28, 68, 3), np.uint8), DIGITS) is None
    assert bondling_count.read(None, DIGITS) is None


def test_every_bondling_has_its_own_slot():
    assert {b.slot for b in bondling.BONDLINGS} <= set(range(len(bondling.SLOTS)))
    assert len({(b.map, b.slot) for b in bondling.BONDLINGS}) == 8


def test_the_task_lists_the_same_bondlings_in_the_same_order():
    import tasks

    assert tasks.BONDLING_OPTIONS == tuple(
        "%s · %s" % (b.name, b.map) for b in bondling.BONDLINGS)


# ── the map ─────────────────────────────────────────────────────────────────

def test_short_of_the_stock_it_searches():
    made, shown = build("map_ominous_9", stock=10)
    assert not step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], SEARCH)


def test_at_the_stock_it_opens_the_bondling():
    made, shown = build("map_ominous_10", stock=10)
    step(made)
    assert len(shown.clicks) == 1
    assert near(shown.clicks[0], bondling.SLOTS[2])
    assert made._capturing


def test_once_capturing_it_keeps_on_below_the_stock():
    """The stock starts the captures; only none left ends them."""
    made, shown = build("map_ominous_9", stock=10)
    made._capturing = True
    step(made)
    assert near(shown.clicks[0], bondling.SLOTS[2])


@pytest.mark.parametrize("target, slot", [("snowball", 2), ("azure_basan", 1),
                                          ("kuro", 3)])
def test_a_bondling_on_heian_kyo_is_read_from_its_own_slot(target, slot):
    made, shown = build("map_heian", bondling=target, stock=3)
    step(made)
    assert near(shown.clicks[0], bondling.SLOTS[slot])


def test_a_plus_is_never_pressed():
    """Tomb Guard reads "+": Search, never the Echo Pact."""
    made, shown = build("map_heian", bondling="tomb_guard", stock=1)
    made._capturing = True
    for _ in range(3):
        step(made)
    assert shown.clicks and all(near(c, SEARCH) for c in shown.clicks)
    assert not made._capturing


def test_a_plus_while_capturing_is_looked_at_twice_and_never_pressed():
    made, shown = build("map_heian", bondling="tomb_guard", stock=1)
    made._capturing = True
    step(made)
    assert shown.clicks == [] and made._capturing
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], SEARCH)


def test_a_pale_blob_over_a_count_is_not_a_plus():
    """A Snowball or a Lunar Lepus walking over "×1" is big, bright and solid."""
    frame = load("map_ominous_10")
    x, y = bondling.SLOTS[2]
    frame[y - 10:y + 10, x - 12:x + 12] = (235, 235, 240)
    assert bondling_count.read(cut_slot(frame, 2), DIGITS) is None


def test_digits_with_no_times_before_them_are_not_a_count():
    frame = load("map_ominous_9")
    x, y = bondling.SLOTS[2]
    frame[y - 14:y + 14, x - 34:x - 4] = (40, 60, 90)      # the "×" gone
    assert bondling_count.read(cut_slot(frame, 2), DIGITS) is None


def test_a_catch_whose_card_went_unseen_is_counted_from_the_map():
    made, shown = build("map_ominous_9", stock=5)
    made._capturing = True
    made._awaiting_catch = True
    made._count_at_open = 10
    step(made)
    assert made.progress == 1 and not made._awaiting_catch


def test_a_map_that_will_not_switch_ends_the_run():
    made, shown = build("map_heian", bondling="lunar_lepus")
    ended = [step(made) for _ in range(bondling.PRESS_LIMIT + 1)]
    assert ended[-1] and not any(ended[:-1])
    assert "Ominous Land" in made._finish_message


def test_the_other_map_is_switched_to():
    made, shown = build("map_heian", bondling="lunar_lepus")
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], GO_OMINOUS, 40)


def test_heian_kyo_is_switched_to_from_ominous_land():
    made, shown = build("map_ominous_10", bondling="kuro")
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], GO_HEIAN, 40)


def hidden(name):
    frame = load(name)
    x, y = bondling.SLOTS[2]
    frame[y - 14:y + 14, x - 34:x + 34] = (40, 60, 90)
    return frame


def test_a_hidden_count_waits_then_searches():
    """A Bondling walking over its count: Search needs no count."""
    made, shown = build(hidden("map_ominous_10"), stock=5)
    for _ in range(bondling.UNREADABLE_LIMIT - 1):
        step(made)
    assert shown.clicks == []
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], SEARCH)


def test_a_hidden_count_while_capturing_is_waited_out():
    made, shown = build(hidden("map_ominous_10"), stock=5)
    made._capturing = True
    for _ in range(bondling.UNREADABLE_LIMIT * 2):
        step(made)
    assert shown.clicks == []


# ── Pact-forming ────────────────────────────────────────────────────────────

def test_pact_forming_this_run_opened_is_challenged():
    made, shown = build("pact")
    made._opened = True
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], CHALLENGE)
    assert made._awaiting_catch


def pact_of(name):
    """The Pact-forming screen with this Bondling's name on it."""
    frame = load("pact")
    if name is not None:
        path = bondling.template("Bondling", "names/%s.png" % name)
        picture = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
        height, width = picture.shape[:2]
        frame[202:202 + height, 200:200 + width] = picture
    return frame


@pytest.mark.parametrize("name", ["tomb_guard", "azure_basan", "snowball", "kuro",
                                  "soul_edge", "lunar_lepus"])
def test_the_target_already_open_is_fought_there_and_any_other_left(name):
    for target, place in ((name, CHALLENGE),
                          ("kuro" if name != "kuro" else "snowball", BACK)):
        made, shown = build(pact_of(name), bondling=target)
        step(made)
        assert len(shown.clicks) == 1 and near(shown.clicks[0], place)


@pytest.mark.parametrize("target, place", [
    ("lunar_lepus", BACK),              # its name is known, and is not there
    ("fox_fire", CHALLENGE)])           # no picture of its name to go by
def test_a_name_that_does_not_read_is_looked_at_again_first(target, place):
    made, shown = build(pact_of(None), bondling=target)
    for _ in range(bondling.NAME_LOOKS):
        step(made)
    assert shown.clicks == []
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], place)


def none_remaining():
    """The Pact-forming screen with its "10/99" turned into "0/99"."""
    frame = load("pact")
    frame[588:612, 1073:1112] = frame[588:612, 1083:1122].copy()
    return frame


def test_after_a_catch_it_fights_on_while_any_remain():
    made, shown = build("pact")
    made._opened = made._check_remaining = True
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], CHALLENGE)


def test_after_the_last_catch_it_goes_back_to_the_map():
    made, shown = build(none_remaining())
    made._opened = made._check_remaining = True
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], BACK)


def test_a_remaining_that_does_not_read_is_waited_for_then_left_to_the_map():
    frame = load("pact")
    frame[585:633, 940:] = 0
    made, shown = build(frame)
    made._opened = made._check_remaining = True
    for _ in range(bondling.REMAINING_LOOKS):
        step(made)
    assert shown.clicks == []
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], BACK)


def test_the_card_counts_one_capture_and_is_tapped_away():
    made, shown = build("card")
    made._awaiting_catch = True
    step(made)
    step(made)
    assert made.progress == 1
    assert shown.clicks and all(near(c, RESULT_TAP) for c in shown.clicks)


def test_a_card_nobody_fought_for_counts_nothing():
    made, shown = build("card")
    step(made)
    assert made.progress == 0 and near(shown.clicks[0], RESULT_TAP)


@pytest.mark.parametrize("screen", ["rewards", "search_rewards"])
def test_rewards_are_tapped_away(screen):
    made, shown = build(screen)
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], RESULT_TAP)


def test_a_miss_is_left_to_the_game_first_then_tried_again(monkeypatch):
    made, shown = build("missed")
    monkeypatch.setattr(bondling, "TRY_AGAIN_WAIT_SECONDS", 60)
    step(made)
    assert shown.clicks == []
    monkeypatch.setattr(bondling, "TRY_AGAIN_WAIT_SECONDS", 0)
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], (690, 550), 20)


# ── cancelling a miss for its rewards ───────────────────────────────────────

def cancelling(screen):
    made, shown = build(screen)
    made._cancel_on_miss = True
    made._opened = True
    return made, shown


def ticked(*places):
    """The panel with these ticked: the blue tick copied from Basic Disc."""
    frame, reach = load("settings"), bondling.TICK_HALF + 4
    x, y = bondling.BASIC_DISC
    tick = frame[y - reach:y + reach, x - reach:x + reach].copy()
    for x, y in places:
        frame[y - reach:y + reach, x - reach:x + reach] = tick
    return frame


def test_a_miss_is_cancelled_at_once_and_fought_again():
    made, shown = cancelling("missed")
    made._settings_done = True
    made._awaiting_catch = True
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], bondling.MISS_CANCEL)
    assert made.progress == 0 and not made._awaiting_catch
    shown.show("pact")
    step(made)
    assert near(shown.clicks[-1], CHALLENGE)


def test_a_cancel_that_does_nothing_ends_the_run(monkeypatch):
    monkeypatch.setattr(bondling, "REPEAT_SECONDS", 0)
    made, shown = cancelling("missed")
    for _ in range(bondling.PRESS_LIMIT):
        assert not step(made)
    assert step(made) and len(shown.clicks) == bondling.PRESS_LIMIT


def test_the_disc_panel_is_opened_before_the_first_challenge():
    made, shown = cancelling("pact")
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], (83, 385))
    made._settings_done = True
    step(made)
    assert near(shown.clicks[-1], CHALLENGE)


def test_the_disc_panel_is_set_one_choice_at_a_time_then_confirmed():
    made, shown = cancelling("settings")
    step(made)
    shown.show(ticked(bondling.ONE_DISC))
    step(made)
    shown.show(ticked(bondling.ONE_DISC, bondling.NO_BONDED))
    step(made)
    assert shown.clicks == [bondling.ONE_DISC, bondling.NO_BONDED,
                            bondling.SETTINGS_OK]
    assert made._settings_done


def test_auto_pact_form_is_switched_on_first():
    made, shown = cancelling("settings")
    frame = load("settings")
    frame[178:198, 668:716] = (60, 60, 60)
    shown.show(frame)
    step(made)
    assert shown.clicks == [bondling.AUTO_SWITCH]


def test_a_panel_that_never_changes_ends_the_run():
    made, shown = cancelling("settings")
    for _ in range(bondling.SETTINGS_LIMIT):
        assert not step(made)
    assert step(made) and len(shown.clicks) == bondling.SETTINGS_LIMIT


def test_without_the_option_an_open_panel_is_closed_unchanged():
    made, shown = build("settings")
    step(made)
    assert shown.clicks == [bondling.SETTINGS_CANCEL]


def test_ready_is_pressed():
    made, shown = build("ready")
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], (1031, 516), 40)


def test_the_disc_choice_is_left_to_the_game():
    """Auto pact-form picks the disc; the note tells the player to turn it on."""
    made, shown = build("discs")
    for _ in range(3):
        step(made)
    assert shown.clicks == []


# ── never spending what was not asked ───────────────────────────────────────

def test_the_echo_pact_is_closed_and_never_bought():
    made, shown = build("echo")
    step(made)
    assert len(shown.clicks) == 1 and near(shown.clicks[0], ECHO_CLOSE)
    assert not any(near(c, ECHO_BUTTON, 80) for c in shown.clicks)


def test_an_echo_pact_that_will_not_close_ends_the_run():
    made, shown = build("echo")
    ended = [step(made) for _ in range(bondling.PRESS_LIMIT + 1)]
    assert ended[-1] and not any(ended[:-1])
    assert "Echo Pact" in made._finish_message
    assert not any(near(c, ECHO_BUTTON, 80) for c in shown.clicks)


def test_the_sushi_shop_ends_the_run(monkeypatch):
    made, shown = build("map_ominous_9")
    real = made._control.find
    monkeypatch.setattr(made._control, "find", lambda tpl, *a, **k: (
        (600, 80) if tpl == bondling.TPL_SUPPLIES else real(tpl, *a, **k)))
    assert step(made)
    assert "sushi" in made._finish_message and shown.clicks == []


# ── a whole run ─────────────────────────────────────────────────────────────

class Game(Screen):
    """Ominous Land with Lunar Lepus at ``count``: each Search finds one, each
    Challenge catches one."""

    def __init__(self, count):
        self.count = count
        self.searches = 0
        self.screen = "map"
        super().__init__(self._frame())

    def _frame(self):
        if self.screen != "map":
            return load(self.screen)
        frame = load("map_ominous_10" if self.count >= 10 else "map_ominous_9")
        if self.count == 0:
            # Lepus's slot shows the "+" of the slot beside it.
            x, y = bondling.SLOTS[2]
            frame[y - 14:y + 14, x - 34:x + 34] = cut_slot(frame, 3)
        return frame

    def _click(self, point):
        super()._click(point)
        if self.screen == "map" and near(point, SEARCH):
            self.count += 1
            self.searches += 1
            self.screen = "search_rewards"
        elif self.screen == "map" and near(point, bondling.SLOTS[2]):
            self.screen = "pact"
        elif self.screen == "pact" and near(point, CHALLENGE):
            self.count -= 1
            self.screen = "card"
        elif self.screen == "pact" and near(point, BACK):
            self.screen = "map"
        elif self.screen == "card":
            self.screen = "rewards"
        elif self.screen == "rewards":
            self.screen = "pact"
        elif self.screen == "search_rewards":
            self.screen = "map"
        self.show(self._frame())
        return True


def test_a_run_searches_to_the_stock_and_captures_the_lot():
    game = Game(count=9)
    made, _ = build(game, stock=10, captures=2)
    ended = False
    for _ in range(60):
        if step(made):
            ended = True
            break
    assert ended and made.progress == 2
    assert "2" in made._finish_message
    assert game.searches == 1           # 9 -> 10, then only captures


def test_the_whole_loop_runs_and_reports_the_finish():
    game = Game(count=10)
    told = {}
    made = BondlingWorker(hwnd=1, control=game.control, bondling="lunar_lepus",
                          stock=10, captures=1,
                          on_finished=lambda m: told.setdefault("done", m))
    made.run()
    assert made.progress == 1 and "1 con Lunar Lepus" in told["done"]
