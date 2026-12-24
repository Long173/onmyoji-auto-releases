"""Noticing that a run has stopped getting anywhere.

Two live failures set the shape of this. A raid stood on a screen it had no
picture of for up to 2 h 44 min, and another clicked the same card 2,695 times
in 73 minutes: the first recognised nothing, the second recognised everything.
What they share is that nothing *moved on*, so that is what is timed.

The other half is what must not count as stuck: a guild cooldown, a player's
mouse resting on the game, a paused run, a machine that slept.
"""
from __future__ import annotations

import numpy as np
import pytest

import area_boss
import bondling
import demon_duel
import demon_parade
import duel
import event_clicker
import exploration
import realm_raid
import secret_zone
import souls_dungeon
import stall
from game_control import CaptureError, read_image
from stall import PictureVariety, StalledError, StallWatch
from task_worker import TaskWorker

WARN, STOP = 300.0, 900.0


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def watch(clock):
    made = StallWatch(WARN, STOP, clock=clock)
    made.end_pass()                     # the first pass only starts the clock
    return made


def run_for(watch, clock, seconds, each=lambda: None, step=1.0):
    """Passes of ``step`` seconds; every verdict that came out of them."""
    verdicts = []
    for _ in range(int(seconds / step)):
        clock.now += step
        each()
        verdicts.append(watch.end_pass())
    return [v for v in verdicts if v]


# ── the clock ───────────────────────────────────────────────────────────────


def test_a_run_that_gets_nowhere_is_warned_about_once_then_stopped(watch, clock):
    assert run_for(watch, clock, WARN - 1) == []
    assert run_for(watch, clock, STOP - WARN) == [stall.WARN]
    assert run_for(watch, clock, 2)[0] == stall.STOP


def test_progress_starts_the_clock_again_and_rearms_the_warning(watch, clock):
    assert run_for(watch, clock, WARN + 5) == [stall.WARN]
    watch.moved_on("battle")
    watch.end_pass()
    assert run_for(watch, clock, WARN - 5) == []
    assert run_for(watch, clock, 10) == [stall.WARN]


def test_the_same_screen_every_pass_is_not_progress(watch, clock):
    """A reward panel whose tap does not land reads as "battle over" for ever."""
    verdicts = run_for(watch, clock, STOP + 5, lambda: watch.moved_on("reward"))
    assert verdicts[0] == stall.WARN
    assert stall.STOP in verdicts


def test_the_same_screen_coming_back_is_progress(watch, clock):
    for _ in range(100):                # a battle every 30 s, for 50 minutes
        assert run_for(watch, clock, 29) == []
        assert run_for(watch, clock, 1, lambda: watch.moved_on("reward")) == []


def test_waiting_on_purpose_is_never_a_stall(watch, clock):
    assert run_for(watch, clock, 3 * STOP, watch.restart) == []


def test_held_time_is_left_out_rather_than_forgiven(watch, clock):
    """A mouse crossing the game every few minutes must not hide a stall.

    The 10 December stall had 84 of those in it. Starting over at each one
    would have kept that run silent for the whole 2 h 44 min.
    """
    verdicts = []
    for _ in range(10):
        verdicts += run_for(watch, clock, 60)
        verdicts += run_for(watch, clock, 600, watch.skip_time)
    assert verdicts == [stall.WARN]


def test_a_mouse_passing_over_does_not_make_an_old_screen_new(watch, clock):
    """A held pass reads nothing, so it must not count as the screen leaving."""
    verdicts = []
    for _ in range(60):
        verdicts += run_for(watch, clock, 19, lambda: watch.moved_on("reward"))
        verdicts += run_for(watch, clock, 1, watch.skip_time)
    assert verdicts[0] == stall.WARN
    assert stall.STOP in verdicts


def test_a_machine_that_slept_does_not_come_back_stalled(watch, clock):
    """14 December: half an hour of nothing at all, then straight back to work."""
    run_for(watch, clock, 60)
    clock.now += 1838
    assert watch.end_pass() is None


# ── telling a live picture from a standing one ──────────────────────────────


def flat(value):
    return np.full((633, 1122, 3), value, np.uint8)


def test_a_standing_picture_never_counts_as_alive():
    variety = PictureVariety()
    assert not any(variety.is_moving(flat(90 + i % 2)) for i in range(500))


def test_bouncing_between_a_shop_and_the_screen_behind_it_is_not_alive():
    """Out of tickets: one tap opens the shop, the next one closes it."""
    variety = PictureVariety()
    assert not any(variety.is_moving(flat(40 if i % 2 else 200))
                   for i in range(500))


def test_a_run_going_round_its_screens_stays_alive():
    variety = PictureVariety()
    screens = [flat(v) for v in (20, 60, 100, 140, 180, 220)]
    alive = [variety.is_moving(screens[i % 6]) for i in range(60)]
    assert sum(alive) >= 60 // 6


def test_no_picture_is_not_a_moving_one():
    assert not PictureVariety().is_moving(None)


# ── the picture kept for whoever has to fix it ──────────────────────────────


def test_the_stuck_screen_is_saved_readably(stall_shots):
    frame = flat(120)
    path = stall.save_shot(frame, "RealmRaidWorker")
    assert path.parent == stall_shots
    assert "RealmRaidWorker" in path.name
    assert np.array_equal(read_image(str(path)), frame)


def test_old_pictures_are_cleared_away(stall_shots, monkeypatch):
    monkeypatch.setattr(stall, "SHOTS_KEPT", 3)
    stall_shots.mkdir(parents=True)
    for i in range(6):
        (stall_shots / ("2026-01-0%d_000000_X.png" % (i + 1))).write_bytes(b"x")
    newest = stall.save_shot(flat(1), "X")
    left = sorted(p.name for p in stall_shots.iterdir())
    assert len(left) == 3 and newest.name in left


def test_a_folder_that_cannot_be_written_does_not_end_the_run(
        tmp_path, monkeypatch):
    blocker = tmp_path / "file"
    blocker.write_bytes(b"")
    monkeypatch.setattr(stall, "SHOT_DIR", blocker / "ket")
    assert stall.save_shot(flat(1), "X") is None
    assert stall.save_shot(None, "X") is None


# ── what every loop inherits ────────────────────────────────────────────────


class StubControl:
    """A game that shows the same templates for ever and swallows clicks."""

    hwnd = 1
    client = ""

    def __init__(self, shows=()):
        self.client_width, self.client_height = 1122, 633
        self.shows = dict(shows)
        self.frame = flat(90)
        self.hovering = False
        self.broken = False
        self.clicks = []

    def describe(self):
        return "stub"

    def find(self, template_path, *args, **kwargs):
        if self.broken:
            raise CaptureError("gone")
        return self.shows.get(template_path)

    def find_all(self, template_path, *args, **kwargs):
        where = self.find(template_path)
        return [where] if where else []

    def match(self, template_path, *args, **kwargs):
        where = self.find(template_path)
        return (1.0, where) if where else (0.4, (405, 264))

    def full_shot(self, gray=False):
        return self.frame[:, :, 0] if gray else self.frame

    def part_shot(self, region, gray=False):
        (x1, y1), (x2, y2) = region
        return self.full_shot(gray)[y1:y2, x1:x2]

    reference_shot = full_shot

    def click(self, point):
        self.clicks.append(point)
        return True

    def drag(self, *args, **kwargs):
        return True

    def withholding_clicks(self):
        return self.hovering

    def last_frame(self):
        return self.frame

    def begin_frame(self):
        pass

    end_frame = invalidate_frame = close = begin_frame


BUILDERS = {
    "realm_raid": lambda c, **k: realm_raid.RealmRaidWorker(1, control=c, **k),
    "beans": lambda c, **k: demon_parade.DemonParadeWorker(1, control=c, **k),
    "event": lambda c, **k: event_clicker.EventClickerWorker(1, control=c, **k),
    "exploration": lambda c, **k: exploration.ExplorationWorker(1, control=c, **k),
    "souls": lambda c, **k: souls_dungeon.SoulsDungeonWorker(1, control=c, **k),
    "duel": lambda c, **k: duel.DuelWorker(1, control=c, reader=object(), **k),
    "area_boss": lambda c, **k: area_boss.AreaBossWorker(1, control=c, **k),
    "bondling": lambda c, **k: bondling.BondlingWorker(1, control=c, **k),
    "secret_zone": lambda c, **k: secret_zone.SecretZoneWorker(1, control=c, **k),
    "demon_duel": lambda c, **k: demon_duel.DemonDuelWorker(1, control=c, **k),
}


@pytest.fixture
def play(monkeypatch, clock):
    """Run a real loop on fake time. Every sleep just moves the clock on."""
    def sleep(worker, seconds):
        clock.now += seconds
        if clock.now - 1000.0 > play.limit:
            worker.stop()

    monkeypatch.setattr(TaskWorker, "_sleep", sleep)
    for module in (realm_raid, duel, area_boss, souls_dungeon, exploration,
                   demon_parade, bondling, secret_zone, demon_duel):
        monkeypatch.setattr(module.time, "monotonic", clock)

    def play(task, control, hours=3.0, tick=0.2, **options):
        play.limit = hours * 3600
        told = {"notices": [], "errors": [], "finished": []}
        worker = BUILDERS[task](control, on_error=told["errors"].append,
                                on_finished=told["finished"].append, **options)
        worker._stall = StallWatch(worker.STALL_WARN_SECONDS,
                                   worker.STALL_STOP_SECONDS, clock=clock)
        worker.set_notice(told["notices"].append)
        step = worker._step

        def timed_step():
            clock.now += tick           # a pass takes time even without a wait
            if clock.now - 1000.0 > play.limit:
                worker.stop()
            return step()

        monkeypatch.setattr(worker, "_step", timed_step)
        worker.run()
        told["minutes"] = (clock.now - 1000.0) / 60
        return told

    return play


def test_every_task_is_covered():
    import tasks

    assert set(BUILDERS) == {spec.id for spec in tasks.TASKS if spec.build}


@pytest.mark.parametrize("task", sorted(BUILDERS))
def test_a_screen_no_task_knows_is_reported_and_then_ends_the_run(
        play, stall_shots, task):
    told = play(task, StubControl())
    assert len(told["notices"]) == 1, told
    assert len(told["errors"]) == 1 and "kẹt" in told["errors"][0]
    assert told["finished"] == []
    assert len(list(stall_shots.glob("*.png"))) == 2
    assert told["minutes"] < 31


@pytest.mark.parametrize("task", sorted(BUILDERS))
def test_a_mouse_resting_on_the_game_is_not_a_stall(play, task):
    control = StubControl()
    control.hovering = True
    told = play(task, control)
    assert told["notices"] == [] and told["errors"] == []


@pytest.mark.parametrize("task", sorted(BUILDERS))
def test_a_window_that_cannot_be_captured_is_not_a_stall(play, task):
    """Minimised: said elsewhere already, and it runs again once restored."""
    control = StubControl()
    control.broken = True
    told = play(task, control)
    assert told["notices"] == [] and told["errors"] == []


# ── Realm Raid ──────────────────────────────────────────────────────────────


def test_a_card_that_never_opens_ends_the_run(play):
    """9 December: 2,695 clicks on one card in 73 minutes, nothing said."""
    control = StubControl({realm_raid.TPL_SECTION: (633, 129)})
    told = play("realm_raid", control)
    assert len(told["errors"]) == 1 and told["minutes"] < 16


def test_a_reward_panel_that_will_not_close_ends_the_run(play):
    control = StubControl({realm_raid.TPL_CLAIM_REWARD: (560, 500)})
    assert len(play("realm_raid", control)["errors"]) == 1


def test_a_guild_cooldown_is_waited_out_however_long_it_is(play):
    control = StubControl({realm_raid.TPL_SECTION: (633, 129),
                           realm_raid.TPL_COOLDOWN: (560, 300)})
    told = play("realm_raid", control)
    assert told["notices"] == [] and told["errors"] == []


def test_staying_up_without_tickets_is_what_was_asked_for(play, monkeypatch):
    """"Tự dừng khi hết vé" off: an empty account waits for tickets to refill."""
    control = StubControl({realm_raid.TPL_SECTION: (633, 129)})
    monkeypatch.setattr(realm_raid.RealmRaidWorker, "_tickets_exhausted",
                        lambda self: True)
    told = play("realm_raid", control, stop_when_out_of_tickets=False)
    assert told["notices"] == [] and told["errors"] == []


# ── the others ──────────────────────────────────────────────────────────────


def test_waiting_for_teammates_is_not_a_stall(play):
    """In the room with Fight grey: that is people, not a stuck screen."""
    control = StubControl({souls_dungeon.TPL_FIGHT: (1000, 560)})
    told = play("souls", control)
    assert told["notices"] == [] and told["errors"] == []


def test_a_member_waiting_for_a_third_player_is_not_a_stall(play):
    """A member's window never shows Fight; the empty seat is all it has."""
    control = StubControl({souls_dungeon.TPL_EMPTY_SLOT: (900, 200)})
    told = play("souls", control)
    assert told["notices"] == [] and told["errors"] == []


def test_a_lineup_left_for_the_player_is_not_a_stall(play):
    control = StubControl({area_boss.TPL_READY: (1030, 560)})
    told = play("area_boss", control)
    assert told["errors"] == []
    assert len(told["notices"]) == 1 and "Ready" in told["notices"][0]


def test_an_event_that_keeps_changing_screens_runs_on(play):
    control = StubControl()
    shots = [flat(v) for v in (20, 60, 100, 140, 180, 220)]
    told_frames = iter(range(10 ** 9))
    control.last_frame = lambda: shots[next(told_frames) % len(shots)]
    told = play("event", control)
    assert told["notices"] == [] and told["errors"] == []


def test_a_stuck_borrowed_raid_hands_back_to_the_map(play, monkeypatch):
    """The map farm raids on its own thread; a stuck raid must not end it."""
    control = StubControl()
    worker = BUILDERS["exploration"](control, raid_relay=True)
    assert worker._tickets is not None
    heard = []
    worker.set_notice(heard.append)

    def stuck(raider):
        raider._announce("đang kẹt")
        raise StalledError("kẹt")

    monkeypatch.setattr(realm_raid.RealmRaidWorker,
                        "raid_until_out_of_tickets", stuck)
    assert worker._run_raid_loop() is False
    assert heard[0] == "đang kẹt"
    assert len(heard) == 2 and "farm" in heard[1]
    # Tickets still read 30/30, so without this it would walk straight back in.
    assert worker._tickets is None


def test_a_borrowed_raid_is_called_stuck_before_its_time_runs_out():
    """Otherwise the budget always ends it first and nobody is ever told."""
    assert (realm_raid.RealmRaidWorker.STALL_STOP_SECONDS
            < exploration.RAID_BUDGET_SECONDS)
