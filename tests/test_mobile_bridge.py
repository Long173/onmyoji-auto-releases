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


def test_an_english_phone_reads_english_but_keeps_the_same_values(phone):
    vietnamese = {t["id"]: t for t in phone["described"]["tasks"]}
    english = {t["id"]: t for t in phone["described_en"]["tasks"]}
    assert english["realm_raid"]["name"] == "Realm Raid"
    assert vietnamese["realm_raid"]["name"] == "Phá Kết Giới"
    chapter = next(f for f in english["exploration"]["fields"] if f["key"] == "chapter")
    assert chapter["options"][0] == "Chương 1" and chapter["labels"][0] == "Chapter 1"
    for task in phone["described"]["tasks"]:
        for field in task["fields"]:
            assert field["labels"] == field["options"]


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


def test_a_look_at_half_size_changes_no_answer(phone):
    there, gone = phone["looks"]["there"], phone["looks"]["gone"]
    assert there["hit"] == there["full"] and there["every"] == [there["hit"]]
    assert gone["hit"] is None and gone["every"] == []


def test_what_is_not_there_is_never_searched_for_at_full_size(phone):
    # A fight matches nothing for a minute: each look at full size cost a tablet
    # a whole second of one core, and the game half its frames.
    assert phone["looks"]["gone"]["searched"]
    assert max(phone["looks"]["gone"]["searched"]) < 1122 * 633 / 3


def test_the_screen_is_looked_at_less_when_nothing_has_been_pressed(phone):
    assert phone["pace"]["busy"] == [0.4] * 5
    assert phone["pace"]["quiet"] == [2.0] * 3
    assert phone["pace"]["tapped"] == [0.4] * 3


def test_a_screen_longer_than_any_measured_is_refused_by_size(phone):
    assert "2400x900" in phone["wide"]


def test_a_20_9_phone_is_played_edge_to_edge(phone):
    wide = phone["phone20"]
    assert wide["box"] == [0, 0, 2688, 1216]
    x, y = wide["filter"]
    assert abs(x - 2400) < 60 and abs(y - 75) < 60


def test_a_point_picked_on_a_20_9_phone_is_pressed_where_it_was_picked(phone):
    x, y = phone["phone20"]["picked"]
    assert abs(x - 2000) <= 3 and abs(y - 1000) <= 3


def test_a_16_10_tablet_is_played_edge_to_edge(phone):
    tall = phone["tall"]
    assert tall["box"] == [0, 0, 2560, 1600]
    x, y = tall["filter"]
    assert abs(x - 2260) < 40 and abs(y - 100) < 60


def test_black_bars_on_a_tablet_are_still_bars(phone):
    tall = phone["tall"]
    assert abs(tall["barred"][1] - tall["bar"]) <= 1


def test_bars_seen_while_a_scene_loads_are_not_kept_for_the_run(phone):
    assert phone["tall"]["passing"] == [1600, 2560]


def test_a_point_picked_on_a_tablet_is_pressed_where_it_was_picked(phone):
    x, y = phone["tall"]["picked"]
    assert abs(x - 2000) <= 2 and abs(y - 1500) <= 2


def test_a_4_3_screen_is_refused_until_it_is_measured(phone):
    assert "2048x1536" in phone["square"]


def test_a_black_moment_is_not_taken_for_bars(phone):
    # It would fix the game's place for the whole run, 80 pixels out.
    assert "Chưa chụp được" in phone["black"]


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
