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


def fixture(name, width=1600, height=900, folder="area_boss"):
    path = ROOT / "tests" / "fixtures" / folder / name
    image = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
    return cv2.resize(image, (width, height), interpolation=cv2.INTER_AREA)


def passing_bars(mobile_control, barred, picture):
    """A run started while a scene was loading between black bars."""
    mobile_control.BAR_LOOK_SECONDS = 0
    screen = Screen(barred)
    phone = mobile_control.Phone(screen)
    capture, looks = screen.capture, []

    def then_the_scene_opens():
        looks.append(1)
        screen.picture = barred if len(looks) < 3 else picture
        return capture()

    screen.capture = then_the_scene_opens
    return list(phone.screencap("").shape[:2])


def tall_screen(mobile_control, area_boss, geometry, picture):
    """A 16:10 tablet: what is seen on it, and a point picked on it."""
    barred = np.zeros_like(picture)
    top = round((1600 - 2560 * 633 / 1122) / 2)
    barred[top:1600 - top] = cv2.resize(picture, (2560, 1600 - 2 * top))
    layout = geometry.Geometry(2560, 1600)
    control = mobile_control.MobileControl(Screen(picture))
    kept = mobile_bridge.reference_point(2000, 1500, 2560, 1600)
    return {
        "box": mobile_control.game_box(picture),
        "barred": mobile_control.game_box(barred), "bar": top,
        "passing": passing_bars(mobile_control, barred, picture),
        "filter": control.find(area_boss.TPL_FILTER, threshold=0.8,
                               region=layout.region(area_boss.FILTER_REGION)),
        "picked": layout.picked(tuple(int(v) for v in kept.split(",")))}


def wide_screen(mobile_control, area_boss, geometry):
    """A 20:9 phone: played edge to edge, and a point picked on it."""
    picture = fixture("boss_list.jpg", 2688, 1216, "wide")
    layout = geometry.Geometry(2688, 1216)
    control = mobile_control.MobileControl(Screen(picture))
    kept = mobile_bridge.reference_point(2000, 1000, 2688, 1216)
    return {
        "box": mobile_control.game_box(picture),
        "filter": control.find(area_boss.TPL_FILTER, threshold=0.8,
                               region=layout.region(area_boss.FILTER_REGION)),
        "picked": layout.picked(tuple(int(v) for v in kept.split(",")))}


def glances(mobile_control, area_boss):
    """What a find costs and answers, with the thing there and not there."""
    import cv2 as cv
    sizes, match = [], cv.matchTemplate

    def counted(source, template, *rest):
        sizes.append(source.shape[0] * source.shape[1])
        return match(source, template, *rest)

    answers = {}
    cv.matchTemplate = counted
    try:
        for label, picture in (("there", fixture("map.png")),
                               ("gone", np.full((900, 1600, 3), 90, np.uint8))):
            control = mobile_control.MobileControl(Screen(picture))
            full = control.match(area_boss.TPL_FILTER)[1]
            sizes.clear()
            answers[label] = {
                "full": full, "hit": control.find(area_boss.TPL_FILTER, 0.8),
                "every": control.find_all(area_boss.TPL_FILTER, 0.8),
                "searched": list(sizes)}
    finally:
        cv.matchTemplate = match
    return answers


def pace(mobile_control):
    """Seconds between looks: at first, when nothing is pressed, after a tap."""
    class Clock:
        now = 100.0

        def monotonic(self):
            return self.now

        def sleep(self, seconds):
            self.now += seconds

    clock, real = Clock(), mobile_control.time
    mobile_control.time = clock
    try:
        phone = mobile_control.Phone(Screen(fixture("map.png")))

        def gaps(count):
            seen = []
            for _ in range(count):
                before = clock.now
                clock.now += 0.4
                phone.screencap("")
                seen.append(round(clock.now - before, 2))
            return seen
        busy = gaps(5)
        clock.now += 20
        gaps(1)
        quiet = gaps(3)
        phone.tap("", 5, 5)
        return {"busy": busy, "quiet": quiet, "tapped": gaps(3)}
    finally:
        mobile_control.time = real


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

    looks = glances(mobile_control, area_boss)

    wide = mobile_bridge.start("area_boss", "{}", Screen(fixture("map.png", 2400, 900)))
    tall_picture = fixture("boss_list.jpg", 2560, 1600, "tall")
    tall = tall_screen(mobile_control, area_boss, geometry, tall_picture)
    phone20 = wide_screen(mobile_control, area_boss, geometry)
    square = mobile_bridge.start("area_boss", "{}", Screen(
        cv2.resize(tall_picture, (2048, 1536))))
    black = mobile_bridge.start("area_boss", "{}", Screen(
        np.zeros((1600, 2560, 3), np.uint8)))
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
    described = json.loads(mobile_bridge.describe())
    import i18n
    i18n.set_language(i18n.ENGLISH)
    described_en = json.loads(mobile_bridge.describe())
    i18n.set_language(i18n.VIETNAMESE)
    print(json.dumps({
        "described": described, "described_en": described_en,
        "looks": looks, "pace": pace(mobile_control),
        "found": found, "wide": wide, "dark": dark, "tall": tall, "phone20": phone20,
        "square": square, "black": black, "started": started,
        "twice": twice, "ultra": ultra, "running": running,
        "stopped": stopped, "again": again,
        "point": mobile_bridge.reference_point(800, 450, 1600, 900),
        "point_in_bars": mobile_bridge.reference_point(1000, 450, 2000, 900),
        "log": (Path(home) / "logs" / "onmyoji_auto.log").is_file(),
    }), file=sys.__stdout__)


main()
