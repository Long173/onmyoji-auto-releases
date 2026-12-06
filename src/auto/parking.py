"""Keep a minimised game running by parking it off-screen instead.

A minimised window has no client area: the game stops drawing and every
capture fails, so a task on it waits for as long as it stays minimised. Users
minimise anyway — the dash in the game's own title bar is the one control they
reach for — so the app answers it: the moment a window with a task running is
minimised, it is opened again *just past the left edge of the leftmost
monitor*. The game keeps drawing there (DWM composes off-screen windows the
same as covered ones; measured on 2026-12-06: live frames, full 1122x633,
nothing on screen) and clicks still land because they are posted messages.

How it was measured to stay out of the way:

- ``SetWindowPlacement`` un-minimises **without taking the focus**. That is
  not true of ``ShowWindow(SW_RESTORE)``, or of ``SW_SHOWNOACTIVATE`` for an
  iconic window, which both activate (see `window_scanner.open_if_minimised`).
- Windows clamps a placement onto a monitor, so the window is restored at
  home first and then moved out. It is made fully transparent for those few
  milliseconds so nothing flashes; the whole step took ~100 ms.
- **One pixel stays on a monitor** (`PARK_OVERLAP`), inside the frame's
  invisible resize border, so nothing shows. Fully off every monitor, the
  taskbar ignored the first click on the game's button outright — traced
  with WinEvents on 2026-12-06: the taskbar took the focus and the game got
  nothing. With the border touching the screen the same click activated it.

Getting it back is what people already do with a minimised window: click its
taskbar button. Two things that click can do, both seen:

- it **activates the game's owned popup** (``Win32Window0title``, a 30x30
  window on its title bar), not the game window itself — the taskbar brings
  up an owner's last active popup. So "the game is in front" is asked of the
  foreground window's root owner (`foreground_window`), never of it alone;
- it **minimises** it, when the shell still counted the game as active. A
  parked window cannot be minimised any other way (its own dash is
  off-screen), so a parked window that turns up minimised is opened at home,
  in front.

Either way one click shows the game. When its task ends the window goes home
*minimised* — the state the user left it in.

Qt-free on purpose, like the rest of ``auto/``.
"""

import logging
from typing import Callable, Dict, Iterable, List, Optional, Set, Tuple

import win32api
import win32con
import win32gui

import dpi
import game_control
from auto import window_scanner

logger = logging.getLogger(__name__)

Home = Tuple[int, int]

# How much of a parked window stays on the leftmost monitor. Its frame has an
# invisible resize border (7 px at 100%), so one pixel shows nothing, yet the
# window still counts as on a monitor — which the taskbar needs before a click
# on the button does anything (see the module docstring).
PARK_OVERLAP = game_control.PARKED_OVERLAP_PX

_MOVE_ONLY = win32con.SWP_NOSIZE | win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE


class _Invisible:
    """Fully transparent for the duration of the block, then as it was."""

    def __init__(self, hwnd: int) -> None:
        self._hwnd = hwnd
        self._style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)

    def __enter__(self) -> None:
        win32gui.SetWindowLong(self._hwnd, win32con.GWL_EXSTYLE,
                               self._style | win32con.WS_EX_LAYERED)
        win32gui.SetLayeredWindowAttributes(self._hwnd, 0, 0, win32con.LWA_ALPHA)

    def __exit__(self, *exc) -> None:
        win32gui.SetWindowLong(self._hwnd, win32con.GWL_EXSTYLE, self._style)


def _parked_left(width: int) -> int:
    return win32api.GetSystemMetrics(win32con.SM_XVIRTUALSCREEN) - width + PARK_OVERLAP


def park(hwnd: int) -> Optional[Home]:
    """Un-minimise ``hwnd`` outside every monitor, without taking the focus.

    Returns where the window sat before (its top-left corner), or None when it
    could not be done — the window then stays minimised and the task waits, as
    it always has.
    """
    try:
        with dpi.window_space(hwnd):
            with _Invisible(hwnd):
                _, _, low, high, normal = win32gui.GetWindowPlacement(hwnd)
                win32gui.SetWindowPlacement(
                    hwnd, (0, win32con.SW_SHOWNOACTIVATE, low, high, normal))
                left, top, right, _ = win32gui.GetWindowRect(hwnd)
                win32gui.SetWindowPos(hwnd, 0, _parked_left(right - left),
                                      top, 0, 0, _MOVE_ONLY)
    except Exception:      # noqa: BLE001 - a window that will not move is left minimised
        logger.warning("Could not park 0x%08x off-screen", hwnd, exc_info=True)
        return None
    logger.info("Window 0x%08x minimised while running; parked off-screen "
                "(home %d,%d)", hwnd, left, top)
    return left, top


def unpark(hwnd: int, home: Home, minimise: bool) -> None:
    """Put a parked window back at ``home``; minimised again if ``minimise``.

    Going back minimised is done invisibly too: moved home first, so the
    taskbar restores it to the right place later, then minimised without
    activating — ``SW_SHOWMINNOACTIVE`` leaves the focus where it is.
    """
    try:
        with dpi.window_space(hwnd):
            if not minimise:
                win32gui.SetWindowPos(hwnd, 0, home[0], home[1], 0, 0, _MOVE_ONLY)
            else:
                with _Invisible(hwnd):
                    win32gui.SetWindowPos(hwnd, 0, home[0], home[1], 0, 0, _MOVE_ONLY)
                    win32gui.ShowWindow(hwnd, win32con.SW_SHOWMINNOACTIVE)
    except Exception:      # noqa: BLE001 - a closed window needs no bringing back
        logger.debug("Could not bring 0x%08x back", hwnd, exc_info=True)
        return
    logger.info("Window 0x%08x brought back to %d,%d%s", hwnd, home[0], home[1],
                " (minimised)" if minimise else "")


def show_home(hwnd: int, home: Home) -> None:
    """Open a parked window that got minimised at ``home``, in front.

    Restored invisibly — a restore puts it back off-screen, where it was — then
    moved home. Taking the focus is the point here: this answers a click on
    its taskbar button.
    """
    try:
        with dpi.window_space(hwnd):
            with _Invisible(hwnd):
                win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                win32gui.SetWindowPos(hwnd, 0, home[0], home[1], 0, 0,
                                      win32con.SWP_NOSIZE | win32con.SWP_NOZORDER)
    except Exception:      # noqa: BLE001 - a closed window needs no showing
        logger.debug("Could not show 0x%08x", hwnd, exc_info=True)
        return
    try:
        win32gui.SetForegroundWindow(hwnd)
    except Exception:      # noqa: BLE001 - the restore usually activated it already
        logger.debug("Could not bring 0x%08x to the front", hwnd, exc_info=True)
    logger.info("Window 0x%08x clicked on the taskbar; shown at %d,%d",
                hwnd, home[0], home[1])


def is_offscreen(hwnd: int) -> bool:
    """True while the window sits where `park` puts one: past the left edge
    of the leftmost monitor, bar the `PARK_OVERLAP` pixel."""
    try:
        with dpi.window_space(hwnd):
            right = win32gui.GetWindowRect(hwnd)[2]
            left_edge = win32api.GetSystemMetrics(win32con.SM_XVIRTUALSCREEN)
            return right <= left_edge + PARK_OVERLAP
    except Exception:      # noqa: BLE001 - an unanswerable handle is not parked
        return False


def foreground_window() -> int:
    """The window in front, as the top-level window that owns it.

    A click on the game's taskbar button activates the game's owned title-bar
    popup rather than the game window; asked of the foreground window alone,
    that click was never seen (2026-12-06).
    """
    try:
        hwnd = win32gui.GetForegroundWindow()
        for _ in range(8):     # owner chains are short; a cycle must not hang
            owner = win32gui.GetWindow(hwnd, win32con.GW_OWNER)
            if not owner:
                break
            hwnd = owner
        return hwnd
    except Exception:      # noqa: BLE001 - no foreground, e.g. on the lock screen
        return 0


class Parking:
    """Which windows are parked, and the rules that move them.

    ``sessions`` returns the live sessions; ``remember`` is handed the parked
    set whenever it changes, so a crash cannot strand a window off-screen (see
    `recover`).
    """

    def __init__(self, sessions: Callable[[], Iterable],
                 remember: Callable[[Dict[int, Home]], None] = lambda homes: None
                 ) -> None:
        self._sessions = sessions
        self._remember = remember
        self._homes: Dict[int, Home] = {}
        # Running windows that are minimised and could not be parked: the only
        # ones left actually waiting, so the only ones worth a warning.
        self._stuck: Set[int] = set()

    @property
    def stuck(self) -> Set[int]:
        return set(self._stuck)

    @property
    def parked(self) -> Dict[int, Home]:
        return dict(self._homes)

    def adopt(self, hwnd: int, home: Home) -> None:
        """Track a window parked elsewhere — by `GameSession.start`, which
        leaves the home on ``session.parked_home`` for `tick` to pick up."""
        self._homes[hwnd] = home
        self._remember(self.parked)

    def tick(self) -> None:
        """Park newly minimised running windows; bring back the finished ones."""
        sessions = {s.hwnd: s for s in self._sessions()}
        for hwnd, session in sessions.items():
            home = getattr(session, "parked_home", None)
            if home is not None:
                self.adopt(hwnd, home)
                session.parked_home = None
        before = self.parked
        foreground = foreground_window()
        for hwnd, home in before.items():
            session = sessions.get(hwnd)
            if session is None or window_scanner.is_gone(hwnd):
                del self._homes[hwnd]
            elif not session.is_running:
                del self._homes[hwnd]
                unpark(hwnd, home, minimise=True)
            elif window_scanner.is_minimised(hwnd):
                # Its taskbar button was clicked while the shell counted it as
                # active (see the module docstring). Before the foreground
                # check: a window minimised that way can still be foreground.
                del self._homes[hwnd]
                show_home(hwnd, home)
            elif hwnd == foreground:
                # Clicked on the taskbar, or Alt+Tabbed to: the user wants it.
                del self._homes[hwnd]
                unpark(hwnd, home, minimise=False)
        shown = set(before) - set(self._homes)
        self._stuck &= {h for h, s in sessions.items() if s.is_running}
        for hwnd, session in sessions.items():
            if (hwnd in self._homes or hwnd in shown or not session.is_running
                    or not window_scanner.is_minimised(hwnd)):
                self._stuck.discard(hwnd)
                continue
            home = park(hwnd)
            if home is None:
                self._stuck.add(hwnd)
            else:
                self._stuck.discard(hwnd)
                self._homes[hwnd] = home
        if self._homes != before:
            self._remember(self.parked)

    def release_all(self) -> None:
        """Bring every parked window home, minimised. Called on quit."""
        for hwnd, home in self.parked.items():
            unpark(hwnd, home, minimise=True)
        self._homes.clear()
        self._remember({})

    def recover(self, stored: Dict[int, Home]) -> List[int]:
        """Bring back windows a previous run left parked — it crashed, or was
        killed — so none stays somewhere nobody can see it. Returns them."""
        recovered = []
        for hwnd, home in stored.items():
            if not window_scanner.is_gone(hwnd) and is_offscreen(hwnd):
                unpark(hwnd, home, minimise=True)
                recovered.append(hwnd)
        self._remember(self.parked)
        return recovered


def encode(homes: Dict[int, Home]) -> str:
    """``{hwnd: (x, y)}`` as one settings string: ``"hwnd:x,y;..."``."""
    return ";".join("%d:%d,%d" % (h, x, y) for h, (x, y) in sorted(homes.items()))


def decode(text) -> Dict[int, Home]:
    homes: Dict[int, Home] = {}
    for part in str(text or "").split(";"):
        try:
            hwnd, point = part.split(":")
            x, y = point.split(",")
            homes[int(hwnd)] = (int(x), int(y))
        except ValueError:
            continue
    return homes
