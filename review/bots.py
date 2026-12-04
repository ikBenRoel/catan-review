"""The bots that can suggest a move.

A bot never gets the real game: it chooses in a world sampled with
infoset.sample_world, so whatever it looks at, it can only use what the player
could know at that moment.

These bots only give advice. The win chances of a review still come from games
that the value bot plays out (analyze.py).
"""

import collections
import functools
import importlib.util
import json
import os
import random
import sys

import analyze
import generate
from catanatron.models.actions import generate_playable_actions
from catanatron.players.value import ValueFunctionPlayer
from infoset import sample_world

HERE = os.path.dirname(os.path.abspath(__file__))
PL = os.path.join(HERE, os.pardir, "third_party", "catanatron_1v1")


#: Worlds the PeterLP123 bot votes over (it plays one sampled world at a time).
PLANNER_WORLDS = 1  # E21 audit: the planner reads only public state, so votes over 3 worlds never differed (0/56); 3 cost 3x


class Cannot(Exception):
    """This bot has no answer for this kind of decision."""


def _value(world, color, **_):
    return ValueFunctionPlayer(color).decide(world, world.playable_actions)


def _contender(world, color, **_):
    return ValueFunctionPlayer(color, ValueFunctionPlayer.Params(value_fn="contender")).decide(
        world, world.playable_actions
    )


def _alphabeta(world, color, **_):
    if world.state.current_prompt in generate.TRADE_PROMPTS:
        raise Cannot("it can't search trade answers")
    return generate.TradingAlphaBeta(color).decide(world, world.playable_actions)


def _rollout(n):
    """The five moves the value bot likes best, each played out in ``n``
    worlds by the value bot; the one that wins most often."""

    def decide(world, color, seed, threads, engine):
        rng = random.Random(seed)
        options = analyze.pick_candidates(world, color, None, rng, 5)
        rates = analyze.estimate(world, color, options, n, rng, workers=threads, engine=engine)
        return max(options, key=rates.get)

    return decide


# ------------------------------------------------- PeterLP123/catanatron-1v1


@functools.lru_cache(maxsize=None)
def _weights(name):
    import catan_pl

    with open(os.path.join(PL, "weights", name), encoding="utf-8") as f:
        payload = json.load(f)

    def net(c):
        return catan_pl.RustNnue(
            int(c["h1"]),
            int(c["h2"]),
            [float(x) for x in c["w1"]],
            [float(x) for x in c["b1"]],
            [float(x) for x in c["w2"]],
            [float(x) for x in c["b2"]],
            [float(x) for x in c["w3"]],
            float(c["b3"]),
            [float(x) for x in c["w_skip"]] if c.get("w_skip") else None,
        )

    if "models" in payload:
        return catan_pl.RustNnueEnsemble([net(m) for m in payload["models"]])
    return net(payload)


@functools.lru_cache(maxsize=None)
def _params():
    with open(os.path.join(PL, "weights", "spsa_leaf_params_v1.json"), encoding="utf-8") as f:
        payload = json.load(f)
    if "mid_params" in payload:
        return payload.get("open_params", payload["mid_params"]), payload["mid_params"]
    return payload["params"], payload["params"]


def _public_belief():
    """Its card counter, where its Rust code looks for it."""
    name = "catanatron.players.public_belief"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, os.path.join(PL, "python", "public_belief.py"))
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)


def _as_theirs(action, color_index):
    value = action.value
    kind = action.action_type.name
    if kind == "BUILD_ROAD":
        value = (min(value), max(value))
    elif kind == "MOVE_ROBBER":
        value = (tuple(value[0]), None if value[1] is None else color_index[value[1]])
    elif kind in ("PLAY_YEAR_OF_PLENTY", "MARITIME_TRADE"):
        value = tuple(value)
    return kind, value


def _planner(mid, opening):
    def decide(world, color, seed, **_):
        import catan_pl

        state = world.state
        if len(state.colors) != 2:
            raise Cannot("it only plays 1 vs 1")
        if state.is_resolving_trade or state.current_prompt in generate.TRADE_PROMPTS:
            raise Cannot("it doesn't trade with players")
        _public_belief()
        open_params, mid_params = _params()
        index = {c: i for i, c in enumerate(state.colors)}
        votes = []  # one answer per sampled world, in order
        for k in range(PLANNER_WORLDS):
            if k == 0:
                w = world
            else:
                # another guess at the hidden cards, from what the viewer sees
                w = sample_world(world, color, random.Random(f"planner-{seed}-{k}"))
                w.playable_actions = generate_playable_actions(w.state)
            game = catan_pl.RustGame.from_python_game(w, seed=1)
            kind, value = game.choose_hybrid_move(
                list(mid_params),
                open_params=list(open_params),
                mid_nnue=_weights(mid),
                open_nnue=_weights(opening),
                spsa_weight=1.0,
                nnue_weight=18.0,
                open_spsa_weight=0.5,
                open_nnue_weight=20.0,
                beam_width=12,
                max_depth=4,
            )
            votes.append((kind, value))
        counts = collections.Counter(repr(v) for v in votes)
        top = max(counts.values())
        kind, value = next(v for v in votes if counts[repr(v)] == top)  # a tie goes to the first world
        for action in world.playable_actions:
            if _as_theirs(action, index) == (kind, value):
                return action
        raise Cannot(f"its move {kind} isn't allowed here")

    return decide


# --------------------------------------------------------------- registry

_planner_built = importlib.util.find_spec("catan_pl") is not None

#: id -> (name, explanation, function), only those that can run here.
BOTS = {}
if _planner_built:
    BOTS["planner2"] = ("PeterLP123 v2", "Strongest, neural; 1 vs 1 only", _planner("nnue_mid_v2_ens5.json", "nnue_open_v2_ens5.json"))
    BOTS["planner1"] = ("PeterLP123 v1", "Faster, a little weaker", _planner("nnue_mid_v1.json", "nnue_open_v1.json"))
BOTS["rollout32"] = ("Rollout 32", "Top 5 moves, 32 worlds each", _rollout(32))
BOTS["rollout128"] = ("Rollout 128", "Top 5 moves, 128 worlds each; slower", _rollout(128))
BOTS["alphabeta"] = ("AlphaBeta", "Catanatron's search, depth 2", _alphabeta)
BOTS["value"] = ("Value bot", "Catanatron's value function", _value)
BOTS["contender"] = ("Contender", "Value function with other weights", _contender)

DEFAULT = next(iter(BOTS))


def suggest(bot, game, viewer, seed, threads=1, engine=None):
    """(move, bot that gave it, reason). The move is one of
    ``game.playable_actions``; where ``bot`` has no answer the value bot gives
    one and ``reason`` says why."""
    world = sample_world(game, viewer, random.Random(seed))
    world.playable_actions = generate_playable_actions(world.state)
    options = list(world.playable_actions)
    if len(options) == 1:
        action, used, reason = options[0], bot, None
    else:
        used, reason = bot, None
        arguments = dict(seed=seed, threads=threads, engine=engine or analyze.default_engine())
        try:
            action = BOTS[bot][2](world, viewer, **arguments)
        except Cannot as why:
            used, reason = "value", str(why)
            action = _value(world, viewer)
    # the viewer's own choices don't depend on what is hidden
    return game.playable_actions[game.playable_actions.index(action)], used, reason
