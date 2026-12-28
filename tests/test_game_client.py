"""The Japanese client is told apart, and gets its own pictures."""
import numpy as np
import pytest

import adb
import adb_control
import game_client
import paths
from conftest import bare_control


@pytest.fixture
def pictures(tmp_path, monkeypatch):
    """A screenshots folder where only ready.png has a Japanese version."""
    import cv2

    monkeypatch.setattr(paths, "SCREENSHOT_DIR", tmp_path)
    for name, value in (("Duel/ready.png", 10), ("Duel/plain.png", 20),
                        ("jp/Duel/ready.png", 200)):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(target), np.full((4, 4), value, np.uint8))
    return tmp_path


def test_packages_name_the_client():
    assert game_client.of_package("com.netease.onmyoji.na") == game_client.JAPAN
    assert game_client.of_package("com.netease.onmyoji") == game_client.CHINA
    assert game_client.of_package("com.netease.onmyoji.gb") == game_client.GLOBAL
    assert game_client.of_package("") == game_client.GLOBAL


def test_the_global_client_loads_the_shared_picture(pictures):
    control = bare_control()
    assert control._template(paths.template("Duel", "ready.png"), True)[0, 0] == 10


def test_the_japanese_client_loads_its_own_picture(pictures):
    control = bare_control()
    control.client = game_client.JAPAN
    assert control._template(paths.template("Duel", "ready.png"), True)[0, 0] == 200


def test_a_picture_without_a_japanese_version_is_shared(pictures):
    control = bare_control()
    control.client = game_client.JAPAN
    assert control._template(paths.template("Duel", "plain.png"), True)[0, 0] == 20


FRONT = ("  topResumedActivity=ActivityRecord{190 u0 %s/com.netease.onmyoji.Client t45}\n"
         "  ResumedActivity: ActivityRecord{190 u0 %s/com.netease.onmyoji.Client t45}\n")


class FakeAdb:
    """An emulator with both clients installed and one in front."""

    def __init__(self, front, installed=("com.netease.onmyoji.gb",
                                         "com.netease.onmyoji.na")):
        self.front, self.installed = front, list(installed)

    def screencap(self, serial):
        return np.zeros((900, 1600, 3), np.uint8)

    def game_package(self, serial):
        return adb.Adb.game_package(self, serial)

    def packages(self, serial):
        return self.installed

    def shell(self, serial, command, timeout=None):
        if self.front is None:
            raise adb.AdbError("closed")
        return FRONT % (self.front, self.front)


@pytest.mark.parametrize("front, client", [
    ("com.netease.onmyoji.na", game_client.JAPAN),
    ("com.netease.onmyoji.gb", game_client.GLOBAL),
    ("com.netease.onmyoji", game_client.CHINA),
])
def test_the_client_in_front_decides_when_both_are_installed(front, client):
    control = adb_control.AdbControl("127.0.0.1:16384", -1, FakeAdb(front))
    assert control.client == client


def test_only_the_japanese_client_installed_counts_even_from_the_home_screen():
    fake = FakeAdb("com.android.launcher3", ["com.netease.onmyoji.na"])
    assert adb_control.AdbControl("s", -1, fake).client == game_client.JAPAN


def test_an_emulator_that_will_not_say_is_the_global_client():
    fake = FakeAdb(None, [])
    assert adb_control.AdbControl("s", -1, fake).client == game_client.GLOBAL


def test_start_asks_again_which_game_is_in_front():
    """The preview may have built the control before the game was opened."""
    fake = FakeAdb("com.android.launcher3")
    control = adb_control.AdbControl("s", -1, fake)
    assert control.client == game_client.GLOBAL
    control._templates["stale"] = np.zeros((1, 1), np.uint8)
    fake.front = "com.netease.onmyoji.na"
    control.refresh_metrics()
    assert control.client == game_client.JAPAN
    assert not control._templates


def test_a_question_that_fails_at_start_keeps_what_was_known():
    fake = FakeAdb("com.netease.onmyoji.na")
    control = adb_control.AdbControl("s", -1, fake)
    fake.front, fake.installed = None, []
    control.refresh_metrics()
    assert control.client == game_client.JAPAN


def test_what_is_installed_is_still_asked_when_the_front_app_is_not_told():
    fake = FakeAdb(None, ["com.netease.onmyoji.na"])
    assert adb_control.AdbControl("s", -1, fake).client == game_client.JAPAN
