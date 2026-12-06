"""A running game that is minimised is parked off-screen and keeps going.

Users press the dash in the game's own title bar; a minimised window cannot be
captured, so the task used to wait until it was opened again. Now the window
is opened *outside every monitor* without taking the focus, and comes home
when its taskbar button is clicked or its task ends. See auto/parking.py.

No real window is ever touched here: every Win32 call is faked.
"""

import pytest

from auto import parking


class FakeSession:
    def __init__(self, hwnd, running=True):
        self.hwnd = hwnd
        self.is_running = running
        self.parked_home = None


@pytest.fixture
def desk(monkeypatch):
    """A fake desktop: which windows are minimised, gone, in front; and a log
    of every park/unpark the rules asked for."""
    state = {"minimised": set(), "gone": set(), "foreground": 0,
             "parked": [], "unparked": [], "shown": [], "park_fails": set()}

    def park(hwnd):
        if hwnd in state["park_fails"]:
            return None
        state["parked"].append(hwnd)
        state["minimised"].discard(hwnd)
        return (10, 20)

    def unpark(hwnd, home, minimise):
        state["unparked"].append((hwnd, home, minimise))

    monkeypatch.setattr(parking, "park", park)
    monkeypatch.setattr(parking, "unpark", unpark)
    monkeypatch.setattr(parking, "show_home",
                        lambda hwnd, home: state["shown"].append((hwnd, home)))
    monkeypatch.setattr(parking, "foreground_window", lambda: state["foreground"])
    monkeypatch.setattr(parking.window_scanner, "is_minimised",
                        lambda hwnd: hwnd in state["minimised"])
    monkeypatch.setattr(parking.window_scanner, "is_gone",
                        lambda hwnd: hwnd in state["gone"])
    return state


def make(sessions):
    remembered = []
    return parking.Parking(lambda: sessions, remembered.append), remembered


def test_a_running_window_that_is_minimised_is_parked(desk):
    session = FakeSession(101)
    rules, remembered = make([session])
    desk["minimised"].add(101)

    rules.tick()

    assert desk["parked"] == [101]
    assert rules.parked == {101: (10, 20)}
    assert remembered[-1] == {101: (10, 20)}, "a crash would strand it off-screen"


def test_an_idle_window_that_is_minimised_is_left_alone(desk):
    """Minimising a game nothing runs on is just minimising it."""
    rules, _ = make([FakeSession(101, running=False)])
    desk["minimised"].add(101)

    rules.tick()

    assert desk["parked"] == []


def test_clicking_a_parked_window_on_the_taskbar_brings_it_home(desk):
    rules, remembered = make([FakeSession(101)])
    desk["minimised"].add(101)
    rules.tick()

    desk["foreground"] = 101   # the taskbar button activates it
    rules.tick()

    assert desk["unparked"] == [(101, (10, 20), False)]
    assert rules.parked == {}
    assert remembered[-1] == {}


def test_a_window_brought_home_and_minimised_again_is_parked_again(desk):
    rules, _ = make([FakeSession(101)])
    desk["minimised"].add(101)
    rules.tick()
    desk["foreground"] = 101
    rules.tick()

    desk["foreground"] = 0
    desk["minimised"].add(101)
    rules.tick()

    assert desk["parked"] == [101, 101]


def test_a_taskbar_click_that_minimises_a_parked_window_shows_it(desk):
    """What the user hit on 2026-12-06: right after using the game and
    pressing its dash, the taskbar still counted it as active, so clicking
    its button *minimised* the parked window instead of activating it."""
    rules, remembered = make([FakeSession(101)])
    desk["minimised"].add(101)
    rules.tick()

    desk["minimised"].add(101)   # the taskbar click
    rules.tick()

    assert desk["shown"] == [(101, (10, 20))]
    assert desk["parked"] == [101], "parked it straight back off-screen"
    assert rules.parked == {}
    assert remembered[-1] == {}


def test_minimised_wins_over_foreground(desk):
    """A window minimised by its taskbar button can still be the foreground
    one; moving it home without opening it showed the user nothing."""
    rules, _ = make([FakeSession(101)])
    desk["minimised"].add(101)
    rules.tick()

    desk["minimised"].add(101)
    desk["foreground"] = 101
    rules.tick()

    assert desk["shown"] == [(101, (10, 20))]
    assert desk["unparked"] == []


def test_a_shown_window_minimised_again_is_parked_again(desk):
    rules, _ = make([FakeSession(101)])
    desk["minimised"].add(101)
    rules.tick()
    desk["minimised"].add(101)   # the taskbar click → shown
    rules.tick()
    desk["minimised"].discard(101)
    rules.tick()

    desk["minimised"].add(101)   # its own dash, now that it is on screen
    rules.tick()

    assert desk["parked"] == [101, 101]


def test_only_windows_that_could_not_be_parked_are_stuck(desk):
    """The minimised warning goes to these, and only these."""
    session = FakeSession(101)
    rules, _ = make([session, FakeSession(102)])
    desk["minimised"].update({101, 102})
    desk["park_fails"].add(101)

    rules.tick()
    assert rules.stuck == {101}

    session.is_running = False
    rules.tick()
    assert rules.stuck == set(), "a stopped task is not waiting on anything"


def test_a_parked_window_goes_home_minimised_when_its_task_ends(desk):
    """Minimised is how the user left it."""
    session = FakeSession(101)
    rules, _ = make([session])
    desk["minimised"].add(101)
    rules.tick()

    session.is_running = False
    rules.tick()

    assert desk["unparked"] == [(101, (10, 20), True)]
    assert rules.parked == {}


def test_a_closed_game_is_forgotten_without_moving_anything(desk):
    rules, _ = make([FakeSession(101)])
    desk["minimised"].add(101)
    rules.tick()

    desk["gone"].add(101)
    rules.tick()

    assert desk["unparked"] == []
    assert rules.parked == {}


def test_a_window_that_cannot_be_parked_stays_minimised_and_is_tried_again(desk):
    """It waits, as before, and the minimised warning still covers it."""
    rules, remembered = make([FakeSession(101)])
    desk["minimised"].add(101)
    desk["park_fails"].add(101)

    rules.tick()
    rules.tick()

    assert rules.parked == {}
    assert remembered == [], "nothing changed, nothing to write down"


def test_a_window_parked_by_start_is_adopted(desk):
    session = FakeSession(101)
    session.parked_home = (5, 6)
    rules, _ = make([session])

    rules.tick()

    assert rules.parked == {101: (5, 6)}
    assert session.parked_home is None


def test_quitting_brings_every_parked_window_home_minimised(desk):
    rules, remembered = make([FakeSession(101), FakeSession(102)])
    desk["minimised"].update({101, 102})
    rules.tick()

    rules.release_all()

    assert sorted(desk["unparked"]) == [(101, (10, 20), True), (102, (10, 20), True)]
    assert remembered[-1] == {}


def test_windows_a_crashed_run_left_off_screen_are_brought_back(desk, monkeypatch):
    monkeypatch.setattr(parking, "is_offscreen", lambda hwnd: hwnd == 101)
    desk["gone"].add(103)
    rules, remembered = make([])

    recovered = rules.recover({101: (1, 2), 102: (3, 4), 103: (5, 6)})

    # 102 was moved back on screen by hand already; 103 no longer exists.
    assert recovered == [101]
    assert desk["unparked"] == [(101, (1, 2), True)]
    assert remembered[-1] == {}


@pytest.mark.parametrize("homes", [{}, {101: (-8, 17)}, {5: (1, 2), 6: (-1338, 0)}])
def test_the_stored_form_round_trips(homes):
    assert parking.decode(parking.encode(homes)) == homes


@pytest.mark.parametrize("junk", [None, "", "garbage", "1:2", "a:b,c"])
def test_unreadable_stored_values_are_ignored(junk):
    assert parking.decode(junk) == {}


# ── the Win32 sequence itself ───────────────────────────────────────────────


@pytest.fixture
def win32(monkeypatch):
    """Records the calls `park`/`unpark` make, against a fake window."""
    calls = []
    style = {"ex": 0x100}
    rect = {"now": (-8, 17, 1130, 689)}
    w = parking.win32gui

    def set_long(hwnd, index, value):
        calls.append(("style", value))
        style["ex"] = value

    def set_pos(hwnd, after, x, y, cx, cy, flags):
        calls.append(("pos", x, y, flags))
        width = rect["now"][2] - rect["now"][0]
        rect["now"] = (x, y, x + width, rect["now"][3])

    monkeypatch.setattr(w, "GetWindowLong", lambda hwnd, index: style["ex"])
    monkeypatch.setattr(w, "SetWindowLong", set_long)
    monkeypatch.setattr(w, "SetLayeredWindowAttributes",
                        lambda hwnd, key, alpha, flags: calls.append(("alpha", alpha)))
    monkeypatch.setattr(w, "GetWindowPlacement",
                        lambda hwnd: (0, 2, (-1, -1), (-1, -1), (0, 0, 1138, 672)))
    monkeypatch.setattr(w, "SetWindowPlacement",
                        lambda hwnd, p: calls.append(("placement", p[1])))
    monkeypatch.setattr(w, "GetWindowRect", lambda hwnd: rect["now"])
    monkeypatch.setattr(w, "SetWindowPos", set_pos)
    monkeypatch.setattr(w, "ShowWindow", lambda hwnd, cmd: calls.append(("show", cmd)))
    monkeypatch.setattr(parking.win32api, "GetSystemMetrics", lambda index: 0)
    return calls, style


def test_park_opens_the_window_invisibly_and_moves_it_past_every_monitor(win32):
    calls, style = win32
    c = parking.win32con

    home = parking.park(0x30570)

    assert home == (-8, 17)
    kinds = [call[0] for call in calls]
    # Invisible before it is opened, visible again only once it is outside.
    assert kinds == ["style", "alpha", "placement", "pos", "style"]
    assert ("placement", c.SW_SHOWNOACTIVATE) in calls
    _, x, _, flags = calls[3]
    # One pixel of its invisible border on screen: nothing shows, and the
    # taskbar still answers a click on its button.
    assert x + 1138 == parking.PARK_OVERLAP
    assert flags & c.SWP_NOACTIVATE
    assert style["ex"] == 0x100, "left the game layered"


def test_the_game_in_front_is_its_owned_popup_as_often_as_not(monkeypatch):
    """The taskbar activates the game's title-bar popup, not the game window
    (WinEvent trace, 2026-12-06); the click must still count as the game."""
    owners = {0x3056E: 0x30570, 0x30570: 0}
    monkeypatch.setattr(parking.win32gui, "GetForegroundWindow", lambda: 0x3056E)
    monkeypatch.setattr(parking.win32gui, "GetWindow",
                        lambda hwnd, cmd: owners.get(hwnd, 0))

    assert parking.foreground_window() == 0x30570


def test_an_owner_cycle_does_not_hang(monkeypatch):
    monkeypatch.setattr(parking.win32gui, "GetForegroundWindow", lambda: 1)
    monkeypatch.setattr(parking.win32gui, "GetWindow", lambda hwnd, cmd: 3 - hwnd)

    assert parking.foreground_window() in (1, 2)


@pytest.mark.parametrize("right, parked", [(1, True), (0, True), (2, False), (1130, False)])
def test_where_a_parked_window_sits(monkeypatch, right, parked):
    monkeypatch.setattr(parking.win32gui, "GetWindowRect",
                        lambda hwnd: (right - 1138, 17, right, 689))
    monkeypatch.setattr(parking.win32api, "GetSystemMetrics", lambda index: 0)

    assert parking.is_offscreen(0x30570) is parked


def test_park_reports_failure_rather_than_raising(win32, monkeypatch):
    def boom(hwnd, p):
        raise OSError("access denied")

    monkeypatch.setattr(parking.win32gui, "SetWindowPlacement", boom)

    assert parking.park(0x30570) is None


def test_going_home_minimised_never_takes_the_focus(win32):
    calls, style = win32
    c = parking.win32con

    parking.unpark(0x30570, (-8, 17), minimise=True)

    assert ("show", c.SW_SHOWMINNOACTIVE) in calls
    assert [call[:3] for call in calls if call[0] == "pos"] == [("pos", -8, 17)]
    assert style["ex"] == 0x100


def test_show_home_restores_invisibly_then_brings_it_forward(win32, monkeypatch):
    calls, style = win32
    c = parking.win32con
    monkeypatch.setattr(parking.win32gui, "SetForegroundWindow",
                        lambda hwnd: calls.append(("front",)))

    parking.show_home(0x30570, (-8, 17))

    kinds = [call[0] for call in calls]
    assert kinds == ["style", "alpha", "show", "pos", "style", "front"]
    assert ("show", c.SW_RESTORE) in calls
    assert calls[3][1:3] == (-8, 17)
    assert style["ex"] == 0x100


def test_going_home_shown_only_moves_it(win32):
    calls, _ = win32

    parking.unpark(0x30570, (-8, 17), minimise=False)

    assert [call[0] for call in calls] == ["pos"]


# ── the dashboard ───────────────────────────────────────────────────────────


def test_start_parks_a_minimised_window_instead_of_raising_it(dashboard, monkeypatch):
    from auto import session as session_module

    raised = []
    monkeypatch.setattr(session_module, "is_minimised", lambda hwnd: True)
    monkeypatch.setattr(parking, "park", lambda hwnd: (7, 8))
    monkeypatch.setattr(session_module, "open_if_minimised",
                        lambda hwnd, timeout=None: raised.append(hwnd) or True)

    session = dashboard._manager.sessions[0]
    dashboard._manager.start(session.hwnd)
    dashboard._parking.tick()

    assert raised == [], "pulled a minimised game to the front"
    assert dashboard._parking.parked == {session.hwnd: (7, 8)}


def test_closing_the_app_brings_parked_windows_home(dashboard, monkeypatch):
    released = []
    dashboard._parking.adopt(101, (1, 2))
    monkeypatch.setattr(parking, "unpark",
                        lambda hwnd, home, minimise: released.append((hwnd, minimise)))

    dashboard._parking.release_all()

    assert released == [(101, True)]
    assert dashboard._settings.value("parked_windows") is None


def test_parked_windows_are_written_down_for_crash_recovery(dashboard):
    dashboard._parking.adopt(101, (-8, 17))

    assert parking.decode(dashboard._settings.value("parked_windows")) == {101: (-8, 17)}
