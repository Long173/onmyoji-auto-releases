"""Exploration (Tham hiem chuong): sweep a chapter map and fight every enemy nest.

One hand-played lap was recorded — 77 frames, `recordings/map/` — and the loop
below is that lap, written down:

    world map          find the chapter's row by its number, press it
                       (chapter_list.py; the list is dragged until it shows)
    chapter panel      press Exploration
    exploration map    press a crossed-swords badge -> straight into battle
    battle             plays itself out
    victory / rewards  "Tap to continue"
    back on the map    next badge; when none is in view, drag sideways
    boss spawns        "Boss Found!", and a badge of its own — taken first
    boss cleared       a reward node may be left on the map — collect it
    reward node        opens a "Claim Reward" scroll; tap outside it to close
    nothing left       the game returns to the world map by itself
    treasure found     sometimes a red chest waits on the world map for five
                       minutes — opened before the next lap

Two things about that flow decide the shape of this file.

**A badge click enters the battle directly.** There is no deploy board and no
confirm drum, unlike Realm Raid or an event — so between the click and the
victory screen there is nothing for the loop to do but wait.

**The map only scrolls horizontally.** Phase correlation over every consecutive
pair of the 77 frames gave dy about 0 throughout, and dx between 40 and 184 px
whenever the view was being dragged against about 0.5 px when it was not. That
gives a sweep with one axis and a dependable edge signal: drag, and if the
picture did not move, that end of the map has been reached.

Recognition is by template, and each one was scored against all 77 frames
before being kept, best-elsewhere in brackets:

    enemy.png        12 frames at 0.97-1.00   (median 0.555)
    onMap.png        14 frames at 0.99-1.00   (median 0.666)
    explore.png       2 frames at 0.99-1.00   (median 0.391)
    tapContinue.png  12 frames at 0.93-1.00   (median 0.311)
    worldMap.png      5 frames at 0.90-1.00   (next best 0.453)
    bossFound.png     2 frames at 1.00        (median 0.587)
    boss.png          see below — re-cut since this table was measured
    mapReward.png     2 frames at 0.86-0.97   (median 0.612)
    claimReward.png   absent from all 77       (best 0.400)

**The boss is not the ordinary badge.** It was worth finding out the hard way:
with only the boss left on a live map, `enemy.png` scored **0.674** on it, so a
loop carrying one badge template fights every nest and then sits in front of the
boss forever. The two are the same motif — crossed swords on a dark disc — but
the boss disc is about 73 px against 48 and carries a scabbard, petals and
colour the plain one does not.

Scaling the plain badge up was tried first, because one scale-tolerant template
would also cover whatever the next chapter's boss looks like. It does not work:
against the live boss the plain badge scores 0.674 at its own size and *falls*
from there — 0.598 at x1.1, 0.546 at x1.2, 0.459 at x1.4. Same position
throughout, so it is finding the right thing and simply disagreeing with it. The
extra artwork is the difference, not the size, and a second template is the
honest answer.

`boss.png` is the **inside of the disc only**, 48 px, with none of the map
around it. The first cut, from a live capture of Chapter 28, was the whole 69 px
square — and a square round a circle carries four corners of whatever map the
badge stands on. On 3.27 a player fought six nests and then swept for minutes,
logging only "Reached the edge of the map", beside a boss on a bamboo-forest
map: the old cut found it in the right place on every frame of their recording
and scored **0.735-0.751**. Comparing the two badges themselves, the whole
squares agreed 0.746 and their insides 0.952. Same artwork; the corners were the
difference.

Cut to the core, measured over that recording, the Chapter 28 frames and every
other frame and fixture on hand: the boss scores 0.903-0.969 wherever it
appears, on four different maps, and nothing else reaches 0.654 — plain nests
included. `red_sword.png`, filed for a long time as an older chapter's nest, is
this same boss badge and scores 0.968; it is the earlier sighting of this bug,
and nobody saw it because that recording never reached the boss.

`onMap.png` is the words "Auto Rotation" in the bottom-left corner, and it is
the one that makes the rest safe: it matched 17 frames — the map, with and
without a nest in view — so "on the map with nothing to fight" is a state the
loop can name instead of guessing.

It is the words and not the pill they sit in, which is the second thing found by
running this against the live game rather than the recording. Cut with the pill's
blue icon included it scored 0.99-1.00 on every recorded frame and then **0.876,
0.879, 0.918 and 0.945 on four live captures** — the icon is a swirl that spins,
and a template holding a moving part scores whatever phase it was cut at. Below
threshold, the whole map branch goes dead and the loop idles in front of a map it
cannot see. Text only, the same frames score 0.936-1.000 with everything else at
0.494, and it finds three map frames the old cut missed.

`claimReward.png` is the one template no recorded frame contains, and the reason
it is here is worth the paragraph. A live run cleared the boss, collected the
reward node, and then spent **110 seconds flipping direction 75 times** — logging
nothing but "Reached the edge of the map" — because the reward opened a modal
scroll the loop could not see. The map's own furniture stays visible behind that
panel, so `onMap` read 0.999 and the loop concluded it was on an empty map;
dragging is what a modal blocks, so every sweep reported no movement and turned
around. Recognising the panel fixes this instance. `STUCK_SWEEPS` is there for
the next one: both ends of a map cannot both be the edge, so a run of sweeps that
move nothing now says so in the log instead of spinning quietly.

**When nothing at all is recognised the loop does nothing**: a battle is in progress, or a screen is
loading, and both resolve on their own. The alternative, clicking a default
point and hoping, is how a stray press lands on a skill mid-battle.

**Raiding in the middle of it.** With `raid_relay` on, every return to the
chapter panel reads the Realm Raid ticket counter in the top bar, and at exactly
30/30 this worker breaks off and runs the raid loop before coming back. Raid
tickets refill on a timer and stop accruing once full, so sitting at 30/30 while
farming a map throws tickets away.

It runs that loop **here, on this thread**, rather than handing the window to the
Realm Raid task. One worker keeps the window, the clock and the callbacks the
whole time, so Stop and Pause behave identically whichever loop is running and
there is no instant where the window belongs to nobody — which a hand-over
between two tasks would have, and which is exactly when a user presses Stop.
:meth:`TaskWorker.share_signals_with` is what makes the borrowed loop answer to
this worker's Stop.

Reading the counter is :mod:`raid_tickets`, and it reads the digits rather than
comparing a picture of the whole box — the difference between "is it full" and
"does it look a bit like full" is the difference between raiding and abandoning a
map to raid with no tickets.

Two limits worth knowing before leaving it unattended:

* **Out of sushi it will not say so.** Every battle costs sushi and the game
  answers an empty larder with a purchase panel, for which there is no template
  here — nothing in the recording shows one. What happens instead is that the
  loop keeps pressing the same badge and the badge stays put, so the stall
  guard below logs it. That is a symptom, not a diagnosis.
* **The reward node is the one from Chapter 28 on Hard.** Whether every chapter
  leaves one behind, and whether it always carries the same chest, is not
  known — only that this one does and that the game does not always hand the
  reward over unprompted.
* **The count is battles entered, not battles won.** A defeat also clears the
  badge from the map, and the loop cannot tell the two apart. It does at least
  not count a press that never started a fight — see :meth:`_enter_battle`.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Optional, Tuple

import cv2
import numpy as np

import geometry
import wanted_invite
from chapter_list import TPL_CHAPTER_WORD, ChapterList
from game_control import CaptureError, GameControl
from paths import template
from stall import StalledError
from task_worker import Callback, TaskWorker
from raid_tickets import TicketReader
from i18n import tr

logger = logging.getLogger(__name__)

TPL_ENEMY = template("Exploration", "enemy.png")
TPL_ON_MAP = template("Exploration", "onMap.png")
TPL_EXPLORE = template("Exploration", "explore.png")
TPL_TAP_CONTINUE = template("Exploration", "tapContinue.png")
TPL_WORLD_MAP = template("Exploration", "worldMap.png")
TPL_BOSS_FOUND = template("Exploration", "bossFound.png")
TPL_BOSS = template("Exploration", "boss.png")
TPL_MAP_REWARD = template("Exploration", "mapReward.png")
TPL_CLAIM_REWARD = template("Exploration", "claimReward.png")
TPL_RAID_ENTRY = template("Exploration", "raidEntry.png")
# "Treasure Found!": the red chest in the world map's left column.
TPL_TREASURE = template("Exploration", "treasure.png")
# The same chest standing on the map itself, without its countdown.
TPL_TREASURE_ON_MAP = template("Exploration", "treasureMap.png")
# The game's usual reward bag, shared with the Secret Zone.
TPL_REWARD_BAG = template("SecretZone", "rewardBag.png")
# The red X on the Realm Raid board, shared with the raid task.
TPL_RAID_BOARD_CLOSE = template("RealmRaid", "exit.png")
# OK on a dialog drawn over that board — in practice "Raid log progress will be
# reset if you refresh. Continue?", left open by a relay raid that pressed
# Refresh. It swallows every click, the X's included. Shared with the raid task.
TPL_RAID_CONFIRM_OK = template("RealmRaid", "ok.png")

# --- Tuning ----------------------------------------------------------------
# Thresholds. 0.9 everywhere the measured gap is wide; the world map is the one
# exception at 0.85, because the fifth frame that really is the world map scored
# 0.905 while the best frame that is not scored 0.453. Anything in between would
# do; 0.85 sits in the middle of a gap half the scale wide.
THRESHOLD = 0.9
# The exploration map can be drawn smaller than the captures the badge
# templates were cut from: one player's map showed every badge at about 0.88 of
# its size while the UI on top stayed full size, so it is the map's own zoom.
# There the plain nest scored 0.835 and the boss 0.639 at full size, both under
# their cut-offs, and that run fought four nests then swept for an hour beside
# a nest and the boss it could not see. Badges are looked for at each of these
# sizes; the best one counts.
#
# Measured before trusting it, over 224 frames of the chapter-28 map. Nests
# score 0.977 and up; the best a frame with no nest scores at any of these
# sizes is 0.804 (a glowing badge). The boss scores 0.89-0.93; without it, at
# most 0.643. On the zoomed-out player's frame, at 0.88: nest 0.988, boss 0.887
# — a lossy screen recording, so a live capture should do better.
MAP_SCALES = (1.0, 0.94, 0.88, 0.82)
WORLD_MAP_THRESHOLD = 0.85
# The disc core scores 0.903-0.969 on every frame the boss is in — all of them
# lossy recordings, so live should do better — against 0.654 for the best of
# about 2,000 frames and fixtures it is absent from. 0.8 sits in that gap, a
# little nearer the top, because another chapter's rendering is the likelier
# surprise than something new that looks like the boss.
BOSS_THRESHOLD = 0.8
# Glowing nests: a bright gold arc sweeps round the rim of some badges, and the
# player wants those fought before anything else. See `glow_sectors`.
#
# GLOW_FLOOR is the nest match a glowing badge has to clear first. The plain
# template covers only the 48px core, which the arc partly washes out: glowing
# badges scored 0.77-0.90 on a live map against 0.98-1.00 for plain ones. The
# boss badge in `red_sword.png` (long taken for an older chapter's nest), which
# has gold trim and no glow, scored 0.65 — so 0.72 keeps it out while letting
# every glowing badge in.
GLOW_FLOOR = 0.72
# How much of the rim the arc must cover, in slices of GLOW_SLICES. Measured:
# plain 1-8, glowing 14-19 across one sweep of the arc, the red-sword boss 12.
GLOW_SLICES = 24
GLOW_SECTORS = 13
# The rim band the arc runs in, in reference pixels from the badge centre. The
# opaque disc ends at about 36; inside 29 the sword art carries gold of its own.
GLOW_RING = (29, 39)
# What counts as the arc's gold: yellow-orange, saturated, and near white-hot.
# The brightness bar is what keeps the sword's own brass hilt out of it.
GLOW_HUE = (10, 38)
GLOW_MIN_SATURATION = 60
GLOW_MIN_VALUE = 210

# The reward node scored 0.969 on the recorded frame it appears in and 1.000 on
# the live capture it was cut from, against 0.692 for the best map frame with no
# reward on it — 0.781 once every size in MAP_SCALES is tried. On a player's
# zoomed-out map it scored 0.98 at 88-92% and only about 0.85 at full size.
REWARD_THRESHOLD = 0.85
# The treasure chest left after a chapter, cut from a player's video. There it
# scored 0.91-1.00 while waiting on the world map (0.83 with the game's cursor on
# it) against 0.60 for anything else, the exploration map's own small chest
# included, and 0.49 at most over 3,653 recorded frames.
#
# The icon in the left column is tried first. It holds about three entries, and on
# a live run two "Demon Force" ones pushed the chest out of sight, so the chest
# standing on the map is the second place to look: 0.96-1.00 there, 0.68 at most
# over the same recorded frames.
TREASURE_ON_MAP_THRESHOLD = 0.85
TREASURE_MAP_REGION = ((110, 110), (910, 540))
TREASURE_THRESHOLD = 0.8
TREASURE_REGION = geometry.left(((0, 110), (170, 560)))
REWARD_BAG_THRESHOLD = 0.9
REWARD_BAG_REGION = ((380, 330), (740, 600))
REWARD_BAG_TAP = geometry.bottom((560, 612))
# The character walks to the chest before it opens: the bag came 2.4 s after the
# press in the video, from a chest close by.
TREASURE_SECONDS = 12.0
TREASURE_POLL_SECONDS = 0.6
# The left column fades in after the world map does: on a live run the chapter
# was pressed while its icons were still see-through, which would have missed a
# chest. "Treasure Found!" also covers the one on the map for its first 1.2 s.
# So the first look of each visit is repeated this many times, this far apart.
TREASURE_FADE_SECONDS = 0.7
TREASURE_FADE_LOOKS = 4
# Presses that open nothing before leaving the chest alone for this lap.
TREASURE_ATTEMPTS = 3
# The Realm Raid button on the world map's bottom strip. It doubles as the
# second way of recognising the world map itself, and it is the better of the
# two: an opaque icon, where `worldMap.png` — a half-transparent tab strip that
# takes on whatever is behind it — fell to 0.710 over a pale one. Neither is
# enough alone, so both are consulted; see :meth:`_on_world_map`.
#
# It is the only way to the raid board: players reorder that strip, so there is
# no fixed place to press. The template is the scroll and the word "Realm" only.
# The first cut also held "Raid" and the strip around it, and on BlueStacks a
# map label drawn behind the strip sank it to 0.849 — under the old 0.9, which
# sent every press to a fixed coordinate. This cut scores 0.916-1.000 on every
# world map recorded, PC and emulator; nothing else, the strip's other icons
# included, goes above 0.49. A crossfade between screens reached 0.71, and not
# pressing during one is right.
RAID_ENTRY_THRESHOLD = 0.8
# The Realm Raid board's red X, looked for only around where the board draws it.
# On real boards — individual, guild, one with a card's popup open — it scored
# 0.978-0.989 there; over every other screen recorded for this app (the
# exploration map and panels, the town, Duel, the souls room, the Demon Parade)
# the best anything managed in that spot was 0.639.
RAID_BOARD_THRESHOLD = 0.85
RAID_BOARD_CLOSE_REGION = ((988, 58), (1122, 178))
# Tries at a navigation step before giving up and going back to farming.
NAV_ATTEMPTS = 3
NAV_SETTLE_SECONDS = 2.5
# How long the borrowed raid loop may run before this worker takes the window
# back. It is a safety net, not a schedule: the raid loop ends on its own when
# tickets run out, and a full 30 tickets takes nowhere near this long.
#
# It exists because a loop that cannot end is not hypothetical here. A live run
# left the raid pressing the same attack button 107 times with no way out — that
# particular hole is closed now, but the map farm should not be able to hang on
# the next one. Overrunning costs a wasted quarter hour; hanging costs the night.
RAID_BUDGET_SECONDS = 15 * 60
RAID_WATCH_POLL_SECONDS = 0.5

# A drag of at least this many pixels counts as the view having moved. Real
# drags in the recording shifted 40-184 px and a static pair shifted 0.5, so
# there is nothing delicate about where this sits.
MOVED_PIXELS = 8.0

IDLE_SECONDS = 1.5          # nothing recognised: a battle or a loading screen
AFTER_CLICK_SECONDS = 1.0   # a badge press, before checking it took effect
# How long to keep checking that the map has gone after pressing a badge, and how
# often. A fixed wait was tried first and is why this exists: at two seconds a
# live run pressed one badge twice — "Nest 7 at (833, 251)" and then "Nest 8 at
# (833, 251)" 2.3 s later — because the map was still up when the second pass
# looked. The stray press lands on the battle and does nothing, but the count
# tells you eleven battles when there were ten, and a count that drifts is worse
# than no count. Waiting for the map to actually go also gives the time back on
# every transition faster than the fixed wait.
HANDOVER_SECONDS = 8.0
HANDOVER_POLL_SECONDS = 0.6
AFTER_TAP_SECONDS = 1.0     # a reward screen dismissed
AFTER_ENTER_SECONDS = 3.0   # the chapter loading in
AFTER_DRAG_SECONDS = 0.6    # the map coasting to a stop
POPUP_SETTLE_SECONDS = 1.0

# The chapter farmed when nobody chose one: the last, where the list rests.
DEFAULT_CHAPTER = 28
# The chapter list's "Chapter" word, as the world map's third signal. Over every
# recorded frame: 0.979 and up on the world map, 0.566 at most anywhere else —
# bar one, the cross-fade into a chapter panel at 0.886, which this keeps out
# too. It is opaque white on a dark band, so it holds where the other two sink:
# on a live map over green countryside the tab strip read 0.794 and the Realm
# Raid icon 0.74, both under their cut-offs, and the loop stood on a world map
# it could not see.
CHAPTER_LIST_THRESHOLD = 0.93
# The chapter list coasts after a drag; read it before then and the rows are
# still moving. 1.2 s was enough on every drag of a live list.
LIST_SETTLE_SECONDS = 1.2
# Drags, and taps on the Main tab, spent looking for the chapter before giving
# up. The whole list is eleven drags end to end, so this is room for one full
# pass each way; past it the chapter is not in the list — not unlocked yet.
CHAPTER_SEARCH_MOVES = 24
# Drags in a row that left the list reading exactly as before. The list has an
# end, and an account only lists the chapters it has opened: one that has
# reached Chapter 21 shows 19, 20, 21 at the bottom however hard it is dragged.
# Two rather than one, so a single drag the game did not take is not mistaken
# for the end.
END_OF_LIST_DRAGS = 2

# Sweeps in a row that moved nothing before saying so out loud. Two full
# direction cycles: a real edge flips once and the next sweep moves, so anything
# past this means the map is not scrolling at all — something is covering it.
# The number exists because the alternative was measured: a live run spent 110
# seconds flipping direction 75 times behind a panel this loop could not see, and
# logged nothing but "Reached the edge of the map" over and over.
STUCK_SWEEPS = 4

LOOP_LOG_EVERY = 30
# Passes with nothing to show before saying so. At IDLE_SECONDS a battle spans
# a handful of them, so this has to be well clear of one battle: 40 passes is
# about a minute of a screen the loop cannot act on, which no normal step
# reaches.
STALL_PASSES = 40


def glow_sectors(frame: np.ndarray, centre: Tuple[int, int],
                 scale: float = 1.0) -> Optional[int]:
    """How many angular slices of a badge's rim carry the glow's bright gold.

    Counted by slice rather than measured as an amount, because the glow is not
    a ring: it is a comet-shaped arc sweeping round the badge, at a different
    angle every frame. Two measures that ignored that were tried first and
    failed. Rim brightness separated the live map cleanly, 77 against 145, and
    then read 115-121 on a red-sword boss badge that does not glow at all. A template of a glowing badge scored its own kind 0.13-0.64,
    because the arc it was cut with had moved on.

    How much of the rim the arc covers survives the rotation: 14-19 of 24
    slices on a glowing badge, 1-8 on a plain one, where the only gold is a
    corner of the sword's hilt.

    None when the badge is too near the frame's edge to see the whole rim —
    half a rim cannot be counted honestly.
    """
    r_in = GLOW_RING[0] * scale
    r_out = GLOW_RING[1] * scale
    pad = int(np.ceil(r_out)) + 1
    cx, cy = int(round(centre[0])), int(round(centre[1]))
    y0, y1, x0, x1 = cy - pad, cy + pad, cx - pad, cx + pad
    if y0 < 0 or x0 < 0 or y1 > frame.shape[0] or x1 > frame.shape[1]:
        return None
    hsv = cv2.cvtColor(frame[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    yy, xx = np.mgrid[-pad:pad, -pad:pad]
    distance = np.hypot(xx, yy)
    hue, saturation, value = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    lit = ((distance >= r_in) & (distance < r_out)
           & (hue >= GLOW_HUE[0]) & (hue <= GLOW_HUE[1])
           & (saturation >= GLOW_MIN_SATURATION) & (value >= GLOW_MIN_VALUE))
    slices = ((np.degrees(np.arctan2(yy, xx)) + 360) % 360
              * GLOW_SLICES / 360).astype(int)
    return len(set(slices[lit].tolist()))


def is_glowing(frame: np.ndarray, centre: Tuple[int, int],
               scale: float = 1.0) -> bool:
    """Whether the badge at ``centre`` is one of the glowing nests."""
    covered = glow_sectors(frame, centre, scale)
    return covered is not None and covered >= GLOW_SECTORS


class ExplorationWorker(TaskWorker):
    """Fights its way across one chapter's exploration map, then does it again."""

    def __init__(
        self,
        hwnd: int,
        chapter: int = DEFAULT_CHAPTER,
        accept_wanted_quest: bool = False,
        raid_relay: bool = False,
        on_finished: Callback = None,
        on_error: Callback = None,
        control: Optional[GameControl] = None,
    ) -> None:
        super().__init__("ExplorationWorker", hwnd, control, on_finished, on_error)
        self._accept_wanted_quest = accept_wanted_quest
        self._raid_relay = raid_relay
        # Built once, because it loads three glyph templates off disk. None when
        # the option is off, which is also what switches the check off entirely.
        self._tickets = (TicketReader(self._control, self._control.client)
                         if raid_relay else None)
        self._raids = 0

        self._chapter = int(chapter)
        self._chapters = ChapterList(self._control, self._geometry)
        self._list_moves = 0
        # The reading before the last drag, and how many drags in a row have
        # left it unchanged. See END_OF_LIST_DRAGS.
        self._last_view: Optional[list] = None
        self._still_drags = 0
        self._list_top =self._geometry.point(geometry.EXPLORATION_CHAPTER_DRAG_TOP)
        self._list_bottom = self._geometry.point(geometry.EXPLORATION_CHAPTER_DRAG_BOTTOM)
        self._main_tab = self._geometry.point(geometry.EXPLORATION_MAIN_TAB)
        self._chapter_list = self._geometry.region(geometry.EXPLORATION_CHAPTER_LIST)
        self._drag_left = self._geometry.point(geometry.EXPLORATION_DRAG_LEFT)
        self._drag_right = self._geometry.point(geometry.EXPLORATION_DRAG_RIGHT)
        self._map_area = self._geometry.region(geometry.EXPLORATION_MAP_AREA)
        self._claim_dismiss = self._geometry.point(
            geometry.EXPLORATION_CLAIM_DISMISS_POINT
        )
        self._back_arrow = self._geometry.point(geometry.EXPLORATION_BACK_ARROW)
        self._raid_close = self._geometry.point(geometry.RAID_CLOSE_POINT)
        self._raid_close_region = self._geometry.region(RAID_BOARD_CLOSE_REGION)
        self._treasure_region = self._geometry.region(TREASURE_REGION)
        self._treasure_map_region = self._geometry.region(TREASURE_MAP_REGION)
        self._bag_region = self._geometry.region(REWARD_BAG_REGION)
        self._bag_tap = self._geometry.point(REWARD_BAG_TAP)

        self._nests = 0
        self._rewards = 0
        self._treasure_tries = 0
        self._treasure_looked = False   # this visit has waited for a chest
        # Entries into the exploration map, counted where the loop actually
        # presses Exploration. It used to count returns to the world map, which
        # under-reported: a finished chapter sometimes drops back to the world
        # map and sometimes straight to the chapter panel, and only the first
        # was being seen. A live run showed twelve nests over "0 laps".
        self._entries = 0
        self._invites_handled = 0
        # +1 sweeps the view one way, -1 the other. Flipped on reaching an edge.
        self._direction = 1
        self._idle_passes = 0
        self._still_sweeps = 0

    @property
    def progress(self) -> int:
        """Enemy nests entered. See the module docstring: entered, not won."""
        return self._nests

    def run(self) -> None:
        logger.info(
            "Exploration starting — chapter %d — %s",
            self._chapter, self._control.describe(),
        )
        self._begin_timing()
        try:
            self._loop()
        except Exception as exc:  # noqa: BLE001 - surfaced to the UI below
            logger.exception("Exploration crashed")
            self._notify(self._on_error, str(exc))
            return
        finally:
            self._end_timing()
            self._control.close()
        logger.info(
            "Exploration stopped after %d nests, %d rewards, %d raids "
            "over %d entries",
            self._nests, self._rewards, self._raids, self._entries,
        )

    # ---------- main loop ----------

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            self._wait_while_paused()
            if self._stop_event.is_set():
                break
            self._iteration += 1
            if self._iteration % LOOP_LOG_EVERY == 1:
                logger.info(
                    "loop iter=%d nests=%d rewards=%d entries=%d",
                    self._iteration, self._nests, self._rewards, self._entries,
                )
            try:
                self._control.begin_frame()
                self._step()
                self._end_pass()
            except CaptureError:
                # Transient: the window resized, was minimised, or is being
                # rebuilt. Nothing to read this pass.
                self._capture_failed(IDLE_SECONDS)
            finally:
                self._control.end_frame()

    def _step(self) -> None:
        """One pass. Ordered so the screens that block everything go first."""
        if self._holding_for_the_cursor():
            return
        for act in (
            self._handle_wanted_invite,
            self._dismiss_reward,
            self._close_claim_panel,
            self._leave_a_raid_board,
            self._raid_if_tickets_are_full,
            self._enter_chapter,
            self._work_the_map,
            self._open_treasure,
            self._open_chapter,
        ):
            if act():
                self._idle_passes = 0
                return
        self._wait_it_out()

    # ---------- the screens ----------

    def _dismiss_reward(self) -> bool:
        """A victory or reward screen: tap the words it is asking to be tapped."""
        target = self._control.find(TPL_TAP_CONTINUE, THRESHOLD)
        if target is None:
            return False
        self._stall.moved_on("reward")
        self._control.click(target)
        self._sleep(AFTER_TAP_SECONDS)
        return True

    def _close_claim_panel(self) -> bool:
        """Close the "Claim Reward" scroll a reward node opens.

        It has to be handled by name, because it does not look like a screen the
        loop is stuck on: the panel is modal but the map's own furniture stays
        visible behind it, so ``onMap`` still matches at 0.999 and the loop
        happily decides it is on an empty map and starts dragging. Dragging is
        exactly what a modal blocks, so the sweep reads "the view did not move",
        turns around, and does that forever.

        The tap goes outside the panel. Tapping the panel — its title included —
        leaves it open; both were tried live.
        """
        if self._control.find(TPL_CLAIM_REWARD, THRESHOLD) is None:
            return False
        logger.info("Closing the reward panel")
        self._control.click(self._claim_dismiss)
        self._sleep(AFTER_TAP_SECONDS)
        return True

    def _leave_a_raid_board(self) -> bool:
        """On the Realm Raid board outside a relay: close it and go farm.

        A run started from the raid board did nothing at all. No step here
        recognised it, so the loop waited for it to go away — reported by a
        player who had spent their tickets, pressed Start on the board at 0/30,
        and expected the map farm to take it from there. It now leaves the way a
        relay raid does, and the world map step opens the chapter; if the
        tickets are full by then, the chapter panel sends it back to raid.

        A relay raid never reaches this: it runs to the end inside
        :meth:`_raid`, which leaves the board itself before the loop resumes.
        """
        if self._control.find(TPL_RAID_BOARD_CLOSE, RAID_BOARD_THRESHOLD,
                              region=self._raid_close_region) is None:
            return False
        logger.info("On the Realm Raid board — closing it to go and farm")
        self._leave_the_raid_board()
        return True

    def _raid_if_tickets_are_full(self) -> bool:
        """On the chapter panel with 30/30 raid tickets: go and spend them.

        The counter only exists on this screen, which is why the check lives
        here rather than in the loop at large — and once a lap is the right
        cadence for it anyway. Tickets refill on a timer and stop accruing at
        30, so every minute spent at 30/30 is a wasted ticket.

        Anything other than a confident "full" carries on farming. That includes
        the counter being unreadable: see :mod:`raid_tickets` for why the two
        are kept apart.
        """
        if self._tickets is None:
            return False
        if self._control.find(TPL_EXPLORE, THRESHOLD) is None:
            return False
        verdict = self._tickets.is_full()
        # Logged every lap: the reading used to be silent, and a counter that was
        # never read as full looked exactly like a counter that never was.
        logger.info("Raid tickets on the chapter panel: %s", {
            True: "30/30 — going to raid", False: "not full",
        }.get(verdict, "unreadable"))
        if verdict is not True:
            return False
        self._raid()
        return True

    def _raid(self) -> None:
        """Walk to the raid board, run the raid loop here, walk back.

        Not a handover to the other task: this worker keeps the window, the
        clock and the callbacks throughout, so Stop and Pause behave the same
        whichever loop happens to be running, and there is no moment where the
        window belongs to nobody.

        The walk is the part that was missing at first. The raid loop knows what
        to do once the board is up, but it cannot reach the board from a chapter
        panel — left to itself it simply sat in front of one for the whole run.
        So the route is walked explicitly, and every step is confirmed before the
        next: a navigation that presses on regardless is how a stray press ends
        up on the town screen opening Settings over everything, which is what
        happened while the route was being measured.
        """
        if not self._reach_the_raid_board():
            logger.warning("Could not reach the raid board — carrying on farming")
            return
        self._raids += 1
        logger.info("Tickets are 30/30 — raid %d starting", self._raids)
        spent = self._run_raid_loop()
        if self._stop_event.is_set():
            return
        logger.info(
            "Raid %d %s — leaving the board",
            self._raids,
            "done (out of tickets)" if spent else "ended early",
        )
        self._leave_the_raid_board()

    def _run_raid_loop(self) -> bool:
        import realm_raid

        raider = realm_raid.RealmRaidWorker(
            hwnd=self._control.hwnd,
            auto_refresh=True,
            stop_when_out_of_tickets=True,
            accept_wanted_quest=self._accept_wanted_quest,
            control=self._control,
        )
        # Pause is shared outright: whichever loop is running should hold still.
        self.share_pause_with(raider)
        # Its own watch tells the player about a stuck raid, through this
        # worker's line to them.
        raider.set_notice(self._on_notice)
        # Stop is *relayed* rather than shared, which is the difference that
        # matters. Sharing it would mean the only way to end an overrunning raid
        # was to end this worker too; relaying lets the window be taken back
        # while the map farm carries on.
        guard = threading.Event()
        raider._stop_event = guard
        deadline = time.monotonic() + RAID_BUDGET_SECONDS
        watcher = threading.Thread(
            target=self._watch_raid, args=(guard, deadline),
            name="ExplorationRaidWatch", daemon=True,
        )
        watcher.start()
        try:
            return raider.raid_until_out_of_tickets()
        except StalledError as exc:
            # The raid is stuck, not the map farm: leave the board and go on.
            # Without raiding again — the tickets still read 30/30, so the next
            # lap would walk straight back into the same stall.
            logger.warning("The raid got nowhere — farming only for the rest "
                           "of this run (%s)", exc)
            self._tickets = None
            self._announce(tr("Phá kết giới bị kẹt nên tạm bỏ qua. Tác vụ vẫn "
                           "farm map tiếp, không đi phá nữa cho tới lần chạy sau."))
            return False
        finally:
            guard.set()          # releases the watcher
            self._control.invalidate_frame()
            # The raid kept its own time; none of it was this loop standing still.
            self._stall.restart()

    def _watch_raid(self, guard: threading.Event, deadline: float) -> None:
        """Stop the borrowed loop when this worker stops, or when it overruns."""
        while not guard.is_set():
            if self._stop_event.wait(RAID_WATCH_POLL_SECONDS):
                guard.set()
                return
            if time.monotonic() >= deadline:
                logger.warning(
                    "The raid has run for %.0f minutes without ending — taking "
                    "the window back and going to farm",
                    RAID_BUDGET_SECONDS / 60,
                )
                guard.set()
                return

    def _reach_the_raid_board(self) -> bool:
        """Chapter panel -> world map -> raid board, checking after each press."""
        # Out of the chapter panel. The arrow is only safe to press while that
        # panel is confirmed up: one screen further back the same coordinate is
        # the player's portrait, and it opens Settings over the whole game.
        if self._control.find(TPL_EXPLORE, THRESHOLD) is None:
            return False
        self._control.click(self._back_arrow)
        self._sleep(NAV_SETTLE_SECONDS)

        for _ in range(NAV_ATTEMPTS):
            if self._stop_event.is_set():
                return False
            # Only ever where the button was seen. Players reorder the strip,
            # so a remembered position presses some other feature's button.
            entry = self._control.find(TPL_RAID_ENTRY, RAID_ENTRY_THRESHOLD)
            if entry is not None:
                self._control.click(entry)
                self._sleep(NAV_SETTLE_SECONDS)
                # The button is gone once the board is up, which is the only
                # confirmation available: the board itself is the raid task's
                # business, not this one's.
                return self._control.find(TPL_RAID_ENTRY, RAID_ENTRY_THRESHOLD) is None
            self._sleep(NAV_SETTLE_SECONDS)
        if self._on_world_map():
            self._stop_raiding()
        return False

    def _stop_raiding(self) -> None:
        """The world map is up and Realm Raid is not on its strip: stop trying.

        Players can take it off the strip altogether. Trying again would never
        farm at all: the world map opens the chapter, the chapter panel reads
        30/30, and the walk comes straight back here — every lap.
        """
        logger.warning(
            "On the world map but the Realm Raid button is not on its bottom "
            "strip — raiding is off for the rest of this run; put Realm Raid "
            "back on the strip to have it raid"
        )
        self._tickets = None

    def _leave_the_raid_board(self) -> None:
        """Close the board and get back to the world map.

        The board ignores the top-left arrow entirely — pressing it there does
        nothing, measured — so this is the red X on its right-hand edge, pressed
        until the world map answers.

        A dialog over the board is answered first: it takes every click, so
        pressing the X under it does nothing, and one live run did exactly that
        for three hours. OK is what the raid that opened it was asking for.
        """
        for _ in range(NAV_ATTEMPTS):
            if self._stop_event.is_set() or self._on_world_map():
                return
            confirm = self._control.find(TPL_RAID_CONFIRM_OK, THRESHOLD)
            if confirm is not None:
                logger.info("A dialog is over the raid board — pressing OK first")
                self._control.click(confirm)
            else:
                self._control.click(self._raid_close)
            self._sleep(NAV_SETTLE_SECONDS)
        if not self._on_world_map():
            logger.warning(
                "Still not back on the world map after the raid — the loop will "
                "carry on from whatever screen this is"
            )

    def _enter_chapter(self) -> bool:
        """The chapter panel is open: press Exploration to go in.

        The difficulty toggle beside it is left alone — the game remembers the
        last one chosen, so whatever the user set by hand is what runs.
        """
        target = self._control.find(TPL_EXPLORE, THRESHOLD)
        if target is None:
            return False
        self._entries += 1
        self._treasure_tries = 0
        self._treasure_looked = False
        logger.info("Entering the chapter (%d)", self._entries)
        self._control.click(target)
        self._sleep(AFTER_ENTER_SECONDS)
        return True

    def _work_the_map(self) -> bool:
        """On the exploration map: fight what is in view, or go looking."""
        if self._control.find(TPL_ON_MAP, THRESHOLD) is None:
            return False
        if self._control.find(TPL_BOSS_FOUND, THRESHOLD) is not None:
            logger.info("Boss found")
        # The boss goes first whenever it is on screen, ahead of any ordinary
        # nest still standing. The banner announces it as soon as it spawns
        # rather than once the map is clear — both badges were in view together
        # in the recording — so this is a real choice, and it is the user's:
        # beating the boss ends the chapter, and the chapter is what the lap is
        # for. Nests left behind cost nothing, where clearing them all first
        # spends sushi and minutes on the way to the same reward.
        # A reward node before any fight: it is free, and it is what the lap was
        # for. Beating the boss can leave one behind on the map — the game does
        # not always hand the chapter's reward over by itself.
        # Every size, like the badges: the chest shrinks with a zoomed-out map
        # too, and at full size it scored right on the cut-off there — a player
        # on 3.22 watched the loop sweep past two of them for two minutes.
        target = self._control.find(TPL_MAP_REWARD, REWARD_THRESHOLD,
                                    scales=MAP_SCALES)
        if target is not None:
            self._rewards += 1
            logger.info("Reward %d at %s — collecting", self._rewards, target)
            self._control.click(target)
            self._sleep(AFTER_TAP_SECONDS)
            return True
        # Glowing nests ahead of the boss, which reverses the order the comment
        # above describes for ordinary nests — and that is the point. Beating
        # the boss ends the chapter, so a glowing nest still standing at that
        # moment is lost, and fighting it is what the player asked for.
        target = self._glowing_nest()
        if target is not None:
            return self._enter_battle(target, "Glowing nest")
        target = self._control.find(TPL_BOSS, BOSS_THRESHOLD, scales=MAP_SCALES)
        if target is not None:
            return self._enter_battle(target, "Boss")
        target = self._control.find(TPL_ENEMY, THRESHOLD, scales=MAP_SCALES)
        if target is not None:
            return self._enter_battle(target, "Nest")
        self._sweep()
        return True

    def _glowing_nest(self):
        """A glowing nest in view, or None.

        Every nest is looked at, not just the best match. The plain template
        scores a plain badge 0.98-1.00 and a glowing one at most 0.90, so asking
        for the single best always answered with a plain nest — and the 0.9
        cut-off the plain nests use left a glowing one on its own mostly out of
        reach. Lowered here to GLOW_FLOOR, which is safe only because nothing is
        fought on that score alone: it must also show the glow.
        """
        nests = self._control.find_all(TPL_ENEMY, threshold=GLOW_FLOOR,
                                       scales=MAP_SCALES)
        if not nests:
            return None
        try:
            frame = self._control.full_shot()
        except CaptureError:
            return None
        scale = self._geometry.scale[0]
        for point in nests:
            if is_glowing(frame, point, scale):
                return point
        return None

    def _enter_battle(self, target, what: str) -> bool:
        """Press a badge. There is no deploy board — this is the fight starting.

        Counted only once the map has actually gone. Some presses do not take —
        (1040, 259) near the right edge missed on roughly half the tries across
        three live runs — and counting the press rather than the battle reported
        five nests for four fights. The retry happens either way: the next pass
        sees the badge still standing and presses it again.
        """
        self._control.click(target)
        if not self._await_handover():
            logger.info("%s at %s — the press did not take; will try again",
                        what, target)
            return True
        self._nests += 1
        self._stall.moved_on("nest")
        logger.info("%s %d at %s", what, self._nests, target)
        return True

    def _await_handover(self) -> bool:
        """Wait until the map has gone. False if it never did.

        Not a fixed wait: see ``HANDOVER_SECONDS``.
        """
        self._sleep(AFTER_CLICK_SECONDS)
        waited = AFTER_CLICK_SECONDS
        while waited < HANDOVER_SECONDS and not self._stop_event.is_set():
            if self._control.find(TPL_ON_MAP, THRESHOLD) is None:
                return True
            self._sleep(HANDOVER_POLL_SECONDS)
            waited += HANDOVER_POLL_SECONDS
        return False

    def _on_world_map(self) -> bool:
        """Either of the two world-map signals. Neither is dependable alone.

        `worldMap.png` is the "Main | Gameplay" tab strip, which is
        half-transparent: over a pale stretch of map it drops to 0.710, under
        threshold, and the loop then sits on a world map it cannot see.
        `raidEntry.png` is an opaque icon and holds up across backgrounds, but it
        missed one recorded frame at 0.758. No other screen scores above 0.53 on
        either, so taking the pair as an OR costs nothing.

        Both did sink together on a live map, so the chapter list is the third:
        see CHAPTER_LIST_THRESHOLD.
        """
        return (
            self._control.find(TPL_WORLD_MAP, WORLD_MAP_THRESHOLD) is not None
            or self._control.find(TPL_RAID_ENTRY, RAID_ENTRY_THRESHOLD) is not None
            or self._control.find(TPL_CHAPTER_WORD, CHAPTER_LIST_THRESHOLD,
                                  region=self._chapter_list) is not None
        )

    def _open_treasure(self) -> bool:
        """A treasure chest waits on the world map: open it before moving on.

        It stands for five minutes, and the loop used to go straight back into
        the chapter past it. The world map still matches while the chest is being
        walked to and behind its reward, so this waits for the bag itself:
        going on early would open the chapter instead.
        """
        if self._treasure_tries >= TREASURE_ATTEMPTS:
            return False
        if not self._on_world_map():
            return False
        target = self._find_treasure()
        if not self._treasure_looked:
            for _ in range(TREASURE_FADE_LOOKS):
                if target is not None or self._stop_event.is_set():
                    break
                self._sleep(TREASURE_FADE_SECONDS)
                target = self._find_treasure()
        self._treasure_looked = True
        if target is None:
            return False
        if self._control.click(target) is False:
            return True                 # the player's cursor is in the way
        self._treasure_tries += 1
        logger.info("Treasure chest at %s — opening", target)
        if not self._await_the_bag():
            logger.info("The treasure chest did not open (try %d of %d)",
                        self._treasure_tries, TREASURE_ATTEMPTS)
            return True
        self._rewards += 1
        self._treasure_tries = 0
        self._stall.moved_on("treasure")
        logger.info("Treasure collected (reward %d)", self._rewards)
        for _ in range(TREASURE_ATTEMPTS):
            self._sleep(AFTER_TAP_SECONDS)
            if self._stop_event.is_set() or not self._sees_the_bag():
                break
            self._control.click(self._bag_tap)
        return True

    def _find_treasure(self):
        return (self._control.find(TPL_TREASURE, TREASURE_THRESHOLD,
                                   region=self._treasure_region)
                or self._control.find(TPL_TREASURE_ON_MAP, TREASURE_ON_MAP_THRESHOLD,
                                      region=self._treasure_map_region))

    def _await_the_bag(self) -> bool:
        """Wait for the opened chest's reward. False if it never came."""
        waited = 0.0
        while waited < TREASURE_SECONDS and not self._stop_event.is_set():
            self._sleep(TREASURE_POLL_SECONDS)
            waited += TREASURE_POLL_SECONDS
            if self._sees_the_bag():
                return True
        return False

    def _sees_the_bag(self) -> bool:
        return self._control.find(TPL_REWARD_BAG, REWARD_BAG_THRESHOLD,
                                  region=self._bag_region) is not None

    def _open_chapter(self) -> bool:
        """Back on the world map, which means the chapter finished. Open it again.

        Found by reading the chapter list rather than clicked at a saved point:
        see :mod:`chapter_list`. Not in view, the list is dragged towards it and
        read again on the next pass.
        """
        if not self._on_world_map():
            return False
        rows = self._chapters.read()
        for number, point in rows:
            if number == self._chapter:
                logger.info("On the world map — opening Chapter %d", number)
                self._control.click(point)
                self._list_moves = 0
                self._last_view, self._still_drags = None, 0
                self._sleep(AFTER_ENTER_SECONDS)
                return True
        self._look_for_chapter([number for number, _ in rows])
        return True

    def _look_for_chapter(self, in_view) -> None:
        """Move the list one step towards the chapter, or give up on it."""
        if self._list_moves >= CHAPTER_SEARCH_MOVES:
            raise RuntimeError(
                tr("Không tìm thấy Chương %d trong danh sách bên phải bản đồ — "
                "chương này có thể chưa mở") % self._chapter)
        self._list_moves += 1
        if not in_view:
            # Nothing readable: the Gameplay tab is showing its own list, or
            # this one has not stopped moving. Main is harmless to press either
            # way, and the settle covers the second case.
            logger.info("Chapter list not readable — pressing the Main tab")
            self._control.click(self._main_tab)
            self._last_view, self._still_drags = None, 0
            self._sleep(LIST_SETTLE_SECONDS)
            return
        self._stop_at_the_end_of_the_list(in_view)
        towards_first = self._chapter < in_view[0]
        start, end = ((self._list_top, self._list_bottom) if towards_first
                      else (self._list_bottom, self._list_top))
        logger.info("Chapter %d is not in view (%s) — scrolling the list %s",
                    self._chapter, ", ".join(map(str, in_view)),
                    "up" if towards_first else "down")
        if self._control.drag(start, end):
            self._last_view = list(in_view)
        else:
            # Withheld for the player's cursor: the list was not asked to move,
            # so its standing still says nothing about where it ends.
            self._last_view, self._still_drags = None, 0
        self._sleep(LIST_SETTLE_SECONDS)

    def _stop_at_the_end_of_the_list(self, in_view) -> None:
        """End the run if dragging has stopped moving the list short of the chapter.

        Asked to run Chapter 28 on an account that has opened up to Chapter 21,
        the list ends at 19, 20, 21 and nothing will bring 28 into view. Said
        plainly and at once, rather than dragging for the length of
        CHAPTER_SEARCH_MOVES and then giving a vaguer reason.
        """
        if self._last_view is not None and list(in_view) == self._last_view:
            self._still_drags += 1
        else:
            self._still_drags = 0
        if self._still_drags < END_OF_LIST_DRAGS:
            return
        if self._chapter > in_view[-1]:
            raise RuntimeError(
                tr("Chương %d chưa mở trên tài khoản này — danh sách chỉ tới "
                "Chương %d. Chọn chương đã mở rồi bấm Bắt đầu lại.")
                % (self._chapter, in_view[-1]))
        raise RuntimeError(
            tr("Không cuộn được danh sách chương tới Chương %d — danh sách đứng ở "
            "Chương %d–%d.") % (self._chapter, in_view[0], in_view[-1]))

    def _wait_it_out(self) -> None:
        """Nothing recognised: a battle, or a screen loading. Both pass."""
        self._idle_passes += 1
        if self._idle_passes % STALL_PASSES == 0:
            logger.warning(
                "%d passes with nothing to act on. A battle is not this long — "
                "out of sushi, or a screen this task does not know",
                self._idle_passes,
            )
        self._sleep(IDLE_SECONDS)

    # ---------- sweeping ----------

    def _sweep(self) -> None:
        """Drag the map sideways; on reaching an edge, turn around."""
        start = self._drag_right if self._direction > 0 else self._drag_left
        end = self._drag_left if self._direction > 0 else self._drag_right

        before = self._map_patch()
        if not self._control.drag(start, end):
            # Withheld while the player's cursor is over the game. The map has
            # not moved, and that says nothing about having reached its edge —
            # judging it here would turn the sweep around for no reason.
            return
        self._sleep(AFTER_DRAG_SECONDS)
        after = self._map_patch()

        if self._shift(before, after) >= MOVED_PIXELS:
            self._still_sweeps = 0
            return
        self._direction = -self._direction
        self._still_sweeps += 1
        if self._still_sweeps % STUCK_SWEEPS:
            logger.info("Reached the edge of the map — sweeping back the other way")
            return
        logger.warning(
            "%d sweeps in a row moved nothing. Both ends cannot be the edge — "
            "something is covering the map that this task does not recognise",
            self._still_sweeps,
        )
        self._sleep(IDLE_SECONDS)

    def _map_patch(self) -> np.ndarray:
        """The stretch of map that is compared to tell whether the view moved."""
        return self._control.part_shot(self._map_area, gray=True)

    @staticmethod
    def _shift(before: np.ndarray, after: np.ndarray) -> float:
        """How far the picture moved horizontally, in pixels.

        Phase correlation rather than a difference: two map positions overlap
        almost entirely, so they differ by very little pixel for pixel even when
        the view has plainly moved, and a threshold on that difference would sit
        somewhere arbitrary. The correlation answers with the shift itself.

        Through a Hanning window, which is not a refinement. Without one the
        patch's own borders — a hard edge all the way round, identical in both
        captures — correlate at zero shift, and on a map that gives the eye
        little else to hold that peak wins. A player on 3.28 had a chapter whose
        far layer barely moves with the drag and whose foreground is flat
        ground: drags that carried the view 110-176 px read 0.0-0.5, every sweep
        was taken for an edge, and the view rocked back and forth over one
        stretch of map without ever reaching the rest. Windowed, the same drags
        read 198 px and up while still pairs stay under 1. On the original
        lap the two agree on every drag; they part only on screen changes —
        a battle coming in — where the window says "moved", the true answer.
        """
        if before.shape != after.shape:
            # A resize mid-drag. Treat it as movement so the sweep does not
            # conclude it has hit an edge on the strength of a bad comparison.
            return float("inf")
        window = cv2.createHanningWindow(before.shape[::-1], cv2.CV_32F)
        (dx, _dy), _response = cv2.phaseCorrelate(
            np.float32(before), np.float32(after), window
        )
        return abs(dx)

    # ---------- shared with every other task ----------

    def _handle_wanted_invite(self) -> bool:
        """Answer a co-op Wanted Quest invite; it covers and swallows clicks."""
        target = wanted_invite.find_reply(
            self._control, self._geometry, self._accept_wanted_quest
        )
        if target is None:
            return False
        self._invites_handled += 1
        logger.info(
            "Wanted Quest invite: %s at %s (total %d)",
            "chap nhan" if self._accept_wanted_quest else "tu choi",
            target,
            self._invites_handled,
        )
        self._control.click(target)
        self._sleep(POPUP_SETTLE_SECONDS)
        return True
