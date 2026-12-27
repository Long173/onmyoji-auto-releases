"""Shared test setup: import path, and the Qt fixtures the UI tests need."""
from __future__ import annotations

import importlib
import os
import sys
import threading
from pathlib import Path

import pytest

SOURCE_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(SOURCE_DIR))

# Must be set before Qt picks a platform plugin, so the UI tests run headless.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5 import QtCore  # noqa: E402 - after the platform is chosen


@pytest.fixture(autouse=True)
def no_real_emulators(monkeypatch):
    """Keep every test away from whatever emulator this machine has open.

    A window scan also asks ADB for emulators. On a machine with BlueStacks
    running, the scanner tests found it and counted it as a game window — and a
    test that went further could have tapped a real game. Tests of emulator
    support build their own fake adb (see test_emulator.py).
    """
    from auto import window_scanner

    monkeypatch.setattr(window_scanner, "scan_emulators", lambda: [])


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    """Give every test its own empty settings store.

    The dashboard remembers each window's task queue in QSettings, which on
    Windows means the registry. Without this a test run rewrites the real
    user's settings — and, because the store outlives a single test, one test's
    saved queue decides what the next one starts with.
    """
    import app_settings

    def open_store(scope=app_settings.theme.SETTINGS_SCOPE):
        return QtCore.QSettings(
            str(tmp_path / ("settings-%s.ini" % scope)), QtCore.QSettings.IniFormat
        )

    monkeypatch.setattr(app_settings, "open_store", open_store)
    # Yielded so a test can reopen it: QSettings hands unsynced writes straight
    # back from its own cache, so reading through the same object proves
    # nothing about what a later launch would actually see.
    yield tmp_path / ("settings-%s.ini" % app_settings.theme.SETTINGS_SCOPE)


# Where the startup entry goes during a test run.
# One per process: test files run side by side, and each deletes its own after.
STARTUP_SCRATCH_KEY = r"Software\OnmyojiToolTests\Run" + str(os.getpid())


@pytest.fixture(autouse=True)
def stall_shots(tmp_path, monkeypatch):
    """Where a stuck run saves its picture, kept out of the real logs folder."""
    import stall

    folder = tmp_path / "ket"
    monkeypatch.setattr(stall, "SHOT_DIR", folder)
    return folder


@pytest.fixture(autouse=True)
def no_real_startup_entry(tmp_path, monkeypatch):
    """Keep every test off the real "start with Windows" entry.

    The main window repairs that entry whenever it points at another copy of
    the app — so every test that builds a dashboard rewrote the real Run key to
    the checkout the tests ran from. From the usual checkout that rewrote it to
    itself and nobody could see it. Run once from a scratch worktree, it pointed
    the developer's sign-in at that worktree, and the machine started the tool
    from a temporary folder for days.

    test_autostart.py redirects the same things for its own tests; this does it
    for all the others, which is where the leak was.
    """
    import autostart

    folder = tmp_path / "startup-scratch"
    folder.mkdir()
    monkeypatch.setattr(autostart, "RUN_KEY", STARTUP_SCRATCH_KEY)
    monkeypatch.setattr(autostart, "VALUE_NAME", "OnmyojiToolTest")
    monkeypatch.setattr(autostart, "startup_dir", lambda: folder)
    yield
    try:
        import winreg
    except ImportError:  # not Windows: nothing was written
        return
    for key in (STARTUP_SCRATCH_KEY, r"Software\OnmyojiToolTests"):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
        except OSError:
            pass


@pytest.fixture(scope="session")
def qt_app():
    """One QApplication for the whole run — Qt allows only one."""
    QtWidgets = pytest.importorskip("PyQt5.QtWidgets")
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    yield app


# One entry per task that has a `build` in the registry, keyed by its task id:
#   task id -> (module, worker class)
# The dashboard fixture swaps each worker for SpyWorker. Keyed by id rather
# than by module so the guard test can compare the two sets exactly.
STUBBED_WORKERS = {
    "realm_raid": ("realm_raid", "RealmRaidWorker"),
    "souls": ("souls_dungeon", "SoulsDungeonWorker"),
    "beans": ("demon_parade", "DemonParadeWorker"),
    "event": ("event_clicker", "EventClickerWorker"),
    "exploration": ("exploration", "ExplorationWorker"),
    "duel": ("duel", "DuelWorker"),
    "area_boss": ("area_boss", "AreaBossWorker"),
    "bondling": ("bondling", "BondlingWorker"),
    "secret_zone": ("secret_zone", "SecretZoneWorker"),
    "demon_duel": ("demon_duel", "DemonDuelWorker"),
}


def bare_control(hwnd: int = 1, client=(1136, 640)):
    """A GameControl with no window behind it, for tests that stub the capture.

    One factory rather than a copy per test file. Three files were each
    hand-mirroring the constructor, so adding one field to it broke all three at
    once — for a reason that had nothing to do with what they were testing.
    Anything added to ``GameControl.__init__`` belongs here too.
    """
    from game_control import GameControl

    made = GameControl.__new__(GameControl)
    made.hwnd = hwnd
    made.client_width, made.client_height = client
    made.window_width, made.window_height = client
    made._frame_cache = {}
    made._scaled_cache = {}
    made._templates = {}
    made._caching = False
    made._last_frame = None
    made._dc_ready = False
    made._printwindow_failed = False
    return made


PLACEHOLDER_TASK_ID = "_unbuilt_placeholder"


def unbuilt_task_id() -> str:
    """A task the registry declares but does not build.

    Several tests need one to check that the UI refuses to start it. Taken from
    the registry rather than named outright: it used to be spelled "beans", and
    implementing that task turned seven tests red at once for no reason other
    than the stand-in having grown up.

    Every shipped task is implemented now — "Nhiệm vụ truy nã" was the last
    unbuilt one and has been dropped — so this installs its own. The app still
    renders an unbuilt task's "CHƯA CÀI ĐẶT" page, and that path should be
    watched by something: this used to ``pytest.skip``, which would have quietly
    stood ten UI tests down the moment the placeholder left the registry.
    """
    import tasks

    for spec in tasks.TASKS:
        if spec.build is None:
            return spec.id
    spec = tasks.TaskSpec(
        id=PLACEHOLDER_TASK_ID,
        name="Chưa cài đặt",
        kicker="Tác vụ · chỗ giữ chỗ của test",
        summary="Không có trong bản chạy thật; dựng ở đây để kiểm màn của một "
                "tác vụ chưa cài đặt.",
        # It counts, because two tests use this task to check that removing the
        # raid's counter did not remove the counter machinery.
        progress_label="lần đã chạy",
        todo="Chỗ giữ chỗ do bộ test dựng lên, không phải việc đang chờ làm.",
    )
    tasks.TASKS = tasks.TASKS + (spec,)
    tasks.BY_ID[spec.id] = spec
    return spec.id


class SpyWorker(threading.Thread):
    """Stands in for a task worker: runs until asked to stop, records that."""

    live: list = []

    def __init__(self, **kwargs):
        super().__init__(name="SpyWorker", daemon=True)
        self.kwargs = kwargs
        self.progress = 0
        self.elapsed_seconds = 0.0
        self.is_paused = False
        self.stop_called = False
        self._halt = threading.Event()
        SpyWorker.live.append(self)

    def run(self):
        while not self._halt.is_set():
            self._halt.wait(0.02)

    def stop(self):
        self.stop_called = True
        self._halt.set()

    def pause(self):
        self.is_paused = True

    def resume(self):
        self.is_paused = False

    def latest_frame(self):
        return None


class FakeControl:
    """Stands in for GameControl in the UI tests.

    Its surface has to keep up with the real one. When
    ``client_is_measurable`` was added and not mirrored here, reading it raised
    AttributeError inside ``GameSession.start``; the manager collected that as
    a per-window error, the dashboard answered with a modal QMessageBox, and an
    offscreen modal took the whole run down with an access violation. The
    symptom was three files away from the change.
    """

    client = ""

    def __init__(self, hwnd):
        self.client_width, self.client_height = 1122, 633
        self.closed = False

    @property
    def client_is_measurable(self):
        return self.client_width > 0 and self.client_height > 0

    def describe(self):
        return "fake control"

    def refresh_metrics(self):
        pass

    def full_shot(self):
        return None

    def preview(self):
        return self.full_shot()

    def close(self):
        self.closed = True


@pytest.fixture
def wiki_on(monkeypatch):
    """Turn the switched-off encyclopaedia back on, for the tests of it.

    Listed before ``dashboard`` in a test's arguments, so the switch is set by
    the time the sidebar is built. The wiki is off in the shipped app (see
    features.WIKI), but its tests stay: turning it back on should find it
    working, not find out it rotted while nobody looked.
    """
    import features

    monkeypatch.setattr(features, "WIKI", True)


# A per-window setting for the tests of that machinery. The only real one was the
# souls room role, and it went when the loop learned to tell leader from member
# by the Fight button itself — but the seam stays, so a task that needs a value
# per window can declare one, and these keep it honest.
SIDE_LEFT, SIDE_RIGHT = "Trái", "Phải"


@pytest.fixture
def per_window_field(monkeypatch):
    """The souls task, given a per-window setting called "side".

    Request it *before* ``dashboard``: the window builds its pages from the
    registry when it is created.
    """
    import dataclasses

    import tasks

    side = tasks.Field("side", tasks.SEGMENTED, "Bên", (SIDE_LEFT, SIDE_RIGHT),
                       SIDE_LEFT, per_window=True)
    patched = dataclasses.replace(tasks.BY_ID["souls"],
                                  fields=(side,) + tasks.BY_ID["souls"].fields)
    monkeypatch.setitem(tasks.BY_ID, "souls", patched)
    monkeypatch.setattr(tasks, "TASKS", tuple(
        patched if spec.id == "souls" else spec for spec in tasks.TASKS))
    return patched


@pytest.fixture
def dashboard(qt_app, monkeypatch):
    """An AutoWindow wired to fake game windows and fake workers."""
    import realm_raid
    import auto.manager as manager_module
    from auto import session as session_module
    from auto.window_scanner import GameWindow

    SpyWorker.live = []

    monkeypatch.setattr(session_module, "GameControl", FakeControl)
    monkeypatch.setattr(session_module, "is_alive", lambda hwnd: True)
    # The other half of the same claim. These hwnds are invented, so the real
    # IsWindow says every one of them has been destroyed — and the dashboard's
    # tick would drop all of them before a test could look.
    monkeypatch.setattr(manager_module.window_scanner, "is_gone",
                        lambda hwnd: False)
    monkeypatch.setattr(realm_raid, "resize_game_window", lambda hwnd: None)
    # Same reason as `is_alive` above: these hwnds are invented, so the real
    # ShowWindow and GetClientRect answer "Invalid window handle" and take the
    # start path down with them.
    monkeypatch.setattr(session_module, "open_if_minimised",
                        lambda hwnd, timeout=None: True)
    # The dashboard parks minimised running windows on a timer; on invented
    # hwnds nothing is minimised, and nothing real may ever be moved.
    from auto import parking as parking_module
    monkeypatch.setattr(session_module, "is_minimised", lambda hwnd: False)
    monkeypatch.setattr(parking_module.window_scanner, "is_minimised",
                        lambda hwnd: False)
    monkeypatch.setattr(parking_module, "park", lambda hwnd: None)
    monkeypatch.setattr(parking_module, "unpark",
                        lambda hwnd, home, minimise: None)
    monkeypatch.setattr(parking_module, "is_offscreen", lambda hwnd: False)
    monkeypatch.setattr(parking_module, "show_home", lambda hwnd, home: None)
    monkeypatch.setattr(parking_module, "foreground_window", lambda: 0)

    # Every implemented task, not just the raid. A real worker here captures a
    # window that is not there, fails, and calls back into Qt from its own
    # thread — which on Windows is an access violation that takes the whole
    # test run down, not a failure with a message. `test_every_implemented_task
    # _is_stubbed_for_the_ui_tests` keeps this list honest.
    for module_name, class_name in STUBBED_WORKERS.values():
        module = importlib.import_module(module_name)
        monkeypatch.setattr(module, class_name, SpyWorker)

    monkeypatch.setattr(
        manager_module.window_scanner,
        "scan",
        lambda patterns=None: [
            GameWindow(101, "陰陽師Onmyoji", 1122, 633),
            GameWindow(102, "陰陽師Onmyoji — acc 2", 1122, 633),
        ],
    )

    import app_settings
    from ui import welcome
    from ui.auto_window import AutoWindow

    # The welcome screen would sit over whatever the test is about;
    # test_welcome.py clears this to see it.
    app_settings.open_store().setValue(welcome.SEEN_KEY, True)
    window = AutoWindow()
    # Shown so isVisible() actually reflects whether a close was vetoed.
    window.show()
    # The refresh timer would keep polling the fake windows during the test.
    window._timer.stop()
    # Worker callbacks are marshalled through signals; a direct connection keeps
    # them synchronous so a test does not need to spin the event loop.
    window.sessionFinished.disconnect()
    window.sessionFailed.disconnect()
    window.sessionFinished.connect(
        window._on_session_finished, QtCore.Qt.DirectConnection
    )
    window.sessionFailed.connect(
        window._on_session_failed, QtCore.Qt.DirectConnection
    )
    # Closing with workers running raises a modal; answer it without a display.
    # Individual tests override this to exercise the prompt itself.
    monkeypatch.setattr(window, "_confirm_exit", lambda running: True)
    window._on_scan()
    yield window
    # Dong that. `close_to_tray` mac dinh la True, nen close() thuong chi an cua
    # so xuong khay: closeEvent thoat som va khong thao gi ca. Moi dashboard vi
    # the de lai mot native event filter tren QApplication dung chung, va sau
    # vai chuc test thi Qt duyet danh sach do di vao vung nho da giai phong.
    window._force_close = True
    window.close()


@pytest.fixture
def instant_background(monkeypatch):
    """Answer every :class:`ui.background.Busy` call on the spot.

    A test seam, not a shortcut: the thread is tested where it lives, and a
    widget test that waits on one goes flaky on a slow machine. Requested by
    name rather than autouse, so a test that wants the real thread still gets
    it.
    """
    from ui.background import Busy

    def run(self, call, on_done, on_failed):
        try:
            result = call()
        except Exception as exc:  # noqa: BLE001 - mirrors CallWorker
            on_failed(str(exc))
            return
        on_done(result)

    monkeypatch.setattr(Busy, "run", run)
    monkeypatch.setattr(Busy, "wait", lambda self, ms=3000: None)


@pytest.fixture
def quiet_dialogs(monkeypatch):
    """Answer modal message boxes instead of blocking on them.

    Returns the list of (title, text) pairs that were raised, so a test can
    check that something *was* asked. Questions answer Yes; override in the test
    when refusing is the point.
    """
    from PyQt5 import QtWidgets

    raised = []

    def record(answer):
        def show(parent, title, text, *args, **kwargs):
            raised.append((title, text))
            return answer
        return staticmethod(show)

    monkeypatch.setattr(QtWidgets.QMessageBox, "information",
                        record(QtWidgets.QMessageBox.Ok))
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning",
                        record(QtWidgets.QMessageBox.Ok))
    monkeypatch.setattr(QtWidgets.QMessageBox, "critical",
                        record(QtWidgets.QMessageBox.Ok))
    monkeypatch.setattr(QtWidgets.QMessageBox, "question",
                        record(QtWidgets.QMessageBox.Yes))
    return raised
