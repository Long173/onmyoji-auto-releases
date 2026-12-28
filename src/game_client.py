"""Which server's client a window runs, and that client's template pictures.

The Japanese and mainland Chinese clients are the same game drawn the same way,
with other lettering on it. Pictures without words match on all of them; a
button with words on it does not. So a template is looked up in the client's
own folder first (``screenshots/jp``, ``screenshots/cn``), and falls back to the
shared picture when there is no version of it there.

Tasks keep naming the shared path (``template("Duel", "ready.png")``) and never
ask which client they are on: :class:`game_control.GameControl` swaps the file
as it loads it.
"""
from __future__ import annotations

import os

import paths

GLOBAL = ""
JAPAN = "jp"
CHINA = "cn"

# The Android packages. Every other one (com.netease.onmyoji.gb) is treated as
# the global client, which is all the app knew before.
JAPAN_PACKAGE = "com.netease.onmyoji.na"
CHINA_PACKAGE = "com.netease.onmyoji"
_CLIENTS = {JAPAN_PACKAGE: JAPAN, CHINA_PACKAGE: CHINA}


def of_package(package: str) -> str:
    """The client an Android package is."""
    return _CLIENTS.get(package, GLOBAL)


def localised(template_path: str, client: str) -> str:
    """This client's own version of a template, or the shared one.

    Works for a folder of pictures as well as for one picture.
    """
    if client == GLOBAL:
        return template_path
    relative = os.path.relpath(template_path, paths.SCREENSHOT_DIR)
    own = os.path.join(str(paths.SCREENSHOT_DIR), client, relative)
    return own if os.path.exists(own) else template_path
