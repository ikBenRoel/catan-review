"""Extra 1v1-to-15 duels against the value bot, same set-up as review/botmatch.py
(maps 20000+m, each map twice with colors swapped, no player trading).
Results go to experiments/bot-onderzoek/duel_<bot>.json; review/ is only read.

    python duel.py BOT --maps 200 [--opponent waardebot]
"""
import argparse, json, math, os, random, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "review")))
from catanatron.game import Game
from catanatron.models.player import Color, Player
from catanatron.players.minimax import AlphaBetaPlayer, SameTurnAlphaBetaPlayer
from catanatron.players.value import ValueFunctionPlayer, get_value_fn
from botmatch import timed
from infoset import sample_world
from rust_bridge import snapshot, encode

AB = AlphaBetaPlayer.Params


class Legal(Player):
    """Runs another bot on a re-sampled world, so it cannot see hidden cards or the real random stream."""
    def __init__(self, color, inner):
        super().__init__(color)
        self.inner, self.rng = inner, None
    def decide(self, game, playable_actions):
        if len(playable_actions) == 1:
            return playable_actions[0]
        self.rng = self.rng or random.Random(f"{game.seed}-{self.color.value}")
        world = sample_world(game, self.color, random.Random(self.rng.getrandbits(64)))
        return self.inner.decide(world, world.playable_actions)


class Rollout(Player):
    """Top-k moves by the value function, each played out in n sampled worlds by the Rust value bot."""
    def __init__(self, color, n, k=5, z=0.0):
        super().__init__(color)
        self.n, self.k, self.z, self.rng = n, k, z, None
    def decide(self, game, playable_actions):
        if len(playable_actions) == 1:
            return playable_actions[0]
        import catan_rs
        self.rng = self.rng or random.Random(f"{game.seed}-{self.color.value}")
        first = sample_world(game, self.color, random.Random(self.rng.getrandbits(64)))
        fn = get_value_fn("base_fn", None)
        scored = []
        for i, a in enumerate(playable_actions):
            w = first.copy()
            w.execute(a, validate_action=False)
            scored.append((-fn(w, self.color), i, a))
        candidates = [a for _, _, a in sorted(scored, key=lambda x: x[:2])[: self.k]]
        jobs = []
        for _ in range(self.n):
            seed = self.rng.getrandbits(64)
            world = sample_world(game, self.color, random.Random(seed))
            jobs.append((snapshot(world), [encode(world, a) for a in candidates], seed))
        seat = game.state.color_to_index[self.color]
        res = [[w == seat for w, _ in r] for r in catan_rs.playouts(jobs, 250, 1)]
        wins = [sum(r[i] for r in res) for i in range(len(candidates))]
        best = max(range(len(candidates)), key=lambda i: wins[i])
        if best and self.z:
            d = [r[best] - r[0] for r in res]
            m = sum(d) / self.n
            se = math.sqrt(sum((x - m) ** 2 for x in d) / max(1, self.n - 1) / self.n)
            if m <= self.z * se:
                best = 0
        return candidates[best]


BOTS = {
    "waardebot": lambda c: ValueFunctionPlayer(c),
    "ab1": lambda c: AlphaBetaPlayer(c, AB(depth=1)),
    "ab2": lambda c: AlphaBetaPlayer(c),
    "ab2_prune": lambda c: AlphaBetaPlayer(c, AB(prunning=True)),
    "ab2_legal": lambda c: Legal(c, AlphaBetaPlayer(c)),
    "ab3_prune": lambda c: AlphaBetaPlayer(c, AB(depth=3, prunning=True)),
    "sameturn_ab3_prune": lambda c: SameTurnAlphaBetaPlayer(c, AB(depth=3, prunning=True)),
    "rollout8": lambda c: Rollout(c, 8),
    "rollout32": lambda c: Rollout(c, 32),
    "rollout32_z1": lambda c: Rollout(c, 32, z=1.0),
    "rollout128": lambda c: Rollout(c, 128),
    "rollout128_z1": lambda c: Rollout(c, 128, z=1.0),
}


def play(job):
    a, b, seed, swapped = job
    random.seed(seed * 2 + swapped)
    colors = (Color.BLUE, Color.RED) if swapped else (Color.RED, Color.BLUE)
    spent = {a: [0.0, 0], b: [0.0, 0]}
    seats = {color: timed(BOTS[name](color), spent[name]) for name, color in ((a, colors[0]), (b, colors[1]))}
    game = Game([seats[Color.RED], seats[Color.BLUE]], seed=seed, vps_to_win=15)
    t = time.perf_counter()
    game.play()
    winner = game.winning_color()
    name = None if winner is None else (a if winner == colors[0] else b)
    return dict(seed=seed, swapped=swapped, winner=name, spent=spent, seconds=time.perf_counter() - t, turns=game.state.num_turns)


def summary(a, b, results, wall, planned, procs):
    dec = [r for r in results if r["winner"]]
    n = len(dec)
    p = sum(r["winner"] == a for r in dec) / max(1, n)
    # per-map pairs: margin that respects that both colors share a map
    maps = {}
    for r in dec:
        maps.setdefault(r["seed"], []).append(r["winner"] == a)
    means = [sum(v) / 2 for v in maps.values() if len(v) == 2]
    mm = sum(means) / max(1, len(means))
    pm = 1.96 * math.sqrt(sum((x - mm) ** 2 for x in means) / max(1, len(means) - 1) / max(1, len(means)))
    ms = {bot: 1000 * sum(r["spent"][bot][0] for r in results) / max(1, sum(r["spent"][bot][1] for r in results)) for bot in (a, b)}
    return dict(pair=[a, b], planned=planned, games=n, unfinished=len(results) - n, win_rate=p,
                margin95=1.96 * math.sqrt(p * (1 - p) / max(1, n)), margin95_by_map=pm, ms_per_decision_loaded=ms,
                decisions_per_game={bot: sum(r["spent"][bot][1] for r in results) / max(1, len(results)) for bot in (a, b)},
                wall_seconds=wall, processes=procs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bot")
    ap.add_argument("--opponent", default="waardebot")
    ap.add_argument("--maps", type=int, default=200)
    ap.add_argument("--procs", type=int, default=16)
    ap.add_argument("--first-map", type=int, default=0)
    args = ap.parse_args()
    a, b = args.bot, args.opponent
    jobs = [(a, b, 20000 + args.first_map + m, s) for m in range(args.maps) for s in (False, True)]
    results, t = [], time.time()
    path = os.path.join(HERE, f"duel_{a}_vs_{b}.json")
    with ProcessPoolExecutor(args.procs) as pool:
        for f in as_completed([pool.submit(play, j) for j in jobs]):
            results.append(f.result())
            if len(results) % 20 == 0 or len(results) == len(jobs):
                s = summary(a, b, results, time.time() - t, len(jobs), args.procs)
                with open(path, "w") as out:
                    json.dump(dict(summary=s, results=results), out)
                print(f"{len(results)}/{len(jobs)} {time.time() - t:.0f}s p={s['win_rate']:.3f}", flush=True)
    print(json.dumps(summary(a, b, results, time.time() - t, len(jobs), args.procs)))


if __name__ == "__main__":
    main()
