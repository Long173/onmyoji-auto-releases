"""Following the picked boss through the Demon Parade, so beans go at it alone.

Hitting the boss picked before the round pays triple shards, and the boss is
the whole point of the pick: the pick chooses the biggest silhouette, which is
the SSR/SP when one is offered. Spraying beans at the parade spends them on
whoever walks by.

The game marks the boss itself. The word "Picked" orbits the chosen shikigami
for as long as it is on screen, and nothing else wears it. Matched on the frame
in greyscale over 3402 frames of five filmed rounds, it found the badge in as
many frames as matching in colour did (154 against 149 at 0.6) at a quarter of
the cost, and never scored above 0.55 where there was no badge — on the pick
screen, the result scroll, or a parade without the boss.

The badge is not where the boss is, though. It circles it, 96 px to either side,
once in 4.4 seconds. In front it moves right while the boss walks left, so on
screen it all but stands still. Taken for the boss's own place it was up to 130 px
out, and the figure nearest to it was often a neighbour, a lantern or the
player's own.

But a circle around something that walks at a steady pace has one solution: from
where the badge was at each moment, and how large, follow the boss's place and
speed. Reckoned 0.65 seconds ahead over 47 filmed passes, from no more than had
been seen by then, that came within 40 px of the boss in 74% of the cases at the
second reading and in 95% from the fifth on. It also carries over the second or
so in which the badge is behind the boss.

The figures themselves only tell whether anyone still stands there: a boss that is
hit vanishes on the spot.

Freeze stops everyone where they stand, so no time passes for the walk or for the
circle while it lasts. Slow halves both: with the clock at half speed the badge fits
to 11 px, against 21 with it at full speed.

A bean that bursts on the boss is a draw, not a hit: more often than not the game
says "Miss". Of 300 throws well aimed 56 took it, so what counts is how many of
them fit into the seven seconds it is on stage, one every 0.97. They start as soon
as it is on stage, therefore. Waiting for it to come nearer won 7 rounds in 20;
not waiting, turn and turn about with that, 12 in 21.

Beans fly from the player's own figure, in the middle of the stage, and burst on
the first shikigami in the way. So once the boss has walked past, one is thrown
only with nobody between the two.

Everything here works at the reference client size, 1122x633.
"""
from __future__ import annotations

from typing import List, NamedTuple, Optional, Tuple

import cv2
import numpy as np

import game_client
import geometry
import parade_pick
from game_control import read_image
from paths import template

Point = Tuple[float, float]

TPL_BADGE = template("DemonParade", "pickedBadge.png")
BADGE_ACCURACY = 0.6
# It shrinks towards the back of its circle: 0.98 of the template in front of the
# boss, 0.79 behind. Matched at one size it was read in 5 to 29% of the frames out
# at the sides, at these in 37 to 71%, and a third of the passes were not noticed
# before the boss had reached the middle. Over 900 frames without a boss nothing
# scored above 0.58.
BADGE_SIZES = (1.0, 0.92, 0.85, 0.78)
# Scouted at half size and confirmed around the spot: 6.5 ms for all four, less
# than one of them took over the whole stage, for 183 of the 184 badges.
BADGE_SCOUT_ACCURACY = 0.45
BADGE_CONFIRM_SLACK = 6
# The stage the parade walks on; the counter and the bean slider are outside.
BADGE_ROWS = (100, 540)
BODY_ROWS = (110, 530)

# A body is what differs from the empty stage by more than this, in one blob
# at least this big — beans in flight and sparkles are smaller.
BODY_DIFFERENCE = 40
BODY_MIN_AREA = 1500
BODY_MIN_HEIGHT = 70

# The boss's walk, px/s: figures filmed on the Steam client kept to 140-180.
WALKING_SPEEDS = (-140.0, -155.0, -170.0)
# Now and then it walks at half that: 70 to 85 in some passes. A few readings of
# the usual walk look slow too, since the badge all but stands still in front, so a
# slow walk has to explain them better by this many px.
SLOW_WALKING_SPEED = -75.0
SLOW_WALK_COST = 10.0
# The badge's circle around the boss: half its width, how long once round takes,
# and its size, halfway back and how much more than that in front. Fitted freely to
# 47 passes: 95.6 px, 4.42 s, and 0.98 of the template in front to 0.79 behind.
ORBIT_RADIUS = 96.0
ORBIT_SECONDS = 4.42
ORBIT_STEPS = 40
BADGE_SIDE_SIZE = 0.885
BADGE_SIZE_SWING = 0.095
# What a size that does not fit costs, in px for a whole template's worth. It tells
# the front of the circle from the back, which its place on screen alone does not.
SIZE_COST = 200.0
# One wild reading counts for no more than this many px.
MAX_MISFIT = 60.0
# A badge this far to the right of the boss followed is another pass of it: nobody
# walks back. To the left it only says that the first reading was misjudged, which
# a single one easily is.
NEW_PASS_DISTANCE = 200
# Readings older than this no longer count: the boss may change its pace on the way.
MEMORY_SECONDS = 5.0
# The badge can be out of sight for a second or two of each turn, more in a crowd;
# longer without it and the boss is lost.
CHASE_SECONDS = 3.2
# Passing the near side unread for this long, the badge is gone, and the boss.
BADGE_OVERDUE_SECONDS = 1.2
BADGE_NEAR_SIDE = 0.3
# One look counts for no more than this: turning an invite down takes over a second,
# in which the badge was not unread but not looked for.
LONGEST_LOOK_SECONDS = 0.5
# Fewer sightings do not say yet where on its circle the badge is.
MIN_SIGHTINGS_FOR_TURN = 2
# How long beans go on being thrown where nobody stands any more. Hit, the boss
# vanishes in a cloud of smoke; a quarter of its beans went at the spot.
UNSEEN_THROW_SECONDS = 0.6
# How far beside a figure's outline the boss may be reckoned and still be it.
BODY_SLACK = 20
# How far ahead of the figure the bean is aimed: a click bursts 0.65 seconds later
# (150 throws filmed on the Steam client). At 0.4 the aim lay 41 px behind.
LEAD_SECONDS = 0.65
# Within the client, with a little room for the frame's edge.
AIM_X_RANGE = (10, 1110)

# Where the boss will be when the bean bursts. Right of the first it is not on
# stage yet; left of the second a bean needs a clear way.
REACH_FAR_X = 1080
REACH_NEAR_X = 400
# The way there: from beside the boss to the player's own figure.
PATH_FROM_BOSS = 50
PATH_END_X = 650
# Shikigami standing on the bridge. Fliers above do not stop a bean, and lower
# down is the player's own figure.
PATH_ROWS = (330, 470)


def _rows(frame: np.ndarray, rows: Tuple[int, int]) -> geometry.Region:
    """The rows to look in, reaching lower on a screen with more of them."""
    whole = geometry.Geometry(frame.shape[1], frame.shape[0])
    return whole.region(((0, rows[0]), (0, rows[1])))


class Badge(NamedTuple):
    """The "Picked" badge: its centre in reference units, and how large it is."""

    x: float
    y: float
    size: float


def badge_at(frame: np.ndarray,
             client: str = game_client.GLOBAL) -> Optional[Badge]:
    """Where the "Picked" badge is, in reference units — or None."""
    small = parade_pick.at_reference(frame)
    badge = cv2.cvtColor(read_image(game_client.localised(TPL_BADGE, client)),
                         cv2.COLOR_BGR2GRAY)
    (_, top), (_, bottom) = _rows(small, BADGE_ROWS)
    stage = cv2.cvtColor(small[top:bottom], cv2.COLOR_BGR2GRAY)
    scout = _scaled(stage)
    best_score, best = BADGE_ACCURACY, None
    for size in BADGE_SIZES:
        mark = _shrunk(badge, size)
        _, score, _, (x, y) = cv2.minMaxLoc(cv2.matchTemplate(
            scout, _shrunk(badge, size * HELPER_SCOUT_SCALE), cv2.TM_CCOEFF_NORMED))
        if score < BADGE_SCOUT_ACCURACY:
            continue
        x0 = max(0, int(x / HELPER_SCOUT_SCALE) - BADGE_CONFIRM_SLACK)
        y0 = max(0, int(y / HELPER_SCOUT_SCALE) - BADGE_CONFIRM_SLACK)
        height, width = mark.shape
        window = stage[y0:y0 + height + 2 * BADGE_CONFIRM_SLACK,
                       x0:x0 + width + 2 * BADGE_CONFIRM_SLACK]
        if window.shape[0] < height or window.shape[1] < width:
            continue
        _, score, _, (x, y) = cv2.minMaxLoc(
            cv2.matchTemplate(window, mark, cv2.TM_CCOEFF_NORMED))
        if score >= best_score:
            best_score = score
            best = Badge(x0 + x + width / 2.0, y0 + y + top + height / 2.0, size)
    return best


# Fliers that carry a label below them — "Assist Up" and "Got Beans" — are worth
# one bean each before the boss comes: the owner's rule. Cut from the Steam
# client and matched in colour over 557 parade frames: the labels scored 0.9 and
# up, the rest of the stage at most 0.6 for Assist Up and 0.8 for Got Beans.
HELPER_LABELS = (
    ("assist", template("DemonParade", "assistUp.png"), 0.8),
    ("beans", template("DemonParade", "gotBeans.png"), 0.88),
    ("chance", template("DemonParade", "chanceUp.png"), 0.8),
)
# Slow halves the walk, and the badge's circle with it.
SLOW_RATE = 0.5
# The name of a buff stands at the top while it lasts. 0.9 and up when it is Slow's,
# never over 0.7 otherwise.
TPL_SLOW_LIT = template("DemonParade", "slowLit.png")
SLOW_LIT_ACCURACY = 0.8
SLOW_LIT_ROWS = (0, 52)
HELPER_ROWS = (100, 420)
# The flier's body hangs about 90 px above its label; a little to the left of
# it, because fliers drift left too.
HELPER_ABOVE_LABEL = 90
HELPER_LEAD_X = 30


# Found at half size first — a quarter of the work, about 15 ms for both labels
# where full size took 80, too slow beside a 0.3 s throw — and then confirmed at
# full size around the spot, since half size alone puts Got Beans' label and the
# stage within 0.05 of each other.
HELPER_SCOUT_SCALE = 0.5
HELPER_SCOUT_ACCURACY = 0.75
HELPER_CONFIRM_SLACK = 6


def _shrunk(image: np.ndarray, size: float) -> np.ndarray:
    return cv2.resize(image, None, fx=size, fy=size, interpolation=cv2.INTER_AREA)


def _scaled(image: np.ndarray) -> np.ndarray:
    return _shrunk(image, HELPER_SCOUT_SCALE)


def helpers(frame: np.ndarray,
            client: str = game_client.GLOBAL) -> List[Tuple[str, Tuple[int, int]]]:
    """(kind, where to throw) for each labelled flier in sight, reference units."""
    small = parade_pick.at_reference(frame)
    (_, top), (_, bottom) = _rows(small, HELPER_ROWS)
    stage = small[top:bottom]
    scout = _scaled(stage)
    found = []
    for kind, path, accuracy in HELPER_LABELS:
        label = read_image(game_client.localised(path, client))
        mini = _scaled(label)
        if mini.shape[0] > scout.shape[0] or mini.shape[1] > scout.shape[1]:
            continue
        _, rough, _, (sx, sy) = cv2.minMaxLoc(
            cv2.matchTemplate(scout, mini, cv2.TM_CCOEFF_NORMED))
        if rough < HELPER_SCOUT_ACCURACY:
            continue
        x0 = max(0, int(sx / HELPER_SCOUT_SCALE) - HELPER_CONFIRM_SLACK)
        y0 = max(0, int(sy / HELPER_SCOUT_SCALE) - HELPER_CONFIRM_SLACK)
        window = stage[y0:y0 + label.shape[0] + 2 * HELPER_CONFIRM_SLACK,
                       x0:x0 + label.shape[1] + 2 * HELPER_CONFIRM_SLACK]
        if window.shape[0] < label.shape[0] or window.shape[1] < label.shape[1]:
            continue
        _, score, _, (x, y) = cv2.minMaxLoc(
            cv2.matchTemplate(window, label, cv2.TM_CCOEFF_NORMED))
        if score < accuracy:
            continue
        cx = x0 + x + label.shape[1] // 2 - HELPER_LEAD_X
        cy = y0 + y + top + label.shape[0] // 2 - HELPER_ABOVE_LABEL
        found.append((kind, (int(max(cx, AIM_X_RANGE[0] + 1)), int(max(cy, 0)))))
    return found


def is_slowed(frame: np.ndarray) -> bool:
    """Whether Slow is lit at the top of the screen."""
    small = parade_pick.at_reference(frame)
    top, bottom = SLOW_LIT_ROWS
    strip = cv2.cvtColor(small[top:bottom], cv2.COLOR_BGR2GRAY)
    lit = cv2.cvtColor(read_image(TPL_SLOW_LIT), cv2.COLOR_BGR2GRAY)
    return bool(cv2.matchTemplate(strip, lit, cv2.TM_CCOEFF_NORMED).max()
                >= SLOW_LIT_ACCURACY)


class Body(NamedTuple):
    """A figure on the stage: its centre and how far it reaches to either side."""

    x: float
    y: float
    left: float
    right: float


def bodies(frame: np.ndarray, background: np.ndarray) -> List[Body]:
    """The figures on the stage. Both frames at reference size."""
    if frame is None or background is None or frame.shape != background.shape:
        return []
    moved = (cv2.absdiff(frame, background).max(axis=2) > BODY_DIFFERENCE).astype(np.uint8)
    top, bottom = BODY_ROWS
    moved[:top] = 0
    moved[bottom:] = 0
    moved = cv2.morphologyEx(moved, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    moved = cv2.morphologyEx(moved, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    total, _, stats, centres = cv2.connectedComponentsWithStats(moved, 8)
    found = []
    for i in range(1, total):
        x, _, w, h, area = (int(v) for v in stats[i])
        if area > BODY_MIN_AREA and h > BODY_MIN_HEIGHT:
            found.append(Body(float(centres[i][0]), float(centres[i][1]), x, x + w))
    return found


class Walk(NamedTuple):
    """A steady walk with a badge circling it."""

    start: float        # when, on the walk's own clock
    x: float            # where the boss was then
    velocity: float
    near_at: float      # when the badge passed right in front of it

    def at(self, clock: float) -> float:
        return self.x + self.velocity * (clock - self.start)

    def turn(self, clock: float) -> float:
        """How far round the badge is: 0 right in front, +-0.5 right behind."""
        return ((clock - self.near_at) / ORBIT_SECONDS + 0.5) % 1.0 - 0.5


def fit_walk(sightings: List[Tuple[float, float, float]]) -> Walk:
    """The walk that best explains the badge, given (clock, x, size) readings."""
    start = sightings[0][0]
    times, places, sizes = np.array(sightings, dtype=float).T
    times = times - start
    offsets = np.arange(ORBIT_STEPS) * ORBIT_SECONDS / ORBIT_STEPS
    angles = 2 * np.pi * (times[None] - offsets[:, None]) / ORBIT_SECONDS
    swing = ORBIT_RADIUS * np.sin(angles)
    expected = BADGE_SIDE_SIZE + BADGE_SIZE_SWING * np.cos(angles)
    wrong_size = SIZE_COST * np.abs(sizes - expected).mean(axis=1)
    best_cost, best = float("inf"), None
    for velocity in WALKING_SPEEDS + (SLOW_WALKING_SPEED,):
        left_over = places - velocity * times - swing
        x = np.median(left_over, axis=1)
        misfit = np.minimum(np.abs(left_over - x[:, None]), MAX_MISFIT).mean(axis=1)
        cost = misfit + wrong_size + (SLOW_WALK_COST if velocity == SLOW_WALKING_SPEED else 0.0)
        i = int(np.argmin(cost))
        if cost[i] < best_cost:
            best_cost = float(cost[i])
            best = Walk(start, float(x[i]), velocity, start + float(offsets[i]))
    return best


class BossChase:
    """The boss's walk across the stage, worked out from its circling badge."""

    def __init__(self, lead_seconds: float = LEAD_SECONDS) -> None:
        self._lead = lead_seconds
        self._now: Optional[float] = None
        self._clock = 0.0           # seconds the parade has walked, Freeze left out
        self._frozen = False
        self._rate = 1.0            # how fast that clock runs just now
        self._badges: List[Tuple[float, Badge]] = []            # (clock, badge)
        self._walk: Optional[Walk] = None
        self._standing_at = 0.0     # when somebody last stood where the boss should
        self._overdue = 0.0
        self._crowd: Tuple[float, List[Body]] = (0.0, [])       # (clock, who was there)

    def _clock_at(self, now: float) -> float:
        if self._now is None:
            return self._clock
        return self._clock + self._rate * (now - self._now)

    def _place(self, now: float) -> Point:
        rows = [badge.y for _, badge in self._badges]
        return (self._walk.at(self._clock_at(now)), float(np.median(rows)))

    def is_following(self, now: float) -> bool:
        """Whether the boss is still on stage as far as anyone can tell."""
        return (self._walk is not None
                and self._clock_at(now) - self._badges[-1][0] <= CHASE_SECONDS
                and self._overdue < BADGE_OVERDUE_SECONDS
                and self._place(now)[0] > 0)

    def see(self, now: float, badge: Optional[Badge], seen: List[Body],
            frozen: bool = False, slowed: bool = False) -> bool:
        """Take in one frame. True when this frame (re)found a lost boss."""
        clock = self._clock_at(now)
        passed = clock - self._clock
        self._now, self._clock, self._frozen = now, clock, frozen
        self._rate = 0.0 if frozen else SLOW_RATE if slowed else 1.0
        self._crowd = (clock, list(seen))
        following = self.is_following(now)
        if badge is not None:
            if not following or badge.x - self._place(now)[0] > NEW_PASS_DISTANCE:
                self._badges, following = [], False
            self._badges = [(t, seen_as) for t, seen_as in self._badges
                            if clock - t <= MEMORY_SECONDS] + [(clock, badge)]
            self._walk = fit_walk([(t, seen_as.x, seen_as.size) for t, seen_as in self._badges])
            self._overdue = 0.0
            self._standing_at = now
            return not following
        if following:
            if (len(self._badges) >= MIN_SIGHTINGS_FOR_TURN
                    and abs(self._walk.turn(clock)) < BADGE_NEAR_SIDE):
                self._overdue += min(passed, LONGEST_LOOK_SECONDS)
            x = self._place(now)[0]
            if any(self._covers(body, x) for body in seen):
                self._standing_at = now
        return False

    @staticmethod
    def _covers(body: Body, x: float) -> bool:
        return body.left - BODY_SLACK <= x <= body.right + BODY_SLACK

    def aim(self, now: float) -> Optional[Tuple[int, int]]:
        """Where a bean thrown now should go, in reference units — or None.

        None too while the boss is followed but out of a bean's reach.
        """
        if not self.is_following(now) or now - self._standing_at > UNSEEN_THROW_SECONDS:
            return None
        x, y = self._place(now + self._lead)        # where it stands, if frozen
        low, high = AIM_X_RANGE
        if not low < x < high or x >= REACH_FAR_X:
            return None
        if x < REACH_NEAR_X and self._is_blocked(x, now + self._lead):
            return None
        return (int(round(x)), int(round(y)))

    def held_up(self, now: float) -> float:
        """Seconds the parade has lost to Freeze or Slow since the last look."""
        if self._now is None or not self.is_following(now):
            return 0.0
        return (1.0 - self._rate) * min(now - self._now, LONGEST_LOOK_SECONDS)

    def is_coming(self, now: float) -> bool:
        """Whether the boss walks on stage in a moment, so a throw is best saved."""
        return (self.is_following(now) and not self._frozen
                and self._place(now + self._lead)[0] >= REACH_FAR_X)

    def _is_blocked(self, boss_x: float, then: float) -> bool:
        """Whether someone stands between the player and the boss by then."""
        seen_at, crowd = self._crowd
        walked = self._walk.velocity * (self._clock_at(then) - seen_at)
        top, bottom = PATH_ROWS
        return any(boss_x + PATH_FROM_BOSS < body.x + walked < PATH_END_X
                   and not self._covers(body, boss_x - walked)
                   and top <= body.y < bottom for body in crowd)
