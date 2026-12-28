"""Inviting a friend before each Demon Parade round."""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

import demon_parade
import geometry
import parade_invite
from game_control import read_image
from parade_invite import CARD_HEIGHT, CARDS, PORTRAIT, ROW_PITCH, SCROLL, STRIP, TABS, FriendInviter

RING = (147, 526)
PANEL = (785, 137)
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "demon_parade"


def _spot(offset):
    return PANEL[0] + offset[0], PANEL[1] + offset[1]


class EntryScreen:
    """The entry screen with its ring and its panel.

    Each tab is a list of how many times each player can still be invited. In the
    game a player at 0 goes to the end of the list, greyed out, but may be a while
    in their old place first, where tapping them does nothing: ``moves`` says which.
    """

    TOP = STRIP[0][1] + 3          # of the first card, and of what can be seen
    BOTTOM = STRIP[1][1]
    SLIDE = 17                     # what a drag goes on for by itself

    def __init__(self, friends=(3,), guildmates=(3,), opens=True, clicking=True,
                 moves=False):
        self.left = [list(friends), list(guildmates)]
        self.opens = opens
        self.clicking = clicking
        self.moves = moves
        self.dragging = True
        self.tab = 1            # it opens on whichever was looked at last
        self.scrolled = 0
        self.is_open = False
        self.is_filled = False
        self.clicks = []

    def find(self, template_path, threshold=0.9, **_):
        if template_path == parade_invite.TPL_PANEL:
            return PANEL if self.is_open else None
        if template_path == parade_invite.TPL_PLUS:
            return None if self.is_filled else RING
        return None

    def click(self, point):
        if not self.clicking:
            return False
        self.clicks.append(point)
        if self.is_open:
            self._tap_panel(point)
        elif point == RING and not self.is_filled:
            self.is_open, self.scrolled = self.opens, 0
            if self.moves:
                for players in self.left:
                    players.sort(key=lambda left: not left)
        return True

    def drag(self, start, end, steps=16):
        assert self.is_open and (start, end) == tuple(_spot(corner) for corner in SCROLL)
        if not self.dragging:
            return False
        rows = (len(self.left[self.tab]) + 1) // 2
        last = max(0, rows * ROW_PITCH - (self.BOTTOM - self.TOP))
        self.scrolled = min(self.scrolled + start[1] - end[1] + self.SLIDE, last)
        return True

    def full_shot(self, gray=False):
        frame = np.full((633, 1122, 3), 200, np.uint8)
        for index, left in enumerate(self.left[self.tab]):
            x, y = self._middle(index)
            half = CARD_HEIGHT // 2
            cv2.rectangle(frame, (x - 112, y - half), (x + 112, y + half), (60, 90, 120), 2)
            if 0 <= y - 12 and y + 12 < 633:       # a name, no two alike
                name = np.random.default_rng(index).integers(0, 2, (3, 10), np.uint8)
                frame[y - 12:y + 12, x - 60:x + 40] = np.kron(
                    name, np.ones((8, 10), np.uint8))[..., None] * 150 + 50
            is_grey = self.moves and not left
            x, y = x + PORTRAIT[0], y + PORTRAIT[1]
            shade = 40 + 37 * index % 160
            cv2.circle(frame, (x, y), 25, (shade,) * 3 if is_grey else (shade, 60, 220), -1)
            cv2.circle(frame, (x, y), 9, (255, 255, 255), -1)
        top, bottom = (PANEL[1] + edge for edge in (self.TOP - 3, self.BOTTOM))
        frame[:top] = frame[bottom:] = 200
        return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if gray else frame

    def _middle(self, index):
        return (PANEL[0] + CARDS[index % 2][0],
                PANEL[1] + self.TOP + CARD_HEIGHT // 2 + index // 2 * ROW_PITCH - self.scrolled)

    def _tap_panel(self, point):
        for index, (_, offset) in enumerate(TABS):
            if point == _spot(offset):
                self.tab, self.scrolled = index, 0
        players = self.left[self.tab]
        for index, left in enumerate(players):
            x, y = self._middle(index)
            if left and abs(point[0] - x) < 100 and abs(point[1] - y) < CARD_HEIGHT // 2 - 5:
                players[index] -= 1
                self.is_filled, self.is_open = True, False
                return
        if point == geometry.PARADE_DISMISS:
            self.is_open = False


def _inviter(screen):
    return FriendInviter(screen, geometry.Geometry(*geometry.REFERENCE_CLIENT_SIZE),
                         lambda seconds: None)


def _play(inviter, screen, rounds, looks=80):
    """How many of the rounds had a friend in."""
    helped = 0
    for _ in range(rounds):
        for _ in range(looks):
            if inviter.is_done():
                break
        else:
            pytest.fail("never got round to pressing Enter")
        assert not screen.is_open, "Enter would be pressed under the open panel"
        helped += screen.is_filled
        screen.is_filled = False        # the ring empties after every round
    return helped


def test_a_friend_is_invited_before_every_round():
    screen = EntryScreen()
    inviter = _inviter(screen)

    assert _play(inviter, screen, rounds=3) == 3
    assert screen.left == [[0], [3]], "friends come before guildmates"
    assert inviter.invited == 3


def test_the_next_friend_is_invited_once_the_first_is_used_up():
    """Live, somebody invited three times stays first in the list, and the whole
    list was given up on because of them."""
    screen = EntryScreen(friends=(1, 0, 3, 3))

    assert _play(_inviter(screen), screen, rounds=5) == 5
    assert screen.left == [[0, 0, 0, 2], [3]]


@pytest.mark.parametrize("moves", [False, True])
def test_a_long_list_is_gone_through_to_its_end(moves):
    """Whether used up players stay in their place or leave it, moving others up."""
    screen = EntryScreen(friends=[2, 1, 3] * 8, guildmates=(1,), moves=moves)

    # A round now and then is played alone, getting past those used up.
    assert _play(_inviter(screen), screen, rounds=60) == 49
    assert not any(map(sum, screen.left))


def test_a_list_of_used_up_players_does_not_hold_a_round_up():
    screen = EntryScreen(friends=[0] * 200, guildmates=(1,))
    looks = parade_invite.MOST_REFUSALS + parade_invite.MOST_PAGES + 8

    assert _play(_inviter(screen), screen, rounds=8, looks=looks) == 1
    assert screen.left[1] == [0]


def test_a_friend_who_worked_is_tried_first_the_next_round():
    screen = EntryScreen(friends=[0] * 9 + [3])
    inviter = _inviter(screen)
    _play(inviter, screen, rounds=1)
    screen.clicks.clear()

    assert _play(inviter, screen, rounds=1) == 1
    assert len(screen.clicks) == 3, "the ring, the tab and the card"


def test_players_greyed_out_are_not_even_tapped():
    screen = EntryScreen(friends=(3, 0, 0, 0), guildmates=(1,), moves=True)

    assert _play(_inviter(screen), screen, rounds=4) == 4
    cards = [click for click in screen.clicks if click[1] > PANEL[1] + 20 and click != RING
             and click != geometry.PARADE_DISMISS]
    assert len(cards) == 4


@pytest.mark.parametrize("many", range(1, 21))
def test_everybody_in_a_list_of_any_length_is_reached(many):
    screen = EntryScreen(friends=[1] * many, guildmates=(0,))

    _play(_inviter(screen), screen, rounds=many + 6)

    assert screen.left[0] == [0] * many


def test_a_list_that_cannot_be_dragged_just_now_is_not_at_its_end():
    """The player's cursor over the window holds drags back as well as clicks."""
    screen = EntryScreen(friends=[0] * 9 + [3])
    screen.dragging = False
    inviter = _inviter(screen)
    for _ in range(60):
        assert not inviter.is_done()

    screen.dragging = True

    assert _play(inviter, screen, rounds=1) == 1
    assert screen.left[0][9] == 2


def test_a_list_whose_pictures_never_stop_moving_is_given_up_on(monkeypatch):
    screen = EntryScreen(friends=(0,), guildmates=(1,))
    shade = iter(range(10 ** 6))
    noise = np.random.default_rng(0).integers(0, 200, (633, 1122, 3), np.uint8)
    monkeypatch.setattr(screen, "full_shot", lambda gray=False: (
        noise[..., 0] if gray else noise) + np.uint8(50 * (next(shade) % 2)))

    inviter = _inviter(screen)
    monkeypatch.setattr(inviter, "_find_first_row", lambda panel: 90)
    _play(inviter, screen, rounds=9 * parade_invite.MOST_PAGES // parade_invite.MOST_REFUSALS + 2)

    assert _spot(TABS[1][1]) in screen.clicks, "the first tab was never left"


def test_guildmates_follow_once_the_friends_are_used_up():
    screen = EntryScreen(friends=(2,), guildmates=(2,))

    assert _play(_inviter(screen), screen, rounds=4) == 4
    assert screen.left == [[0], [0]]


def test_with_nobody_left_the_rounds_are_played_alone(monkeypatch):
    screen = EntryScreen(friends=(1,), guildmates=(0,))
    inviter = _inviter(screen)

    assert _play(inviter, screen, rounds=3) == 1

    taps = len(screen.clicks)
    _play(inviter, screen, rounds=5)
    assert len(screen.clicks) == taps, "nobody was asked again right away"


def test_a_new_day_is_noticed_in_a_long_run(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(parade_invite.time, "monotonic", lambda: now[0])
    screen = EntryScreen(friends=(0,), guildmates=(0,))
    inviter = _inviter(screen)
    assert _play(inviter, screen, rounds=1) == 0

    screen.left = [[3], [3]]
    now[0] += parade_invite.REST_SECONDS + 1

    assert _play(inviter, screen, rounds=2) == 2


def test_somebody_already_in_the_ring_is_left_there():
    screen = EntryScreen()
    screen.is_filled = True

    assert _inviter(screen).is_done()
    assert screen.clicks == []


def test_a_panel_that_never_opens_does_not_hold_the_round_up():
    screen = EntryScreen(opens=False)

    assert _play(_inviter(screen), screen, rounds=2) == 0


def test_clicks_held_back_for_the_cursor_do_not_use_the_list_up():
    screen = EntryScreen(clicking=False)
    inviter = _inviter(screen)
    for _ in range(10):
        assert not inviter.is_done()

    screen.clicking = True

    assert _play(inviter, screen, rounds=1) == 1
    assert screen.left == [[2], [3]]


@pytest.mark.parametrize("capture, plus, panel", [
    ("invite-empty.jpg", RING, None),
    ("invite-filled.jpg", None, None),
    ("invite-panel.jpg", RING, PANEL),
])
def test_the_ring_and_the_panel_are_read_off_the_screen(capture, plus, panel):
    frame = cv2.imdecode(np.fromfile(str(FIXTURES / capture), np.uint8), cv2.IMREAD_GRAYSCALE)

    for path, expected in ((parade_invite.TPL_PLUS, plus), (parade_invite.TPL_PANEL, panel)):
        mark = cv2.cvtColor(read_image(path), cv2.COLOR_BGR2GRAY)
        _, score, _, (x, y) = cv2.minMaxLoc(
            cv2.matchTemplate(frame, mark, cv2.TM_CCOEFF_NORMED))
        assert (score > parade_invite.ACCURACY) == (expected is not None)
        if expected is not None:
            centre = x + mark.shape[1] / 2, y + mark.shape[0] / 2
            assert centre == pytest.approx(expected, abs=4)


def test_the_worker_invites_only_when_asked_to():
    from test_demon_parade import ENTRY, StubControl

    alone = demon_parade.DemonParadeWorker(hwnd=1, control=StubControl([ENTRY]))
    helped = demon_parade.DemonParadeWorker(
        hwnd=1, control=StubControl([ENTRY]), invite_friends=True)

    assert alone._inviter is None and helped._inviter is not None


def test_enter_waits_until_the_invitation_is_through(monkeypatch):
    from test_demon_parade import ENTRY, StubControl

    control = StubControl([ENTRY])
    worker = demon_parade.DemonParadeWorker(hwnd=1, control=control, invite_friends=True)
    monkeypatch.setattr(worker, "_sleep", lambda seconds: None)
    answers = [False, True]
    monkeypatch.setattr(worker._inviter, "is_done", lambda: answers.pop(0))

    worker._handle_entry((10, 20))
    assert control.clicks == []
    worker._handle_entry((10, 20))
    assert control.clicks == [worker._enter]


def test_nobody_is_invited_once_stop_or_pause_is_pressed():
    """The tab is given a moment before the card is tapped, and Stop can land in it."""
    screen = EntryScreen()
    pressed = []
    inviter = FriendInviter(screen, geometry.Geometry(*geometry.REFERENCE_CLIENT_SIZE),
                            lambda seconds: pressed.append(seconds) if screen.is_open else None,
                            is_held=lambda: bool(pressed))
    for _ in range(5):         # the ring, then the tab, and Stop is pressed there
        inviter.is_done()

    assert screen.left == [[3], [3]]
    assert not screen.is_filled


@pytest.mark.parametrize("press, held", [
    (lambda worker: None, False),
    (lambda worker: worker.pause(), True),
    (lambda worker: worker.stop(), True),
])
def test_the_worker_tells_the_inviter_when_it_is_stopped_or_paused(press, held):
    from test_demon_parade import ENTRY, StubControl

    worker = demon_parade.DemonParadeWorker(
        hwnd=1, control=StubControl([ENTRY]), invite_friends=True)
    press(worker)

    assert worker._inviter._is_held() is held
