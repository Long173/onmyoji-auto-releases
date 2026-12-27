"""English coverage: every string a user reads has an English entry.

The app is written in Vietnamese and translated on the way to the screen by
``i18n.tr``. A string without an entry does not fail loudly — it just shows up
in Vietnamese in the English app — so these tests are the only thing that
notices. They read the source rather than run it, the same way ``tr`` would see
it: the literal handed to ``tr``, and the text in the task registry.
"""
from __future__ import annotations

import ast
import pathlib
import re

import pytest

import contact
import i18n
import tasks
import theme
from i18n_en import EN

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCES = (ROOT / "src", ROOT / "android" / "app" / "src" / "main" / "python")

VIETNAMESE_LETTER = re.compile(
    "[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]",
    re.IGNORECASE,
)
PLACEHOLDER = re.compile(r"%[-+ 0#]*\d*(?:\.\d+)?[sdgf%]")

# Text in these is translated where it is shown, not where it is written: the
# registry and theme are imported before the language is chosen, and contact
# also feeds the GitHub release body, which stays Vietnamese. The wiki is
# switched off and stays Vietnamese.
TRANSLATED_AT_USE = {"tasks.py", "theme.py", "contact.py", "i18n.py", "i18n_en.py",
                     "features.py"}

# Vietnamese kept on purpose because it is stored, and translated where shown.
STORED = {("adb.py", "Giả lập"),
          # On the welcome screen in both languages at once.
          ("welcome.py", "Ngôn ngữ / Language"),
          # Settings values; the chips show tr(answer).
          ("welcome.py", "Từ chối"), ("welcome.py", "Chấp nhận")}


def _python_files():
    for root in SOURCES:
        for path in sorted(root.rglob("*.py")):
            if "wiki" in path.parts or path.name.startswith("wiki"):
                continue
            yield path


def _tree(path):
    return ast.parse(path.read_text(encoding="utf-8-sig"))


def _call_name(call: ast.Call) -> str:
    func = call.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def _tr_literals():
    """(file, text) for every literal handed straight to ``tr``."""
    for path in _python_files():
        for node in ast.walk(_tree(path)):
            if (isinstance(node, ast.Call) and _call_name(node) == "tr" and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)):
                yield path.name, node.args[0].value


def _registry_texts():
    """Every registry string that reaches the screen through ``tr``."""
    def of_field(field):
        yield from (field.label, field.special, field.suffix)
        yield from (o for o in field.options if isinstance(o, str))

    for field in tasks.APP_FIELDS:
        yield from of_field(field)
    yield from tasks.APP_FIELD_NOTES.values()
    from conftest import PLACEHOLDER_TASK_ID

    for spec in tasks.TASKS:
        if spec.id == PLACEHOLDER_TASK_ID:
            continue  # the suite's own stand-in, added by conftest.unbuilt_task_id
        yield from (spec.name, spec.kicker, spec.summary, spec.progress_label, spec.todo)
        for field in spec.fields:
            yield from of_field(field)
    yield from (label for _colour, _border, label in theme.STATUS.values())
    yield from (theme.APP_SUBTITLE, contact.INTRO, contact.FREE_NOTICE,
                contact.LICENCE_NOTE)
    yield from (name for name, _value in contact.CONTACTS)


def _needs_entry(text) -> bool:
    return bool(text) and bool(VIETNAMESE_LETTER.search(text))


def test_every_literal_given_to_tr_has_an_english_entry():
    missing = sorted({"%s: %r" % (name, text) for name, text in _tr_literals()
                      if _needs_entry(text) and text not in EN})
    assert not missing, "No English for:\n" + "\n".join(missing)


def test_every_registry_text_has_an_english_entry():
    missing = sorted({text for text in _registry_texts()
                      if _needs_entry(text) and text not in EN})
    assert not missing, "No English for:\n" + "\n".join(missing)


def test_no_vietnamese_reaches_the_screen_without_tr():
    """A Vietnamese literal outside ``tr`` would stay Vietnamese in English.

    Docstrings, log lines and comparisons are not shown, so they may be in
    any language.
    """
    leaks = []
    for path in _python_files():
        if path.name in TRANSLATED_AT_USE:
            continue
        tree = _tree(path)
        allowed = set()
        for node in ast.walk(tree):
            body = getattr(node, "body", None)
            if (isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef,
                                  ast.ClassDef)) and body
                    and isinstance(body[0], ast.Expr)
                    and isinstance(body[0].value, ast.Constant)):
                allowed.add(id(body[0].value))
            logged = (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                      and getattr(node.func.value, "id", "") in ("logger", "log", "logging"))
            if (isinstance(node, ast.Call) and _call_name(node) == "tr") or logged \
                    or isinstance(node, ast.Compare):
                allowed.update(id(inner) for inner in ast.walk(node))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                    and id(node) not in allowed and VIETNAMESE_LETTER.search(node.value)
                    and (path.name, node.value) not in STORED):
                leaks.append("%s:%d %r" % (path.name, node.lineno, node.value[:60]))
    assert not leaks, "Vietnamese outside tr():\n" + "\n".join(leaks)


@pytest.mark.parametrize("vietnamese", sorted(EN))
def test_english_keeps_the_placeholders(vietnamese):
    english = EN[vietnamese]
    assert sorted(PLACEHOLDER.findall(english)) == sorted(PLACEHOLDER.findall(vietnamese))


def test_english_has_no_vietnamese_left_in_it():
    left = [text for text in EN.values()
            if VIETNAMESE_LETTER.search(text) and text != i18n.OPTIONS[i18n.VIETNAMESE]]
    assert not left


def test_tr_translates_only_in_english():
    try:
        i18n.set_language(i18n.ENGLISH)
        assert i18n.tr("Bắt đầu") == "Start"
        assert i18n.tr("not in the table") == "not in the table"
        i18n.set_language(i18n.VIETNAMESE)
        assert i18n.tr("Bắt đầu") == "Bắt đầu"
    finally:
        i18n.set_language(i18n.VIETNAMESE)


def test_choose_reads_the_stored_option_and_falls_back_to_the_system(monkeypatch):
    try:
        assert i18n.choose("English") == i18n.ENGLISH
        assert i18n.choose("Tiếng Việt") == i18n.VIETNAMESE
        monkeypatch.setattr(i18n, "system_language", lambda: i18n.ENGLISH)
        assert i18n.choose(None) == i18n.ENGLISH
        assert i18n.choose("garbage") == i18n.ENGLISH
    finally:
        i18n.set_language(i18n.VIETNAMESE)


def test_language_is_an_app_setting_offering_both_languages():
    field = next(f for f in tasks.APP_FIELDS if f.key == "language")
    assert set(field.options) == set(i18n.OPTIONS.values())
    assert field.default in field.options
    assert "language" in tasks.APP_FIELD_NOTES


def test_first_launch_follows_the_system_but_an_old_install_stays_vietnamese(
        isolated_settings, monkeypatch):
    import app
    import app_settings

    monkeypatch.setattr(i18n, "system_language", lambda: i18n.ENGLISH)
    try:
        app._choose_language()
        assert i18n.language() == i18n.ENGLISH
        assert app_settings.open_store().value("language") == "English"

        store = app_settings.open_store()
        store.remove("language")
        store.setValue("text_size", "100%")
        store.sync()
        app._choose_language()
        assert i18n.language() == i18n.VIETNAMESE
    finally:
        i18n.set_language(i18n.VIETNAMESE)


def test_dropdown_shows_english_but_stores_the_vietnamese_value(qt_app):
    from PyQt5 import QtWidgets
    from ui import fields as fields_module

    i18n.set_language(i18n.ENGLISH)
    try:
        spec = tasks.get("exploration")
        form = fields_module.FieldForm(spec.shared_fields, spec.defaults())
        emitted = []
        form.changed.connect(lambda key, value: emitted.append((key, value)))
        box = form.findChild(QtWidgets.QComboBox)
        assert box.currentText() == "Chapter 28"
        box.setCurrentIndex(13)
        assert emitted[-1] == ("chapter", "Chương 14")
    finally:
        i18n.set_language(i18n.VIETNAMESE)


def test_an_unknown_emulator_keeps_its_key_but_reads_in_english():
    """The title is the key a window's task is remembered by: switching language
    must not lose the task an emulator was given."""
    import adb
    from auto.session import GameSession as Session
    from auto.window_scanner import GameWindow

    assert adb.brand_of(r"C:\Program Files\Strange\emu.exe") == "Giả lập"
    session = Session(GameWindow(1, "Giả lập · 5555", 1600, 900, serial="x:5555"))
    try:
        i18n.set_language(i18n.ENGLISH)
        assert session.title == "Giả lập · 5555"
        assert session.shown_title == "Emulator · 5555"
        assert Session(GameWindow(2, "陰陽師Onmyoji", 1, 1)).shown_title == "陰陽師Onmyoji"
    finally:
        i18n.set_language(i18n.VIETNAMESE)
