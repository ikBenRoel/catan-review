"""Does PeterLP123's Rust engine (catan_pl) play the same game as ours?

To let the planner play whole simulated games natively (see
experiments/mixed-playouts/BRIEF.md), its engine must follow the same rules as
Catanatron with the Colonist patch: same legal moves, same results, same
balanced dice. These tests lock that down:

1. a game copied into the planner engine (``RustGame.from_python_game``) shows
   the same position;
2. the planner engine lists the same legal moves;
3. stepping the planner engine with the moves and random outcomes of a
   Catanatron game (forced: dice total, drawn card, stolen card) keeps the two
   in the same position at every step, for the saved games and for random games;
4. the balanced dice give the same chance of a 7 at every roll.

More random games than the test plays:

    cd review && ../.venv/Scripts/python tests/test_planner_engine.py 2000
"""

import importlib.util
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from catanatron.models.enums import RESOURCES, ActionType  # noqa: E402
from catanatron.state_functions import get_player_freqdeck, player_key  # noqa: E402

import bots  # noqa: E402
import gamefile  # noqa: E402
import generate  # noqa: E402

pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("catan_pl") is None, reason="catan_pl not built (third_party/catanatron_1v1/build.py)"
)

T = ActionType
SAVED = ["colonist_200", "colonist_201", "colonist_202", "colonist_203"]
# Rust's prompts; any other Python prompt (trades) has no counterpart.
PROMPTS = {"BUILD_INITIAL_SETTLEMENT", "BUILD_INITIAL_ROAD", "PLAY_TURN", "DISCARD", "MOVE_ROBBER"}


def _rust(game):
    import catan_pl

    bots._public_belief()  # the copy reads Python's card counter
    return catan_pl.RustGame.from_python_game(game, seed=1)


def python_view(game):
    """The position as the planner engine's ``summary()`` describes it."""
    s = game.state
    ps = s.player_state
    keys = [player_key(s, c) for c in s.colors]

    def holder(flag):
        held = [i for i, k in enumerate(keys) if ps[f"{k}_{flag}"]]
        return held[0] if held else None

    winner = game.winning_color()
    weights = s.dice_controller.weights(s.colors[0]), s.dice_controller.weights(s.colors[1]) \
        if s.dice_mode == "balanced" else (None, None)
    return {
        "current_player": s.current_player_index,
        "prompt": s.current_prompt.name,
        "visible_vp": tuple(ps[f"{k}_VICTORY_POINTS"] for k in keys),
        "actual_vp": tuple(ps[f"{k}_ACTUAL_VICTORY_POINTS"] for k in keys),
        "hands": tuple(tuple(get_player_freqdeck(s, c)) for c in s.colors),
        "bank": tuple(s.resource_freqdeck),
        "road_len": tuple(ps[f"{k}_LONGEST_ROAD_LENGTH"] for k in keys),
        "longest_road_holder": holder("HAS_ROAD"),
        "largest_army_holder": holder("HAS_ARMY"),
        "robber_coord": tuple(s.board.robber_coordinate),
        "num_turns": s.num_turns,
        "dev_deck_len": len(s.development_listdeck),
        "winner": None if winner is None else s.colors.index(winner),
        "p7": tuple(None if w is None else round(w[5] / sum(w), 6) for w in weights),
    }


def rust_view(rg):
    d = rg.summary()
    return {
        "current_player": d["current_player"],
        "prompt": d["prompt"],
        "visible_vp": tuple(d["visible_vp"]),
        "actual_vp": tuple(d["actual_vp"]),
        "hands": tuple(tuple(h) for h in d["hands"]),
        "bank": tuple(d["bank"]),
        "road_len": tuple(d["road_len"]),
        "longest_road_holder": d["longest_road_holder"],
        "largest_army_holder": d["largest_army_holder"],
        "robber_coord": tuple(d["robber_coord"]),
        "num_turns": d["num_turns"],
        "dev_deck_len": d["dev_deck_len"],
        "winner": d["winner"],
        "p7": (round(d["p7_p0"], 6), round(d["p7_p1"], 6)),
    }


def _norm(kind, value):
    """One spelling for a move in both engines."""
    if kind == "MARITIME_TRADE":
        value = tuple(value)
    elif kind == "PLAY_YEAR_OF_PLENTY":
        value = tuple(value)
    elif kind == "MOVE_ROBBER":
        value = (tuple(value[0]), value[1])
    elif kind == "BUILD_ROAD":
        value = (min(value), max(value))
    elif kind in ("ROLL", "END_TURN", "BUY_DEVELOPMENT_CARD", "PLAY_KNIGHT_CARD", "PLAY_ROAD_BUILDING"):
        value = None
    return kind, value


def python_moves(game):
    index = {c: i for i, c in enumerate(game.state.colors)}
    return {_norm(*bots._as_theirs(a, index)) for a in game.playable_actions}


def rust_moves(rg):
    return {_norm(kind, value) for kind, value in rg.legal_actions()}


def differences(game, rg):
    """Fields where the two engines disagree, as {field: (python, rust)}."""
    a, b = python_view(game), rust_view(rg)
    out = {k: (a[k], b[k]) for k in a if a[k] != b[k]}
    if game.state.current_prompt.name in PROMPTS and game.winning_color() is None:
        pm, rm = python_moves(game), rust_moves(rg)
        if pm != rm:
            out["moves"] = (sorted(map(repr, pm - rm)), sorted(map(repr, rm - pm)))
    return out


def step_like(rg, game, record):
    """Play ``record`` (already executed on ``game``) on the planner engine,
    with Catanatron's random outcome forced."""
    index = {c: i for i, c in enumerate(game.state.colors)}
    action = record.action
    kind, value = bots._as_theirs(action, index)
    forced = {}
    if action.action_type == T.ROLL:
        forced["forced_roll"] = sum(record.result)
    elif action.action_type == T.BUY_DEVELOPMENT_CARD:
        forced["forced_dev"] = record.result
    elif action.action_type == T.MOVE_ROBBER and action.value[1] is not None and record.result:
        forced["forced_rob"] = record.result
    if kind in ("ROLL", "END_TURN", "BUY_DEVELOPMENT_CARD", "PLAY_KNIGHT_CARD", "PLAY_ROAD_BUILDING"):
        value = None
    rg.step(kind, value, **forced)


def lockstep(game, records):
    """Replay ``records`` on ``game`` and on a planner-engine copy of it;
    the first step where they differ, or None."""
    rg = _rust(game)
    diff = differences(game, rg)
    if diff:
        return (-1, "start", diff)
    for n, record in enumerate(records):
        game.execute(record.action, validate_action=False, action_record=record)
        step_like(rg, game, game.state.action_records[-1])
        diff = differences(game, rg)
        if diff:
            return (n, repr(record.action), diff)
    return None


def random_game(seed, max_steps=3000):
    """A Colonist-rules game played with random legal moves; returns
    (fresh game with the same seed, its records)."""
    g = generate.new_game(seed, "colonist")
    rng = random.Random(seed)
    for _ in range(max_steps):
        if g.winning_color() is not None:
            break
        g.execute(rng.choice(g.playable_actions))
    return generate.new_game(seed, "colonist"), list(g.state.action_records)


# Difference found on 6 December 2026 (300 random games), to be fixed in the
# planner engine (see experiments/mixed-playouts/BRIEF.md): at a reshuffle
# (fewer than 13 of the 36 dice cards left, so from the 25th roll) catan_pl
# forgets the recent rolls (dice.rs reshuffle and weights_for_player zero
# recent_counts), as PeterLP123's original Python did; our balanced dice were
# changed to keep them (see the patch in patches/). Every game differs from
# then on (field "p7").
# The other difference found then, a road ending at an opponent's building,
# was fixed on our side: Catanatron now counts it, as catan_pl does.
KNOWN = {"p7"}
KNOWN_REASON = "known difference: balanced dice at a reshuffle (see KNOWN)"


def only_known(result):
    """True when a lockstep result is None or its first difference is one
    of the known ones (everything before it matched)."""
    return result is None or set(result[2]) <= KNOWN


def _saved(name):
    return gamefile.load(str(Path(__file__).resolve().parents[1] / "games" / f"{name}.pkl"))


@pytest.mark.parametrize("name", SAVED)
def test_copy_shows_the_same_position(name):
    """Apart from the known differences; once they are fixed, drop ``- KNOWN``."""
    saved = _saved(name)
    g = generate.new_game(saved["seed"], saved["mode"])
    for n, rec in enumerate(saved["records"]):
        if n % 7 == 0:
            diff = differences(g, _rust(g))
            assert not set(diff) - KNOWN, (n, diff)
        g.execute(rec.action, validate_action=False, action_record=rec)


@pytest.mark.xfail(strict=True, reason=KNOWN_REASON)
@pytest.mark.parametrize("name", SAVED)
def test_saved_game_replays_in_lockstep(name):
    saved = _saved(name)
    g = generate.new_game(saved["seed"], saved["mode"])
    assert lockstep(g, saved["records"]) is None


@pytest.mark.xfail(strict=True, reason=KNOWN_REASON)
@pytest.mark.parametrize("seed", range(20))
def test_random_game_replays_in_lockstep(seed):
    g, records = random_game(10_000 + seed)
    assert lockstep(g, records) is None


# What already matches: up to the first known difference, everything does
# (position, legal moves, results). These must keep passing while the known
# differences are fixed; remove them once the tests above pass.
@pytest.mark.parametrize("name", SAVED)
def test_saved_game_matches_up_to_a_known_difference(name):
    saved = _saved(name)
    g = generate.new_game(saved["seed"], saved["mode"])
    result = lockstep(g, saved["records"])
    assert only_known(result), result


@pytest.mark.parametrize("seed", range(20))
def test_random_game_matches_up_to_a_known_difference(seed):
    g, records = random_game(10_000 + seed)
    result = lockstep(g, records)
    assert only_known(result), result


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    bad = 0
    for seed in range(n):
        g, records = random_game(10_000 + seed)
        result = lockstep(g, records)
        if result:
            bad += 1
            if bad <= 10 or not only_known(result):
                print(seed, "known" if only_known(result) else "NEW", result)
    print(f"{n - bad}/{n} random games in lockstep")
