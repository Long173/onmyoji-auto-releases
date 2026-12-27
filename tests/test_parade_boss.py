"""Following the picked boss through the parade, and counting its cards after."""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

import parade_boss
import parade_figures
import parade_results
from game_control import read_image

FIXTURES = Path(__file__).parent / "fixtures" / "demon_parade"


def _fixture(name):
    return read_image(str(FIXTURES / name))


def _emulator_sized(frame):
    return cv2.resize(frame, (1600, 900), interpolation=cv2.INTER_LINEAR)


# ── the "Picked" badge ──────────────────────────────────────────────────────


def test_the_picked_badge_is_found_where_it_circles_the_boss():
    x, y, _ = parade_boss.badge_at(_fixture("round-picked-boss.jpg"))

    assert abs(x - 715) < 6 and abs(y - 311) < 6


def test_the_badge_is_found_on_an_emulator_sized_frame_in_reference_units():
    x, y, _ = parade_boss.badge_at(_emulator_sized(_fixture("round-picked-boss.jpg")))

    assert abs(x - 715) < 6 and abs(y - 311) < 6


@pytest.mark.parametrize("name, place", [("round-badge-behind-left.jpg", (582, 403)),
                                         ("round-badge-behind-right.jpg", (964, 402))])
def test_the_badge_is_read_where_it_is_smaller_at_the_back_of_its_circle(name, place):
    """At one size it was missed there, and with it the boss just walking in."""
    badge = parade_boss.badge_at(_fixture(name))

    assert badge[:2] == pytest.approx(place, abs=6)
    assert badge.size < 0.9


@pytest.mark.parametrize("name", ["round-counter-0.jpg", "round-counter-2.jpg",
                                  "pick.png", "result-two-boss-cards.jpg"])
def test_no_badge_is_seen_where_there_is_none(name):
    assert parade_boss.badge_at(_fixture(name)) is None


# ── bodies on the stage ─────────────────────────────────────────────────────


def test_a_figure_on_the_stage_is_a_body_and_the_sky_is_not():
    background = np.zeros((633, 1122, 3), dtype=np.uint8)
    frame = background.copy()
    frame[250:400, 500:580] = 255          # a figure on the stage
    frame[20:90, 100:300] = 255            # something in the sky: the counter

    found = parade_boss.bodies(frame, background)

    assert len(found) == 1
    assert abs(found[0][0] - 540) < 3 and abs(found[0][1] - 325) < 3


def test_specks_are_not_bodies():
    background = np.zeros((633, 1122, 3), dtype=np.uint8)
    frame = background.copy()
    frame[300:320, 500:520] = 255          # a bean in flight

    assert parade_boss.bodies(frame, background) == []


# ── the chase ───────────────────────────────────────────────────────────────


SPEED = parade_boss.WALKING_SPEEDS[1]


def _body(x, y=400, half=50):
    return parade_boss.Body(x, y, x - half, x + half)


def _badge(boss_x, turn):
    """Where the badge is seen when the boss is at boss_x; turn 0 is right in front."""
    size = (parade_boss.BADGE_SIDE_SIZE
            + parade_boss.BADGE_SIZE_SWING * np.cos(2 * np.pi * turn))
    return parade_boss.Badge(boss_x + parade_boss.ORBIT_RADIUS * np.sin(2 * np.pi * turn),
                             400, min(parade_boss.BADGE_SIZES, key=lambda s: abs(s - size)))


def _watch(chase, x=1000.0, turn=-0.3, seconds=2.0, start=0.0, step=0.25, speed=SPEED,
           others=(), stands=True):
    """Show the chase a boss walking in; returns the last moment and its place then."""
    found = []
    for i in range(int(round(seconds / step)) + 1):
        now, boss_x = start + i * step, x + speed * i * step
        at = turn + i * step / parade_boss.ORBIT_SECONDS
        at = (at + 0.5) % 1.0 - 0.5
        badge = _badge(boss_x, at) if abs(at) < 0.31 else None
        crowd = ([_body(boss_x)] if stands else []) + [_body(o) for o in others]
        found.append(chase.see(now, badge, crowd))
    return now, boss_x, found


def test_nothing_is_aimed_at_before_the_boss_is_seen():
    chase = parade_boss.BossChase()
    chase.see(0.0, None, [_body(600)])

    assert chase.aim(0.0) is None


@pytest.mark.parametrize("turn", [-0.3, -0.2, -0.1])
def test_the_boss_is_found_from_the_way_its_badge_circles_it(turn):
    """The badge all but stands still while it can be read, up to 115 px beside
    the boss. Taken for the boss's own place, beans went at the neighbour."""
    chase = parade_boss.BossChase(lead_seconds=0.0)
    now, boss_x, _ = _watch(chase, turn=turn, seconds=1.5)

    assert chase.aim(now)[0] == pytest.approx(boss_x, abs=30)


@pytest.mark.parametrize("speed", [-145.0, -165.0])
def test_a_boss_a_little_slower_or_faster_is_found_too(speed):
    chase = parade_boss.BossChase(lead_seconds=0.0)
    now, boss_x, _ = _watch(chase, speed=speed, seconds=2.5)

    assert chase.aim(now)[0] == pytest.approx(boss_x, abs=40)


def test_a_boss_walking_at_half_speed_is_found_too():
    """Live, two passes in ten were at 70 to 85 px/s. Reckoned at the usual walk
    the boss came out 130 px off, and was lost and found again on the way."""
    chase = parade_boss.BossChase(lead_seconds=0.0)
    now, boss_x, found = _watch(chase, speed=-78.0, seconds=6.0)

    assert chase.aim(now)[0] == pytest.approx(boss_x, abs=40)
    assert found.count(True) == 1, "lost on the way"


@pytest.mark.parametrize("turn", [-0.3, -0.2, -0.1])
def test_a_few_sightings_do_not_make_a_boss_slow(turn):
    """The badge all but stands still at the usual walk, which a slow one would
    explain as well."""
    chase = parade_boss.BossChase(lead_seconds=0.0)
    now, boss_x, _ = _watch(chase, turn=turn, seconds=0.75)

    assert chase.aim(now)[0] == pytest.approx(boss_x, abs=60)
    assert chase._walk.velocity in parade_boss.WALKING_SPEEDS


def test_beans_are_aimed_ahead_of_where_the_boss_walks():
    """They take time to land and the figure keeps walking left."""
    ahead, here = parade_boss.BossChase(lead_seconds=0.65), parade_boss.BossChase(lead_seconds=0.0)
    now, _, _ = _watch(ahead)
    _watch(here)

    assert here.aim(now)[0] - ahead.aim(now)[0] == pytest.approx(-0.65 * SPEED, abs=12)


def test_the_boss_is_followed_while_its_badge_is_behind_it():
    chase = parade_boss.BossChase(lead_seconds=0.0)
    now, boss_x, _ = _watch(chase, turn=-0.2, seconds=4.0)

    assert chase.aim(now)[0] == pytest.approx(boss_x, abs=40)


def test_a_lantern_beside_the_badge_does_not_draw_the_beans():
    """Live, the follow took a lantern for the boss and left the stage with it."""
    chase = parade_boss.BossChase(lead_seconds=0.0)
    now, boss_x, _ = _watch(chase, others=(700, 850))

    assert chase.aim(now)[0] == pytest.approx(boss_x, abs=30)


def test_the_chase_is_dropped_when_the_badge_stays_away_too_long():
    chase = parade_boss.BossChase()
    now, _, _ = _watch(chase, seconds=1.0)
    later = now + parade_boss.CHASE_SECONDS + 0.5
    chase.see(later, None, [_body(x) for x in range(0, 1100, 100)])

    assert not chase.is_following(later)
    assert chase.aim(later) is None


def test_a_badge_unread_where_it_should_pass_in_front_means_the_boss_is_gone():
    """Somebody else may be standing right there, so the figures cannot tell."""
    chase = parade_boss.BossChase()
    now, boss_x, _ = _watch(chase, turn=-0.3, seconds=0.5)
    for i in range(1, 11):
        chase.see(now + 0.2 * i, None, [_body(boss_x + SPEED * 0.2 * i)])

    assert not chase.is_following(now + 2.0)


def test_a_pause_in_the_looking_does_not_lose_the_boss():
    """An invite takes over a second to turn down; the badge was not unread in
    that time, nobody looked."""
    chase = parade_boss.BossChase()
    now, boss_x, _ = _watch(chase, turn=-0.3, seconds=0.5)
    chase.see(now + 1.05, None, [_body(boss_x + SPEED * 1.05)])

    assert chase.is_following(now + 1.05)


def test_a_boss_that_walked_off_is_not_thrown_at():
    chase = parade_boss.BossChase()
    now, _, _ = _watch(chase, x=300.0, seconds=1.75)

    assert chase.aim(now) is None


def test_the_chase_says_when_it_has_just_found_the_boss():
    _, _, found = _watch(parade_boss.BossChase(), seconds=1.0)

    assert found == [True, False, False, False, False]


def test_a_boss_that_vanished_is_not_thrown_at_for_long():
    """A boss that is hit is gone on the spot, while its badge may be due behind
    it anyway. Live, a quarter of its beans went at the empty place."""
    chase = parade_boss.BossChase()
    now, boss_x, _ = _watch(chase, seconds=1.5)
    assert chase.aim(now) is not None
    gone_for = parade_boss.UNSEEN_THROW_SECONDS + 0.1
    chase.see(now + gone_for, None, [_body(boss_x - 300), _body(boss_x + 200)])

    assert chase.aim(now + gone_for) is None


def test_no_time_passes_for_a_frozen_boss():
    """Freeze stops the boss for some nine seconds, and hides the badge."""
    chase = parade_boss.BossChase()
    now, boss_x, _ = _watch(chase, seconds=1.5)
    for i in range(1, 30):
        chase.see(now + 0.3 * i, None, [_body(boss_x)], frozen=True)
    thawed = now + 0.3 * 29

    assert chase.aim(thawed)[0] == pytest.approx(boss_x, abs=60)

    chase.see(thawed + 0.1, None, [_body(boss_x)])
    chase.see(thawed + 1.1, None, [_body(boss_x + SPEED)])

    assert chase.aim(thawed + 1.1)[0] == pytest.approx(boss_x + SPEED * 1.65, abs=60)


def test_the_boss_coming_back_is_a_new_walk():
    """It can walk by twice, and its next pass starts while the last one is
    still being followed."""
    chase = parade_boss.BossChase(lead_seconds=0.0)
    now, _, _ = _watch(chase, x=600.0, seconds=1.0)

    later, boss_x, found = _watch(chase, x=1000.0, seconds=1.5, start=now + 0.5)

    assert found[0] is True
    assert chase.aim(later)[0] == pytest.approx(boss_x, abs=30)


def test_a_first_reading_taken_the_wrong_way_does_not_start_a_new_walk():
    """One reading does not say whether the badge comes or goes. Live, the next one
    came 280 px to the left, and what was known of the walk was thrown away."""
    chase = parade_boss.BossChase(lead_seconds=0.0)
    chase.see(0.0, parade_boss.Badge(1047, 358, 0.85), [])

    assert chase.see(1.2, parade_boss.Badge(739, 370, 0.85), []) is False
    assert chase.aim(1.2)[0] == pytest.approx(790, abs=60)


# ── within a bean's reach ───────────────────────────────────────────────────


def _standing(x, crowd=(), frozen=False):
    """A chase that knows the boss to be at x right now."""
    chase = parade_boss.BossChase(lead_seconds=0.0)
    chase.see(0.0, _badge(x, 0.0), [_body(x), *crowd], frozen=frozen)
    return chase


def test_a_boss_is_thrown_at_as_soon_as_it_is_on_stage():
    """Each throw is a draw, and there is time for five or so."""
    assert _standing(1000).aim(0.0) is not None


def test_a_boss_not_on_stage_yet_is_waited_for():
    chase = _standing(1100)

    assert chase.aim(0.0) is None
    assert chase.is_coming(0.0)

    chase.see(1.0, None, [_body(1100 + SPEED)])

    assert chase.aim(1.0) is not None
    assert not chase.is_coming(1.0)


def test_nothing_waits_for_a_boss_frozen_out_at_the_right():
    assert not _standing(1100, frozen=True).is_coming(0.3)


@pytest.mark.parametrize("other, is_thrown_at", [
    (None, True),
    ((450, 400), False),        # on the bridge, between the player and the boss
    ((450, 200), True),         # a flier overhead
    ((590, 500), True),         # the player's own figure
    ((100, 400), True),         # behind the boss
    ((800, 400), True),         # behind the player
])
def test_a_boss_past_the_middle_is_thrown_at_when_nobody_is_in_the_way(other, is_thrown_at):
    chase = _standing(300, [_body(*other)] if other else [])

    assert (chase.aim(0.0) is not None) is is_thrown_at


def test_a_wide_boss_does_not_stand_in_its_own_way():
    chase = parade_boss.BossChase(lead_seconds=0.0)
    chase.see(0.0, _badge(300, 0.0), [parade_boss.Body(370, 400, 250, 490)])

    assert chase.aim(0.0) is not None


def test_in_the_middle_the_boss_is_thrown_at_whoever_stands_beside_it():
    assert _standing(450, [_body(560)]).aim(0.0) is not None


def test_both_boss_cards_on_a_scroll_are_counted():
    assert parade_results.boss_cards(_fixture("result-two-boss-cards.jpg")) == 2


def test_a_boss_card_is_counted_where_its_mark_is_fainter():
    """On the Steam client the mark scores 0.80 to 0.84, and at a floor of 0.8
    this round counted one boss card for the two it won."""
    assert parade_results.boss_cards(_fixture("result-two-faint-boss-cards.jpg")) == 2


@pytest.mark.parametrize("scroll, rarity", [
    ("result-two-faint-boss-cards.jpg", "N"),
    ("result-two-boss-cards.jpg", "R"),
    ("result-no-boss-card.jpg", None),
])
def test_the_boss_s_rarity_is_read_off_its_own_card(scroll, rarity):
    assert parade_results.boss_rarity(_fixture(scroll)) == rarity


def test_the_boss_s_rarity_is_read_on_an_emulator_sized_scroll():
    frame = _emulator_sized(_fixture("result-two-boss-cards.jpg"))

    assert parade_results.boss_rarity(frame) == "R"


def test_a_scroll_without_the_boss_counts_none():
    assert parade_results.boss_cards(_fixture("result-no-boss-card.jpg")) == 0


def test_boss_cards_are_counted_on_an_emulator_sized_scroll():
    frame = _emulator_sized(_fixture("result-two-boss-cards.jpg"))

    assert parade_results.boss_cards(frame) == 2


# ── helpers worth one bean: Assist Up, Got Beans ────────────────────────────


def test_an_assist_up_flier_is_found_above_its_label():
    found = parade_boss.helpers(_fixture("round-assist-up.jpg"))

    kinds = {kind for kind, _ in found}
    assert "assist" in kinds
    x, y = next(p for kind, p in found if kind == "assist")
    # The label's centre is at about (452, 259); the flier hangs above it and
    # drifts left, so the aim is above and a little ahead.
    assert abs(x - (452 - parade_boss.HELPER_LEAD_X)) < 15
    assert y < 259 - 60, "aim at the flier, above its label"


def test_a_got_beans_flier_is_found():
    found = parade_boss.helpers(_fixture("round-got-beans.jpg"))

    assert "beans" in {kind for kind, _ in found}


def test_a_chance_up_flier_is_found_and_not_taken_for_assist_up():
    """Both labels are the same green; only the words tell them apart."""
    found = parade_boss.helpers(_fixture("round-chance-up.jpg"))

    assert [kind for kind, _ in found] == ["chance"]


def test_an_assist_up_flier_is_not_taken_for_chance_up():
    assert "chance" not in {kind for kind, _ in parade_boss.helpers(_fixture("round-assist-up.jpg"))}


@pytest.mark.parametrize("name", ["round-counter-2.jpg", "round-slow-lit.jpg",
                                  "pick.png", "result-two-boss-cards.jpg"])
def test_no_helper_is_seen_where_there_is_none(name):
    assert parade_boss.helpers(_fixture(name)) == []


# ── Slow and Freeze ──────────────────────────────────────────────────────────


def test_slow_is_read_off_the_top_and_not_off_a_flier():
    assert parade_boss.is_slowed(_fixture("round-slow-lit.jpg"))
    assert parade_boss.is_slowed(_emulator_sized(_fixture("round-slow-lit.jpg")))
    assert not parade_boss.is_slowed(_fixture("round-slow-flier.jpg"))


def test_under_slow_the_boss_walks_half_as_fast():
    chase = parade_boss.BossChase()
    now, boss_x, _ = _watch(chase, seconds=2.0)
    for i in range(9):
        chase.see(now + 0.25 * i, None, [_body(boss_x + SPEED * 0.5 * 0.25 * i)], slowed=True)

    assert chase.aim(now + 2.0)[0] == pytest.approx(
        boss_x + SPEED * 0.5 * (2 + parade_boss.LEAD_SECONDS), abs=30)


def test_the_time_a_boss_is_held_up_is_counted():
    chase = parade_boss.BossChase()
    assert chase.held_up(0.0) == 0.0
    chase.see(0.0, _badge(800, 0.0), [])
    assert chase.held_up(0.3) == 0.0
    chase.see(0.3, None, [_body(760)], slowed=True)
    assert chase.held_up(0.6) == pytest.approx(0.15)
    chase.see(0.6, None, [_body(740)], frozen=True)
    assert chase.held_up(0.9) == pytest.approx(0.3)
