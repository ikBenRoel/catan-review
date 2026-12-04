"""Games for calibrating the accuracy number: RED is a bot of known strength,
BLUE always the plain value bot, Colonist ranked 1v1 rules.

usage: ladder.py LEVEL SEED [SEED ...]
LEVEL: random, vf50 (value bot, 50% random moves), vf12, vf, ab (AlphaBeta)
Writes games/ladder_LEVEL_SEED.pkl (same format as save_games.py, so build.py
replays it with mode "colonist"). Never overwrites an existing file.
"""

import os
import pickle
import sys

import generate
from catanatron.game import Game, TURNS_LIMIT
from catanatron.models.player import Color, RandomPlayer
from catanatron.players.value import ValueFunctionPlayer
from catanatron.state_functions import player_key

LEVELS = {
    "random": lambda c: RandomPlayer(c),
    "vf50": lambda c: ValueFunctionPlayer(c, ValueFunctionPlayer.Params(epsilon=0.5)),
    "vf12": lambda c: ValueFunctionPlayer(c, ValueFunctionPlayer.Params(epsilon=0.12)),
    "vf": lambda c: ValueFunctionPlayer(c),
    "ab": lambda c: generate.TradingAlphaBeta(c),
}


def play(level, seed):
    spec = generate.MODES["colonist"]
    players = [LEVELS[level](Color.RED), ValueFunctionPlayer(Color.BLUE)]
    game = Game(players, seed=seed, vps_to_win=spec["vps_to_win"], **spec["rules"])
    while game.winning_color() is None and game.state.num_turns < TURNS_LIMIT:
        game.play_tick()
    return game


if __name__ == "__main__":
    level = sys.argv[1]
    for seed in map(int, sys.argv[2:]):
        name = f"games/ladder_{level}_{seed}.pkl"
        if os.path.exists(name):
            print(name, "exists, skipped", flush=True)
            continue
        g = play(level, seed)
        s = g.state
        with open(name, "wb") as f:
            pickle.dump({"seed": seed, "mode": "colonist", "records": list(s.action_records)}, f)
        vps = {c.value: s.player_state[f"{player_key(s, c)}_ACTUAL_VICTORY_POINTS"] for c in s.colors}
        w = g.winning_color()
        print(name, w.value if w else None, vps, s.num_turns, flush=True)
