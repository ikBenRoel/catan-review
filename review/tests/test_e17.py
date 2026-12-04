"""E17: planner vote, rollout bot played=None, main filter, fresh dev cards."""

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from catanatron.game import Game
from catanatron.models.enums import Action, ActionRecord, ActionType, DEVELOPMENT_CARDS
from catanatron.models.player import Color
from catanatron.players.weighted_random import WeightedRandomPlayer
from catanatron.state_functions import player_key

import analyze
import bots
from analyze import make_players, is_main, pick_candidates
from infoset import sample_world, bought_this_turn

VIEWER = Color.RED


def game_at_decision(seed=3):
    game = Game(make_players(WeightedRandomPlayer), seed=seed)
    while not (game.state.current_color() == VIEWER and len(game.playable_actions) > 4 and game.state.num_turns > 20):
        game.play_tick()
    return game


def test_is_main_counts_end_turn_when_a_build_was_possible():
    end = Action(VIEWER, ActionType.END_TURN, None)
    build = Action(VIEWER, ActionType.BUILD_CITY, 1)
    road = Action(VIEWER, ActionType.BUILD_ROAD, (1, 2))
    assert is_main(end, [end, road])  # ending the turn was always main
    assert is_main(road, [road, build])  # a road played where a city was possible
    assert not is_main(road, [road, end])
    assert is_main(build, [road])
    # a bank trade alone doesn't make the position main
    trade = Action(VIEWER, ActionType.MARITIME_TRADE, ("WOOD", "WOOD", "WOOD", "WOOD", "BRICK"))
    assert not is_main(road, [road, trade])


def test_pick_candidates_accepts_no_played_move():
    g = game_at_decision()
    cands = pick_candidates(g, VIEWER, None, random.Random(1), 5)
    assert cands and None not in cands


def test_fresh_dev_cards_are_not_playable_for_opponents():
    g = game_at_decision()
    opp = Color.BLUE
    k = player_key(g.state, opp)
    for c in DEVELOPMENT_CARDS:
        g.state.player_state[f"{k}_{c}_IN_HAND"] = 0
    g.state.player_state[f"{k}_KNIGHT_IN_HAND"] = 3
    buy = Action(opp, ActionType.BUY_DEVELOPMENT_CARD, None)
    g.state.action_records = list(g.state.action_records) + [ActionRecord(action=buy, result=None)] * 2
    assert bought_this_turn(g.state, opp) == 2
    seen = set()
    for n in range(30):
        w = sample_world(g, VIEWER, random.Random(n))
        ps = w.state.player_state
        hand = sum(ps[f"{k}_{c}_IN_HAND"] for c in DEVELOPMENT_CARDS)
        assert hand == 3
        seen.add(sum(1 for c in ("KNIGHT", "MONOPOLY", "YEAR_OF_PLENTY", "ROAD_BUILDING") if ps[f"{k}_{c}_OWNED_AT_START"]))
    # 3 cards, 2 new: at most one type is old, and some worlds have none
    assert max(seen) <= 1 and 0 in seen


@pytest.mark.skipif("planner2" not in bots.BOTS, reason="planner not built")
def test_planner_vote_is_deterministic():
    g = game_at_decision()
    a = bots.suggest("planner2", g, VIEWER, 7)
    b = bots.suggest("planner2", g, VIEWER, 7)
    assert a == b
