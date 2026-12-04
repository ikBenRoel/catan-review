"""Between the Python engine (Catanatron) and the Rust engine (catan_rs).

``snapshot(game)`` is a Catanatron game as plain data: what Rust is built from,
and what Rust gives back, so the two can be compared field by field.
Players are seat numbers, resources and dev cards indexes in RESOURCES and
DEVELOPMENT_CARDS, tiles indexes in the map's land tiles.
"""

import functools
import os
import random

from catanatron.models.board import STATIC_GRAPH
from catanatron.models.enums import (
    CITY,
    DEVELOPMENT_CARDS,
    RESOURCES,
    SETTLEMENT,
    Action,
    ActionPrompt,
    ActionType,
)
from catanatron.models.map import NUM_NODES, number_probability

TYPES = list(ActionType)
PROMPTS = list(ActionPrompt)
PLAYABLE = DEVELOPMENT_CARDS[:4]  # all but VICTORY_POINT
FIELDS = (
    ["VICTORY_POINTS", "ACTUAL_VICTORY_POINTS", "ROADS_AVAILABLE", "SETTLEMENTS_AVAILABLE",
     "CITIES_AVAILABLE", "HAS_ROAD", "HAS_ARMY", "HAS_ROLLED", "HAS_PLAYED_DEVELOPMENT_CARD_IN_TURN",
     "LONGEST_ROAD_LENGTH"]
    + [f"{c}_OWNED_AT_START" for c in PLAYABLE]
    + [f"{r}_IN_HAND" for r in RESOURCES]
    + [f"{d}_IN_HAND" for d in DEVELOPMENT_CARDS]
    + [f"PLAYED_{d}" for d in DEVELOPMENT_CARDS]
)
LAND_EDGES = sorted(tuple(sorted(e)) for e in STATIC_GRAPH.subgraph(range(NUM_NODES)).edges())
# In graph order: which half of a cut road network comes first depends on it.
NEIGHBORS = [[n for n in STATIC_GRAPH.neighbors(v) if n < NUM_NODES] for v in range(NUM_NODES)]


def _res(resource):
    return -1 if resource is None else RESOURCES.index(resource)


@functools.lru_cache(maxsize=8)  # a map never changes, and every world has one
def map_snapshot(catan_map):
    return {
        "edges": [(a, b) for a, b in LAND_EDGES],
        "neighbors": NEIGHBORS,
        "tiles": [
            (_res(t.resource), t.number or 0, number_probability(t.number) if t.number else 0.0,
             list(t.nodes.values()))
            for t in catan_map.land_tiles.values()
        ],
        "ports": [(_res(r), sorted(nodes)) for r, nodes in catan_map.port_nodes.items()],
    }


def dice_snapshot(state):
    """The balanced dice as numbers, empty for ordinary dice: per total 2-12
    which pairs are left (bit = first die), per total how often it was among the
    last rolls, who has the seven streak and how long, the sevens per seat (-1:
    has not rolled yet) and the last totals."""
    c = state.dice_controller
    if c is None:
        return []
    holder = c.seven_streak_count["player_color"]
    return (
        [sum(1 << a for a, _ in d.dice_pairs) for d in c.weighted_dice_deck]
        + [d.recently_rolled_count for d in c.weighted_dice_deck]
        + [-1 if holder is None else state.color_to_index[holder], c.seven_streak_count["streak_count"]]
        + [c.total_sevens_rolled_by_player.get(color, -1) for color in state.colors]
        + list(c.recent_rolls)
    )


def snapshot(game):
    state = game.state
    board = state.board
    seat = state.color_to_index
    ps = state.player_state
    seats = range(len(state.colors))

    def owned(kind):
        return [list(state.buildings_by_color.get(c, {}).get(kind, [])) for c in state.colors]

    def trade(values):
        return [int(v) for v in values]

    return {
        "map": map_snapshot(board.map),
        "vps_to_win": game.vps_to_win,
        "discard_limit": state.discard_limit,
        "friendly_robber": bool(state.friendly_robber),
        "dice": dice_snapshot(state),
        "players": [[int(ps[f"P{i}_{f}"]) for f in FIELDS] for i in seats],
        "bank": list(state.resource_freqdeck),
        "deck": [DEVELOPMENT_CARDS.index(d) for d in state.development_listdeck],
        "settlements": owned(SETTLEMENT),
        "cities": owned(CITY),
        "buildings": sorted((n, seat[c], int(kind == CITY)) for n, (c, kind) in board.buildings.items()),
        "roads": sorted((a, b, seat[c]) for (a, b), c in board.roads.items() if a < b),
        "components": [[sorted(s) for s in board.connected_components.get(c, [])] for c in state.colors],
        "buildable": sorted(board.board_buildable_ids),
        "road_lengths": [(seat[c], n) for c, n in board.road_lengths.items()],
        "road_color": -1 if board.road_color is None else seat[board.road_color],
        "road_length": board.road_length,
        "robber": list(board.map.land_tiles).index(board.robber_coordinate),
        "num_turns": state.num_turns,
        "current_player": state.current_player_index,
        "current_turn": state.current_turn_index,
        "prompt": PROMPTS.index(state.current_prompt),
        "initial_phase": bool(state.is_initial_build_phase),
        "discarding": bool(state.is_discarding),
        "discard_counts": list(state.discard_counts),
        "moving_knight": bool(state.is_moving_knight),
        "road_building": bool(state.is_road_building),
        "free_roads": state.free_roads_available,
        "resolving_trade": bool(state.is_resolving_trade),
        "trade": trade(state.current_trade),
        "acceptees": [bool(a) for a in state.acceptees],
    }


# ---------------------------------------------------------------- actions


def encode(game, action):
    """An Action as (seat, type number, list of ints)."""
    state = game.state
    kind, v = action.action_type, action.value
    if v is None or kind in (ActionType.ROLL, ActionType.BUY_DEVELOPMENT_CARD):
        value = []  # a logged roll or draw carries its result; the choice doesn't
    elif kind in (ActionType.BUILD_SETTLEMENT, ActionType.BUILD_CITY):
        value = [v]
    elif kind == ActionType.BUILD_ROAD:
        value = sorted(v)
    elif kind in (ActionType.DISCARD_RESOURCE, ActionType.PLAY_MONOPOLY):
        value = [_res(v)]
    elif kind in (ActionType.PLAY_YEAR_OF_PLENTY, ActionType.MARITIME_TRADE):
        value = [_res(r) for r in v]
    elif kind == ActionType.MOVE_ROBBER:
        coordinate, victim = v
        value = [list(state.board.map.land_tiles).index(coordinate),
                 -1 if victim is None else state.color_to_index[victim]]
    elif kind == ActionType.CONFIRM_TRADE:
        value = [int(x) for x in v[:10]] + [state.color_to_index[v[10]]]
    else:  # offer, accept, reject
        value = [int(x) for x in v]
    return (state.color_to_index[action.color], TYPES.index(kind), value)


def encode_result(record):
    """What chance (or the log) decided for this record, as a list of ints."""
    kind, result = record.action.action_type, record.result
    if result is None:
        return None
    if kind == ActionType.ROLL:
        return list(result)
    if kind == ActionType.BUY_DEVELOPMENT_CARD:
        return [DEVELOPMENT_CARDS.index(result)]
    if kind in (ActionType.MOVE_ROBBER, ActionType.DISCARD_RESOURCE):
        return [_res(result)]
    return None


def wins(worlds, viewer, candidates, seeds, turn_cap, threads):
    """For every sampled world, whether ``viewer`` wins after each candidate,
    with the Rust engine playing the games out on ``threads`` threads. Rust is
    handed only the sampled worlds, never the real game."""
    import catan_rs

    jobs = []
    for world, seed in zip(worlds, seeds):
        jobs.append((snapshot(world), [encode(world, a) for a in candidates], seed))
        seat = world.state.color_to_index[viewer]
    # experiment knob (E24): noisy playouts; default 0 = plain value bot
    eps = float(os.environ.get("CATAN_PLAYOUT_EPS", "0") or 0)
    noise = os.environ.get("CATAN_PLAYOUT_NOISE", "uniform") or "uniform"
    results = catan_rs.playouts(jobs, turn_cap, threads, eps, noise)
    return [[winner == seat for winner, _ in result] for result in results]


class Recorder(random.Random):
    """A game's random stream that notes dice and stolen cards in ``tape``,
    so Rust can be given the same outcomes."""

    def __init__(self, seed):
        super().__init__(seed)
        self.tape = []

    def randint(self, a, b):
        value = super().randint(a, b)
        self.tape.append(value)
        return value

    def choice(self, seq):
        value = super().choice(seq)
        if value in RESOURCES:
            self.tape.append(RESOURCES.index(value))
        elif type(value) is tuple and len(value) == 2:  # a roll of balanced dice
            self.tape.extend(value)
        return value

    def take(self):
        tape, self.tape = self.tape, []
        return tape


def record(game, seed):
    """Gives ``game`` a recording random stream and returns it."""
    recorder = Recorder(seed)
    game.random = game.state.random = recorder
    return recorder
