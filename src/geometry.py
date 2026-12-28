"""Screen coordinates for the Realm Raid flow, and scaling between client sizes.

All coordinates below were recorded against a client area of
``REFERENCE_CLIENT_SIZE``, which every task resizes the game window to before
looking at it.

They used to be hard-coded integers scattered through the raid loop, so any
other window size silently clicked the wrong pixels. ``Geometry`` scales them
to whatever the window actually reports.

Caveat worth knowing: the template images under ``screenshots/RealmRaid`` are
also captured at the reference size and ``cv2.matchTemplate`` does not scale.
So a non-reference client size still degrades detection — scaling the fixed
coordinates only keeps the blind clicks (Ready button, popup dismiss) aligned.
``Geometry.is_reference_size`` exists so callers can warn about that.
"""
from __future__ import annotations

from typing import Any, Tuple

Point = Tuple[int, int]
Region = Tuple[Point, Point]

# The client area every template was captured against, and what the game window
# is resized to before any task looks at it.
#
# There used to be a TARGET_WINDOW_SIZE of (1138, 672) beside this — the *outer*
# size to ask for. It was measured on one machine, whose window frame eats 16px
# across and 39px down, so 1122x633 of client fell out of it. That frame is not
# a constant: at 125% display scaling it is 21x50, and asking for the same outer
# size left a client of 1117x623 — every template 10px out. `resize_game_window`
# now measures the frame it is actually dealing with and adds it to this.
REFERENCE_CLIENT_SIZE: Point = (1122, 633)

# How far the real client may drift from the reference before it is worth
# warning about. Asking for a 1138px window does not reliably give 1122px of
# client: measured on this machine, GetWindowRect came back 1140 and the client
# 1124, because the game nudges its own window to hold an aspect ratio and
# Windows reports the invisible DWM resize border. Without a tolerance,
# is_reference_size was permanently False and the warning meant nothing.
# Measured cost of that drift: a template cut at 1124 still scored 0.94 at 1136
# (12px out), so a couple of pixels is comfortably inside the noise.
SIZE_TOLERANCE = 6

# ── Screens taller than 16:9 ────────────────────────────────────────────────
# A window is always given the reference shape, but a tablet's screen is what it
# is, often 16:10. The game then fits its width, keeps everything at the same
# size, and shares out the extra height: a thing hangs from the top, stands on
# the bottom, or stays in the middle. Measured on a 2560x1600 tablet against the
# same screens at 16:9, thirty-odd things moved by exactly 0, 34 or 68 of the 68
# extra pixels, and nothing by any other amount.
#
# So a place below says which it is: ``bottom(...)``, ``centre(...)``, or bare
# for the top. It matters on tall screens only; everywhere else the three are one.
#
# Closer to 16:9 than this is treated as 16:9 and stretched to fit. The PC
# window is a few pixels out on most machines.
ASPECT_TOLERANCE = 0.03
# The tallest shape the rule was measured on.
TALLEST_ASPECT = 16 / 10

# ── Screens wider than 16:9 ─────────────────────────────────────────────────
# A phone is longer, often about 20:9. The game then fits its height and shares
# out the extra width the same way: a thing keeps to the left edge, the right
# edge, or the middle. Measured on 2688x1216 (1399 wide at the reference
# height, 277 extra) against the same eight screens at 16:9: every piece moved
# by 0, 138 or 277, and none moved up or down.
#
# So a place also says where it keeps across: ``left(...)``, ``right(...)``, or
# bare for the middle, the commonest by far, since most screens are a panel in
# the middle. Each wraps a top/centre/bottom place, or a bare one.
#
# The widest shape the rule was measured on.
WIDEST_ASPECT = 2688 / 1216


class Anchored(tuple):
    """A point or region, and how much of any extra height goes above it and
    of any extra width to its left. ``None``: not said."""

    share = None
    across = None


def _anchored(place: Any, share: Any = None, across: Any = None) -> Any:
    anchored = Anchored(place)
    anchored.share = getattr(place, "share", None) if share is None else share
    anchored.across = getattr(place, "across", None) if across is None else across
    return anchored


def top(place: Any) -> Any:
    """Hangs from the top. Only a region needs to say so: see Geometry.region."""
    return _anchored(place, share=0.0)


def centre(place: Any) -> Any:
    return _anchored(place, share=0.5)


def bottom(place: Any) -> Any:
    return _anchored(place, share=1.0)


def left(place: Any) -> Any:
    """Keeps to the left edge of a wide screen."""
    return _anchored(place, across=0.0)


def middle(place: Any) -> Any:
    """Keeps to the middle of a wide screen. Only a region needs to say so."""
    return _anchored(place, across=0.5)


def right(place: Any) -> Any:
    """Keeps to the right edge of a wide screen."""
    return _anchored(place, across=1.0)


def is_tall(width: int, height: int) -> bool:
    """Whether a screen is taller than 16:9 by more than a stretch can hide."""
    if width <= 0 or height <= 0:
        return False
    ref_w, ref_h = REFERENCE_CLIENT_SIZE
    return width / height < ref_w / ref_h * (1 - ASPECT_TOLERANCE)


def is_wide(width: int, height: int) -> bool:
    """Whether a screen is wider than 16:9 by more than a stretch can hide."""
    if width <= 0 or height <= 0:
        return False
    ref_w, ref_h = REFERENCE_CLIENT_SIZE
    return width / height > ref_w / ref_h * (1 + ASPECT_TOLERANCE)


def template_size(width: int, height: int) -> Point:
    """The size a frame is brought to before templates are laid over it."""
    ref_w, ref_h = REFERENCE_CLIENT_SIZE
    if is_wide(width, height):
        return (round(width * ref_h / height), ref_h)
    if not is_tall(width, height):
        return (ref_w, ref_h)
    return (ref_w, round(height * ref_w / width))


def cut(frame: Any, region: Region) -> Any:
    """The pixels of a region, from a frame already at template scale."""
    (x1, y1), (x2, y2) = Geometry(frame.shape[1], frame.shape[0]).region(region)
    return frame[y1:y2, x1:x2]


# There is deliberately no table of deployment slots here, and the reason is
# written down so nobody fills the gap back in. It used to hold five points on
# the screen reading "Tap the shikigami areas to deploy.", offered in the UI as
# "Vị trí target" — the player's own positions, not the enemy's, whatever the
# comment here claimed for years.
#
# Measured against the live game before removing it: a tap there deploys
# nothing, it opens the shikigami picker, which scores at most 0.803 against
# every template in this app and so is a screen the raid loop cannot see. And
# the handler that used it fired on 30 of 11,244 attacks (0.27%), always *after*
# pressing Ready, by which point the tap was too late to place anything. It
# promised something the app could not do. Making it real needs the picker
# recognised and a rule for which shikigami to place.

# "Ready" button, bottom-right. Clicked blind after the tap banner matches.
TAP_READY_BUTTON: Point = right(bottom((1033, 547)))
# Empty top-left area, used to dismiss modal popups such as
# "Cooldown time is not yet up!".
POPUP_DISMISS_POINT: Point = left((10, 10))
# The "N/30" ticket counter, top right. This box covers the text only — it
# starts right of the ticket icon, whose white highlight would otherwise be
# picked up as the first glyph.
TICKET_TEXT_REGION: Region = middle(centre(((1000, 12), (1105, 45))))

# A co-op Wanted Quest invite stacks Refuse directly under Accept. Requiring
# that arrangement is what stops a lone green tick elsewhere in the game from
# being mistaken for this dialog.
WANTED_BUTTON_GAP = 79       # Accept centre to Refuse centre, vertically
WANTED_GAP_TOLERANCE = 22
WANTED_ALIGN_TOLERANCE = 16  # how far the two may drift apart horizontally


# ── Souls dungeon (Phụ bản ngự hồn) ─────────────────────────────────────────
# Recorded from a live co-op room at a client area of 1124x633.

# Centre of the "Fight" button, bottom right.
SOULS_FIGHT_BUTTON: Point = right(bottom((1072, 562)))
# A patch inside that button. Its *colour* is what says whether the button is
# live: gold when the room can start, grey when it cannot. Shape alone cannot
# tell — both states share the same lettering, so a greyscale template matches
# either at 0.94, and matching in colour barely separates them (0.04) because
# TM_CCOEFF_NORMED subtracts the mean and cancels a uniform colour shift.
# Measured mean HSV saturation over this patch: 149 lit, 4.5 dead.
SOULS_FIGHT_PATCH: Region = right(bottom(((1026, 540), (1103, 579))))
SOULS_FIGHT_LIT_SATURATION = 80.0   # midway between 4.5 and 149
# The room's two guest seats, where an empty one shows a "+" ring. Searched for
# that ring only here: the result screens and the battle have nothing like it,
# but the whole frame is a lot of picture to give a 44px template the chance.
SOULS_GUEST_SLOTS: Region = middle(((380, 140), (1090, 320)))

# Where both result screens are tapped: low and to the right, on bare ground.
#
# There used to be two spots, and the reward screen's was the middle of the
# screen. That is exactly where the game piles the loot and stands the shikigami
# line-up, and players reported runs sticking there — the tap opened a reward
# instead of dismissing the screen.
#
# Picked by measuring rather than by eye. Across the nine result frames in
# recordings/chu-phong, the worst-case standard deviation of a 28x28 patch was
# 56.5 at the old middle spot, 13.7 at the old Victory spot, and 3.8 here: flat
# ground on every one of them, on both screens.
#
# It also sits 50px above the top of the Fight button rather than on it. A tap
# that arrives one pass late — the result screen having just gone — then lands
# on nothing, instead of pressing Fight past the lit-check that exists to stop
# exactly that.
SOULS_RESULT_TAP: Point = right(bottom((1054, 490)))


# ── Duel (Đấu PvP) ──────────────────────────────────────────────────────────
# Recorded at a client area of 1136x640 (recordings/pvp) and scaled down.

# The score under the tier in the lobby, "1958/2000". Starts left of the text's
# first column, which does not move with the digits.
DUEL_SCORE_BOX: Region = middle(centre(((528, 431), (640, 450))))
# From Danh sĩ up the lobby counts stars instead, "5/30", about ten pixels lower
# and after a star icon this box starts clear of.
DUEL_STARS_BOX: Region = middle(centre(((548, 440), (640, 461))))

# Where every tap-away screen is tapped: the result ("Tap to continue"), a new
# tier ("Tap a blank area to skip") and the "Achievement Complete" popup — the
# last of which is how the first 1/3/5 wins of the week hand out their reward.
# Bottom centre is the prompt line on the first two and the popup's own banner
# on the third. It is clear of the lineup cards in the middle of the result
# screen, where a tap opens a shikigami's details instead.
DUEL_TAP: Point = bottom((560, 612))


# ── Demon Parade (Ném đậu) ──────────────────────────────────────────────────
# Measured live at a client of 1122x633.

# Entry screen: one ticket per press, and it commits — press it only when the
# run is actually going to be played out.
PARADE_ENTER: Point = centre((978, 528))
# Pick screen: a shikigami must be selected or Start does nothing at all.
#
# Not one point but several, tried in turn until the "Pick" banner shows.
# The line-up changes every round and the figures differ wildly in height: a
# single point at (560, 330) worked on a tall one standing on a pot and then,
# next round, landed in empty sky above a short one. Worse than missing —
# clicking empty ground *deselects*, so a fixed point can undo its own work.
# Measured on one line-up: (560, 480) and (560, 500) selected, (560, 440) and
# (555, 460) did not.
PARADE_PICK_POINTS = ((560, 490), (560, 450), (560, 520), (230, 480), (890, 470))
PARADE_START: Point = right(bottom((1020, 525)))
# Back, top left of the pick screen. It always asks "Demon Parade pass won't be
# returned if you quit. Continue?", and OK on that dialog never moves.
PARADE_BACK: Point = left((45, 42))
PARADE_QUIT_OK: Point = centre((679, 355))
# The result scroll takes a tap anywhere; this corner is never a button.
PARADE_DISMISS: Point = left(bottom((60, 600)))

# Beans-per-throw slider, bottom left while a round is running.
#
# Calibrated by dragging the knob to a series of x positions and reading the
# number off the knob:
#
#     x    200  240  300  360  400  440  480  520
#     val    1    1    3    5    6    7    9   10
#
# So value = (x - 225) / 30, saturating at 1 and 10. Only 5 and 10 are offered
# to the user; the rest of the range is here to explain the two numbers.
PARADE_SLIDER_Y = 578
PARADE_SLIDER_X = {5: 360, 10: 520}
# Where to look along the track for the knob. The knob sits at the right-hand
# end of the gold fill, so the last gold pixel finds it.
PARADE_SLIDER_SCAN = (200, 545)
# Knob is within this many pixels of the target for the setting to count.
PARADE_SLIDER_TOLERANCE = 12
# The knob is a dark disc with a gold rim, so the last gold pixel is its right
# edge, not its middle; the middle is this far to the left. A mouse grab on the
# rim takes, and the PC client never minded. An emulator's touch on the rim
# misses: on BlueStacks the slider stayed at 5 for every round until the swipe
# started from the middle. Measured there: 48 px across at 1600x900, 34 here.
PARADE_KNOB_RADIUS = 17

# Where anything in the parade can be, walking or flying. Used to ignore
# movement elsewhere on screen — the timer counting down, the bean counter.
PARADE_FIGURE_BAND = (110, 530)

# Where an invited friend stands for the whole round, throwing beans: the middle of
# the figure, and the most it measures. They come on after the empty stage was
# learnt, so they look like part of the parade. Filmed with two friends: 57 to
# 117 px wide and 79 to 124 high, all within 6 px of here across and 10 down.
PARADE_FRIEND: Point = (414, 414)
PARADE_FRIEND_SLACK: Point = (18, 16)
PARADE_FRIEND_SIZE: Point = (140, 132)

# Fallback spray, for when nothing can be picked out of the frame. The parade
# walks the bridge along these rows.
PARADE_THROW_ROWS = (400, 445)
PARADE_THROW_X = (180, 1010)       # start, stop
PARADE_THROW_STEP = 95


# ── Event dungeon (Event) ───────────────────────────────────────────────────
# Measured on a live event screen ("Shadowed Sand City") at a client of
# 1122x633, by reading the brightness profile of the bottom-right corner: the
# start button is a parchment diamond centred at (1029, 548) with a
# half-diagonal of 53 px.
#
# The word printed across it is *not* part of the button's identity. It reads
# "Challenge" on this event and "Fight" on others, so nothing here matches the
# lettering — the loop clicks the point and never looks.
#
# The same point also lands on the Ready button of the deploy board, the Fight
# drum that confirms it, and the "Tap to continue" of all three reward screens.
# Verified on a live run: eleven complete runs in 150 seconds off this one
# coordinate. The game keeps its "next" button in this corner throughout, which
# is what makes a single point workable at all.
#
# This point is also the safest place on the screen to keep clicking, which is
# not a coincidence and is worth stating. Out of tickets, the game answers a
# press with a shop panel selling more, priced in jade. On the frame captured
# of that panel it spans x 170-930: a click here falls outside it and reads as
# a tap that closes it, where a point chosen nearer the middle would land on a
# purchase button. Anyone moving this point should stay out of that band.
EVENT_CLICK_POINT: Point = right(bottom((1030, 549)))

# --- Exploration (Tham hiem chuong) ------------------------------------------------
# The chapter list down the right of the world map, read by chapter_list.py.
# The chapter is chosen by number now; it used to be a point clicked blind, by
# default Chapter 28's row, and opened whatever the list had scrolled under it.
EXPLORATION_CHAPTER_LIST: Region = right(top(((915, 150), (1121, 525))))
# A drag inside the list, top to bottom scrolls it towards Chapter 1. About
# three chapters a drag; eleven took it from 28 to the top on a live list.
EXPLORATION_CHAPTER_DRAG_TOP: Point = right((1017, 267))
EXPLORATION_CHAPTER_DRAG_BOTTOM: Point = right((1017, 464))
# The "Main" tab over the list. The other tab, "Gameplay", lists something else.
EXPLORATION_MAIN_TAB: Point = right((970, 165))

# The two ends of a horizontal sweep across the exploration map, and the patch
# of it that is compared before and after to tell whether the view moved.
#
# Horizontal only, and that is measured rather than assumed: phase correlation
# over all 77 recorded frames gave dy about 0 on every consecutive pair, with dx
# between 40 and 184 px whenever the map was being dragged and about 0.5 px when
# it was not. So "dragged and the picture did not move" is a reliable edge
# signal, and there is no vertical axis to sweep.
#
# The compared patch deliberately excludes the top and bottom strips, which
# carry fixed UI — the sushi cost, the Auto Rotation pill, the back arrow. Left
# in, that furniture is identical between the two captures and drags the
# correlation towards "nothing moved" even when the map did.
EXPLORATION_DRAG_LEFT: Point = centre((300, 300))
EXPLORATION_DRAG_RIGHT: Point = centre((850, 300))
EXPLORATION_MAP_AREA: Region = ((60, 100), (1060, 470))

# Where to tap to close the "Claim Reward" scroll that a reward node opens.
# Outside the panel, which is the whole point: tapping the panel itself — even
# its decorative title — leaves it open, and tapping here closes it. Measured
# live, both ways round.
#
# Chosen to miss everything else on the screen as well: it is left of centre and
# below the panel, clear of the Auto Rotation pill and the Settings owl along the
# bottom, the Lineup/Shikigami/Auto row beside them, and the back arrow up in the
# corner. It can land on the map underneath, which at worst starts a battle the
# loop was going to start anyway.
EXPLORATION_CLAIM_DISMISS_POINT: Point = centre((300, 500))

# The Realm Raid ticket counter in the top bar of the chapter panel, reading
# "N/30". Bounds cover the inside of its plaque and nothing else: the ticket
# icon sits to the left of 805 and the plaque's notched right edge past 900, and
# either one would be segmented as a glyph.
#
# Measured on a live capture at reference size: inside this box the counter
# "0/30" separates into four runs of lit columns 8, 5, 8 and 8 px wide — the
# digits, then the slash. That segmentation is what :mod:`ticket_counter` reads.
RAID_TICKET_BOX: Region = right(top(((805, 16), (900, 36))))

# Getting from the chapter panel to the Realm Raid board and back, for the map
# farm's detour when tickets are full. All three measured live, and none of them
# is the one that looks obvious:
#
# * the chapter panel leaves by the arrow in the top-left corner;
# * the Realm Raid board is entered from the world map's bottom strip, not from
#   the town screen — the strip reads Evo Material / Soul / Realm Raid / Totem…;
# * the board does **not** leave by that same top-left arrow. Pressing it there
#   does nothing at all. The way out is the red X on its right-hand edge.
#
# The back arrow is only ever pressed while the chapter panel is confirmed on
# screen. One press further back is the town screen, where the same coordinate
# is the player's portrait and opens Settings over everything — which is exactly
# what happened while these were being measured.
EXPLORATION_BACK_ARROW: Point = left((45, 32))
# ── Guild raid ──────────────────────────────────────────────────────────────
# The two raid boards count different things, in different places, in opposite
# colours. Individual counts tickets — "0/30", light on dark, top right. Guild
# counts attempts left — "4/6", dark on light, in the left panel. Reading the
# individual spot on a guild board reads bare background, which is why stopping
# on an empty account never fired there.

# Matching patches inside the two tabs on the right rail. The brighter of the
# pair is the board that is open — a comparison, not a threshold, and that
# distinction is the whole point.
#
# An absolute cut-off was tried first and failed in use: an open enemy card dims
# the board behind it, and the lit Guild tab fell from 143.7 to 59.1, under any
# line drawn for the undimmed screen. The dimming hits both tabs alike, so their
# order survives it. Measured: 143.7/82.8 undimmed and 59.1/34.1 dimmed on the
# guild board, 79.4/136.3 on the individual one.
#
# Saturation is no use here (164.7 against 147.6) and neither is a template of
# the tab (1.000 against 0.773): same shape, same word, lit differently.
GUILD_TAB_PATCH: Region = middle(centre(((1046, 363), (1111, 372))))
INDIVIDUAL_TAB_PATCH: Region = middle(centre(((1046, 255), (1111, 264))))
# The middle of the Guild tab itself, for "out of tickets, raid the guild".
# The tab sits on the board's own frame, which nothing on the strip can move.
GUILD_TAB_POINT: Point = centre((1078, 378))

# The "N/6" of "Win(s): N/6", bounded clear of both neighbours: the glyphs of
# "n(s):" end at x=208 and the warning icon starts at x=293, with the digits
# themselves at 246 and 264.
GUILD_ATTEMPTS_REGION: Region = middle(centre(((232, 492), (288, 522))))

# Cancel on "Sure you want to leave the battle?". Confirm sits at (652, 376) and
# is deliberately *not* recorded: pressing it throws the fight away along with
# the ticket that paid for it, so nothing in this app should be able to reach it.
RAID_LEAVE_CANCEL: Point = centre((470, 376))

# There is deliberately no raid back-arrow coordinate. One was added so the raid
# loop could leave a screen it did not recognise, and withdrawn the next day: a
# raid battle matches no template at all, so "unrecognised" is the ordinary state
# during every fight, and the press landed mid-battle on "Sure you want to leave
# the battle?". A loop that cannot read the screen has no business navigating it.
# Where a card's Attack button sits relative to the card itself.
#
# The popup opens over its own card rather than in a fixed place, so this is
# constant and it is what says which card a button belongs to. Measured live on
# the guild board, all at reference size:
#
#     card (633, 133) -> button (579, 333)
#     card (929, 134) -> button (875, 333)
#     card (633, 252) -> button (579, 452) and (580, 454)
#
# Every sample gave (-54, +199) to within 3px.
#
# Worth having because ``match`` answers with one global best over the whole
# screen: without this the raid pressed whichever popup happened to be open and
# then blamed the card it had merely been looking at, so the barrier that was
# really refusing was never skipped. See realm_raid._card_owning.
ATTACK_BUTTON_OFFSET: Point = (-54, 199)

# The bottom row is the exception: below it there is no room, so the game opens
# the popup over the card instead. On the guild board, in the logs:
#
#     card (633, 484) -> button (579, 388)
#     card (930, 484) -> button (875, 388)
#
# Read with the offset above, that button names a card in the second row.
ATTACK_BUTTON_OFFSET_ABOVE: Point = (-54, -96)

# How far a button may sit from where the opened card puts it before it is
# taken to belong to a different card. Columns are 296px apart and rows 119px,
# so this separates neighbours with room to spare while absorbing the few px
# the popup animation leaves behind.
ATTACK_BUTTON_TOLERANCE: int = 60

# The same question for a card the loop has just opened, where both placements
# are tried. A bottom-row button sits 55px from a first-row one, so telling
# those two apart needs less than that.
OPENED_BUTTON_TOLERANCE: int = 30

# Half the inside of the Attack button, around its centre: what is measured to
# tell a lit button from a grey one. Kept inside the frame, which is brown on
# both. See realm_raid.ATTACK_GREY_SATURATION.
ATTACK_BUTTON_HALF_SIZE: Point = (40, 12)

RAID_CLOSE_POINT: Point = centre((1058, 118))


# Where a place that does not say keeps across a wide screen.
MIDDLE = 0.5


class Geometry:
    """Maps reference-size coordinates onto the window's actual client area."""

    def __init__(self, client_width: int, client_height: int) -> None:
        ref_w, ref_h = REFERENCE_CLIENT_SIZE
        self.client_width = client_width
        self.client_height = client_height
        self._scale_x = client_width / ref_w
        # What a tall screen shows beyond the reference height, or a wide one
        # beyond the reference width, in reference pixels.
        self.extra_height = 0.0
        self.extra_width = 0.0
        if is_tall(client_width, client_height):
            self._scale_y = self._scale_x
            self.extra_height = client_height / self._scale_y - ref_h
        elif is_wide(client_width, client_height):
            self._scale_y = self._scale_x = client_height / ref_h
            self.extra_width = client_width / self._scale_x - ref_w
        else:
            self._scale_y = client_height / ref_h

    @property
    def is_reference_size(self) -> bool:
        """Close enough to the size the templates were captured at.

        Not an equality test — see :data:`SIZE_TOLERANCE` for why the client
        never lands exactly on the reference.
        """
        return (
            abs(self.client_width - REFERENCE_CLIENT_SIZE[0]) <= SIZE_TOLERANCE
            and abs(self.client_height - REFERENCE_CLIENT_SIZE[1]) <= SIZE_TOLERANCE
        )

    @property
    def scale(self) -> Tuple[float, float]:
        return (self._scale_x, self._scale_y)

    def point(self, point: Point) -> Point:
        """Where a place is on this screen. A bare one hangs from the top and
        keeps to the middle."""
        share = getattr(point, "share", None)
        across = getattr(point, "across", None)
        return self._at(point, 0.0 if share is None else share,
                        MIDDLE if across is None else across)

    def size(self, size: Point) -> Point:
        """A distance or a size, which no extra room moves."""
        return self._at(size, 0.0, 0.0)

    def found(self, place: Point) -> Point:
        """A place found on a frame at template scale, in this client's pixels.

        Already where it is on this screen, so only scaled: anchoring it would
        move it a second time.
        """
        return self._at(place, 0.0, 0.0)

    def region(self, region: Region) -> Region:
        """A region that says where it belongs moves there whole.

        A bare one is only somewhere to look, and grows instead: it reaches
        from where its top would be if it hung to where its bottom would be if
        it stood, so what it was drawn around is inside whichever that is.
        Across, the same: one that does not say grows from the left edge's
        place to the right edge's.
        """
        share = getattr(region, "share", None)
        across = getattr(region, "across", None)
        down = (0.0, 1.0) if share is None else (share, share)
        side = (0.0, 1.0) if across is None else (across, across)
        return (self._at(region[0], down[0], side[0]), self._at(region[1], down[1], side[1]))

    def picked(self, point: Point) -> Point:
        """A place the player chose by pointing at their own screen.

        Nobody knows what it belongs to, so it is kept as a fraction of the
        screen, and comes back exactly where it was put.
        """
        if tuple(point) == tuple(EVENT_CLICK_POINT):
            return self.point(EVENT_CLICK_POINT)
        return (round(point[0] * self.client_width / REFERENCE_CLIENT_SIZE[0]),
                round(point[1] * self.client_height / REFERENCE_CLIENT_SIZE[1]))

    def _at(self, point: Point, share: float, across: float = 0.0) -> Point:
        return (round((point[0] + across * self.extra_width) * self._scale_x),
                round((point[1] + share * self.extra_height) * self._scale_y))


def is_parade_friend(x: float, y: float, width: float, height: float) -> bool:
    """Whether a figure on the parade's stage, in reference px, is the invited friend.

    Somebody in the parade as small as that is passed over too, for the quarter of
    a second it takes them to walk through the spot.
    """
    return (abs(x - PARADE_FRIEND[0]) <= PARADE_FRIEND_SLACK[0]
            and abs(y - PARADE_FRIEND[1]) <= PARADE_FRIEND_SLACK[1]
            and width <= PARADE_FRIEND_SIZE[0] and height <= PARADE_FRIEND_SIZE[1])
