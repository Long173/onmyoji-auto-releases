"""The welcome screen: once per installation, new or updated."""
from __future__ import annotations

import pathlib
import subprocess
import sys

import pytest
from PyQt5 import QtWidgets

import app_settings
import game_control
import i18n
import tasks
import theme
from ui import welcome


@pytest.fixture(autouse=True)
def globals_put_back():
    """These belong to modules, so a test must not leave them changed."""
    language = i18n.language()
    yield
    i18n.set_language(language)
    theme.set_text_scale(1.0)
    game_control.set_pause_while_hovering(True)


def press(page, text):
    """Press a button by its Vietnamese text, in the language on the page."""
    shown = i18n.EN.get(text, text) if page.language == i18n.ENGLISH else text
    next(b for b in page.findChildren(QtWidgets.QAbstractButton)
         if b.text() == shown and page._page.isAncestorOf(b)).click()


@pytest.fixture
def answers(qt_app, monkeypatch):
    """Runs the screen, pressing the given buttons instead of a person."""
    def run(*texts, close=False):
        def exec_(page):
            page.show()
            for text in texts:
                press(page, text)
            if close:
                page.close()
            return page.result()
        monkeypatch.setattr(welcome.Welcome, "exec_", exec_)
        store = app_settings.open_store()
        welcome.ask(store)
        return store
    return run


# --- Before the main window exists ------------------------------------------


def test_the_language_picked_rewrites_the_page_and_is_kept(answers):
    i18n.set_language(i18n.ENGLISH)
    store = answers("Tiếng Việt", "Vẫn bấm", "Bắt đầu")

    assert i18n.language() == i18n.VIETNAMESE, "the main window would be in English"
    assert store.value("language") == "Tiếng Việt"
    assert not tasks.as_bool(store.value("pause_while_hovering"))
    assert welcome.seen(store)


def test_changing_language_or_size_keeps_the_answers_already_picked(answers):
    store = answers("Vẫn bấm", "Chấp nhận", "English", "125%", "Bắt đầu")

    assert store.value("language") == "English"
    assert store.value("text_size") == "125%"
    assert store.value("wanted_invite") == tasks.ACCEPT
    assert not tasks.as_bool(store.value("pause_while_hovering"))


def test_a_new_installation_gets_the_defaults(answers):
    store = answers("Bắt đầu")

    assert store.value("wanted_invite") == tasks.REFUSE
    assert store.value("text_size") == "100%"
    assert tasks.as_bool(store.value("pause_while_hovering"))


@pytest.mark.parametrize("hovering", [False, "false"])
def test_an_updated_installation_keeps_what_it_uses_unless_changed(answers, hovering):
    before = {"language": "English", "text_size": "110%",
              "wanted_invite": tasks.ACCEPT}
    store = app_settings.open_store()
    for key, value in before.items():
        store.setValue(key, value)
    store.setValue("pause_while_hovering", hovering)
    assert not welcome.seen(store), "an update would never show it"

    answers("Bắt đầu")

    assert {key: store.value(key) for key in before} == before
    assert not tasks.as_bool(store.value("pause_while_hovering"))
    assert welcome.seen(store)


def test_closing_it_keeps_only_what_was_on_screen(answers):
    i18n.set_language(i18n.ENGLISH)
    store = answers("Tiếng Việt", "Vẫn bấm", "Chấp nhận", close=True)

    assert store.value("language") == "Tiếng Việt"
    assert store.value("pause_while_hovering") is None
    assert store.value("wanted_invite") is None
    assert welcome.seen(store), "closed on purpose, and it would come back"


def test_seen_survives_the_registry_turning_it_into_text():
    store = app_settings.open_store()
    store.setValue(welcome.SEEN_KEY, "true")
    assert welcome.seen(store)
    store.setValue(welcome.SEEN_KEY, "false")
    assert not welcome.seen(store)


@pytest.mark.parametrize("key, options", [
    ("wanted_invite", welcome.INVITE_ANSWERS), ("text_size", welcome.TEXT_SIZES)])
def test_the_choices_are_the_ones_in_settings(key, options):
    field = next(f for f in tasks.APP_FIELDS if f.key == key)
    assert options == field.options and options[0] == field.default


def test_every_text_size_fits_the_screen_and_the_button_is_reachable(qt_app):
    page = welcome.Welcome({})
    page.show()
    room = page.screen().availableGeometry().height()
    for size in welcome.TEXT_SIZES:
        press(page, size)
        qt_app.processEvents()
        body = page._page
        assert page.height() <= room
        assert body.width() <= page.width(), "%s: cut at the side" % size
        assert body.height() == body.layout().heightForWidth(body.width()), (
            "%s: empty bands, or text cut short" % size)
        hidden = body.height() - page._scroll.viewport().height()
        assert page._scroll.verticalScrollBar().maximum() == max(0, hidden)
    page.close()


def test_it_loads_nothing_that_fixes_the_language():
    """Text is translated at import: the main window must come after the choice."""
    code = ("import sys; import ui.welcome, ui.app_icon, single_instance;"
            "print([m for m in ('ui.auto_window', 'tasks') if m in sys.modules])")
    source = pathlib.Path(welcome.__file__).parents[1]
    done = subprocess.run([sys.executable, "-c", code], cwd=source,
                          capture_output=True, text=True, check=True)
    assert done.stdout.strip() == "[]"


# --- Started into the tray: the main window is already there ----------------


@pytest.fixture
def updated(dashboard):
    """The dashboard of somebody who has not had the screen yet."""
    dashboard._settings.remove(welcome.SEEN_KEY)
    return dashboard


def test_opening_the_window_from_the_tray_shows_it_once(updated):
    updated._welcome_once()
    page = updated._welcome
    assert page is not None and page.isVisible()
    updated._welcome_once()
    assert updated._welcome is page, "two of them"

    press(page, "Bắt đầu")

    assert updated._welcome is None and welcome.seen(updated._settings)
    updated._welcome_once()
    assert updated._welcome is None, "shown a second time"


def test_the_answers_apply_at_once(updated):
    updated._welcome_once()
    for text in ("Vẫn bấm", "Chấp nhận", "125%", "Bắt đầu"):
        press(updated._welcome, text)

    config = updated._manager.app_config
    assert not tasks.as_bool(config["pause_while_hovering"])
    assert not game_control._pause_while_hovering
    assert config["wanted_invite"] == tasks.ACCEPT
    assert theme.text_scale() == 1.25


def test_the_window_behind_keeps_its_language_until_a_restart(updated, quiet_dialogs):
    updated._manager.set_app_option("language", "Tiếng Việt")
    updated._welcome_once()
    press(updated._welcome, "English")
    assert i18n.language() == i18n.VIETNAMESE, "half the window would turn English"

    press(updated._welcome, "Bắt đầu")
    assert i18n.language() == i18n.VIETNAMESE
    assert updated._settings.value("language") == "English"


def test_it_waits_until_the_window_is_on_screen(updated):
    updated.hide()
    updated._welcome_once()

    assert updated._welcome is None and not welcome.seen(updated._settings)


def test_showing_the_window_is_what_brings_it_up(updated, monkeypatch):
    from ui import auto_window

    asked = []
    monkeypatch.setattr(auto_window.QtCore.QTimer, "singleShot",
                        staticmethod(lambda ms, call: asked.append(call)))
    updated.hide()
    updated.show()

    assert updated._welcome_once in asked
