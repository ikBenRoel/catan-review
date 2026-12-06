"""Engine "planner": the review's simulated games played inside catan_pl by
PeterLP123's planner, on both seats (Colonist 1 vs 1 only).

For STRONG_TURNS turns after the move under review the planner uses its v2
networks; then it plays on without them, about a hundred times faster. Over 4
games this mix chose the same opening settlement as v2 for the whole game in
7 of 8 and never a clearly worse one, while the value bot did in 4 of 8
(experiments/mixed-playouts). catan_pl plays the same rules as Catanatron
with the Colonist patch (tests/test_planner_engine.py).

Like rust_bridge, it is handed only worlds sampled for the viewer, never the
real game.
"""

import importlib.util

import bots

STRONG_TURNS = 6
NETS = ("nnue_mid_v2_ens5.json", "nnue_open_v2_ens5.json")


def available():
    return importlib.util.find_spec("catan_pl") is not None


def supports(game):
    """catan_pl plays 1 vs 1 without trades between players."""
    return len(game.state.colors) == 2 and not game.state.is_resolving_trade


def wins(worlds, viewer, candidates, seeds, turn_cap, threads, strong_turns=STRONG_TURNS):
    """For every sampled world, whether ``viewer`` wins after each candidate
    (None: play on from the world as it is)."""
    import catan_pl

    worlds = list(worlds)
    if not worlds:
        return []
    colors = worlds[0].state.colors
    index = {c: i for i, c in enumerate(colors)}
    bots._public_belief()  # the copy into catan_pl reads this card counter
    open_params, mid_params = bots._params()
    nets = (bots._weights(NETS[0]), bots._weights(NETS[1])) if strong_turns else (None, None)
    results = catan_pl.review_playouts(
        worlds,
        [None if a is None else bots._as_theirs(a, index) for a in candidates],
        [int(s) for s in seeds],
        list(mid_params),
        list(open_params),
        strong_mid=nets[0],
        strong_open=nets[1],
        strong_turns=strong_turns,
        turn_cap=turn_cap,
        threads=threads,
    )
    seat = index[viewer]
    return [[winner == seat for winner in result] for result in results]
