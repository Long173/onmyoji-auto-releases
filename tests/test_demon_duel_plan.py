"""What a Demon Duel round buys and where it puts it. No screen involved."""
from __future__ import annotations

import pytest

import demon_duel_plan as plan
from demon_duel_plan import Buy, BuyExp, Refresh, Unit, next_spend
from demon_duel_screen import FRONT, REAR, ShopCard


def card(slot=0, price=1, suggested=False, owned=False):
    return ShopCard(slot, price, suggested, owned)


def spend(cards=(), coins=20, level=5, hp=100, wants_filler=False, **more):
    return next_spend(cards, coins, level, hp, wants_filler, **more)


def test_unread_coins_buy_nothing_at_all():
    assert spend([card(suggested=True)], coins=None, hp=10) is None


def test_a_suggested_card_is_bought_before_any_filler():
    main = card(1, 1, suggested=True)
    assert spend([card(0, 3, owned=True), main], wants_filler=True) == Buy(main)


def test_a_suggested_card_is_bought_out_of_the_savings():
    main = card(1, 5, suggested=True)
    assert spend([main], coins=5) == Buy(main)


def test_a_card_there_are_not_coins_for_is_left():
    assert spend([card(price=5, suggested=True)], coins=4) is None


def test_fillers_are_bought_only_while_wanted():
    assert spend([card(price=2)]) is None
    assert spend([card(price=2)], wants_filler=True) == Buy(card(price=2))


def test_a_second_copy_comes_after_a_cheaper_filler():
    new = card(0, 1)
    assert spend([new, card(1, 3, owned=True)], wants_filler=True) == Buy(new)


def test_a_five_coin_card_is_bought_for_a_cheap_fillers_place():
    cards = [card(0, 1), card(1, 5)]
    assert spend(cards, coins=12, wants_strong=True) == Buy(cards[1])
    assert spend(cards, coins=12) is None
    assert spend(cards, coins=4, wants_strong=True) is None
    main = card(2, 2, suggested=True)
    assert spend([*cards, main], coins=12, wants_strong=True) == Buy(main)


def test_the_cheapest_filler_goes_first_and_only_to_a_dearer_card():
    board = {(FRONT, 0): Unit(False, price=3), (REAR, 0): Unit(False, price=1),
             (REAR, 1): Unit(True, price=1)}
    assert plan.filler_to_replace(FRONT, board) == (REAR, 0)
    assert plan.filler_to_replace(FRONT, board, price=2) == (REAR, 0)
    assert plan.filler_to_replace(FRONT, board, price=1) is None


def test_the_dearest_filler_up_to_three_coins_is_taken():
    cards = [card(0, 1), card(1, 3), card(2, 4), card(3, 5)]
    assert spend(cards, wants_filler=True) == Buy(cards[1])


@pytest.mark.parametrize("coins, expected", [(53, None), (54, BuyExp())])
def test_exp_leaves_fifty_coins(coins, expected):
    assert spend(coins=coins, level=7) == expected


@pytest.mark.parametrize("coins, expected", [(52, None), (53, Refresh())])
def test_from_level_eight_the_surplus_refreshes_the_shop(coins, expected):
    assert spend(coins=coins, level=8) == expected


@pytest.mark.parametrize("coins, level, expected", [
    (103, 8, Refresh()), (104, 8, BuyExp()), (250, 9, Refresh())])
def test_over_a_hundred_coins_buy_one_slot_more_than_the_lineup_needs(
        coins, level, expected):
    assert plan.next_spend((), coins, level, 100, False, lineup_size=8) == expected


@pytest.mark.parametrize("hp, expected", [(40, None), (39, BuyExp()), (None, None)])
def test_low_hp_spends_the_savings_and_unknown_hp_does_not(hp, expected):
    assert spend(coins=30, hp=hp) == expected


def test_an_unread_level_buys_cards_but_neither_exp_nor_refresh():
    main = card(suggested=True)
    assert spend([main], coins=90, level=None) == Buy(main)
    assert spend(coins=90, level=None) is None


@pytest.mark.parametrize("coins, level, expected", [
    (21, 2, None), (53, 2, None), (54, 2, BuyExp())])
def test_the_first_rounds_save_too_however_small_the_board(coins, level, expected):
    assert spend(coins=coins, level=level) == expected


def test_a_full_hand_buys_no_cards_and_no_new_shop():
    assert spend([card(suggested=True)], coins=90, level=9,
                 can_hold_more=False) is None
    assert spend([card(suggested=True)], coins=90, level=5,
                 can_hold_more=False) == BuyExp()


def test_a_card_goes_to_its_own_row_and_to_the_other_when_that_is_full():
    free = ((FRONT, 0), (FRONT, 3), (REAR, 2))
    assert plan.slot_for(FRONT, free) == (FRONT, 0)
    assert plan.slot_for(REAR, free) == (REAR, 2)
    assert plan.slot_for(REAR, free[:2]) == (FRONT, 0)
    assert plan.slot_for(REAR, ()) is None


def test_only_fillers_are_replaced_own_row_first():
    board = {(FRONT, 1): Unit(False), (REAR, 1): Unit(False), (REAR, 2): Unit(True)}
    assert plan.filler_to_replace(REAR, board) == (REAR, 1)
    assert plan.filler_to_replace(FRONT, board) == (FRONT, 1)
    assert plan.filler_to_replace(FRONT, {(FRONT, 1): Unit(True)}) is None


def test_defensive_souls_go_front_and_the_others_rear():
    board = {(FRONT, 1): Unit(True), (REAR, 1): Unit(True)}
    assert plan.slot_for_soul(True, board) == (FRONT, 1)
    assert plan.slot_for_soul(False, board) == (REAR, 1)


def test_souls_go_to_the_lineup_first_and_two_at_most():
    board = {(FRONT, 0): Unit(False), (FRONT, 1): Unit(True, 1),
             (FRONT, 2): Unit(True, 2)}
    assert plan.slot_for_soul(True, board) == (FRONT, 1)
    assert plan.slot_for_soul(True, {(FRONT, 2): Unit(True, 2)}) is None


@pytest.mark.parametrize("size, level, expected", [
    (8, 7, BuyExp()), (8, 8, Refresh()), (9, 8, BuyExp()), (9, 9, Refresh())])
def test_exp_stops_at_the_level_that_holds_the_whole_lineup(size, level, expected):
    assert plan.next_spend((), 80, level, 100, False, lineup_size=size) == expected


def test_an_emblem_goes_to_the_lineup_in_either_row():
    board = {(REAR, 0): Unit(False), (FRONT, 5): Unit(True)}
    assert plan.slot_for_soul(None, board) == (FRONT, 5)


def test_a_card_that_completes_three_of_a_kind_is_bought_first():
    third = ShopCard(1, 2, upgrades=True)
    dear = ShopCard(3, 4, suggested=True)
    assert plan.next_spend((third, dear), 20, 5, 100, False) == Buy(third)
    assert plan.next_spend((third,), 1, 5, 100, False) is None


def test_a_second_copy_goes_first_whatever_its_price():
    board = {(FRONT, 0): Unit(False, price=1), (REAR, 2): Unit(False, price=4, twin=True)}
    assert plan.filler_to_replace(FRONT, board) == (REAR, 2)
    assert plan.filler_to_replace(FRONT, board, price=1) == (REAR, 2)


def test_another_shikigami_is_bought_to_replace_a_second_copy():
    same, other = ShopCard(0, 3, owned=True), ShopCard(1, 2)
    assert plan.next_spend((same, other), 40, 8, 100, False, wants_other=True) == Buy(other)
    assert plan.next_spend((same,), 40, 8, 100, False, wants_other=True) is None


def test_a_second_copy_from_the_lineup_yields_only_to_another_of_the_lineup():
    board = {(REAR, 1): Unit(True, price=4), (REAR, 2): Unit(True, price=4, twin=True)}
    assert plan.filler_to_replace(FRONT, board) == (REAR, 2)
    assert plan.filler_to_replace(FRONT, board, price=5) is None
