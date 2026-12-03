"""How well does Rust rebuild the order in which the Python engine, as it
normally runs (without canonical.py), lists road moves?

    python order.py --games 300
"""

import argparse
import random

import common  # noqa: F401 - paths

import catan_rs
from catanatron.game import Game
from catanatron.models.enums import ActionType
from catanatron.models.player import Color, SimplePlayer

from rust_bridge import encode, snapshot

ROAD = list(ActionType).index(ActionType.BUILD_ROAD)


def check(games):
    """(lists of two or more roads, of which in exactly Python's order)."""
    lists = exact = 0
    for seed in range(games):
        rng = random.Random(seed)
        game = Game([SimplePlayer(c) for c in (Color.RED, Color.BLUE)], seed=seed, vps_to_win=15)
        steps = 0
        while game.winning_color() is None and steps < 1500:
            actions = game.playable_actions
            roads = [encode(game, a) for a in actions if a.action_type == ActionType.BUILD_ROAD]
            if len(roads) > 1:
                mirror = catan_rs.Game(snapshot(game))
                got = [(s, k, list(v)) for s, k, v in mirror.actions_python_order() if k == ROAD]
                lists += 1
                exact += got == roads
            kinds = sorted({a.action_type for a in actions}, key=lambda k: k.value)
            weights = [8 if k in (ActionType.BUILD_ROAD, ActionType.BUILD_SETTLEMENT) else 3 for k in kinds]
            kind = rng.choices(kinds, weights)[0]
            game.execute(rng.choice([a for a in actions if a.action_type == kind]))
            steps += 1
    return lists, exact


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=300)
    args = ap.parse_args()
    lists, exact = check(args.games)
    print(f"{exact} of {lists} road lists in exactly Python's order ({exact / lists:.2%})")


if __name__ == "__main__":
    main()
