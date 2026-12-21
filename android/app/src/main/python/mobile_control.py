"""The game on the same phone, reached through the accessibility service.

``AdbControl`` already drives the Android game from a PC and needs just three
things of its ``Adb``: ``screencap``, ``tap`` and ``swipe``. :class:`Phone`
answers those three from the Kotlin side, so matching, caching and every task
loop run here unchanged.
"""
from __future__ import annotations

import logging
import time
from typing import List, Optional, Sequence, Tuple

import cv2
import numpy as np

from adb import AdbError
from adb_control import TAP_FAILURE_LIMIT, AdbControl
from game_control import DEFAULT_MATCH_DELAY_SECONDS, MATCH_SPACING
from geometry import (ASPECT_TOLERANCE, REFERENCE_CLIENT_SIZE, TALLEST_ASPECT,
                      WIDEST_ASPECT, Point, Region, is_tall, is_wide)
from i18n import tr

logger = logging.getLogger(__name__)

# A letterbox bar is this dark throughout. Not zero: some phones dither it.
BAR_BRIGHTNESS = 10
# How often, and how far apart, bars are looked at again before they are believed
# on a screen the game could fill.
BAR_LOOKS = 4
BAR_LOOK_SECONDS = 0.8

# With nothing pressed for this long a fight is being watched, not played, and
# every look costs the game frames. So look less often until the next press.
QUIET_AFTER_SECONDS = 8.0
QUIET_LOOK_SECONDS = 2.0

# A template is first looked for at half size, a quarter of the work or less.
# One scoring this far under its threshold there is not on the screen.
GLANCE_SCALE = 0.5
GLANCE_MARGIN = 0.3
# Thinner than this, half size leaves too little of it to judge.
GLANCE_MIN_SIDE = 24

Box = Tuple[int, int, int, int]      # left, top, width, height


class WrongShape(RuntimeError):
    """A shape the game has not been measured on."""

    def __init__(self, width: int, height: int) -> None:
        super().__init__(
            tr("Màn hình game đang là %dx%d. Tool mới chạy đúng trên màn "
            "hình ngang tỉ lệ 16:9, 16:10 hoặc dài tới 20:9 (ví dụ 1600x900, "
            "2560x1600, 2688x1216).")
            % (width, height))


def game_box(frame: np.ndarray) -> Box:
    """Where the game sits in a capture: all of it, or between black bars.

    Phones are longer than 16:9. One told to show the game at its own shape
    pads it with black, and then the middle is exactly what a PC would show.
    """
    height, width = frame.shape[:2]
    left, top, inner_width, inner_height = box = centred_box(width, height)
    if box == (0, 0, width, height):
        return box
    inner = frame[top:top + inner_height, left:left + inner_width]
    bars = (frame[:, :left], frame[:, left + inner_width:],
            frame[:top], frame[top + inner_height:])
    if all(not bar.size or bar.max() <= BAR_BRIGHTNESS for bar in bars):
        if inner.max() <= BAR_BRIGHTNESS:
            # Black from edge to edge: between two screens, and no telling
            # which black is a bar. The next look will know.
            raise AdbError("the whole screen is black")
        return box
    if fills_the_screen(width, height):
        return 0, 0, width, height
    raise WrongShape(width, height)


def fills_the_screen(width: int, height: int) -> bool:
    """Whether the game can be played edge to edge on a screen this shape."""
    if is_wide(width, height):
        return width / height <= WIDEST_ASPECT * (1 + ASPECT_TOLERANCE)
    if not is_tall(width, height):
        return True
    return width / height >= TALLEST_ASPECT * (1 - ASPECT_TOLERANCE)


def picking_box(width: int, height: int) -> Box:
    """Where the game is on a screen of this size, with no picture to go by."""
    if fills_the_screen(width, height):
        return 0, 0, width, height
    return centred_box(width, height)


def _wanted_aspect() -> float:
    return REFERENCE_CLIENT_SIZE[0] / REFERENCE_CLIENT_SIZE[1]


def centred_box(width: int, height: int) -> Box:
    """The only place a 16:9 game can be on a screen of this size."""
    wanted = _wanted_aspect()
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
        self._looked_at = self._pressed_at = time.monotonic()

    def _pace(self) -> None:
        """Waits before a look, when nothing has been pressed for a while."""
        now = time.monotonic()
        if now - self._pressed_at >= QUIET_AFTER_SECONDS:
            time.sleep(max(0.0, self._looked_at + QUIET_LOOK_SECONDS - now))
        self._looked_at = time.monotonic()

    def screencap(self, _serial: str) -> np.ndarray:
        self._pace()
        frame = self._capture()
        height, width = frame.shape[:2]
        if self._seen != (width, height):
            frame = self._past_passing_bars(frame)
            height, width = frame.shape[:2]
            self._box = game_box(frame)
            self._seen = (width, height)
            logger.info("Screen %dx%d, game at %s", width, height, self._box)
        left, top, inner_width, inner_height = self._box
        # Contiguous: OpenCV takes a view, but the frame outlives this capture.
        return np.ascontiguousarray(
            frame[top:top + inner_height, left:left + inner_width])

    def _capture(self) -> np.ndarray:
        try:
            shot = self._screen.capture()
        except Exception as exc:  # noqa: BLE001 - a Java exception, any of them
            raise AdbError(str(exc)) from exc
        width, height = int(shot.getWidth()), int(shot.getHeight())
        pixels = np.frombuffer(bytes(shot.getPixels()), np.uint8)
        return cv2.cvtColor(pixels.reshape(height, width, 4), cv2.COLOR_RGBA2BGR)

    def _past_passing_bars(self, frame: np.ndarray) -> np.ndarray:
        """The frame, or a later one if its black bars were only a transition.

        Where the game sits is settled once for the whole run, and a screen the
        game can fill still shows bars for a moment while a scene loads.
        """
        for _ in range(BAR_LOOKS):
            height, width = frame.shape[:2]
            whole = (0, 0, width, height)
            if not fills_the_screen(width, height) or game_box(frame) == whole:
                break
            time.sleep(BAR_LOOK_SECONDS)
            frame = self._capture()
        return frame

    def tap(self, _serial: str, x: int, y: int) -> None:
        self._send(self._screen.tap, *self._on_screen(x, y))

    def swipe(self, _serial: str, start, end, milliseconds: int) -> None:
        self._send(self._screen.swipe, *self._on_screen(*start),
                   *self._on_screen(*end), int(milliseconds))

    def _on_screen(self, x: int, y: int) -> Tuple[int, int]:
        left, top = self._box[:2] if self._box else (0, 0)
        return int(x) + left, int(y) + top

    def _send(self, action, *numbers) -> None:
        self._pressed_at = time.monotonic()
        try:
            action(*numbers)
        except Exception as exc:  # noqa: BLE001 - a Java exception, any of them
            raise AdbError(str(exc)) from exc


class MobileControl(AdbControl):
    """``AdbControl`` made light enough to share a phone with the game.

    Every answer is the one ``AdbControl`` gives. What changes is the cost of
    "not there", which is nearly all of them: in a fight nothing matches.
    """

    def __init__(self, screen) -> None:
        super().__init__("android", 1, adb=Phone(screen))

    def find(self, template_path: str, threshold: float = 0.9,
             region: Optional[Region] = None, gray: bool = True,
             delay: float = DEFAULT_MATCH_DELAY_SECONDS,
             scales: Sequence[float] = (1.0,)) -> Optional[Point]:
        if not self._may_be_there(template_path, threshold, region, gray, delay, scales):
            return None
        return super().find(template_path, threshold, region, gray, 0, scales)

    def find_all(self, template_path: str, threshold: float = 0.9, gray: bool = True,
                 delay: float = DEFAULT_MATCH_DELAY_SECONDS, spacing: int = MATCH_SPACING,
                 scales: Sequence[float] = (1.0,)) -> List[Point]:
        if not self._may_be_there(template_path, threshold, None, gray, delay, scales):
            return []
        return super().find_all(template_path, threshold, gray, 0, spacing, scales)

    def _may_be_there(self, template_path: str, threshold: float,
                      region: Optional[Region], gray: bool, delay: float,
                      scales: Sequence[float]) -> bool:
        """False only when a look at half size rules the template out."""
        if delay and self._will_capture():
            time.sleep(delay)
        frame = self._half_frame(gray)
        if region is not None:
            scale_x, scale_y = (s * GLANCE_SCALE for s in self._reference_scale())
            (x1, y1), (x2, y2) = region
            # A pixel over on each side: a template at the very edge still fits.
            frame = frame[max(0, int(y1 * scale_y) - 1):int(y2 * scale_y) + 2,
                          max(0, int(x1 * scale_x) - 1):int(x2 * scale_x) + 2]
        for size in scales:
            whole = self._sized_template(template_path, gray, size)
            if min(whole.shape[:2]) < GLANCE_MIN_SIDE:
                return True
            small = self._sized_template(template_path, gray, size * GLANCE_SCALE)
            if frame.shape[0] < small.shape[0] or frame.shape[1] < small.shape[1]:
                return True
            best = cv2.matchTemplate(frame, small, cv2.TM_CCOEFF_NORMED).max()
            if best > threshold - GLANCE_MARGIN:
                return True
        return False

    def _half_frame(self, gray: bool) -> np.ndarray:
        """The frame at half the templates' scale, kept for the pass."""
        frame = self._search_frame(gray)
        key = ("half", gray)
        half = self._scaled_cache.get(key)
        if half is None:
            half = cv2.resize(frame, None, fx=GLANCE_SCALE, fy=GLANCE_SCALE,
                              interpolation=cv2.INTER_AREA)
            if self._caching:
                self._scaled_cache[key] = half
        return half

    def _input_failed(self, exc: Exception) -> None:
        self._tap_failures += 1
        logger.warning("Tap refused (%d/%d): %s", self._tap_failures,
                       TAP_FAILURE_LIMIT, exc)
        if self._tap_failures >= TAP_FAILURE_LIMIT:
            raise RuntimeError(
                tr("Máy không cho tool bấm vào game. Tắt rồi bật lại quyền Trợ "
                "năng của Onmyoji Tool.")) from exc
