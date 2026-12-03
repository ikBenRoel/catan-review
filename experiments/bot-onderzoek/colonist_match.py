"""Every suggestion bot against the value bot, under Colonist's ranked 1 vs 1
rules, in our own engine. Each map twice, colors swapped. The bots are asked
through bots.suggest, the same way the app asks them.

    python colonist_match.py planner2 200
"""

import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, os.pardir, os.pardir, "review"))

import bots
import generate
from catanatron.game import TURNS_LIMIT, Game
from catanatron.models.player import Color
from catanatron.players.value import ValueFunctionPlayer


class Suggested(ValueFunctionPlayer):
    def __init__(self, color, bot, seed):
        super().__init__(color)
        self.bot, self.seed, self.n, self.spent, self.refused = bot, seed, 0, 0.0, 0

    def decide(self, game, playable_actions):
        if len(playable_actions) == 1:
            return playable_actions[0]
        self.n += 1
        t = time.perf_counter()
        action, used, reason = bots.suggest(self.bot, game, self.color, self.seed * 100003 + self.n, threads=1)
        self.spent += time.perf_counter() - t
        self.refused += reason is not None
        return action


def play(job):
    bot, seed, swapped = job
    mine, other = (Color.BLUE, Color.RED) if swapped else (Color.RED, Color.BLUE)
    player = Suggested(mine, bot, seed)
    seats = {mine: player, other: ValueFunctionPlayer(other)}
    spec = generate.MODES["colonist"]
    game = Game([seats[Color.RED], seats[Color.BLUE]], seed=seed, vps_to_win=spec["vps_to_win"], **spec["rules"])
    game.play()
    winner = game.winning_color()
    return (None if winner is None else winner == mine), player.n, player.spent, player.refused


def main():
    bot, maps = sys.argv[1], int(sys.argv[2])
    jobs = [(bot, 30000 + m, s) for m in range(maps) for s in (False, True)]
    start = time.time()
    with ProcessPoolExecutor(os.cpu_count()) as pool:
        results = list(pool.map(play, jobs))
    decided = [r for r in results if r[0] is not None]
    n = len(decided)
    p = sum(r[0] for r in decided) / n
    out = {
        "bot": bot,
        "games": n,
        "unfinished": len(results) - n,
        "win_rate": p,
        "margin95": 1.96 * math.sqrt(p * (1 - p) / n),
        "ms_per_decision": 1000 * sum(r[2] for r in results) / sum(r[1] for r in results),
        "refused": sum(r[3] for r in results),
        "decisions": sum(r[1] for r in results),
        "seconds": time.time() - start,
    }
    print(json.dumps(out))
    with open(os.path.join(HERE, f"colonist_{bot}.json"), "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
