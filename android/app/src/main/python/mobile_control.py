"""The game on the same phone, reached through the accessibility service.

``AdbControl`` already drives the Android game from a PC and needs just three
things of its ``Adb``: ``screencap``, ``tap`` and ``swipe``. :class:`Phone`
answers those three from the Kotlin side, so matching, caching and every task
loop run here unchanged.
"""
from __future__ import annotations

import logging
from typing import Optional, Tuple

import cv2
import numpy as np

from adb import AdbError
from adb_control import TAP_FAILURE_LIMIT, AdbControl
from geometry import REFERENCE_CLIENT_SIZE

logger = logging.getLogger(__name__)

# How far the picture may be from the templates' shape. They are stretched to
# fit, and past this the stretch is visible to the matcher.
ASPECT_TOLERANCE = 0.03
# A letterbox bar is this dark throughout. Not zero: some phones dither it.
BAR_BRIGHTNESS = 10

Box = Tuple[int, int, int, int]      # left, top, width, height


class WrongShape(RuntimeError):
    """The screen is not 16:9, so the templates cannot be laid over it."""

    def __init__(self, width: int, height: int) -> None:
        super().__init__(
            "Màn hình game đang là %dx%d. Tool mới chạy đúng trên màn "
            "hình ngang tỉ lệ 16:9 (ví dụ 1600x900)." % (width, height))


def game_box(frame: np.ndarray) -> Box:
    """Where the 16:9 game sits in a capture: all of it, or between black bars.

    Phones are longer than 16:9. One told to show the game at its own shape
    pads it with black, and then the middle is exactly what a PC would show.
    """
    height, width = frame.shape[:2]
    left, top, inner_width, inner_height = box = centred_box(width, height)
    bars = (frame[:, :left], frame[:, left + inner_width:],
            frame[:top], frame[top + inner_height:])
    if all(not bar.size or bar.max() <= BAR_BRIGHTNESS for bar in bars):
        return box
    raise WrongShape(width, height)


def centred_box(width: int, height: int) -> Box:
    """The only place a 16:9 game can be on a screen of this size."""
    wanted = REFERENCE_CLIENT_SIZE[0] / REFERENCE_CLIENT_SIZE[1]
    if abs(width / height / wanted - 1) <= ASPECT_TOLERANCE:
        return 0, 0, width, height
    if width / height > wanted:
        inner = round(height * wanted)
        return (width - inner) // 2, 0, inner, height
    inner = round(width / wanted)
    return 0, (height - inner) // 2, width, inner


class Phone:
    """What ``AdbControl`` takes for an ``Adb``, over the Kotlin ``Screen``."""

    def __init__(self, screen) -> None:
        self._screen = screen
        self._box: Optional[Box] = None
        self._seen: Optional[Tuple[int, int]] = None

    def screencap(self, _serial: str) -> np.ndarray:
        try:
            shot = self._screen.capture()
        except Exception as exc:  # noqa: BLE001 - a Java exception, any of them
            raise AdbError(str(exc)) from exc
        width, height = int(shot.getWidth()), int(shot.getHeight())
        pixels = np.frombuffer(bytes(shot.getPixels()), np.uint8)
        frame = cv2.cvtColor(pixels.reshape(height, width, 4), cv2.COLOR_RGBA2BGR)
        if self._seen != (width, height):
            self._box = game_box(frame)
            self._seen = (width, height)
            logger.info("Screen %dx%d, game at %s", width, height, self._box)
        left, top, inner_width, inner_height = self._box
        # Contiguous: OpenCV takes a view, but the frame outlives this capture.
        return np.ascontiguousarray(
            frame[top:top + inner_height, left:left + inner_width])

    def tap(self, _serial: str, x: int, y: int) -> None:
        self._send(self._screen.tap, *self._on_screen(x, y))

    def swipe(self, _serial: str, start, end, milliseconds: int) -> None:
        self._send(self._screen.swipe, *self._on_screen(*start),
                   *self._on_screen(*end), int(milliseconds))

    def _on_screen(self, x: int, y: int) -> Tuple[int, int]:
        left, top = self._box[:2] if self._box else (0, 0)
        return int(x) + left, int(y) + top

    @staticmethod
    def _send(action, *numbers) -> None:
        try:
            action(*numbers)
        except Exception as exc:  # noqa: BLE001 - a Java exception, any of them
            raise AdbError(str(exc)) from exc


class MobileControl(AdbControl):
    """``AdbControl`` with nothing to say about ADB when a tap is refused."""

    def __init__(self, screen) -> None:
        super().__init__("android", 1, adb=Phone(screen))

    def _input_failed(self, exc: Exception) -> None:
        self._tap_failures += 1
        logger.warning("Tap refused (%d/%d): %s", self._tap_failures,
                       TAP_FAILURE_LIMIT, exc)
        if self._tap_failures >= TAP_FAILURE_LIMIT:
            raise RuntimeError(
                "Máy không cho tool bấm vào game. Tắt rồi bật lại quyền Trợ "
                "năng của Onmyoji Tool.") from exc
