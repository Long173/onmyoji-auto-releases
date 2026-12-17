"""The Android app's Python half, driven by a pretend phone.

It has to keep working whenever a task or ``GameControl`` changes, and nothing
else here would notice: the APK is built from the same ``src/``.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

import tasks

HARNESS = Path(__file__).with_name("mobile_harness.py")


@pytest.fixture(scope="module")
def phone():
    run = subprocess.run([sys.executable, "-X", "utf8", str(HARNESS)],
                         capture_output=True, text=True, encoding="utf8", timeout=120)
    assert run.returncode == 0, run.stderr[-3000:]
    return json.loads(run.stdout.strip().splitlines()[-1])


def test_every_task_of_the_pc_app_is_offered(phone):
    assert [t["id"] for t in phone["described"]["tasks"]] == [
        spec.id for spec in tasks.available()]


def test_only_settings_a_phone_has_are_shared(phone):
    assert [f["key"] for f in phone["described"]["shared"]] == ["wanted_invite"]


def test_a_tap_lands_where_the_button_was_seen(phone):
    (x, y), = phone["found"]["plain"]
    assert x > 1600 * 0.85 and y < 900 * 0.14


def test_black_bars_shift_the_tap_by_their_width(phone):
    (x, y), = phone["found"]["plain"]
    (shifted, same), = phone["found"]["bars"]
    assert abs(shifted - x - phone["found"]["bar"]) <= 4
    assert abs(same - y) <= 4


def test_a_screen_that_is_not_16_9_is_refused_by_size(phone):
    assert "2000x900" in phone["wide"]


def test_a_screen_that_cannot_be_captured_is_said(phone):
    assert phone["dark"]


def test_a_task_runs_with_the_options_chosen_and_stops(phone):
    assert phone["started"] == ""
    assert phone["ultra"] is True
    assert phone["running"]["running"] and phone["running"]["task"] == "area_boss"
    assert not phone["stopped"]["running"]


def test_one_task_at_a_time(phone):
    assert phone["twice"]


def test_a_picked_point_is_kept_in_template_coordinates(phone):
    assert phone["point"] == "561,316"


def test_a_picked_point_is_measured_inside_the_black_bars(phone):
    assert phone["point_in_bars"] == "561,316"


def test_a_stopped_task_can_be_started_again_at_once(phone):
    assert phone["again"] == ""


def test_the_log_goes_to_the_apps_own_folder(phone):
    assert phone["log"]
