"""Finishing a run notifies Windows instead of opening a dialog.

A modal is the wrong shape for an unattended bot: it sits in front of
everything until clicked, and a second window finishing behind it stacks
another one. Notifications go to the Windows notification centre, so they are
still there when the user comes back.
"""
from __future__ import annotations

import pytest

QtWidgets = pytest.importorskip("PyQt5.QtWidgets")

from ui import notifications  # noqa: E402

# The icon itself is covered by test_app_icon.py.

# ── routing ─────────────────────────────────────────────────────────────────


class RecordingTray:
    def __init__(self):
        self.messages = []
        self.hidden = False

    def showMessage(self, title, body, kind, msecs):
        self.messages.append((title, body, kind))

    def setToolTip(self, text):
        pass

    def show(self):
        pass

    def hide(self):
        self.hidden = True


@pytest.fixture
def notifier(qt_app, monkeypatch):
    """A Notifier whose tray is replaced by a recorder."""
    made = notifications.Notifier()
    tray = RecordingTray()
    made._tray = tray
    monkeypatch.setattr(
        QtWidgets.QSystemTrayIcon, "supportsMessages", staticmethod(lambda: True)
    )
    return made, tray


def test_a_notification_goes_to_the_tray(notifier):
    made, tray = notifier
    made.notify("Xong", "Đã hoàn thành 27 trận.")

    assert tray.messages == [("Xong", "Đã hoàn thành 27 trận.", notifications.INFO)]


def test_errors_are_flagged_as_critical(notifier):
    made, tray = notifier
    made.notify("Lỗi", "Mất cửa sổ", notifications.CRITICAL)

    assert tray.messages[0][2] == notifications.CRITICAL


def test_without_a_tray_it_falls_back_to_a_dialog(qt_app, monkeypatch):
    """Better an intrusive dialog than a notice that vanishes."""
    monkeypatch.setattr(
        QtWidgets.QSystemTrayIcon,
        "isSystemTrayAvailable",
        staticmethod(lambda: False),
    )
    shown = []
    monkeypatch.setattr(
        QtWidgets.QMessageBox,
        "information",
        staticmethod(lambda parent, title, body: shown.append((title, body))),
    )

    made = notifications.Notifier()
    assert not made.available
    made.notify("Xong", "Đã hoàn thành 27 trận.")

    assert shown == [("Xong", "Đã hoàn thành 27 trận.")]


def test_closing_hides_the_tray_icon(notifier):
    made, tray = notifier
    made.close()
    assert tray.hidden


# ── what the dashboard actually does ────────────────────────────────────────


@pytest.fixture
def captured(dashboard, monkeypatch):
    """Records notifications, and fails the test if a dialog is opened."""
    sent = []
    monkeypatch.setattr(
        dashboard._notifier, "notify",
        lambda title, body, kind=notifications.INFO: sent.append((title, body, kind)),
    )
    for name in ("information", "critical", "warning"):
        monkeypatch.setattr(
            QtWidgets.QMessageBox, name,
            staticmethod(lambda *a, **k: pytest.fail("a dialog was opened: %s" % name)),
        )
    return dashboard, sent


def test_finishing_notifies_instead_of_opening_a_dialog(captured):
    dashboard, sent = captured
    dashboard._manager.set_app_option("notify_on_finish", True)

    dashboard._on_session_finished("Hết vé phá kết giới.", 101)

    assert len(sent) == 1
    title, body, kind = sent[0]
    assert "hoàn thành" in title
    assert "Hết vé" in body, "the worker's own message was not passed through"
    assert kind == notifications.INFO


def test_the_toggle_still_gates_the_finish_notice(captured):
    dashboard, sent = captured
    dashboard._manager.set_app_option("notify_on_finish", False)

    dashboard._on_session_finished("Hết vé.", 101)

    assert sent == [], "it notified even though the toggle is off"


def test_souls_reaching_its_chosen_count_always_notifies(captured):
    """Somebody who sets "Dừng sau 50" and walks away needs to hear it is done,
    toggle or not. Souls only ever finishes by reaching that count; Stop is
    not a finish, so this never fires on a run the user ended themselves."""
    dashboard, sent = captured
    dashboard._manager.set_app_option("notify_on_finish", False)
    dashboard._manager.select(101, "souls")

    dashboard._on_session_finished("Xong 50 trận phụ bản ngự hồn.", 101)

    assert len(sent) == 1, "souls finished its battles without a notification"
    title, body, kind = sent[0]
    assert "hoàn thành" in title
    assert "50 trận" in body
    assert kind == notifications.INFO


def _souls_on_both_windows(dashboard):
    dashboard._manager.set_app_option("notify_on_finish", False)
    for hwnd in (101, 102):
        dashboard._manager.select(hwnd, "souls")
        dashboard._manager.start(hwnd)


def test_two_souls_windows_finishing_together_send_one_notification(captured):
    """A co-op party is two windows finishing seconds apart (19:37:23 and
    19:37:25 live); that is one run to whoever is waiting, so one toast."""
    dashboard, sent = captured
    _souls_on_both_windows(dashboard)

    dashboard._on_session_finished("Xong 50 trận phụ bản ngự hồn.", 101)
    assert sent == [], "announced while the other window was still playing"

    dashboard._on_session_finished("Xong 50 trận phụ bản ngự hồn.", 102)
    assert len(sent) == 1
    assert "50 trận" in sent[0][1] and "2 cửa sổ" in sent[0][1]


def test_a_late_duplicate_finish_is_not_announced_again(captured):
    """If the second window's finish arrives after the first was already
    announced (its worker gone before its callback landed), stay quiet."""
    dashboard, sent = captured
    _souls_on_both_windows(dashboard)
    dashboard._manager.get(102).status = "idle"   # as sync_status leaves it

    dashboard._on_session_finished("Xong 50 trận phụ bản ngự hồn.", 101)
    dashboard._on_session_finished("Xong 50 trận phụ bản ngự hồn.", 102)

    assert len(sent) == 1, "one co-op run announced twice"


def test_a_window_stopped_by_hand_does_not_hold_the_notification_back(captured):
    dashboard, sent = captured
    _souls_on_both_windows(dashboard)
    dashboard._manager.stop(102)

    dashboard._on_session_finished("Xong 50 trận phụ bản ngự hồn.", 101)

    assert len(sent) == 1
    assert "cửa sổ" not in sent[0][1], "a single finished window was counted as several"


def test_a_waiting_announcement_goes_out_when_the_other_window_stops(captured):
    """One window done, the other still "playing" — stuck, say — and then
    stopped by hand. The finished one must still be announced."""
    dashboard, sent = captured
    _souls_on_both_windows(dashboard)
    dashboard._on_session_finished("Xong 50 trận phụ bản ngự hồn.", 101)
    assert sent == []

    dashboard._manager.stop(102)
    dashboard._refresh()

    assert len(sent) == 1
    assert "50 trận" in sent[0][1]


def test_only_tasks_that_announce_their_finish_skip_the_toggle():
    import tasks

    announcing = {spec.id for spec in tasks.TASKS if spec.announces_finish}
    assert announcing == {"souls", "bondling"}


def test_a_finished_run_announces_once_and_stops(captured):
    """One task, one notification. An earlier version chained to the next task
    in a queue and sent a second "moving on" toast; there is no next task."""
    dashboard, sent = captured
    dashboard._manager.set_app_option("notify_on_finish", True)
    dashboard._manager.start(101)

    dashboard._on_session_finished("Hết vé.", 101)

    assert len(sent) == 1, "more than one notification for a single run"
    assert not dashboard._manager.get(101).is_running

def test_a_failure_notifies_as_critical(captured):
    dashboard, sent = captured

    dashboard._on_session_failed("Mất cửa sổ game", 101)

    assert len(sent) == 1
    title, body, kind = sent[0]
    assert "lỗi" in title
    assert "Mất cửa sổ game" in body
    assert kind == notifications.CRITICAL


def test_a_failure_still_marks_the_card(captured):
    """The toast is transient; the card must keep showing the error."""
    dashboard, _sent = captured

    dashboard._on_session_failed("Mất cửa sổ game", 101)

    session = dashboard._manager.get(101)
    assert session is not None
    assert session.status == "error"
    assert session.message == "Mất cửa sổ game"


def test_a_running_tasks_notice_reaches_the_tray_even_with_finish_notices_off(captured):
    """"Thua thì thông báo" is its own opt-in; it must not also need
    "Thông báo khi xong" switched on."""
    dashboard, sent = captured
    dashboard._manager.set_app_option("notify_on_finish", False)

    dashboard._on_session_notice("Thua một trận phá kết giới (lần 1 trong lượt chạy này).", 101)

    assert len(sent) == 1
    title, body, _kind = sent[0]
    assert "Thua" in body
    assert dashboard._manager.get(101).title in title
