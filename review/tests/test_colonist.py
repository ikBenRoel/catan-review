"""The rules of Colonist's ranked 1 vs 1: safe up to 9 cards, a friendly robber
that goes by visible points, and balanced dice. In both engines."""

import os
import random
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), os.pardir))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), os.pardir, "reference"))

import gamefile  # noqa: E402
import generate  # noqa: E402
from catanatron.models.actions import generate_playable_actions  # noqa: E402
from catanatron.models.enums import Action, ActionPrompt, ActionType  # noqa: E402
from catanatron.state_functions import player_key  # noqa: E402
from infoset import sample_world  # noqa: E402


@pytest.fixture(scope="module")
def played():
    return generate.play(3, "colonist")


def replayed(records, upto=None):
    game = generate.new_game(3, "colonist")
    for record in records[:upto]:
        game.execute(record.action, validate_action=False, action_record=record)
    return game


def after_setup():
    game = generate.new_game(5, "colonist")
    while game.state.is_initial_build_phase:
        game.play_tick()
    return game


def test_rules_of_the_mode():
    game = generate.new_game(1, "colonist")
    assert (game.vps_to_win, game.state.discard_limit, game.state.friendly_robber) == (15, 9, True)
    assert game.state.dice_mode == "balanced"
    old = generate.new_game(1, "1v1")
    assert (old.state.discard_limit, old.state.friendly_robber, old.state.dice_controller) == (7, False, None)


@pytest.mark.parametrize("cards, discards", [(9, 0), (10, 5)])
def test_safe_up_to_nine_cards(cards, discards):
    game = after_setup()
    state = game.state
    key = player_key(state, state.current_color())
    for resource in ("WOOD", "BRICK", "SHEEP", "WHEAT", "ORE"):
        state.player_state[f"{key}_{resource}_IN_HAND"] = 0
    state.player_state[f"{key}_WOOD_IN_HAND"] = cards
    other = [c for c in state.colors if c != state.current_color()][0]
    for resource in ("WOOD", "BRICK", "SHEEP", "WHEAT", "ORE"):
        state.player_state[f"{player_key(state, other)}_{resource}_IN_HAND"] = 0
    roll = Action(state.current_color(), ActionType.ROLL, None)
    from catanatron.models.enums import ActionRecord

    game.execute(roll, validate_action=False, action_record=ActionRecord(roll, (3, 4)))
    assert state.discard_counts[state.color_to_index[roll.color]] == discards


def robber_targets(game, victim):
    """Tiles next to ``victim`` that the player to move may put the robber on."""
    state = game.state
    state.current_prompt = ActionPrompt.MOVE_ROBBER
    nodes = {n for n, (c, _) in state.board.buildings.items() if c == victim}
    return [
        a
        for a in generate_playable_actions(state)
        if nodes & set(state.board.map.land_tiles[a.value[0]].nodes.values())
    ]


def test_friendly_robber_goes_by_visible_points():
    game = after_setup()
    state = game.state
    victim = [c for c in state.colors if c != state.current_color()][0]
    key = player_key(state, victim)
    assert not robber_targets(game, victim)  # two points: protected
    state.player_state[f"{key}_ACTUAL_VICTORY_POINTS"] = 3  # a hidden point card
    assert not robber_targets(game, victim), "a hidden card must not show"
    state.player_state[f"{key}_VICTORY_POINTS"] = 3
    assert robber_targets(game, victim)


def test_balanced_dice_follow_the_log(played):
    """Replaying a log ends with the same dice deck as playing it."""
    again = replayed(played.state.action_records)
    a, b = played.state.dice_controller, again.state.dice_controller
    assert [d.dice_pairs for d in a.weighted_dice_deck] == [d.dice_pairs for d in b.weighted_dice_deck]
    assert (a.recent_rolls, a.seven_streak_count, a.total_sevens_rolled_by_player) == (
        b.recent_rolls, b.seven_streak_count, b.total_sevens_rolled_by_player)
    assert all(d.recently_rolled_count >= 0 for d in a.weighted_dice_deck)


def test_sampled_worlds_roll_their_own_dice(played):
    game = replayed(played.state.action_records, 120)
    viewer = game.state.current_color()
    before = repr(game.state.dice_controller.__dict__)
    rolls = set()
    for seed in range(30):
        world = sample_world(game, viewer, random.Random(seed))
        rolls.add(tuple(world.state.dice_controller.throw_dice(viewer, world.state.random) for _ in range(3)))
    assert len(rolls) > 10
    assert repr(game.state.dice_controller.__dict__) == before


def test_game_file_round_trip(played):
    doc = gamefile.to_doc(3, "colonist", played.state.action_records)
    assert gamefile.from_doc(doc)["mode"] == "colonist"


def test_rust_plays_the_same_game(played):
    catan_rs = pytest.importorskip("catan_rs")
    from compare import same, same_actions
    from rust_bridge import encode, encode_result, snapshot

    game = generate.new_game(3, "colonist")
    mirror = catan_rs.Game(snapshot(game))
    for i, record in enumerate(played.state.action_records):
        same(game, mirror, f"step {i}")
        same_actions(game, mirror, f"step {i}")
        if i % 10 == 0:
            for seat, color in enumerate(game.state.colors):
                expected = game.state.dice_controller.weights(color)
                assert mirror.dice_weights(seat) == pytest.approx(expected, abs=1e-12)
        mirror.execute(encode(game, record.action), result=encode_result(record))
        game.execute(record.action, validate_action=False, action_record=record)


def test_rust_draws_dice_with_the_same_odds(played):
    catan_rs = pytest.importorskip("catan_rs")
    from rust_bridge import encode, snapshot

    records = played.state.action_records
    at = [i for i, r in enumerate(records) if r.action.action_type == ActionType.ROLL][25]
    game = replayed(records, at)
    color = game.state.current_color()
    weights = game.state.dice_controller.weights(color)
    roll = encode(game, Action(color, ActionType.ROLL, None))
    state = snapshot(game)
    n, counts = 20000, [0] * 11
    for seed in range(n):
        mirror = catan_rs.Game(state)
        mirror.execute(roll, seed=seed)
        total = mirror.snapshot()["dice"][-1]
        counts[total - 2] += 1
    for total, count, weight in zip(range(2, 13), counts, weights):
        assert count / n == pytest.approx(weight / sum(weights), abs=0.012), total


def test_road_counts_up_to_an_enemy_building_but_not_past_it():
    """Printed rules: an opponent's building breaks a road, but the road up to
    it still counts (Catanatron used to drop the last segment)."""
    from catanatron.models.board import Board
    from catanatron.models.player import Color

    def red_length(board):
        return board.road_lengths[Color.RED]

    # RED road 3-2-1-0 ends at BLUE's settlement on 0: three roads.
    board = Board()
    board.build_settlement(Color.BLUE, 0, initial_build_phase=True)
    board.build_settlement(Color.RED, 3, initial_build_phase=True)
    for edge in [(3, 2), (2, 1), (1, 0)]:
        board.build_road(Color.RED, edge)
    assert red_length(board) == 3

    # A second RED road 16-5-0 reaches the same building from the other side:
    # it counts (2), but doesn't join the first one through BLUE's settlement (5).
    board.build_settlement(Color.RED, 16, initial_build_phase=True)
    board.build_road(Color.RED, (16, 5))
    board.build_road(Color.RED, (5, 0))
    assert red_length(board) == 3
    assert sorted(len(p) for p in board.continuous_roads_by_player(Color.RED)) == [2, 3]
