"""The co-op Wanted Quest invite, on real frames.

``invite`` is the dialog as redrawn in the December 2026 game update, with the
sender blurred; ``quest_board`` is the player's own Wanted Quests screen.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

import wanted_invite
from conftest import bare_control
from game_control import read_image
from geometry import Geometry

FIXTURES = Path(__file__).parent / "fixtures" / "wanted"
ACCEPT_AT = (765, 437)
DECLINE_AT = (765, 516)


def reply(name, accept, size=None):
    frame = read_image(str(FIXTURES / (name + ".webp")))
    if size is not None:
        frame = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
    height, width = frame.shape[:2]
    control = bare_control()
    control.client_width, control.client_height = width, height
    control.full_shot = lambda gray=False: (
        cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if gray else frame
    )
    return wanted_invite.find_reply(control, Geometry(width, height), accept)


@pytest.mark.parametrize("accept, where", [(True, ACCEPT_AT), (False, DECLINE_AT)])
def test_the_invite_is_answered_on_the_wanted_button(accept, where):
    assert np.allclose(reply("invite", accept), where, atol=3)


def test_the_invite_is_answered_in_a_slightly_larger_window():
    assert np.allclose(reply("invite", False, (1136, 640)), (775, 522), atol=4)


def test_the_players_own_quest_board_is_not_an_invite():
    assert reply("quest_board", True) is None
