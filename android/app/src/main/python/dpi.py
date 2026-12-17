"""Stands in for ``src/dpi.py``: a phone has one coordinate space."""
from __future__ import annotations

from contextlib import contextmanager


@contextmanager
def game_space():
    yield


@contextmanager
def window_space(_hwnd):
    yield


def scaling_percent(_hwnd) -> int:
    return 100
