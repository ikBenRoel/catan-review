"""Acceptance tests for native planner playouts (experiments/mixed-playouts/BRIEF.md).

``analyze.estimate(..., engine="planner")`` must play the sampled worlds out
inside catan_pl, with PeterLP123's planner (no neural network) on both seats.
These tests are skipped until that engine exists. They check:

1. the same seeds give the same results (reproducible reviews);
2. no information leak: two games that look the same to the viewer give the
   same results (as tests/test_no_leak.py does for the other engines);
3. the win chances agree, within simulation noise, with the reference: the
   same planner (without its networks, ``strong_turns=0``) driven move by move
   from Python on Catanatron (``reference_wins``), which is what
   experiments/mixed-playouts measured as ``spsa:250``;
4. it is fast enough to be worth it.

The agreement test plays about 1,800 games in Python (some minutes), so it
only runs when asked:

    cd review && RUN_SLOW=1 ../.venv/Scripts/python -m pytest -q tests/test_planner_playout.py
"""

import math
import os
import random
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from catanatron.models.player import Color  # noqa: E402

import analyze  # noqa: E402
import bots  # noqa: E402
import gamefile  # noqa: E402
import generate  # noqa: E402
from infoset import sample_world  # noqa: E402

VIEWER = Color.RED
HERE = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.skipif(
    "planner" not in analyze.ENGINES, reason='analyze.ENGINES has no "planner" engine yet (BRIEF.md)'
)


def positions(name="colonist_200", every=40):
    """(game copy, played move, candidates) at RED decisions of a saved game,
    while the game is still open."""
    saved = gamefile.load(str(HERE / "games" / f"{name}.pkl"))
    g = generate.new_game(saved["seed"], saved["mode"])
    out = []
    for i, rec in enumerate(saved["records"]):
        acts = g.playable_actions
        if rec.action.color == VIEWER and len(acts) > 1 and i % every == 0 and g.winning_color() is None:
            played = analyze.normalize(rec.action, acts)
            if played in acts:
                cands = analyze.pick_candidates(g, VIEWER, played, random.Random(i), 3)
                out.append((g.copy(), played, cands))
        g.execute(rec.action, validate_action=False, action_record=rec)
    return out


def planner_move(world, color):
    """The reference policy: the planner without its network, on a copy of
    the Catanatron game (the same call as experiments/mixed-playouts ``spsa``)."""
    import catan_pl

    bots._public_belief()
    open_p, mid_p = bots._params()
    index = {c: i for i, c in enumerate(world.state.colors)}
    game = catan_pl.RustGame.from_python_game(world, seed=1)
    kind, value = game.choose_hybrid_move(
        list(mid_p), open_params=list(open_p), spsa_weight=1.0, nnue_weight=0.0,
        open_spsa_weight=0.5, open_nnue_weight=0.0, beam_width=12, max_depth=4,
    )
    for action in world.playable_actions:
        if bots._as_theirs(action, index) == (kind, value):
            return action
    return analyze._policy_decide(analyze._policy[color], world, world.playable_actions)


def reference_wins(game, candidate, seeds):
    wins = 0
    for seed in seeds:
        world = sample_world(game, VIEWER, random.Random(seed))
        world.execute(candidate, validate_action=False)
        limit = world.state.num_turns + analyze.PLAYOUT_TURN_CAP
        while world.winning_color() is None and world.state.num_turns < limit:
            world.play_tick(decide_fn=lambda p, g, acts: acts[0] if len(acts) == 1 else planner_move(g, p.color))
        wins += world.winning_color() == VIEWER
    return wins / len(seeds)


def test_same_seed_same_result():
    game, _, cands = positions()[1]
    a = analyze.estimate(game, VIEWER, cands, 32, random.Random(7), workers=4, engine="planner")
    b = analyze.estimate(game, VIEWER, cands, 32, random.Random(7), workers=4, engine="planner")
    assert a == b


def test_no_leak():
    """Hidden cards and the real future dice must not matter."""
    game, _, cands = positions()[1]
    twin = sample_world(game, VIEWER, random.Random(99))  # same view, other hidden cards
    twin.random = random.Random(100)
    twin.state.random = twin.random
    a = analyze.estimate(game, VIEWER, cands, 32, random.Random(3), workers=4, engine="planner")
    b = analyze.estimate(twin, VIEWER, cands, 32, random.Random(3), workers=4, engine="planner")
    assert a == b


def test_fast_enough():
    """With v2 for the first turns: at least 40 simulated games a second on 8
    threads (the same mix in the Python loop: about 2 a second per core)."""
    game, _, cands = positions()[1]
    t0 = time.perf_counter()
    analyze.estimate(game, VIEWER, cands, 128, random.Random(1), workers=8, engine="planner")
    games = 128 * len(cands)
    assert games / (time.perf_counter() - t0) >= 40


@pytest.mark.skipif(not os.environ.get("RUN_SLOW"), reason="slow: set RUN_SLOW=1")
def test_agrees_with_the_reference_within_noise():
    """Native and reference use different random streams, so they agree only
    statistically: per candidate within 3 standard errors (plus 0.03 for the
    card counter, which the reference recomputes every move from the log and
    native play updates move by move)."""
    import planner_bridge

    n = 200
    for game, _, cands in positions()[:3]:
        seeds = [random.Random(f"native-{k}").getrandbits(64) for k in range(n)]
        worlds = [sample_world(game, VIEWER, random.Random(s)) for s in seeds]
        won = planner_bridge.wins(worlds, VIEWER, cands, seeds, analyze.PLAYOUT_TURN_CAP, 8, strong_turns=0)
        native = {c: sum(r[i] for r in won) / n for i, c in enumerate(cands)}
        seeds = [random.Random(f"ref-{k}").getrandbits(64) for k in range(n)]
        for c in cands:
            ref = reference_wins(game, c, seeds)
            p = (native[c] + ref) / 2
            se = math.sqrt(max(p * (1 - p), 0.01) * 2 / n)
            assert abs(native[c] - ref) <= 3 * se + 0.03, (c, native[c], ref)
