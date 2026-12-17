"""Runs the Android bridge on a PC, for ``test_mobile_bridge``.

A process of its own, because the phone's empty ``win32gui`` and ``dpi`` must be
imported in place of the real ones the rest of the suite uses. Prints one JSON
object; what it checks is in the test.
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOBILE = ROOT / "android" / "app" / "src" / "main" / "python"
sys.path[:0] = [str(MOBILE), str(ROOT / "src")]

import cv2  # noqa: E402
import numpy as np  # noqa: E402

import mobile_bridge  # noqa: E402


class Shot:
    def __init__(self, bgr):
        self._bgr = bgr

    def getWidth(self):
        return self._bgr.shape[1]

    def getHeight(self):
        return self._bgr.shape[0]

    def getPixels(self):
        return cv2.cvtColor(self._bgr, cv2.COLOR_BGR2RGBA).tobytes()


class Screen:
    """A phone showing one picture, remembering where it was touched."""

    def __init__(self, picture):
        self.picture = picture
        self.taps = []

    def capture(self):
        if self.picture is None:
            raise RuntimeError("no screen")
        return Shot(self.picture)

    def tap(self, x, y):
        self.taps.append([x, y])

    def swipe(self, *numbers):
        self.taps.append(list(numbers))


def fixture(name, width=1600, height=900):
    path = ROOT / "tests" / "fixtures" / "area_boss" / name
    image = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
    return cv2.resize(image, (width, height), interpolation=cv2.INTER_AREA)


def main():
    home = tempfile.mkdtemp()
    mobile_bridge.setup(home)
    # Templates come from the checkout; on the phone they sit beside the code.
    import paths
    paths.SCREENSHOT_DIR = ROOT / "screenshots"
    import geometry
    import mobile_control

    letterboxed = np.zeros((900, 2000, 3), np.uint8)
    inner = round(900 * 1122 / 633)
    left = (2000 - inner) // 2
    letterboxed[:, left:left + inner] = fixture("map.png", inner, 900)

    found = {}
    for label, picture in (("plain", fixture("map.png")), ("bars", letterboxed)):
        screen = Screen(picture)
        control = mobile_control.MobileControl(screen)
        import area_boss
        scale = geometry.Geometry(control.client_width, control.client_height)
        where = control.find(area_boss.TPL_FILTER, threshold=0.8,
                             region=scale.region(area_boss.FILTER_REGION))
        control.click(where)
        found[label] = screen.taps
    found["bar"] = left

    wide = mobile_bridge.start("area_boss", "{}", Screen(fixture("map.png", 2000, 900)))
    dark = mobile_bridge.start("area_boss", "{}", Screen(None))
    screen = Screen(fixture("map.png"))
    started = mobile_bridge.start("area_boss", json.dumps({"difficulty": "Ultra"}), screen)
    twice = mobile_bridge.start("area_boss", "{}", screen)
    ultra = mobile_bridge._worker._ultra
    running = json.loads(mobile_bridge.status())
    mobile_bridge.stop()
    stopped = json.loads(mobile_bridge.status())
    again = mobile_bridge.start("area_boss", "{}", screen)
    mobile_bridge.stop()
    print(json.dumps({
        "described": json.loads(mobile_bridge.describe()),
        "found": found, "wide": wide, "dark": dark, "started": started,
        "twice": twice, "ultra": ultra, "running": running,
        "stopped": stopped, "again": again,
        "point": mobile_bridge.reference_point(800, 450, 1600, 900),
        "point_in_bars": mobile_bridge.reference_point(1000, 450, 2000, 900),
        "log": (Path(home) / "logs" / "onmyoji_auto.log").is_file(),
    }), file=sys.__stdout__)


main()
