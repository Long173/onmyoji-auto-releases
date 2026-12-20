"""A 20:9 phone, whose screen is wider than the picture templates were cut from.

The game fits its height and spreads the extra width: things keep to the left
edge, the right edge or the middle, at the same size as ever. The pictures
here were taken at 2688x1216 (MuMu told to be that shape) and kept at template
scale, other players' names blurred. Each test says of one screen that what
the tasks press is where they press it.
"""
from pathlib import Path

import cv2
import numpy as np
import pytest

import area_boss
import exploration
import geometry
import parade_stage
import raid_tickets
import realm_raid
import souls_dungeon
from adb_control import AdbControl
from game_control import read_image

PICTURES = Path(__file__).parent / "fixtures" / "wide"
PHONE = (2688, 1216)
# What 2688x1216 shows beyond 16:9, at the reference height.
EXTRA = PHONE[0] * 633 / PHONE[1] - 1122


class Phone:
    """An ``Adb`` whose device shows one picture."""

    def __init__(self, picture):
        self.picture = picture

    def screencap(self, _serial):
        return self.picture


def picture(name):
    return cv2.resize(read_image(str(PICTURES / (name + ".jpg"))), PHONE,
                      interpolation=cv2.INTER_CUBIC)


def showing(name):
    return AdbControl("phone", 1, adb=Phone(picture(name)))


def layout():
    return geometry.Geometry(*PHONE)


def near(a, b, within=12):
    """Both in client pixels; ``within`` in reference ones."""
    scale = layout().scale[0]
    return abs(a[0] - b[0]) <= within * scale and abs(a[1] - b[1]) <= within * scale


def on_phone(reference):
    """A place read off a picture at template scale, in the phone's pixels."""
    return tuple(v * PHONE[1] / 633 for v in reference)


def test_a_wide_screen_is_searched_at_the_reference_height():
    assert geometry.is_wide(*PHONE)
    assert not geometry.is_tall(*PHONE)
    assert geometry.template_size(*PHONE) == (1399, 633)


def test_extra_width_is_shared_out_by_where_a_thing_keeps():
    wide = geometry.Geometry(1399, 633)
    assert wide.point(geometry.left((100, 50))) == (100, 50)
    assert wide.point((100, 50)) == (round(100 + 277 / 2), 50)
    assert wide.point(geometry.right((100, 50))) == (377, 50)
    assert wide.point(geometry.right(geometry.bottom((100, 50)))) == (377, 50)


def test_a_search_region_reaches_across_wherever_the_thing_may_have_gone():
    wide = geometry.Geometry(1399, 633)
    assert wide.region(((10, 20), (30, 40))) == ((10, 20), (307, 40))
    assert wide.region(geometry.middle(((10, 20), (30, 40)))) == ((148, 20), (168, 40))


def test_saying_where_a_thing_keeps_across_says_nothing_about_down():
    tall = geometry.Geometry(1122, 701)
    assert tall.region(geometry.middle(((10, 20), (30, 40)))) == ((10, 20), (30, 108))


def test_a_distance_is_not_moved_by_the_extra_width():
    assert layout().size((90, 0)) == (round(90 * PHONE[1] / 633), 0)


def test_a_phone_longer_than_any_measured_is_not_called_wide_enough():
    assert 2400 / 900 > geometry.WIDEST_ASPECT * 1.03


@pytest.mark.parametrize("name,template,threshold", [
    ("world_map", exploration.TPL_WORLD_MAP, exploration.WORLD_MAP_THRESHOLD),
    ("world_map", exploration.TPL_RAID_ENTRY, exploration.RAID_ENTRY_THRESHOLD),
    ("chapter", exploration.TPL_EXPLORE, exploration.THRESHOLD),
    ("raid_individual", realm_raid.TPL_REFRESH, realm_raid.DEFAULT_ACCURACY),
    ("raid_individual", realm_raid.TPL_SECTION, realm_raid.DEFAULT_ACCURACY),
    ("ready", realm_raid.TPL_READY_TAP, realm_raid.DEFAULT_ACCURACY),
    ("reward", souls_dungeon.TPL_TAP_CONTINUE, souls_dungeon.DEFAULT_ACCURACY),
])
def test_screens_are_recognised(name, template, threshold):
    assert showing(name).find(template, threshold=threshold) is not None


@pytest.mark.parametrize("name,template,region", [
    ("world_map", area_boss.TPL_ENTRY, area_boss.ENTRY_REGION),
    ("boss_list", area_boss.TPL_TABS, area_boss.TABS_REGION),
    ("boss_list", area_boss.TPL_MINE, area_boss.MINE_REGION),
    ("boss_panel", area_boss.TPL_CHALLENGE, area_boss.CHALLENGE_REGION),
    ("ready", area_boss.TPL_READY, area_boss.READY_REGION),
    ("boss_victory", area_boss.TPL_VICTORY, area_boss.VICTORY_REGION),
    ("reward", area_boss.TPL_TAP_CONTINUE, area_boss.PROMPT_REGION),
    ("raid_individual", exploration.TPL_RAID_BOARD_CLOSE,
     exploration.RAID_BOARD_CLOSE_REGION),
])
def test_a_thing_is_found_inside_its_region(name, template, region):
    assert showing(name).find(template, threshold=0.8,
                              region=layout().region(region)) is not None


@pytest.mark.parametrize("name,template,place", [
    ("ready", area_boss.TPL_READY, geometry.TAP_READY_BUTTON),
    ("raid_individual", exploration.TPL_RAID_BOARD_CLOSE, geometry.RAID_CLOSE_POINT),
    ("reward", area_boss.TPL_TAP_CONTINUE, geometry.DUEL_TAP),
    ("reward", area_boss.TPL_TAP_CONTINUE, area_boss.RESULT_TAP),
    ("room", souls_dungeon.TPL_FIGHT, geometry.SOULS_FIGHT_BUTTON),
])
def test_a_blind_press_lands_on_its_button(name, template, place):
    found = showing(name).find(template, threshold=0.8)
    assert near(found, layout().point(place), within=45)


# Read off the pictures at template scale: the middle of each button.
@pytest.mark.parametrize("place,seen", [
    (geometry.GUILD_TAB_POINT, (1218, 378)),
    (geometry.EXPLORATION_MAIN_TAB, (1247, 165)),
    (geometry.EXPLORATION_BACK_ARROW, (45, 32)),
    (geometry.RAID_CLOSE_POINT, (1198, 118)),
    (area_boss.ADD_TAB, (1335, 566)),
    (area_boss.CLOSE_PANEL, (1199, 38)),
])
def test_places_nothing_is_matched_for(place, seen):
    assert near(layout().point(place), on_phone(seen))


def test_the_boss_rows_keep_their_numbers():
    worker = area_boss.AreaBossWorker(1, control=showing("boss_list"))
    assert sorted(worker._rows()) == [0, 1, 2]


def test_the_chapter_list_is_read_and_pressed():
    worker = exploration.ExplorationWorker(1, control=showing("world_map"))
    rows = dict(worker._chapters.read())
    assert list(rows)[:3] == [1, 2, 3]
    assert near(rows[1], on_phone((1252, 199)), within=25)


def test_the_ticket_counters_are_read():
    assert raid_tickets.TicketReader(showing("chapter")).is_full() is False
    worker = realm_raid.RealmRaidWorker(1, control=showing("raid_individual"))
    assert not worker._on_guild_board()
    assert not worker._tickets_exhausted()


def test_the_guild_board_is_told_apart():
    worker = realm_raid.RealmRaidWorker(1, control=showing("raid_guild"))
    assert worker._on_guild_board()


def test_the_room_has_an_empty_seat_and_a_dead_fight_button():
    worker = souls_dungeon.SoulsDungeonWorker(1, control=showing("room"))
    assert worker._find(souls_dungeon.TPL_EMPTY_SLOT, souls_dungeon.EMPTY_SLOT_ACCURACY,
                        region=worker._guest_slots) is not None
    assert not worker._fight_is_lit()


# ── the parade's stage: the middle of a wide frame, as 16:9 shows it ────────

def test_a_wide_stage_is_the_middle_of_the_frame():
    stage = parade_stage.Stage(layout())
    frame = np.zeros((PHONE[1], PHONE[0], 3), np.uint8)
    view = stage.view(frame)
    assert abs(view.shape[1] / view.shape[0] - 1122 / 633) < 0.01
    side = (PHONE[0] - view.shape[1]) / 2
    assert stage.on_screen((10, 20)) == (round(10 + side), 20)
    assert stage.seen_at((300.0, 40.0)) == (300.0 - EXTRA / 2, 40.0)
    middle = stage.point((561, 300))
    assert near(middle, (PHONE[0] / 2, 300 * PHONE[1] / 633), within=2)
