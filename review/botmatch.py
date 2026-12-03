"""Which bot plays 1 vs 1 (first to 15) best? Plays the bots against each
other; every map is played twice with the bots swapping colors.

    python botmatch.py --maps 200

Writes botmatch.json. The bots make no player trades.
"""

import argparse
import json
import math
import os
import time
import urllib.request
from concurrent.futures import ProcessPoolExecutor, as_completed

from catanatron.game import Game
from catanatron.models.player import Color
from catanatron.players.minimax import AlphaBetaPlayer
from catanatron.players.value import ValueFunctionPlayer

BOTS = {
    "waardebot": lambda c: ValueFunctionPlayer(c),
    "contender": lambda c: ValueFunctionPlayer(c, ValueFunctionPlayer.Params(value_fn="contender")),
    "alphabeta": lambda c: AlphaBetaPlayer(c),
}
PAIRS = [("contender", "waardebot"), ("alphabeta", "waardebot"), ("alphabeta", "contender")]


def timed(player, spent):
    decide = player.decide

    def wrapper(game, playable_actions):
        t = time.perf_counter()
        try:
            return decide(game, playable_actions)
        finally:
            if len(playable_actions) > 1:
                spent[0] += time.perf_counter() - t
                spent[1] += 1

    player.decide = wrapper
    return player


def play(job):
    a, b, seed, swapped = job
    colors = (Color.BLUE, Color.RED) if swapped else (Color.RED, Color.BLUE)
    spent = {a: [0.0, 0], b: [0.0, 0]}
    seats = {color: timed(BOTS[name](color), spent[name]) for name, color in ((a, colors[0]), (b, colors[1]))}
    game = Game([seats[Color.RED], seats[Color.BLUE]], seed=seed, vps_to_win=15)
    game.play()
    winner = game.winning_color()
    name = None if winner is None else (a if winner == colors[0] else b)
    return a, b, seed, swapped, name, spent


def wait_for_reviews():
    while True:
        try:
            jobs = json.load(urllib.request.urlopen("http://127.0.0.1:8766/api/jobs", timeout=30))
        except OSError:
            return
        if not any(j["state"] in ("queued", "running") for j in jobs):
            return
        time.sleep(15)


def summarize(results):
    out = []
    for a, b in PAIRS:
        games = [r for r in results if r[0] == a and r[1] == b]
        decided = [r for r in games if r[4]]
        if not decided:
            continue
        n = len(decided)
        p = sum(r[4] == a for r in decided) / n
        margin = 1.96 * math.sqrt(p * (1 - p) / n)
        ms = {}
        for bot in (a, b):
            seconds = sum(r[5][bot][0] for r in games)
            count = sum(r[5][bot][1] for r in games)
            ms[bot] = 1000 * seconds / max(1, count)
        out.append({"pair": [a, b], "games": n, "unfinished": len(games) - n, "win_rate": p, "margin95": margin, "ms_per_decision": ms})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--maps", type=int, default=200, help="maps per pair, each played twice")
    args = ap.parse_args()
    wait_for_reviews()
    jobs = [(a, b, 20000 + m, s) for a, b in PAIRS for m in range(args.maps) for s in (False, True)]
    results, t = [], time.time()
    with ProcessPoolExecutor(os.cpu_count()) as pool:
        futures = [pool.submit(play, j) for j in jobs]
        for f in as_completed(futures):
            results.append(f.result())
            if len(results) % 100 == 0 or len(results) == len(jobs):
                with open("botmatch.json", "w") as out:
                    json.dump(summarize(results), out, indent=1)
                print(f"{len(results)}/{len(jobs)} games, {time.time() - t:.0f}s", flush=True)
    for r in summarize(results):
        a, b = r["pair"]
        print(
            f"{a} vs {b}: {a} wins {r['win_rate']:.1%} +/- {r['margin95']:.1%} of {r['games']} games "
            f"({r['unfinished']} unfinished); ms per decision: "
            + ", ".join(f"{k} {v:.1f}" for k, v in r["ms_per_decision"].items())
        )


if __name__ == "__main__":
    main()
