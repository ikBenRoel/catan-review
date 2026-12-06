"""Leak test: two games that look identical to the reviewed player, but differ
in everything hidden (opponents' hands, dev cards, deck order, future dice),
must get exactly the same review."""

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from catanatron.game import Game
from catanatron.models.player import Color

from analyze import ENGINES, make_players, estimate, pick_candidates
from catanatron.players.weighted_random import WeightedRandomPlayer
from infoset import sample_world, viewer_fingerprint

VIEWER = Color.RED


def midgame(seed, plies):
    game = Game(make_players(WeightedRandomPlayer), seed=seed)
    for _ in range(plies):
        if game.winning_color() is not None:
            break
        game.play_tick()
    # advance to a decision of the viewer with a real choice
    while not (game.state.current_color() == VIEWER and len(game.playable_actions) > 1):
        game.play_tick()
    return game


def other_truth(game):
    """Same game from RED's point of view, different hidden truth and
    a different real RNG (so different future dice)."""
    twin = sample_world(game, VIEWER, random.Random(12345))
    twin.random = random.Random(999)
    twin.state.random = twin.random
    return twin


def world_signature(world):
    s = world.state
    return (
        tuple(sorted(s.player_state.items())),
        tuple(s.development_listdeck),
        tuple(s.action_records),
        s.random.random(),  # next "future" draw
    )


def test_hidden_info_actually_differs():
    for seed in range(5):
        g = midgame(seed, 150)
        twin = other_truth(g)
        assert viewer_fingerprint(g, VIEWER) == viewer_fingerprint(twin, VIEWER)


def test_sampled_worlds_ignore_hidden_info():
    for seed in range(10):
        g = midgame(seed, 40 + 15 * seed)
        twin = other_truth(g)
        assert viewer_fingerprint(g, VIEWER) == viewer_fingerprint(twin, VIEWER)
        for s in range(5):
            a = sample_world(g, VIEWER, random.Random(s))
            b = sample_world(twin, VIEWER, random.Random(s))
            assert world_signature(a) == world_signature(b), f"leak at seed {seed}/{s}"


@pytest.mark.parametrize("engine", ENGINES)
def test_review_is_identical(engine):
    if engine == "rust":
        pytest.importorskip("catan_rs")
    if engine == "planner":
        pytest.skip("1 vs 1 only: tests/test_planner_playout.py::test_no_leak checks it")
    g = midgame(3, 120)
    twin = other_truth(g)
    played = g.playable_actions[0]
    ca = pick_candidates(g, VIEWER, played, random.Random(1))
    cb = pick_candidates(twin, VIEWER, played, random.Random(1))
    assert ca == cb
    worlds = 6 if engine == "python" else 200
    ra = estimate(g, VIEWER, ca, worlds, random.Random(2), return_worlds=True, engine=engine)
    rb = estimate(twin, VIEWER, cb, worlds, random.Random(2), return_worlds=True, engine=engine)
    assert ra == rb


def test_rust_is_handed_nothing_hidden():
    """What goes to the Rust engine is the same for two games that look the
    same to the reviewed player."""
    from rust_bridge import snapshot

    for seed in range(10):
        g = midgame(seed, 40 + 15 * seed)
        twin = other_truth(g)
        for s in range(5):
            a = sample_world(g, VIEWER, random.Random(s))
            b = sample_world(twin, VIEWER, random.Random(s))
            assert snapshot(a) == snapshot(b), f"leak at seed {seed}/{s}"


def test_sample_world_does_not_touch_real_game():
    g = midgame(4, 100)
    before = (tuple(sorted(g.state.player_state.items())), tuple(g.state.development_listdeck), g.random.getstate())
    sample_world(g, VIEWER, random.Random(0))
    after = (tuple(sorted(g.state.player_state.items())), tuple(g.state.development_listdeck), g.random.getstate())
    assert before == after


def test_log_hides_opponent_dev_card_draws():
    from catanatron.models.enums import ActionType
    for seed in range(10):
        g = midgame(seed, 300)
        w = sample_world(g, VIEWER, random.Random(0))
        for r in w.state.action_records:
            a = r.action
            if a.action_type == ActionType.BUY_DEVELOPMENT_CARD and a.color != VIEWER:
                assert a.value is None and r.result is None


def test_open_trade_keeps_public_cards_and_does_not_leak():
    from catanatron.models.enums import ActionPrompt
    from catanatron.state_functions import get_player_freqdeck
    import generate

    full = generate.play(8)
    replay = Game(generate.make_players(), seed=8)
    checked = 0
    for record in full.state.action_records:
        s = replay.state
        if s.current_prompt == ActionPrompt.DECIDE_TRADE and s.current_color() == VIEWER:
            offerer = s.colors[s.current_trade[10]]
            twin = other_truth(replay)
            for seed in range(5):
                a = sample_world(replay, VIEWER, random.Random(seed))
                b = sample_world(twin, VIEWER, random.Random(seed))
                assert world_signature(a) == world_signature(b)
                hand = get_player_freqdeck(a.state, offerer)
                assert all(h >= o for h, o in zip(hand, s.current_trade[:5]))
            checked += 1
        replay.execute(record.action, validate_action=False, action_record=record)
    assert checked > 5


def test_one_vs_one_to_15():
    """Same leak check in the 1v1 mode (first to 15)."""
    import generate

    for seed in range(4):
        g = generate.new_game(seed, "1v1")
        assert g.vps_to_win == 15 and len(g.state.colors) == 2
        for _ in range(60 + 40 * seed):
            if g.winning_color() is not None:
                break
            g.play_tick()
        twin = other_truth(g)
        assert viewer_fingerprint(g, VIEWER) == viewer_fingerprint(twin, VIEWER)
        for s in range(5):
            a = sample_world(g, VIEWER, random.Random(s))
            b = sample_world(twin, VIEWER, random.Random(s))
            assert world_signature(a) == world_signature(b)
            assert a.vps_to_win == 15


def test_sampled_worlds_are_never_already_won():
    """A running game can't hide an opponent who already has enough points."""
    import pickle

    import generate

    with open("games/1v1_103.pkl", "rb") as f:
        records = pickle.load(f)["records"]
    game = generate.new_game(103, "1v1")
    for record in records[:-1]:
        game.execute(record.action, validate_action=False, action_record=record)
    assert game.winning_color() is None
    viewer = records[-1].action.color
    for seed in range(100):
        assert sample_world(game, viewer, random.Random(seed)).winning_color() is None
