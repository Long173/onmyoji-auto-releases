"""Reading the Duel score off the lobby — "1958/2000" under the tier.

The auto PvP task stops when a target score is reached (2400, 2700, or 3000 for
Danh sĩ), so it has to *read* the number, not recognise a picture of it. The
method is the one :mod:`raid_tickets` uses on the ticket counter: lit columns in
a fixed strip split into runs, one run per glyph, and each glyph is compared
with a template of every character it could be.

Measured on the 19 lobby screens of recordings/pvp (1000/1200 up to 1958/2000,
every digit represented), at template scale:

* Any brightness split from 100 to 150 segments every one of them into exactly
  the right number of glyphs once runs narrower than 2 px are dropped; 135 is
  the middle. A split of 120 cut one "8" in two.
* The text starts at the same column whatever the digits, and is always
  "NNNN/NNNN" in this range, so nothing has to be centred or aligned.

Comparing glyphs is where the ticket counter's method did not carry over.
Sliding a template across a padded glyph (``raid_tickets.looks_like``) could not
tell 5, 6 and 8 apart here: a "6" from 1760 scored 0.90 as a 5, 0.88 as an 8 and
only 0.84 as itself. These glyphs are seven pixels wide and the differences are
a pixel or two at one corner, which a few pixels of slide wash out. So nothing
slides. Each glyph is cut to its own ink, stretched to one fixed size and
compared pixel for pixel with stored examples — several per character, because
one "6" alone still lost to a "5" (the screen is resized to template scale, and
the same digit lands on the pixel grid differently from frame to frame). Left
out of the examples in turn, every one of the 171 glyphs on the recording was
read right, by at least 0.14 over the next character; the worst right answer
scored 0.85.

The examples named ``*_live*`` come from the tool's own capture of a 1122x633
client rather than from the 1136x640 recording scaled down. The first live run
stopped on its first lobby: its slash was 4 px wide, every recorded one 3, and
it scored 0.66 against them. Rendered at the reference size, glyphs come out a
pixel wider than resized ones; the narrow ones feel that most.

The Japanese client sets the line in a slightly larger face with a hairline
slash, which :data:`LIT` breaks into slivers too narrow to count; hence
:data:`LIT_JAPAN` and a set of examples of its own. The lobby they were cut from
only ever showed 0, 1, 2 and /, so the other digits come from the sushi counter,
which is in the same face, brought down to the lobby's size.

A glyph is only compared with examples of about its own width. "1" is two
pixels wide and the slash three, and stretched to the common size either looks
like any vertical stroke. Width rules them out first.

**One brightness split is not enough.** A player's run stopped at 2470 of 2700
because the lobby would not read, on a machine where it had read minutes before.
Redrawing the recorded lobbies the way other machines might (another client
size, dimmer, brighter, a little soft, half a pixel over) showed how narrow the
single split was: 38 variants of 21 lobbies came back 294 right, 445 unread and
59 *wrong*, the wrong ones all a dropped leading "1" (1812 as 812), which at
10% dimmer falls under the split and vanishes. So the strip is read many times,
at every split in :data:`LIT_LEVELS` and in every rendering of
:func:`renderings`, and the readings vote (:func:`elect`): the longest line
wins, because a split loses thin glyphs and never invents one, and it has to be
seen twice and hold most of the votes. The player's own picture came afterwards
and bore it out: "2470/2700" with its ink at 161 where the live fixture has 225,
so a split at 135 broke every digit into slivers. Softened copies of each example
(:data:`SOFTENING`) took it from 52 to 71 of 72 ways of cropping that picture,
none wrong. They are for faint strips only: on a bright one they let a digit with
a bar across it pass for another. ``tests/test_duel.py`` keeps a cut-down
version of all this.

The reading is checked as a whole, and anything that does not hold up comes
back as :data:`UNREADABLE` rather than as a number: a popup over the lobby, or a
half-faded screen. The task treats "cannot read" as a reason to stop, because
the alternative is fighting on past a target it cannot see.

**Danh sĩ has no score.** From Celebrity up the lobby counts stars instead —
"5/30" beside a star, about ten pixels lower than the score sits — so the rule,
as the player put it, is that a number short of four digits means Danh sĩ has
been reached. :data:`CELEBRITY` is that answer. Both lines are looked at; on the
21 tier lobbies the star line never once read as a short "N/M", and on the one
Celebrity lobby (a player's screenshot) it read "5/30" exactly.
"""
from __future__ import annotations

import glob
import logging
import os
import re
from collections import Counter
from typing import Dict, Iterable, List, Optional, Tuple, Union

import cv2
import numpy as np

import game_client
import geometry
from paths import template

logger = logging.getLogger(__name__)

# A column counts as lit above this. See the module docstring.
LIT = 135
LIT_JAPAN = 115
# The splits a strip is read at; the examples keep the one they were cut with.
LIT_LEVELS = tuple(range(90, 211, 15))
# What a strip's backdrop and its brightest ink are brought to before reading.
DARK, BRIGHT = 40, 245
BACKDROP_PERCENTILE, INK_PERCENTILE = 20, 99.5
# How hard a soft strip is sharpened, mild first.
SHARPENING = (1.5, 3.0)
# Each example is also kept blurred by these, for a strip whose brightest ink is
# under FAINT_INK: 161 on the one real case, 225 on the live fixture. Blurred by
# 1.0 as well, a "0" is so filled in that a plain grey block passes for it.
SOFTENING = (0.6, 0.8)
FAINT_INK = 195
# The winning line must be read this often, and hold this share of the votes.
MIN_VOTES = 2
MIN_SHARE = 0.75
# Runs narrower than this are fringing. "1", the narrowest glyph, is 2 px.
MIN_GLYPH_WIDTH = 2
# An example is tried only on glyphs within this many pixels of its width.
WIDTH_SLACK = 2
# Every glyph is stretched to this (width, height) before comparing.
NORMAL_SIZE = (14, 26)
# The best example must score at least this, and beat the best example of any
# other character by at least MARGIN. Measured: 0.85 and 0.14 at worst.
GLYPH_THRESHOLD = 0.75
MARGIN = 0.05

UNREADABLE = None
# The lobby shows a star count, not a score: Danh sĩ or above.
CELEBRITY = "celebrity"

SLASH = "/"
CHARACTERS = tuple("0123456789") + (SLASH,)

Run = Tuple[int, int]
Score = Tuple[int, int]
Reading = Union[Score, str, None]
# (width, normalised pixels) of every example, by character.
Examples = Dict[str, List[Tuple[int, Optional[np.ndarray]]]]

# "5/30": short of the four digits every tier score has.
_STAR_COUNT = re.compile(r"\d{1,3}/\d{1,3}")


def glyph_runs(band: np.ndarray, lit: int = LIT) -> List[Run]:
    """Column ranges of the strip that hold something bright enough."""
    on = band.max(axis=0) > lit
    found: List[Run] = []
    start: Optional[int] = None
    for index, value in enumerate(on):
        if value and start is None:
            start = index
        elif not value and start is not None:
            found.append((start, index))
            start = None
    if start is not None:
        found.append((start, len(on)))
    return [run for run in found if run[1] - run[0] >= MIN_GLYPH_WIDTH]


def levelled(band: np.ndarray) -> np.ndarray:
    """The strip with its backdrop at DARK and its ink at BRIGHT."""
    pixels = band.astype(np.float32)
    low, high = np.percentile(pixels, (BACKDROP_PERCENTILE, INK_PERCENTILE))
    gain = (BRIGHT - DARK) / max(float(high - low), 1.0)
    return np.clip((pixels - low) * gain + DARK, 0, 255).astype(np.uint8)


def sharpened(band: np.ndarray, amount: float) -> np.ndarray:
    pixels = band.astype(np.float32)
    soft = cv2.GaussianBlur(pixels, (0, 0), 1.0)
    return np.clip(pixels + amount * (pixels - soft), 0, 255).astype(np.uint8)


def renderings(band: np.ndarray) -> List[np.ndarray]:
    """The strip as it came, evened out, and evened out after sharpening."""
    return [band, levelled(band)] + [levelled(sharpened(band, amount))
                                     for amount in SHARPENING]


def elect(texts: Iterable[str]) -> Optional[str]:
    """The line most readings agree on, or None. See the module docstring."""
    votes = Counter(texts)
    if not votes:
        return None
    longest = max(len(text) for text in votes)
    rivals = {text: count for text, count in votes.items()
              if len(text) == longest}
    text = max(rivals, key=lambda each: rivals[each])
    count = rivals[text]
    if count < MIN_VOTES or count < MIN_SHARE * sum(rivals.values()):
        return None
    return text


def normalise(glyph: np.ndarray, lit: int = LIT) -> Optional[np.ndarray]:
    """The glyph cut to its ink, stretched to NORMAL_SIZE, zero mean, unit norm."""
    rows = np.where(glyph.max(axis=1) > lit)[0]
    if rows.size == 0:
        return None
    ink = glyph[rows[0]:rows[-1] + 1]
    out = cv2.resize(ink, NORMAL_SIZE, interpolation=cv2.INTER_LINEAR)
    out = out.astype(np.float32)
    out -= out.mean()
    norm = float(np.linalg.norm(out))
    return out / norm if norm else None


def softened(glyph: np.ndarray) -> List[np.ndarray]:
    """The example as it is, and as a softer screen would show it."""
    return [glyph] + [cv2.GaussianBlur(glyph, (0, 0), sigma,
                                       borderType=cv2.BORDER_REPLICATE)
                      for sigma in SOFTENING]


def similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Correlation of two normalised glyphs: 1.0 is identical."""
    return float((a * b).sum())


def load_examples(
        client: str = game_client.GLOBAL) -> Dict[str, List[np.ndarray]]:
    """Every stored example, by character: ``digits/6_00.png`` is a "6"."""
    folder = game_client.localised(template("Duel", "digits"), client)
    examples: Dict[str, List[np.ndarray]] = {}
    for path in sorted(glob.glob(os.path.join(folder, "*.png"))):
        name = os.path.basename(path).split("_")[0]
        character = SLASH if name == "slash" else name
        image = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_GRAYSCALE)
        if image is None:
            raise ValueError("Could not read the glyph example %s" % path)
        examples.setdefault(character, []).append(image)
    missing = set(CHARACTERS) - set(examples)
    if missing:
        raise ValueError("No glyph examples for %s in %s"
                         % ("".join(sorted(missing)), folder))
    return examples


class ScoreReader:
    """Reads the lobby score. Built once so the examples load once."""

    def __init__(self, examples: Optional[Dict[str, List[np.ndarray]]] = None,
                 client: str = game_client.GLOBAL) -> None:
        raw = examples if examples is not None else load_examples(client)
        cut_at = LIT_JAPAN if client == game_client.JAPAN else LIT
        # (width, normalised pixels) per example; normalised once, here.
        self._examples = {
            character: [(image.shape[1], normalise(image, cut_at))
                        for image in images]
            for character, images in raw.items()
        }
        self._soft_examples = {
            character: [(image.shape[1], normalise(version, cut_at))
                        for image in images for version in softened(image)]
            for character, images in raw.items()
        }

    def read(self, frame: np.ndarray) -> Reading:
        """From a greyscale frame at template scale: (score, next tier's
        score), :data:`CELEBRITY`, or :data:`UNREADABLE`."""
        score = self.read_band(geometry.cut(frame, geometry.DUEL_SCORE_BOX))
        if score is not None:
            return score
        # Only here: a score with a popup's corner over it can come out as
        # "958/000", which is short of four digits without being stars.
        text = self.read_text(geometry.cut(frame, geometry.DUEL_STARS_BOX))
        if text is not None and is_star_count(text):
            logger.debug("Duel lobby shows %r: Danh sĩ", text)
            return CELEBRITY
        return UNREADABLE

    def read_band(self, band: np.ndarray) -> Optional[Score]:
        """The score in one strip, or unreadable. Separated for tests."""
        text = self.read_text(band)
        return None if text is None else parse(text)

    def read_text(self, band: np.ndarray) -> Optional[str]:
        """The "N/M" line in the strip, or None when the readings of it do not
        settle on one."""
        text = self._read_with(self._examples, band)
        if text is None and np.percentile(band, INK_PERCENTILE) < FAINT_INK:
            text = self._read_with(self._soft_examples, band)
        return text

    def _read_with(self, examples: Examples, band: np.ndarray) -> Optional[str]:
        texts = (self._read_once(examples, strip, lit)
                 for strip in renderings(band) for lit in LIT_LEVELS)
        return elect(text for text in texts
                     if text and (parse(text) or is_star_count(text)))

    def _read_once(self, examples: Examples, band: np.ndarray,
                   lit: int) -> Optional[str]:
        """Every glyph at one split, or None if any one will not classify."""
        # A run touching an edge of the box is something the box cut through.
        runs = [run for run in glyph_runs(band, lit)
                if run[0] > 0 and run[1] < band.shape[1]]
        text = ""
        for start, end in runs:
            character = self._classify(examples, band[:, start:end], lit)
            if character is None:
                return None
            text += character
        return text or None

    def _classify(self, examples: Examples, glyph: np.ndarray,
                  lit: int) -> Optional[str]:
        width = glyph.shape[1]
        shape = normalise(glyph, lit)
        if shape is None:
            return None
        best: Dict[str, float] = {}
        for character, known in examples.items():
            fits = [similarity(shape, pixels) for example_width, pixels in known
                    if pixels is not None
                    and abs(example_width - width) <= WIDTH_SLACK]
            if fits:
                best[character] = max(fits)
        scores = sorted(((score, character) for character, score in best.items()),
                        reverse=True)
        if not scores or scores[0][0] < GLYPH_THRESHOLD:
            return None
        if len(scores) > 1 and scores[0][0] - scores[1][0] < MARGIN:
            return None
        return scores[0][1]


def is_star_count(text: str) -> bool:
    """"5/30" — a number short of four digits, which only Danh sĩ shows."""
    return bool(_STAR_COUNT.fullmatch(text or ""))


def parse(text: str) -> Optional[Score]:
    """"1958/2000" -> (1958, 2000). Anything else is unreadable."""
    left, slash, right = text.partition(SLASH)
    if not slash or not left.isdigit() or not right.isdigit():
        return UNREADABLE
    if not (3 <= len(left) <= 4 and 3 <= len(right) <= 4):
        return UNREADABLE
    if len(left) < len(right) or left.startswith("0"):
        # A new account starts at 1000/1200, so "812/2000" lost a digit and
        # "0470/2700" has something else in place of one.
        return UNREADABLE
    score, ceiling = int(left), int(right)
    if score > ceiling:
        # The bar fills towards the next tier; past it would be a misread.
        return UNREADABLE
    return score, ceiling
