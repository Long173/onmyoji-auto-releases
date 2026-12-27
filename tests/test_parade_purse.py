"""Reading the beans left in a Demon Parade round."""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

import geometry
import parade_purse
from game_control import read_image

FIXTURES = Path(__file__).parent / "fixtures"
PARADE = FIXTURES / "demon_parade"
# Where the digits stand at the reference size.
DIGITS = (slice(568, 594), slice(103, 145))


def _whole(corner, size=geometry.REFERENCE_CLIENT_SIZE):
    """A frame of that size with nothing in it but its bottom left corner.

    The ``purse-`` fixtures are only that corner, to keep them small.
    """
    height, width = corner.shape[:2]
    frame = np.zeros((size[1], size[0], 3), np.uint8)
    frame[size[1] - height:, :width] = corner
    return frame


def _purse(name):
    return _whole(read_image(str(PARADE / name)))


# ── what the number says ────────────────────────────────────────────────────


@pytest.mark.parametrize("name, beans", [
    ("purse-0.jpg", 0),
    ("purse-80.jpg", 80),
    ("purse-190.jpg", 190),
    ("purse-300.jpg", 300),
])
def test_the_number_is_read_whatever_its_length(name, beans):
    assert parade_purse.beans_left(_purse(name)) == beans


@pytest.mark.parametrize("name, beans", [
    ("purse-0-frozen.jpg", 0),
    ("purse-210-frozen.jpg", 210),
])
def test_frost_behind_the_number_does_not_matter(name, beans):
    assert parade_purse.beans_left(_purse(name)) == beans


@pytest.mark.parametrize("name, beans", [
    ("round-frozen.jpg", 10),
    ("round-picked-boss.jpg", 40),
    ("round-got-beans.jpg", 200),
    ("round-chance-up.jpg", 240),
])
def test_whole_frames_of_a_round_are_read(name, beans):
    assert parade_purse.beans_left(read_image(str(PARADE / name))) == beans


# ── other screens ───────────────────────────────────────────────────────────


def test_an_emulator_frame_is_read():
    frame = read_image(str(PARADE / "emulator-slider-at-5.png"))

    assert frame.shape[:2] == (900, 1600)
    assert parade_purse.beans_left(frame) == 250


@pytest.mark.parametrize("size", [
    (842, 475), (960, 540), (1117, 623), (1140, 643), (1280, 720), (1366, 768), (1920, 1080),
])
@pytest.mark.parametrize("name, beans", [
    ("purse-190.jpg", 190), ("purse-210-frozen.jpg", 210),
])
def test_a_scaled_client_is_read(size, name, beans):
    frame = cv2.resize(_purse(name), size, interpolation=cv2.INTER_LINEAR)

    assert parade_purse.beans_left(frame) == beans


@pytest.mark.parametrize("name, beans", [
    ("parade_empty.jpg", 250),
    ("parade_round.jpg", 230),
    ("parade_frozen.jpg", 175),
])
def test_on_a_tall_tablet_the_number_stands_on_the_bottom(name, beans):
    assert parade_purse.beans_left(read_image(str(FIXTURES / "tall" / name))) == beans


@pytest.mark.parametrize("extra_on_the_left", [0, 138])
def test_a_wide_phone_is_read_whichever_side_the_number_keeps_to(extra_on_the_left):
    # Composed, not captured: nobody has filmed a parade at 20:9.
    wide = np.zeros((633, 1399, 3), np.uint8)
    wide[:, extra_on_the_left:extra_on_the_left + 1122] = _purse("purse-190.jpg")

    assert parade_purse.beans_left(wide) == 190


# ── when it cannot be told ──────────────────────────────────────────────────


@pytest.mark.parametrize("name", [
    "demon_parade/entry.png",
    "demon_parade/pick.png",
    "demon_parade/result-no-boss-card.jpg",
    "demon_parade/town-lanterns.png",
    "tall/parade_result.jpg",
    "wide/room.jpg",
])
def test_a_screen_that_is_not_a_round_has_no_number(name):
    assert parade_purse.beans_left(read_image(str(FIXTURES / name))) is None


def test_no_icon_means_no_number():
    frame = _purse("purse-190.jpg")
    frame[:, :100] = 0

    assert parade_purse.beans_left(frame) is None


def test_a_number_half_covered_is_not_read_as_a_shorter_one():
    for covered in (slice(103, 117), slice(117, 131), slice(131, 145)):
        frame = _purse("purse-190.jpg")
        frame[DIGITS[0], covered] = 40

        assert parade_purse.beans_left(frame) is None


def test_a_number_that_is_not_a_multiple_of_five_is_a_misreading():
    # The 9 of 190 put where its 0 was.
    frame = _purse("purse-190.jpg")
    frame[DIGITS[0], 131:145] = frame[DIGITS[0], 117:131].copy()

    assert parade_purse.beans_left(frame) is None


def test_more_beans_than_a_round_can_hold_is_a_misreading():
    # The 9 of 190 put where its 1 was: 990.
    frame = _purse("purse-190.jpg")
    frame[DIGITS[0], 103:117] = frame[DIGITS[0], 117:131].copy()

    assert parade_purse.beans_left(frame) is None


def test_the_typeface_of_the_japanese_client_is_not_guessed_at():
    corner = read_image(str(PARADE / "purse-jp-1600x900.jpg"))

    assert parade_purse.beans_left(_whole(corner, (1600, 900))) is None


@pytest.mark.parametrize("size", [(1, 1), (40, 30), (300, 20)])
def test_a_scrap_of_a_frame_is_refused(size):
    assert parade_purse.beans_left(np.zeros((size[1], size[0], 3), np.uint8)) is None
