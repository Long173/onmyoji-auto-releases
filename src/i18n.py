"""The app's two languages: Vietnamese, which the code is written in, and English.

Every string a user reads is written in Vietnamese in the source and goes
through :func:`tr` on its way to the screen. ``tr`` looks it up in
:data:`i18n_en.EN` when the language is English and returns it untouched
otherwise, so the Vietnamese build is exactly what it was before English
existed.

What is *stored* never goes through ``tr``. An option such as "Từ chối" is both
the value written to the settings and the text on its chip; the chip shows
``tr(option)`` and the setting keeps "Từ chối", so switching language never
changes what a saved setting means.

The language is chosen once per launch, before any window is built, and a
change applies at the next launch: module-level text is translated when its
module is imported. ``tests/test_i18n.py`` fails when a string reaches ``tr``
without an English entry, or when Vietnamese text reaches the screen without
going through ``tr`` at all.

Nothing here imports Qt: the Android build uses it as it is.
"""
from __future__ import annotations

import locale
import sys
from typing import Optional

from i18n_en import EN

VIETNAMESE = "vi"
ENGLISH = "en"

# The settings value for each language, written in that language so it can be
# read by whoever has to find it.
OPTIONS = {VIETNAMESE: "Tiếng Việt", ENGLISH: "English"}

# Windows' primary language id for Vietnamese (LANG_VIETNAMESE).
_WINDOWS_VIETNAMESE = 0x2A

_language = VIETNAMESE


def tr(text: str) -> str:
    """``text`` in the current language. Unknown text comes back as it is."""
    if _language == ENGLISH:
        return EN.get(text, text)
    return text


def language() -> str:
    return _language


def set_language(code: str) -> None:
    """Choose the language. Anything not known means Vietnamese."""
    global _language
    _language = ENGLISH if code == ENGLISH else VIETNAMESE


def code_for(option: Optional[str]) -> Optional[str]:
    """The language a stored setting names, or None when it names none."""
    for code, name in OPTIONS.items():
        if option == name:
            return code
    return None


def system_language() -> str:
    """Vietnamese on a Vietnamese system, English on any other.

    Windows is asked for its display language, which is what the user reads
    every day; the locale is only the fallback, since many people keep a
    Vietnamese region with an English Windows, or the other way round.
    """
    if sys.platform == "win32":
        try:
            import ctypes

            ui_language = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            return VIETNAMESE if ui_language & 0x3FF == _WINDOWS_VIETNAMESE else ENGLISH
        except (AttributeError, OSError):
            pass
    name = (locale.getlocale()[0] or "").lower()
    return VIETNAMESE if name.startswith(("vi", "vietnam")) else ENGLISH


def choose(option: Optional[str]) -> str:
    """Set the language from a stored setting, or the system's without one."""
    set_language(code_for(option) or system_language())
    return _language
