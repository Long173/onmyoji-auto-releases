"""What to do in a Demon Duel round: money, who goes where, who gets a soul.

Pure decisions on what :mod:`demon_duel_screen` read. No screen, no clicks.

The player's own lineup is the plan. The game marks its shikigami "Suggested"
once a lineup is in use, and those are the *main* ones: bought whenever they
show. Everything else is a *filler*, bought only to have the board full early
on, and given up for a main one as soon as there is one.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Sequence, Tuple, Union

from demon_duel_screen import FRONT, REAR, ShopCard, Slot

EXP_COST = 4
REFRESH_COST = 2
# Interest is a tenth of the coins kept, five at most, so nothing over this
# earns any more.
# Saved from the first round, small board or not: the player's own rule. A losing
# streak pays like a winning one, and 50 sooner is more interest for longer.
SAVINGS = 50
FILLER_MAX_PRICE = 3
# Outside the lineup, yet strong enough to buy in a cheap filler's place.
STRONG_PRICE = 5
# Taken for the price of a unit this run did not place: only a clearly better
# card goes in its stead, not one much like it.
UNKNOWN_PRICE = 3
# Coins to spare buy EXP until the board, one slot a level, holds the whole
# lineup. From then on they buy fresh cards. This is the level for a lineup
# whose size did not read; the usual ones have eight or nine shikigami.
REFRESH_LEVEL = 8
# With this many coins left over there is money for one more slot than the
# lineup needs, up to the level the recorded matches stopped at.
RICH = 100
RICH_LEVEL = 9
LOW_HP = 40
SOULS_PER_UNIT = 2
# Left to right, as the player asked. It also leaves for last the slots on the
# right, which a card's panel reaches over.
SLOT_ORDER = (0, 1, 2, 3, 4, 5)


@dataclass(frozen=True)
class Unit:
    """A shikigami this run deployed."""

    main: bool
    souls: int = 0
    price: int = 1
    twin: bool = False              # the same shikigami stands elsewhere too


@dataclass(frozen=True)
class Buy:
    card: ShopCard


@dataclass(frozen=True)
class BuyExp:
    pass


@dataclass(frozen=True)
class Refresh:
    pass


Spend = Union[Buy, BuyExp, Refresh]
Board = Dict[Slot, Unit]


def next_spend(cards: Sequence[ShopCard], coins: Optional[int],
               level: Optional[int], hp: Optional[int],
               wants_filler: bool, can_hold_more: bool = True,
               lineup_size: int = 0, wants_strong: bool = False,
               wants_other: bool = False) -> Optional[Spend]:
    """The next thing to buy, or ``None`` when the round's money is spent.

    Without the coins nothing is bought at all. Without the level only cards
    are. HP not seen yet keeps the savings.
    """
    if coins is None:
        return None
    if can_hold_more:
        card = _card_to_buy(cards, coins, wants_filler, wants_strong, wants_other)
        if card is not None:
            return Buy(card)
    if level is None:
        return None
    keep = 0 if hp is not None and hp < LOW_HP else SAVINGS
    if level < (lineup_size or REFRESH_LEVEL):
        return BuyExp() if coins - EXP_COST >= keep else None
    if level < RICH_LEVEL and coins - EXP_COST >= RICH:
        return BuyExp()
    # Not down to the very last of the savings: a card that has to be bought
    # would then come out of them. The player set the line at 52.
    enough = coins - REFRESH_COST > keep if keep else coins >= REFRESH_COST
    # A new shop is no use to a hand with no room for its cards, either.
    return Refresh() if can_hold_more and enough else None


def _card_to_buy(cards: Sequence[ShopCard], coins: int,
                 wants_filler: bool, wants_strong: bool,
                 wants_other: bool) -> Optional[ShopCard]:
    affordable = [card for card in cards if card.price <= coins]
    # Three of a kind make a stronger one at once, in the lineup or not.
    upgrades = [card for card in affordable if card.upgrades]
    if upgrades:
        return max(upgrades, key=lambda card: (card.suggested, card.price))
    main = [card for card in affordable if card.suggested]
    if main:
        return max(main, key=lambda card: card.price)
    strong = [card for card in affordable if card.price >= STRONG_PRICE]
    if wants_strong and strong:
        return strong[0]
    fillers = [card for card in affordable if card.price <= FILLER_MAX_PRICE]
    if wants_other and not wants_filler:        # than the one there twice
        fillers = [card for card in fillers if not card.owned]
    if not (wants_filler or wants_other) or not fillers:
        return None
    # Not a second copy of one already there: it adds nothing to the bonds.
    return max(fillers, key=lambda card: (not card.owned, card.price))


def slot_for(row: str, free: Sequence[Slot]) -> Optional[Slot]:
    """A free slot in the card's own row, or in the other when it is full."""
    def order(slot: Slot) -> Tuple[bool, int]:
        return slot[0] != row, SLOT_ORDER.index(slot[1])

    return min(free, key=order, default=None)


def filler_to_replace(row: str, board: Board,
                      price: Optional[int] = None) -> Optional[Slot]:
    """The filler to give up: a second copy of one already there, whatever its
    price, then the cheapest, then one in this row. A card of the lineup, which
    comes without a price, also takes the place of a second copy of another of
    the lineup; any other card only that of a filler cheaper than itself."""
    fillers = [slot for slot, unit in board.items()
               if (unit.twin or not unit.main if price is None
                   else not unit.main and (unit.twin or unit.price < price))]
    return min(fillers, key=lambda slot: (not board[slot].twin, board[slot].price, slot[0] != row,
                                          board[slot].souls, slot),
               default=None)


def slot_for_soul(for_front: Optional[bool], board: Board) -> Optional[Slot]:
    """Defensive souls to the front row, the others to the rear; main
    shikigami first. The other row only when the right one has no room.
    ``None`` is an emblem, which goes to either row."""
    row = None if for_front is None else FRONT if for_front else REAR
    open_ = [slot for slot, unit in board.items() if unit.souls < SOULS_PER_UNIT]
    return min(open_, key=lambda slot: (row is not None and slot[0] != row,
                                        not board[slot].main,
                                        board[slot].souls, slot), default=None)
