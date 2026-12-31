"""Reading a Demon Duel match off one frame: numbers, shop, hand and board.

Everything here takes a colour frame at template scale and answers a question
about it; nothing clicks. All figures were measured on the 10,900 frames of two
whole matches (recordings/demon_duel and demon_duel2, 1122x633).

A number that does not read clearly is ``None``, and the caller spends nothing
on it. A guess here costs the player's coins.

* **Numbers** are read the way :mod:`duel_score` reads the PvP score: runs of
  lit columns, each cut to its ink, stretched to one size and compared with
  stored examples. Three fonts, so three sets of examples: ``text`` (coins,
  prices, the Itachi count), ``level`` and ``hp``.
* **Cards in the hand** are found by the grade mark in their top left corner,
  which every shikigami card has at the same height; a soul or an emblem has
  none, but a pale name label along its bottom instead.
* **A free slot** shows a small white doll.
* **Room on the board** is the colour of the pot beside "3/4": gold while a
  shikigami can still be deployed, dark once the board is full.
"""
from __future__ import annotations

import glob
import itertools
import os
import re
from dataclasses import dataclass
from typing import Dict, List, NamedTuple, Optional, Sequence, Tuple

import cv2
import numpy as np

import game_client
from game_control import read_image
from geometry import Point, Region
from paths import template

FRONT, REAR = "front", "rear"
ROWS = (FRONT, REAR)
Slot = Tuple[str, int]              # (row, 0..5 from the left)

# A "soul" is any card given to a shikigami: souls, and emblems too.
SHIKIGAMI, SOUL = "shikigami", "soul"

SHOP_SLOTS = 5
SLOTS_PER_ROW = 6
PLAYERS = 8


@dataclass(frozen=True)
class ShopCard:
    slot: int                       # 0..4 from the left
    price: int
    suggested: bool = False         # in the lineup the player put in use
    owned: bool = False             # the player already has one: a gold frame
    upgrades: bool = False          # the third of a kind: buying it adds a star


@dataclass(frozen=True)
class HandCard:
    x: int                          # centre of the card
    kind: str = SHIKIGAMI
    suggested: bool = False
    price: int = 1                  # off the colour of its frame


# --- Where things are (reference coordinates) ------------------------------
COINS_BOX: Region = ((1051, 566), (1084, 592))
# Three digits start further left, where one or two have the coin beside them.
# The third touches the bag's ornament: the box stops short of it.
COINS_WIDE_BOX: Region = ((1045, 566), (1087, 592))
LEVEL_BOX: Region = ((126, 601), (148, 619))
# The Chinese client writes the level out, as one character of its own.
LEVEL_BOX_CHINA: Region = ((112, 597), (139, 625))
LEVEL_ACCURACY, LEVEL_MARGIN = 0.90, 0.05
LEVEL_SIGN_BOX: Region = ((129, 597), (160, 625))      # the character after it
# With the ticket in front of the count, which starts further left in China.
ITACHI_BOX: Region = ((322, 584), (456, 601))
WAITING_BOX: Region = ((420, 40), (700, 70))
POT_BOX: Region = ((405, 222), (495, 280))

SHOP_LEFT, SHOP_PITCH = 300, 164
SHOP_CARD_CENTRE = (78, 145)
PRICE_BOX: Region = ((134, 234), (152, 254))        # within a card
TAG_BOX: Region = ((90, 52), (162, 92))             # within a card
FRAME_LINE = (47, 20, 110)                          # y, then x within a card

HAND_Y = 545
# The panel of a tapped card covers the hand from here on, all but its foot.
PANEL_LEFT, HAND_FOOT_Y = 780, 594
HAND_X = (150, 980)                 # ten cards, the most it holds, and one over
GRADE_ROWS = (478, 512)
GRADE_TO_CENTRE = 39                # left edge of the mark -> middle of the card
HAND_TAG_BOX: Region = ((-39, 494), (-14, 552))     # around a card's centre
# The frame's right edge, around a card's centre; the left one is under the tag.
HAND_FRAME: Region = ((33, 515), (42, 600))
FRAME_SATURATION, FRAME_VALUE, FRAME_SPREAD = 60, 140, 28
# Hue ranges of the frames. Grey, the cheapest, is what none of them matches.
# Red is on both sides of zero, so hues are turned by ten first.
FRAME_PRICES = ((105, 127, 2), (138, 165, 3), (20, 36, 4), (3, 17, 5))
SOUL_LABEL_ROWS = (600, 607)



@dataclass(frozen=True)
class Arena:
    """Where a floor has its slots: x from the left, then y, by row."""

    xs: Dict[str, Tuple[int, ...]]
    y: Dict[str, int]


HOME = Arena({FRONT: (330, 418, 507, 596, 685, 770),
              REAR: (306, 404, 501, 598, 695, 792)}, {FRONT: 352, REAR: 448})
# The boss rounds are played on other floors, with their slots elsewhere: one for
# the snake, blue, and one for the skeleton with the swords, magenta.
BOSS = Arena({FRONT: (304, 406, 509, 611, 714, 816),
              REAR: (264, 384, 503, 623, 742, 861)}, {FRONT: 342, REAR: 444})
SKELETON = Arena({FRONT: (328, 432, 536, 641, 745, 850),
                  REAR: (288, 408, 528, 648, 768, 888)}, {FRONT: 311, REAR: 442})
FLOOR_BOX: Region = ((190, 300), (930, 470))
MAGENTA_HUES, BLUE_HUES = (138, 165), (112, 137)
FLOOR_SATURATION = 80
MAGENTA_LEAD = 0.25                 # skeleton's 0.49 and up, snake's below zero
# The lanterns by the home floor, either of which a panel or an icon may cover.
# On a tall screen the players' names reach over the right one: its own left half
# is looked for as well.
LANTERNS = (("lanternLeft.png", ((180, 277), (230, 358))),
            ("lanternRight.png", ((887, 277), (938, 358))))
CLEARLY_MORE_SLOTS = 2
SLOT_SEARCH = (20, 24)              # half the box one free slot is looked for in

# Three digits begin at 4-7 in the wide box, two at 10-14.
COINS_WIDE_START = 8

PLAYER_X, PLAYER_Y, PLAYER_PITCH = 1091, 66, 54
RING_RADII = (21, 26)
HP_BOX: Region = ((1034, 1), (1065, 21))            # x on screen, y from the row

# The lineup's portraits on My Presets, from the middle of the row's button.
PORTRAIT_LEFT, PORTRAIT_PITCH, PORTRAIT_WIDTH = 120, 70, 50
PORTRAIT_ROWS = (38, 68)
MAX_LINEUP = 10

SECONDS_OFFSET = (23, 52)           # from the middle of the word "Prep"
SECONDS_OFFSET_CHINA = (13, 42)     # its one character is half as wide
SECONDS_ROWS = (3, 27)

# The strip of bridge above the priests' hats, empty when nobody walks past.
PARADE_BOX: Region = ((40, 296), (935, 356))
# The light on the player's own seat, which looks like a figure.
PARADE_BEAM = (470, 655)

# --- Thresholds -------------------------------------------------------------
DARK_TEXT_LIT = 140                 # coins: dark on cream, so read inverted
LEVEL_LIT, HP_LIT = 120, 185
# The week's count: orange, then white, over a gold swirl that drifts by. In grey
# the orange is hardly brighter than the swirl, in red as bright as the white.
# No one level reads both halves while the swirl touches the last 0.
ITACHI_LIT = 105
ITACHI_GRAY_LITS, ITACHI_RED_LITS = (95, 85, 120, 135), (120, 130, 140, 150, 160)
TICKET_WIDTH = (12, 18)             # 15 at every level; a digit has 10 at most
TICKET_GAP = 12                     # to the count: 6, before a 1 up to 10
WEEKLY_ITACHI = 600                 # of every client, for a limit with an unsure 6
PRICE_LITS = (150, 130, 170, 190, 210)
PRICES = ("1", "2", "3", "4", "5")
MIN_GLYPH_WIDTH, MIN_GLYPH_HEIGHT = 2, 8
MIN_TRIMMED_WIDTH = 6               # narrower, a column is a stroke
GLYPH_SIZE = (14, 22)
GLYPH_ACCURACY, GLYPH_MARGIN = 0.88, 0.05
ASPECT_SLACK = 0.22
PIXEL_PARTS = (-0.5, -0.25, 0.0, 0.25, 0.5)
LIT_STEPS, LIT_SLACK = (-20, 20, 40), 2
CLEAR_PRINT = 200                   # its brightest, under any effect far less
EDGE_SHARE = 0.35                   # of a digit's brightness: its outermost pixels

GRADE_ACCURACY = 0.78               # marks 0.80+, everything else under 0.75
HAND_CARD_SPACING = 35
# The round mark on a card that completes three of a kind. 0.75+ on the ones
# recorded, 0.56 half hidden by a banner, under 0.5 on every other card.
UPGRADE_BOX: Region = ((-2, 46), (42, 94))
UPGRADE_ACCURACY = 0.55
# A card's face, around its centre. Unchanged it differs by 0, swapped by 87.
HAND_FACE_BOX: Region = ((-22, 500), (30, 560))
HAND_FACE_CHANGE = 30.0
# The picture on a shikigami's panel, the same one for a card and a unit.
PORTRAIT_BOX: Region = ((818, 92), (866, 140))
TAG_ACCURACY = 0.85
HAND_TAG_ACCURACY = 0.62            # 0.63+ even half hidden, 0.5 without one
LANTERN_ACCURACY = 0.60             # 0.97+ on the home floor, 0.36 at most on the boss's
HALF_LANTERN_ACCURACY = 0.75        # up to 0.60 on the boss's floor
SLOT_ACCURACY = 0.70                # a doll 0.8+, a unit or bare floor under 0.7
WAITING_ACCURACY = 0.5
OWNED_WARMTH = 28                   # red over blue along the card's top edge
SOUL_LABEL_BRIGHT = 185
SOUL_LABEL_WIDTH = (48, 76)
PORTRAIT_CONTRAST = 25              # bare parchment is flat
POT_GOLD_PIXELS = 400               # 1,000+ with room, under 100 when full
# Of the ring around the player's own picture. It drains with their HP, so the
# share of gold also has to agree with the number beside it.
RING_FULL = 0.29
RING_SLACK = 0.07
MAX_HP = 100
SECONDS_LIT = 150                   # the last three seconds are red, and unlit
FIGURE_STEP, FIGURE_SHARE = 35, 0.3
FIGURE_WIDTH = 25

SLASH, UNSURE = "/", "?"
_ITACHI_HAVE = re.compile(r"\?(\d{1,4})/")
_ITACHI_LIMIT = re.compile(r"/(\d{1,2}|\?)00(?:\?|$)")


class Glyph(NamedTuple):
    character: Optional[str]        # None for one not certain
    start: int                      # columns of the box
    end: int


def _box(frame: np.ndarray, region: Region, dx: int = 0, dy: int = 0) -> np.ndarray:
    (x1, y1), (x2, y2) = region
    return frame[max(0, y1 + dy):y2 + dy, max(0, x1 + dx):x2 + dx]


def _gray(image: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)


def _score(image: np.ndarray, pattern: np.ndarray) -> float:
    if image.shape[0] < pattern.shape[0] or image.shape[1] < pattern.shape[1]:
        return 0.0
    best = cv2.matchTemplate(image, pattern, cv2.TM_CCOEFF_NORMED).max()
    return float(best) if np.isfinite(best) else 0.0


def _runs(on: Sequence[bool], shortest: int) -> List[Tuple[int, int]]:
    found: List[Tuple[int, int]] = []
    start: Optional[int] = None
    for index, value in enumerate(list(on) + [False]):
        if value and start is None:
            start = index
        elif not value and start is not None:
            if index - start >= shortest:
                found.append((start, index))
            start = None
    return found


def _without_coin_edge(ink: np.ndarray) -> np.ndarray:
    """The box less the speck the coin's rim leaves at its left edge on a phone.

    Too low for any digit, unlike one the box has cut.
    """
    runs = _runs(ink.max(axis=0) > DARK_TEXT_LIT, 1)
    if not runs or runs[0][0] > 0:
        return ink
    end = runs[0][1]
    rows = np.where(ink[:, :end].max(axis=1) > DARK_TEXT_LIT)[0]
    if rows[-1] - rows[0] + 1 >= MIN_GLYPH_HEIGHT:
        return ink
    return np.pad(ink[:, end:], ((0, 0), (end, 0)))


def face(frame: np.ndarray, card: HandCard) -> np.ndarray:
    """The picture on a card in the hand, which tells who it is."""
    (left, top), (right, bottom) = HAND_FACE_BOX
    return _box(frame, ((card.x + left, top), (card.x + right, bottom))).copy()


def portrait(frame: np.ndarray) -> np.ndarray:
    """Who the open panel is about."""
    return _box(frame, PORTRAIT_BOX).copy()


def same_face(one: np.ndarray, other: np.ndarray) -> bool:
    return (one.shape == other.shape
            and float(cv2.absdiff(one, other).mean()) < HAND_FACE_CHANGE)


def same_faces(before: np.ndarray, after: np.ndarray,
               hand: Tuple[HandCard, ...]) -> bool:
    """Do the cards of this hand look the same in both frames?"""
    return all(same_face(face(before, card), face(after, card)) for card in hand)


class _Examples:
    """Pictures of digits, ready to be compared with a glyph all at once."""

    def __init__(self, inks: Sequence[Tuple[str, np.ndarray]]) -> None:
        self._names = np.array([name for name, _ in inks])
        self._aspects = np.array([ink.shape[1] / ink.shape[0] for _, ink in inks])
        self._shapes = np.stack([_normal(ink).ravel() for _, ink in inks])

    def best(self, cuts: Sequence[np.ndarray]) -> Optional[str]:
        """What the glyph is, by whichever cut of it fits best; None if unsure."""
        best: Dict[str, float] = {}
        for ink in cuts:
            fits = np.abs(self._aspects - ink.shape[1] / ink.shape[0]) <= ASPECT_SLACK
            scores = self._shapes[fits] @ _normal(ink).ravel()
            for name, score in zip(self._names[fits], scores):
                best[name] = max(best.get(name, -1.0), float(score))
        ranked = sorted(((s, c) for c, s in best.items()), reverse=True)
        if not ranked or ranked[0][0] < GLYPH_ACCURACY:
            return None
        if len(ranked) > 1 and ranked[0][0] - ranked[1][0] < GLYPH_MARGIN:
            return None
        return str(ranked[0][1])


def _normal(ink: np.ndarray) -> np.ndarray:
    out = cv2.resize(ink, GLYPH_SIZE, interpolation=cv2.INTER_LINEAR).astype(np.float32)
    out = out - out.mean()
    norm = float(np.linalg.norm(out))
    return out / norm if norm else out


def _between_pixels(ink: np.ndarray) -> List[np.ndarray]:
    """The digit as it would look lying a part of a pixel further on.

    On a PC a number always lies on the same pixels, so one example of a digit is
    enough. A phone's screen is shrunk to template scale, by a different amount
    on every model, and a digit may then fall anywhere between two pixels.
    """
    padded = cv2.copyMakeBorder(ink, 1, 1, 1, 1, cv2.BORDER_CONSTANT,
                                value=int(ink.min()))
    height, width = padded.shape
    moved = []
    for right, down in itertools.product(PIXEL_PARTS, repeat=2):
        shifted = cv2.warpAffine(
            padded, np.float32([[1, 0, right], [0, 1, down]]), (width, height),
            flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        lit = shifted > int(ink.min()) + EDGE_SHARE * (int(ink.max()) - int(ink.min()))
        rows, columns = np.where(lit.any(axis=1))[0], np.where(lit.any(axis=0))[0]
        moved.append(shifted[rows[0]:rows[-1] + 1, columns[0]:columns[-1] + 1])
    return moved


class GlyphReader:
    """Digits of one font, told apart by stored examples."""

    def __init__(self, font: str) -> None:
        folder = template("DemonDuel", os.path.join("digits", font))
        inks: List[Tuple[str, np.ndarray]] = []
        for path in sorted(glob.glob(os.path.join(folder, "*.png"))):
            name = os.path.basename(path).split("_")[0]
            inks.append((SLASH if name == "slash" else name,
                         read_image(path, cv2.IMREAD_GRAYSCALE)))
        if not inks:
            raise ValueError("No digit examples in %s" % folder)
        self._examples = _Examples(inks)
        self._moved = _Examples([(name, moved) for name, ink in inks
                                 for moved in _between_pixels(ink)])

    def characters(self, band: np.ndarray, lit: int) -> List[Optional[str]]:
        """One entry per glyph, left to right; ``None`` for one not certain."""
        return self._read(band, lit, self._strictly)

    def number(self, band: np.ndarray, lit: int) -> Optional[int]:
        """The whole band as one number, or ``None`` if any glyph is unsure."""
        number = _as_number(self._read(band, lit, self._strictly))
        return number if number is not None else self._phone_number(band, lit)

    def phone_characters(self, band: np.ndarray, lit: int) -> List[Optional[str]]:
        """As ``characters``, with room for a part of a pixel."""
        return self._read(band, lit, self._loosely)

    def phone_glyphs(self, band: np.ndarray, lit: int) -> List[Glyph]:
        """As ``phone_characters``, with where each one lies."""
        return self._glyphs(band, lit, self._loosely)

    def _phone_number(self, band: np.ndarray, lit: int) -> Optional[int]:
        """The number as a phone shows it, at several levels of light.

        Two digits may touch there, or one lose an edge. Only of clear print: an
        effect drawn over the number fades it unevenly, and of a pale 53 no more
        than the 3 was seen. So nothing may be left over beside the digits, and
        every level has to span what the first one did.
        """
        columns = band.max(axis=0)
        runs = _runs(columns > lit, 1)
        if not runs or columns.max() < CLEAR_PRINT:
            return None
        for other in (lit, *(lit + step for step in LIT_STEPS)):
            seen = _runs(columns > other, 1)
            if (not seen or abs(seen[0][0] - runs[0][0]) > LIT_SLACK
                    or abs(seen[-1][1] - runs[-1][1]) > LIT_SLACK
                    or min(end - start for start, end in seen) < MIN_GLYPH_WIDTH):
                continue
            number = _as_number(self._read(band, other, self._loosely))
            if number is not None:
                return number
        return None

    @classmethod
    def _read(cls, band: np.ndarray, lit: int, classify) -> List[Optional[str]]:
        return [glyph.character for glyph in cls._glyphs(band, lit, classify)]

    @staticmethod
    def _glyphs(band: np.ndarray, lit: int, classify) -> List[Glyph]:
        found: List[Glyph] = []
        for start, end in _runs(band.max(axis=0) > lit, MIN_GLYPH_WIDTH):
            glyph = band[:, start:end]
            rows = np.where(glyph.max(axis=1) > lit)[0]
            ink = glyph[rows[0]:rows[-1] + 1]
            whole = (start > 0 and end < band.shape[1]
                     and ink.shape[0] >= MIN_GLYPH_HEIGHT)
            found.append(Glyph(classify(ink) if whole else None, start, end))
        return found

    def _strictly(self, ink: np.ndarray) -> Optional[str]:
        return self._examples.best([ink])

    def _loosely(self, ink: np.ndarray) -> Optional[str]:
        character = self._strictly(ink)
        if character is not None or ink.shape[1] < MIN_TRIMMED_WIDTH:
            return character
        height, width = ink.shape
        return self._moved.best([ink[top:height - bottom, left:width - right]
                                 for top, bottom, left, right
                                 in itertools.product((0, 1), repeat=4)])


def _itachi_halves(glyphs: Sequence[Glyph]) -> Tuple[Optional[int], Optional[int]]:
    """What one level of light shows of "150/600", either side of the slash."""
    text = "".join(glyph.character or UNSURE for glyph in glyphs)
    have, limit = _ITACHI_HAVE.search(text), _ITACHI_LIMIT.search(text)
    if have is not None:
        # Right after the ticket, or the first digit is missing: unsure, or still
        # outside the box as the panel slides in. A 600 read as 00 plays on.
        ticket, first = glyphs[have.start()], glyphs[have.start(1)]
        if (not TICKET_WIDTH[0] <= ticket.end - ticket.start <= TICKET_WIDTH[1]
                or first.start - ticket.end > TICKET_GAP):
            have = None
    full = None
    if limit is not None:
        full = (WEEKLY_ITACHI if limit.group(1) == UNSURE
                else int(limit.group(1)) * 100)
    return (int(have.group(1)) if have is not None else None), full


def _as_number(text: Sequence[Optional[str]]) -> Optional[int]:
    if not text or any(c is None or not c.isdigit() for c in text):
        return None
    return int("".join(c for c in text if c))


class TableReader:
    """Built once per run, so its pictures load once."""

    def __init__(self, client: str = game_client.GLOBAL) -> None:
        self._client = client
        self._text = GlyphReader("text")
        self._level = GlyphReader("level")
        self._hp = GlyphReader("hp")
        self._grades = [self._picture(n) for n in ("grade1.png", "grade2.png")]
        self._shop_tag = self._picture("suggestedShop.png")
        self._upgrade = self._picture("upgrade.png")
        self._hand_tag = self._picture("suggestedHand.png")
        self._doll = self._picture("emptySlot.png")
        whole = tuple((self._picture(name), box, LANTERN_ACCURACY)
                      for name, box in LANTERNS)
        right, box, _ = whole[-1]
        self._lanterns = (*whole, (right[:, :right.shape[1] // 2], box,
                                   HALF_LANTERN_ACCURACY))
        self._bridge = read_image(template("DemonDuel", "paradeBand.png"))
        self._waiting = self._raised(self._picture("waiting.png"))
        self._level_words = self._pictures_of_levels()
        self._level_sign = (self._picture("levelSign.png") if self._level_words
                            else None)

    def _picture(self, name: str) -> np.ndarray:
        return read_image(game_client.localised(template("DemonDuel", name),
                                                self._client), cv2.IMREAD_GRAYSCALE)

    def _pictures_of_levels(self) -> Dict[int, np.ndarray]:
        """The levels as the Chinese client writes them; none for the others."""
        if self._client != game_client.CHINA:
            return {}
        folder = game_client.localised(template("DemonDuel", "level"), self._client)
        return {int(os.path.basename(path)[:-len(".png")]):
                read_image(path, cv2.IMREAD_GRAYSCALE)
                for path in sorted(glob.glob(os.path.join(folder, "*.png")))}

    # ---------- numbers ----------

    def coins(self, frame: np.ndarray) -> Optional[int]:
        coins = self._text.number(_without_coin_edge(
            255 - _gray(_box(frame, COINS_BOX))), DARK_TEXT_LIT)
        if coins is not None:
            return coins
        ink = np.pad(255 - _gray(_box(frame, COINS_WIDE_BOX)), ((0, 0), (0, 1)))
        digits = self._text.phone_characters(ink, DARK_TEXT_LIT)
        if len(digits) != 3 or None in digits[:2]:
            return None
        first, _ = _runs(ink.max(axis=0) > DARK_TEXT_LIT, MIN_GLYPH_WIDTH)[0]
        if first > COINS_WIDE_START:
            return None                         # 49 and a mark of some effect: 490
        # Good to the ten is enough to spend by, if the ornament spoils the last.
        return int("%s%s%s" % (digits[0], digits[1], digits[2] or 0))

    def level(self, frame: np.ndarray) -> Optional[int]:
        if self._client != game_client.CHINA:
            return self._level.number(_gray(_box(frame, LEVEL_BOX)), LEVEL_LIT)
        band = _gray(_box(frame, LEVEL_BOX_CHINA))
        ranked = sorted(((_score(band, word), level)
                         for level, word in self._level_words.items()), reverse=True)
        if not ranked:
            return None
        if ranked[0][0] < LEVEL_ACCURACY:
            # Plain to see and none of the known: past the last picture. Taken
            # for unread, the last level known would stand and buy EXP for ever.
            sign = _gray(_box(frame, LEVEL_SIGN_BOX))
            written = _score(sign, self._level_sign) >= LEVEL_ACCURACY
            return max(self._level_words) + 1 if written else None
        if len(ranked) > 1 and ranked[0][0] - ranked[1][0] < LEVEL_MARGIN:
            return None
        return ranked[0][1]

    def itachi(self, frame: np.ndarray) -> Optional[Tuple[int, int]]:
        """The lobby's "150/600": this week's Itachi, and the week's limit.

        Each half is taken from a level of light that shows it: the gold swirl
        behind them often leaves none that shows both.
        """
        colour = _box(frame, ITACHI_BOX)
        gray, red = _gray(colour), colour[..., 2]
        have: Optional[int] = None
        limit: Optional[int] = None
        for band, lit in ((gray, ITACHI_LIT),
                          *((gray, lit) for lit in ITACHI_GRAY_LITS),
                          *((red, lit) for lit in ITACHI_RED_LITS)):
            left, right = _itachi_halves(self._text.phone_glyphs(band, lit))
            if None not in (have, left) and have != left:
                return None         # the levels disagree
            have = left if have is None else have
            limit = right if limit is None else limit
            if have is not None and limit is not None:
                return (have, limit) if have <= limit else None
        return None

    def hp(self, frame: np.ndarray) -> Optional[int]:
        """The player's own HP, from the row whose picture has a gold ring.

        The rows are sorted by HP, so it is never at a fixed place, and it is
        covered while the shop or a card's panel is open.
        """
        gold = [self._ring_gold(frame, row) for row in range(PLAYERS)]
        row = int(np.argmax(gold))
        band = _box(frame, HP_BOX, dy=PLAYER_Y + PLAYER_PITCH * row)
        hp = self._hp.number(_gray(band), HP_LIT)
        if hp is None or not 0 < hp <= MAX_HP:
            return None
        if abs(gold[row] - RING_FULL * hp / MAX_HP) > RING_SLACK:
            return None
        return hp

    @staticmethod
    def _ring_gold(frame: np.ndarray, row: int) -> float:
        reach = RING_RADII[1]
        cy = PLAYER_Y + PLAYER_PITCH * row
        patch = frame[cy - reach:cy + reach + 1,
                      PLAYER_X - reach:PLAYER_X + reach + 1].astype(np.int16)
        ys, xs = np.mgrid[-reach:patch.shape[0] - reach, -reach:patch.shape[1] - reach]
        distance = np.hypot(xs, ys)
        ring = patch[(distance > RING_RADII[0]) & (distance < RING_RADII[1])]
        blue, green, red = ring[:, 0], ring[:, 1], ring[:, 2]
        return float(((red > 200) & (green > 160) & (blue < 150)).mean())

    def seconds_left(self, frame: np.ndarray, prep_x: int) -> Optional[int]:
        """The clock beside "Prep", which sits at ``prep_x``. ``None`` in the
        last three seconds, when it turns red."""
        start, end = (SECONDS_OFFSET_CHINA if self._client == game_client.CHINA
                      else SECONDS_OFFSET)
        band = frame[SECONDS_ROWS[0]:SECONDS_ROWS[1], prep_x + start:prep_x + end]
        return self._text.number(_gray(band), SECONDS_LIT)

    # ---------- the shop ----------

    def shop(self, frame: np.ndarray) -> Tuple[ShopCard, ...]:
        """The cards still for sale. A price that does not read hides its card."""
        cards = []
        for slot in range(SHOP_SLOTS):
            left = SHOP_LEFT + SHOP_PITCH * slot
            price = self._price(_gray(_box(frame, PRICE_BOX, dx=left)))
            if price is None:
                continue
            cards.append(ShopCard(
                slot, price,
                _score(_gray(_box(frame, TAG_BOX, dx=left)),
                       self._shop_tag) > TAG_ACCURACY,
                self._is_owned(frame, left),
                _score(_gray(_box(frame, UPGRADE_BOX, dx=left)),
                       self._upgrade) > UPGRADE_ACCURACY))
        return tuple(cards)

    def _price(self, band: np.ndarray) -> Optional[int]:
        """The digit beside a card's coin.

        On an emulator's screen it runs into the coin at one level of light, or
        is too thin at another; which one is a matter of the slot.
        """
        for lit in PRICE_LITS:
            # The coin's edge is cut by the box, so it comes first and unread.
            digits = self._text.phone_characters(band, lit)
            if digits and digits[-1] in PRICES:
                return int(digits[-1])
        return None

    @staticmethod
    def _is_owned(frame: np.ndarray, left: int) -> bool:
        y, start, end = FRAME_LINE
        line = frame[y, left + start:left + end].astype(np.int16)
        return float(np.median(line[:, 2] - line[:, 0])) > OWNED_WARMTH

    # ---------- the hand ----------

    def hand(self, frame: np.ndarray) -> Tuple[HandCard, ...]:
        """Every card, left to right."""
        gray = _gray(frame)
        cards = [HandCard(x, SHIKIGAMI, self._has_hand_tag(gray, x),
                          self._hand_price(frame, x))
                 for x in self._graded(gray)]
        cards += [HandCard(x, SOUL) for x in self._souls(frame)
                  if all(abs(x - card.x) > HAND_CARD_SPACING for card in cards)]
        return tuple(sorted(cards, key=lambda card: card.x))

    def _graded(self, gray: np.ndarray) -> List[int]:
        strip = gray[GRADE_ROWS[0]:GRADE_ROWS[1], HAND_X[0]:HAND_X[1]]
        result = np.nan_to_num(np.maximum.reduce(
            [cv2.matchTemplate(strip, mark, cv2.TM_CCOEFF_NORMED)
             for mark in self._grades])).max(axis=0)
        found: List[int] = []
        for x in np.argsort(-result):
            if result[x] < GRADE_ACCURACY:
                break
            centre = int(x) + HAND_X[0] + GRADE_TO_CENTRE
            if all(abs(centre - other) > HAND_CARD_SPACING for other in found):
                found.append(centre)
        return found

    @staticmethod
    def _hand_price(frame: np.ndarray, x: int) -> int:
        """1 to 5, from the frame: a bright column of one colour throughout."""
        edge = _box(frame, HAND_FRAME, dx=x)
        columns = np.median(edge, axis=0).astype(np.uint8)[None]
        spread = edge.astype(np.float32).std(axis=0).mean(axis=1)
        colours = cv2.cvtColor(columns, cv2.COLOR_BGR2HSV)[0].astype(int)
        frames = [(s * v, (h + 10) % 180) for (h, s, v), apart in zip(colours, spread)
                  if s >= FRAME_SATURATION and v >= FRAME_VALUE
                  and apart < FRAME_SPREAD]
        if not frames:
            return 1
        hue = max(frames)[1]
        return next((price for low, high, price in FRAME_PRICES
                     if low <= hue <= high), 1)

    def _has_hand_tag(self, gray: np.ndarray, x: int) -> bool:
        return _score(_box(gray, HAND_TAG_BOX, dx=x), self._hand_tag) > HAND_TAG_ACCURACY

    @staticmethod
    def _souls(frame: np.ndarray) -> List[int]:
        rows = frame[SOUL_LABEL_ROWS[0]:SOUL_LABEL_ROWS[1], HAND_X[0]:HAND_X[1]]
        # The brightest row, so that a name on two lines leaves no gaps.
        pale = rows.min(axis=2).max(axis=0) > SOUL_LABEL_BRIGHT
        shortest, longest = SOUL_LABEL_WIDTH
        return [(start + end) // 2 + HAND_X[0]
                for start, end in _runs(pale, shortest) if end - start <= longest]

    # ---------- My Presets ----------

    def lineup_size(self, frame: np.ndarray, button_y: int) -> int:
        """How many shikigami the lineup beside the button at ``button_y`` has."""
        rows = _gray(frame[button_y + PORTRAIT_ROWS[0]:button_y + PORTRAIT_ROWS[1]])
        for index in range(MAX_LINEUP):
            left = PORTRAIT_LEFT + PORTRAIT_PITCH * index
            if rows[:, left:left + PORTRAIT_WIDTH].std() < PORTRAIT_CONTRAST:
                return index
        return MAX_LINEUP

    # ---------- the board ----------

    def has_room(self, frame: np.ndarray) -> bool:
        """Whether one more shikigami can be deployed. Shop closed only."""
        hsv = cv2.cvtColor(_box(frame, POT_BOX), cv2.COLOR_BGR2HSV)
        gold = cv2.inRange(hsv, (15, 171, 191), (30, 255, 255))
        return int(cv2.countNonZero(gold)) > POT_GOLD_PIXELS

    def board(self, frame: np.ndarray) -> Tuple[Arena, Tuple[Slot, ...]]:
        """The floor in play and its free slots. A tall unit can hide one behind it.

        Told by the lanterns: on a full board no free slot is left to go by, and
        a card then dropped by the wrong floor landed on someone else.
        """
        gray = _gray(frame)
        if any(_score(_box(gray, box), lantern) > accuracy
               for lantern, box, accuracy in self._lanterns):
            return HOME, self._free_on(gray, HOME)
        seen = sorted(((arena, self._free_on(gray, arena))
                       for arena in (HOME, BOSS, SKELETON)),
                      key=lambda one: len(one[1]), reverse=True)
        if len(seen[0][1]) >= len(seen[1][1]) + CLEARLY_MORE_SLOTS:
            return seen[0]
        arena = SKELETON if self._is_magenta(frame) else BOSS
        return arena, self._free_on(gray, arena)

    @staticmethod
    def _is_magenta(frame: np.ndarray) -> bool:
        hsv = cv2.cvtColor(_box(frame, FLOOR_BOX), cv2.COLOR_BGR2HSV)
        hues = hsv[..., 0][hsv[..., 1] > FLOOR_SATURATION]
        if not len(hues):
            return False
        magenta, blue = (float(((hues >= low) & (hues <= high)).mean())
                         for low, high in (MAGENTA_HUES, BLUE_HUES))
        return magenta - blue > MAGENTA_LEAD

    def _free_on(self, gray: np.ndarray, arena: Arena) -> Tuple[Slot, ...]:
        half_x, half_y = SLOT_SEARCH
        free = []
        for row in ROWS:
            for index, x in enumerate(arena.xs[row]):
                y = arena.y[row]
                box = gray[y - half_y:y + half_y, x - half_x:x + half_x]
                if _score(box, self._doll) > SLOT_ACCURACY:
                    free.append((row, index))
        return tuple(free)

    def others_fighting(self, frame: np.ndarray) -> bool:
        """The "Waiting for other battles to finish" banner is up.

        The clock above already says Prep while it is, so without this the
        round would look like one to act in. The banner is see-through: only
        its raised strokes are compared, not the picture behind them.
        """
        strokes = self._raised(_gray(_box(frame, WAITING_BOX)))
        return _score(strokes, self._waiting) > WAITING_ACCURACY

    # ---------- the Demon Parade round ----------

    def parade_figures(self, frame: np.ndarray) -> Tuple[int, ...]:
        """Where figures are walking, left to right, by what hides the bridge."""
        left = PARADE_BOX[0][0]
        apart = cv2.absdiff(_box(frame, PARADE_BOX), self._bridge).max(axis=2)
        share = (apart > FIGURE_STEP).mean(axis=0).reshape(1, -1).astype(np.float32)
        hidden = cv2.blur(share, (15, 1))[0] > FIGURE_SHARE
        hidden[PARADE_BEAM[0] - left:PARADE_BEAM[1] - left] = False
        return tuple((start + end) // 2 + left
                     for start, end in _runs(hidden, FIGURE_WIDTH))

    @staticmethod
    def _raised(gray: np.ndarray) -> np.ndarray:
        raised = cv2.subtract(gray, cv2.blur(gray, (15, 15)))
        return cv2.threshold(raised, 60, 255, cv2.THRESH_BINARY)[1]


def slot_point(slot: Slot, arena: Arena = HOME) -> Point:
    row, index = slot
    return arena.xs[row][index], arena.y[row]


def shop_point(slot: int) -> Point:
    return SHOP_LEFT + SHOP_PITCH * slot + SHOP_CARD_CENTRE[0], SHOP_CARD_CENTRE[1]
