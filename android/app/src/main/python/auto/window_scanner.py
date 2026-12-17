"""The two questions ``adb_control`` asks, answered for the only game here."""
from __future__ import annotations


def emulator_serial(_hwnd) -> str:
    return "android"


def mark_emulator_lost(_serial, _lost) -> None:
    """Nothing to drop: losing the screen ends the run, not a window card."""
