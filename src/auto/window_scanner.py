"""Find the game windows currently open.

The single-window build asked for an exact window title. Running several
accounts means the titles differ ("陰陽師Onmyoji", "Onmyoji — Acc phụ", an
emulator's caption), so matching is a case-insensitive substring test against a
list of patterns instead.
"""
from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import win32con
import win32gui
import win32process

import dpi
from i18n import tr

logger = logging.getLogger(__name__)

# How long to wait for a window coming back off the taskbar to have a client
# area, and how often to look. Measured here: a restore lands within a few
# hundred milliseconds, so two seconds is slack rather than a real budget.
OPEN_TIMEOUT_SECONDS = 2.0
OPEN_POLL_SECONDS = 0.05

DEFAULT_PATTERNS: Tuple[str, ...] = ("陰陽師", "Onmyoji")
# Anything smaller is a tooltip, a splash or a stray tool window.
MIN_CLIENT_SIZE = (320, 240)

# A title match alone is not enough: this app's own windows are called
# "Onmyoji Tool …", and an Explorer window browsing the project folder is
# titled "onmyoji_wiki - File Explorer". Both were showing up as game windows.
EXCLUDED_CLASSES = frozenset({
    "CabinetWClass",        # File Explorer
    "ExploreWClass",        # legacy Explorer
    "Progman", "WorkerW",   # desktop
    "Shell_TrayWnd",        # taskbar
    "ApplicationFrameWindow",  # UWP shells
    # Terminals: one open in the project folder is titled after it, and was
    # picked up as a game window showing a live preview of the console.
    "CASCADIA_HOSTING_WINDOW_CLASS",  # Windows Terminal
    "ConsoleWindowClass",             # classic console
})
# The frame of an emulator. Named by its player, it can match the title patterns,
# but the game is out of reach there: a posted click never gets to the Android
# inside. It is driven over ADB or not at all. The other emulators' frames are Qt.
EMULATOR_CLASSES = frozenset({"LDPlayerMainFrame"})
EXCLUDED_CLASS_PREFIXES = (
    "Qt",                   # this app, and any other Qt tool
    "Chrome_WidgetWin",     # Chrome, Edge, Electron
    "MozillaWindowClass",
)
# "Onmyoji Auto" stays alongside the current name: an installed copy that has
# not been updated yet still carries the old title, and a build left running
# from before the rename must not be picked up as a game window either.
EXCLUDED_TITLE_PREFIXES = ("Onmyoji Tool", "Onmyoji Auto", "Onmyoji Wiki")


@dataclass(frozen=True)
class GameWindow:
    """An open window that looks like the game."""

    hwnd: int
    title: str
    client_width: int
    client_height: int
    # A minimised window has no client area to measure, so the size above is
    # the outer rect it will open at. Carried so the card can say so instead of
    # showing that number as though it had been measured.
    minimised: bool = False
    # Set for an emulator, which is reached over ADB rather than as a window.
    # Its ``hwnd`` is then a stand-in, negative so it can never be a real one;
    # see :func:`emulator_key`.
    serial: str = ""

    @property
    def is_emulator(self) -> bool:
        return bool(self.serial)

    @property
    def handle_text(self) -> str:
        """Just the handle, for places too narrow for the full descriptor."""
        if self.serial:
            return "ADB %s" % self.serial
        return "HWND 0x%08X" % self.hwnd

    @property
    def descriptor(self) -> str:
        """The mono caption under a card title, e.g. ``HWND 0x0004A21C · 1122×633``."""
        caption = "%s · %d×%d" % (
            self.handle_text,
            self.client_width,
            self.client_height,
        )
        return caption + tr(" · thu nhỏ") if self.minimised else caption


# -- emulators ---------------------------------------------------------------
#
# Everything in the app keys a game by its window handle: sessions, cards,
# recorders, the start and stop plumbing. An emulator has no handle of its own
# that means anything - its window is a host with the game drawn somewhere
# inside - so it is given a stand-in: a negative number, which no real handle
# is, fixed per ADB serial for as long as the app runs. The functions below
# that would ask Windows about a handle answer for an emulator themselves.

_emulator_keys: Dict[str, int] = {}
_emulator_serials: Dict[int, str] = {}
# Serials the last scan found, so "is it still there" needs no adb call: the
# dashboard asks every second.
_emulators_seen: set = set()
# Serials whose control has stopped getting frames for long enough to call the
# emulator closed; see adb_control.LOST_AFTER_SECONDS. Without it a card on an
# emulator closed mid-run said "đang chạy" for good: nothing rescans on its
# own, and the worker just kept retrying its capture.
_emulators_lost: set = set()


# Whether the last scan saw an emulator's window and no emulator over ADB.
_out_of_reach = False


def emulator_out_of_reach() -> bool:
    """An emulator is open that ADB does not answer for, as the last scan saw it.

    LDPlayer comes with ADB switched off, so this is how it is on most machines
    until the player turns it on.
    """
    return _out_of_reach


def mark_emulator_lost(serial: str, lost: bool) -> None:
    """Called by the emulator's control as frames stop or start arriving."""
    if lost:
        _emulators_lost.add(serial)
    else:
        _emulators_lost.discard(serial)


def emulator_key(serial: str) -> int:
    """The stand-in handle for an emulator, the same every time it is asked."""
    key = _emulator_keys.get(serial)
    if key is None:
        key = -(len(_emulator_keys) + 1)
        _emulator_keys[serial] = key
        _emulator_serials[key] = serial
    return key


def emulator_serial(hwnd: int) -> Optional[str]:
    """The ADB serial behind a stand-in handle, or None for a real window."""
    return _emulator_serials.get(hwnd) if hwnd < 0 else None


def scan_emulators() -> List[GameWindow]:
    """An entry for every emulator with the game installed. Empty, quietly,
    when no emulator has brought an adb along."""
    import adb

    tool = adb.shared()
    if tool is None:
        _emulators_seen.clear()
        return []
    try:
        devices = tool.discover()
    except adb.AdbError:
        logger.warning("Looking for emulators failed", exc_info=True)
        return []
    _emulators_seen.clear()
    found = []
    for device in devices:
        _emulators_seen.add(device.serial)
        _emulators_lost.discard(device.serial)
        # "BlueStacks · 5555": short enough to survive a narrow card, which
        # "陰陽師Onmyoji · giả lập …" was not — it cut to the same "陰陽師…" as
        # the PC window beside it. Also the key a window's task is remembered
        # by, and an emulator keeps its port from one launch to the next.
        label = device.port or device.serial
        found.append(GameWindow(
            emulator_key(device.serial),
            "%s · %s" % (device.brand or tool.brand, label),
            device.width, device.height, serial=device.serial,
        ))
    if found:
        logger.info("Emulator scan matched %d device(s)", len(found))
    return found


def is_excluded_class(class_name: str) -> bool:
    """True for window classes that can never be the game."""
    return (class_name in EXCLUDED_CLASSES or class_name in EMULATOR_CLASSES
            or class_name.startswith(EXCLUDED_CLASS_PREFIXES))


def is_excluded_title(title: str) -> bool:
    """True for this app's own titles, even behind a marker such as "◑ ".

    Some programs put a spinner or an unsaved-changes dot in front of a
    title; "◑ Onmyoji Tool" slipped past a plain prefix test.
    """
    start = 0
    while start < len(title) and not title[start].isalnum():
        start += 1
    return title[start:].startswith(EXCLUDED_TITLE_PREFIXES)


def scan(patterns: Sequence[str] = DEFAULT_PATTERNS) -> List[GameWindow]:
    """Every visible top-level window whose title matches one of ``patterns``.

    Sorted by title then handle so the dashboard keeps a stable card order
    across rescans.
    """
    needles = [p.casefold() for p in patterns if p.strip()]
    own_pid = os.getpid()
    found: List[GameWindow] = []
    emulator_titles: List[str] = []

    def visit(hwnd: int, _extra: object) -> bool:
        if not win32gui.IsWindowVisible(hwnd):
            return True
        title = win32gui.GetWindowText(hwnd)
        if not title:
            return True
        try:
            class_name = win32gui.GetClassName(hwnd)
        except Exception:      # noqa: BLE001 - it closed while being looked at
            return True
        if class_name in EMULATOR_CLASSES:
            emulator_titles.append(title)
            return True
        folded = title.casefold()
        if not any(needle in folded for needle in needles):
            return True
        if is_excluded_title(title):
            return True
        # Our own windows match every pattern; so does anything Qt-based when
        # this app is launched as a separate process.
        try:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            if pid == own_pid:
                return True
        except Exception:
            logger.debug("Could not read owner pid of 0x%08x", hwnd, exc_info=True)
        if is_excluded_class(class_name):
            return True
        try:
            # In the game's own units, like every other client size in the app.
            # Measured as screen pixels instead, a card would advertise
            # "1402×791" for a window the worker is driving as 1122×633, and the
            # minimum-size test below would quietly change meaning with the
            # user's display scaling.
            with dpi.window_space(hwnd):
                iconic = bool(win32gui.IsIconic(hwnd))
                if iconic:
                    # No client area to measure while minimised — it reads 0x0,
                    # which the size rule below drops. Windows still reports the
                    # rect the window will open at, so that is what gets
                    # measured; it is the outer rect, hence `minimised` on the
                    # record so nothing treats it as a client size.
                    #
                    # Without this a minimised game window was not in the list
                    # at all: no card, and no Bắt đầu to press on it.
                    left, top, right, bottom = win32gui.GetWindowPlacement(hwnd)[4]
                    width, height = right - left, bottom - top
                else:
                    _, _, width, height = win32gui.GetClientRect(hwnd)
        except Exception:
            logger.debug("Could not measure hwnd 0x%08x", hwnd, exc_info=True)
            return True
        if width < MIN_CLIENT_SIZE[0] or height < MIN_CLIENT_SIZE[1]:
            return True
        found.append(GameWindow(hwnd, title, width, height, iconic))
        return True

    win32gui.EnumWindows(visit, None)
    found.sort(key=lambda w: (w.title, w.hwnd))
    logger.info("Window scan matched %d window(s)", len(found))
    emulators = scan_emulators()
    _note_out_of_reach(emulator_titles, needles, bool(found), bool(emulators))
    return found + emulators


def _note_out_of_reach(titles: Sequence[str], needles: Sequence[str],
                       has_games: bool, has_emulators: bool) -> None:
    """Remember whether the player's game is in an emulator ADB cannot reach.

    With a PC game found, an emulator counts only when it is named after the
    game: it may well be open for another one.
    """
    global _out_of_reach
    named = any(needle in title.casefold() for title in titles for needle in needles)
    _out_of_reach = not has_emulators and (named or (bool(titles) and not has_games))
    if _out_of_reach:
        logger.warning("%d emulator window(s) open, none answering over ADB: "
                       "it is most likely switched off in the emulator's settings",
                       len(titles))


def is_gone(hwnd: int) -> bool:
    """True once the handle refers to no window at all.

    Deliberately weaker than ``not is_alive``: that is also true of a window
    which is merely hidden — minimised, or on another virtual desktop — and
    such a window comes back. This one cannot. Windows never reissues a
    destroyed handle to the same window, so there is nothing to wait for and
    the session can be closed out rather than left failing.
    """
    if hwnd < 0:
        return emulator_serial(hwnd) in _emulators_lost
    try:
        return not bool(win32gui.IsWindow(hwnd))
    except Exception:      # noqa: BLE001 - treat an unanswerable handle as live
        return False


def is_minimised(hwnd: int) -> bool:
    """True while the window is minimised to the taskbar.

    Worth asking because a minimised window measures no client area at all —
    ``GetClientRect`` answers 0x0 — and every coordinate the app scales is a
    fraction of that. Measured on this machine: 1138x672 window / 1122x633
    client while open, 160x28 / 0x0 once minimised.
    """
    if hwnd < 0:
        return False       # an emulator is reached over ADB, never minimised
    try:
        return bool(win32gui.IsIconic(hwnd))
    except Exception:      # noqa: BLE001 - an unanswerable handle is not iconic
        return False


def open_if_minimised(hwnd: int, timeout: float = OPEN_TIMEOUT_SECONDS) -> bool:
    """Bring a minimised window back, and wait until it has a client area.

    Returns True once there is something to capture — immediately, for a window
    that was never minimised.

    The wait is a poll rather than a fixed sleep because the two ends are far
    apart: a window that is already open answers on the first look, and one
    coming back off the taskbar took up to a few hundred milliseconds here.

    **This pulls the window to the front.** Both SW_RESTORE and
    SW_SHOWNOACTIVATE were measured and neither leaves the focus alone —
    un-minimising activates, and "no activate" applies to showing a hidden
    window, not to restoring an iconic one. ``SetWindowPlacement`` *is* quiet,
    and `auto.parking.park` uses it to open a window off-screen; this is now
    only the fallback for a window that could not be parked.
    """
    if not is_minimised(hwnd):
        return True
    logger.info("Window 0x%08x is minimised; opening it to run on", hwnd)
    try:
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
    except Exception:      # noqa: BLE001 - reported by the caller's own check
        logger.debug("Could not restore 0x%08x", hwnd, exc_info=True)
        return False

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with dpi.window_space(hwnd):
            _, _, width, height = win32gui.GetClientRect(hwnd)
        if width > 0 and height > 0:
            return True
        time.sleep(OPEN_POLL_SECONDS)
    return False


def is_alive(hwnd: int) -> bool:
    """True while the handle still refers to a visible window."""
    if hwnd < 0:
        serial = emulator_serial(hwnd)
        return serial in _emulators_seen and serial not in _emulators_lost
    try:
        return bool(win32gui.IsWindow(hwnd) and win32gui.IsWindowVisible(hwnd))
    except Exception:
        return False
