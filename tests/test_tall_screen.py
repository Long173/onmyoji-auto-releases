"""A 16:10 tablet, whose screen is taller than the picture templates were cut from.

The game fits its width and spreads the extra height: things hang from the top,
stand on the bottom or stay in the middle, at the same size as ever. The
pictures here were taken on one at 2560x1600 and kept at template scale, and
each test says of one screen that what the tasks press is where they press it.
"""
from pathlib import Path

import cv2
import numpy as np
import pytest

import area_boss
import demon_parade
import duel
import exploration
import geometry
import parade_boss
import parade_pick
import parade_results
import parade_stage
import raid_tickets
import realm_raid
import souls_dungeon
from adb_control import AdbControl
from duel_score import CELEBRITY, ScoreReader
from game_control import read_image

PICTURES = Path(__file__).parent / "fixtures" / "tall"
TABLET = (2560, 1600)


class Tablet:
    """An ``Adb`` whose device shows one picture."""

    def __init__(self, picture):
        self.picture = picture

    def screencap(self, _serial):
        return self.picture


def picture(name):
    return cv2.resize(read_image(str(PICTURES / (name + ".jpg"))), TABLET,
                      interpolation=cv2.INTER_CUBIC)


def showing(name):
    return AdbControl("tablet", 1, adb=Tablet(picture(name)))


def layout():
    return geometry.Geometry(*TABLET)


def near(a, b, within=12):
    """Both in client pixels; ``within`` in reference ones."""
    scale = layout().scale[0]
    return abs(a[0] - b[0]) <= within * scale and abs(a[1] - b[1]) <= within * scale


def test_a_16_9_screen_is_laid_out_as_it_always_was():
    for size in ((1122, 633), (1124, 633), (1600, 900), (1063, 599), (2340, 1080)):
        layout_ = geometry.Geometry(*size)
        scale_x, scale_y = size[0] / 1122, size[1] / 633
        for place in (geometry.TAP_READY_BUTTON, geometry.RAID_CLOSE_POINT, (10, 10)):
            assert layout_.point(place) == (round(place[0] * scale_x),
                                            round(place[1] * scale_y))
        assert geometry.template_size(*size) == geometry.REFERENCE_CLIENT_SIZE


def test_extra_height_is_shared_out_by_where_a_thing_hangs():
    tall = geometry.Geometry(1122, 701)
    assert tall.point((100, 50)) == (100, 50)
    assert tall.point(geometry.centre((100, 50))) == (100, 84)
    assert tall.point(geometry.bottom((100, 50))) == (100, 118)


def test_a_search_region_reaches_wherever_the_thing_may_have_gone():
    tall = geometry.Geometry(1122, 701)
    assert tall.region(((10, 20), (30, 40))) == ((10, 20), (30, 108))


def test_a_distance_is_not_moved_by_the_extra_height():
    assert layout().point((0, 90))[1] == round(90 * TABLET[0] / 1122)


@pytest.mark.parametrize("name,template,threshold", [
    ("world_map", exploration.TPL_WORLD_MAP, exploration.WORLD_MAP_THRESHOLD),
    ("world_map", exploration.TPL_RAID_ENTRY, exploration.RAID_ENTRY_THRESHOLD),
    ("chapter", exploration.TPL_EXPLORE, exploration.THRESHOLD),
    ("exploring", exploration.TPL_ON_MAP, exploration.THRESHOLD),
    ("raid_individual", realm_raid.TPL_REFRESH, realm_raid.DEFAULT_ACCURACY),
    ("raid_individual", realm_raid.TPL_SECTION, realm_raid.DEFAULT_ACCURACY),
    ("ready", realm_raid.TPL_READY_TAP, realm_raid.DEFAULT_ACCURACY),
    ("victory", souls_dungeon.TPL_VICTORY, souls_dungeon.VICTORY_ACCURACY),
    ("reward", souls_dungeon.TPL_TAP_CONTINUE, souls_dungeon.DEFAULT_ACCURACY),
    ("parade_entry", demon_parade.TPL_ENTER, demon_parade.DEFAULT_ACCURACY),
    ("parade_pick", demon_parade.TPL_PICK, demon_parade.DEFAULT_ACCURACY),
    ("parade_picked", demon_parade.TPL_PICKED, demon_parade.PICKED_ACCURACY),
    ("parade_result", demon_parade.TPL_RESULT, demon_parade.DEFAULT_ACCURACY),
])
def test_screens_are_recognised(name, template, threshold):
    assert showing(name).find(template, threshold=threshold) is not None


@pytest.mark.parametrize("name,template,region", [
    ("world_map", area_boss.TPL_ENTRY, area_boss.ENTRY_REGION),
    ("boss_list", area_boss.TPL_TABS, area_boss.TABS_REGION),
    ("boss_list", area_boss.TPL_MINE, area_boss.MINE_REGION),
    ("boss_panel", area_boss.TPL_CHALLENGE, area_boss.CHALLENGE_REGION),
    ("boss_panel", area_boss.TPL_SAYS_NORMAL, area_boss.DIFFICULTY_REGION),
    ("ready", area_boss.TPL_READY, area_boss.READY_REGION),
    ("reward", area_boss.TPL_TAP_CONTINUE, area_boss.PROMPT_REGION),
    ("duel_lobby", duel.TPL_PRAC, duel.BATTLE_REGION),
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
    ("parade_entry", demon_parade.TPL_ENTER, geometry.PARADE_ENTER),
])
def test_a_blind_press_lands_on_its_button(name, template, place):
    found = showing(name).find(template, threshold=0.8)
    assert near(found, layout().point(place), within=45)


# Read off the pictures: the middle of each button, in their own pixels.
@pytest.mark.parametrize("place,seen", [
    (geometry.SOULS_FIGHT_BUTTON, (1069, 634)),
    (geometry.GUILD_TAB_POINT, (1078, 412)),
    (geometry.EXPLORATION_MAIN_TAB, (970, 165)),
    (geometry.EXPLORATION_BACK_ARROW, (38, 34)),
    (geometry.PARADE_BACK, (45, 42)),
    (geometry.PARADE_START, (1018, 598)),
    (area_boss.ADD_TAB, (1058, 566)),
    (area_boss.CLOSE_PANEL, (1062, 72)),
])
def test_places_nothing_is_matched_for(place, seen):
    assert near(layout().point(place), tuple(v * TABLET[0] / 1122 for v in seen))


def test_the_boss_rows_keep_their_numbers():
    worker = area_boss.AreaBossWorker(1, control=showing("boss_list"))
    assert sorted(worker._rows()) == [0, 1, 2]


def test_the_chapter_list_is_read_and_pressed():
    worker = exploration.ExplorationWorker(1, control=showing("world_map"))
    rows = dict(worker._chapters.read())
    assert list(rows)[:3] == [1, 2, 3]
    assert near(rows[1], (975 * TABLET[0] / 1122, 199 * TABLET[0] / 1122), within=25)


def test_the_ticket_counters_are_read():
    assert raid_tickets.TicketReader(showing("chapter")).is_full() is False
    worker = realm_raid.RealmRaidWorker(1, control=showing("raid_individual"))
    assert not worker._on_guild_board()
    assert worker._tickets_exhausted()


def test_the_guild_board_is_told_apart_and_has_attempts_left():
    worker = realm_raid.RealmRaidWorker(1, control=showing("raid_guild"))
    assert worker._on_guild_board()
    assert not worker._tickets_exhausted()


def test_the_duel_lobby_is_read():
    frame = showing("duel_lobby").reference_shot(gray=True)
    assert ScoreReader().read(frame) == CELEBRITY


def test_the_room_has_two_empty_seats_and_a_dead_fight_button():
    worker = souls_dungeon.SoulsDungeonWorker(1, control=showing("room"))
    assert worker._find(souls_dungeon.TPL_EMPTY_SLOT, souls_dungeon.EMPTY_SLOT_ACCURACY,
                        region=worker._guest_slots) is not None
    assert not worker._fight_is_lit()


# ── the parade's stage, the one thing drawn smaller ─────────────────────────

def stage():
    return parade_stage.Stage(layout())


def test_a_16_9_stage_is_the_frame_itself():
    frame = np.zeros((900, 1600, 3), np.uint8)
    same = parade_stage.Stage(geometry.Geometry(1600, 900))
    assert same.view(frame) is frame
    assert same.on_screen((7, 8)) == (7, 8)
    assert same.point((561, 490)) == geometry.Geometry(1600, 900).point((561, 490))


def test_the_three_bosses_are_measured_and_pressed_on_their_bodies():
    frame = picture("parade_pick")
    found = parade_pick.candidates(stage().view(frame))
    assert [c.column for c in found] == [0, 1, 2]
    # The big one in the middle, and nobody's shadow joined to the hint below.
    assert parade_pick.choose(stage().view(frame)).column == 1
    for candidate in found:
        x, y = stage().point(candidate.taps[0])
        assert frame[y, x].max() < parade_pick.SILHOUETTE_VALUE


def test_the_picked_boss_is_seen_to_light_up():
    middle = parade_pick.choose(stage().view(picture("parade_pick")))
    assert not parade_pick.is_lit(stage().view(picture("parade_pick")), middle)
    assert parade_pick.is_lit(stage().view(picture("parade_picked")), middle)


def test_walkers_are_found_and_pressed_where_they_stand():
    frame, empty = picture("parade_round"), picture("parade_empty")
    worker = demon_parade.DemonParadeWorker(1, control=showing("parade_round"))
    figures = worker._figures(stage().view(frame), stage().view(empty))
    seen = [tuple(v * 1122 / TABLET[0] for v in stage().on_screen((x, y)))
            for x, y, _area, _figure in figures]
    # The purple walker and the girl in red, read off the picture.
    for walker in ((341, 521), (846, 514)):
        assert any(abs(x - walker[0]) < 30 and abs(y - walker[1]) < 40 for x, y in seen)


def test_labelled_fliers_are_aimed_at():
    kinds = dict(parade_boss.helpers(picture("parade_round")))
    assert {"assist", "beans"} <= set(kinds)
    # The two fliers, read off the picture.
    assert abs(kinds["assist"][0] - 510) < 40 and abs(kinds["assist"][1] - 355) < 30
    assert abs(kinds["beans"][0] - 845) < 45 and abs(kinds["beans"][1] - 385) < 30


@pytest.mark.parametrize("name,expected", [
    ("parade_round", True), ("parade_last", True), ("parade_frozen", True),
    ("parade_entry", False), ("parade_pick", False), ("parade_result", False),
])
def test_a_round_is_on_until_it_is_over_even_frozen(name, expected):
    worker = demon_parade.DemonParadeWorker(1, control=showing(name))
    assert worker._in_round() is expected


def test_the_last_figure_is_announced():
    worker = demon_parade.DemonParadeWorker(1, control=showing("parade_last"))
    assert worker._last_figure_is_in(picture("parade_last"))
    assert not worker._last_figure_is_in(picture("parade_round"))


def test_the_bean_slider_is_found_at_five():
    worker = demon_parade.DemonParadeWorker(1, control=showing("parade_round"))
    scale = TABLET[0] / 1122
    # Its right edge, which is what is read; the middle is at 354.
    assert 360 < worker._find_knob() / scale < 390


def test_the_result_scroll_is_read():
    worker = demon_parade.DemonParadeWorker(1, control=showing("parade_result"))
    frame, scale = worker._result_scroll()
    cards = parade_results.read_cards(frame, *scale)
    assert [(c.name, c.rarity) for c in cards] == [("Ushi no Toki", "R"), ("Umbrella", "N")]
