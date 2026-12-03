"""Speed of full 1v1-to-15 value-bot games, Rust and Python. Read-only use of review/."""
import json, os, random, sys, time, statistics
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "review"))
sys.dont_write_bytecode = True
import catan_rs
from catanatron.game import Game
from catanatron.models.player import Color
from catanatron.players.value import ValueFunctionPlayer
from catanatron.players.minimax import AlphaBetaPlayer
from catanatron.features import create_sample_vector, get_feature_ordering
from infoset import sample_world
from rust_bridge import snapshot, encode

def new(seed, bots=None):
    bots = bots or [ValueFunctionPlayer(Color.RED), ValueFunctionPlayer(Color.BLUE)]
    return Game(bots, seed=seed, vps_to_win=15)

def main():
    out = {}
    # Rust: full games from the opening position
    jobs = []
    for s in range(4000):
        g = new(50000 + s)
        jobs.append((snapshot(g), [encode(g, g.playable_actions[s % len(g.playable_actions)])], s))
    catan_rs.playouts(jobs[:50], 1000, 1)
    for threads, n in ((1, 1000), (8, 4000), (16, 4000)):
        reps = []
        for _ in range(3):
            t = time.perf_counter(); r = catan_rs.playouts(jobs[:n], 1000, threads); dt = time.perf_counter() - t
            moves = sum(m for x in r for _, m in x); unfinished = sum(w < 0 for x in r for w, _ in x)
            reps.append((n / dt, moves / dt, moves / n, unfinished))
        reps.sort()
        out[f"rust_{threads}t"] = dict(games=n, games_per_s=reps[1][0], moves_per_s=reps[1][1], moves_per_game=reps[1][2], unfinished=reps[1][3], all_games_per_s=[x[0] for x in reps])
        print(threads, out[f"rust_{threads}t"], flush=True)
    # Python: full value-bot games, single process
    spent = [0.0, 0]; all_ticks = 0; positions = []
    t = time.perf_counter()
    for s in range(12):
        g = new(50000 + s)
        while g.winning_color() is None and g.state.num_turns < 1000:
            n = len(g.playable_actions)
            if n > 1:
                p = g.state.current_player()
                a = time.perf_counter(); act = p.decide(g, g.playable_actions); spent[0] += time.perf_counter() - a; spent[1] += 1
                g.execute(act)
                if random.random() < 0.03: positions.append(g.copy())
            else:
                g.execute(g.playable_actions[0])
            all_ticks += 1
    dt = time.perf_counter() - t
    out["python_value"] = dict(games=12, s_per_game=dt / 12, ticks_per_game=all_ticks / 12, real_decisions_per_game=spent[1] / 12, ms_per_real_decision=1000 * spent[0] / spent[1])
    print(out["python_value"], flush=True)
    # AlphaBeta depth 2, single process, on the same positions
    for label, mk in (("value", lambda c: ValueFunctionPlayer(c)), ("ab2", lambda c: AlphaBetaPlayer(c)), ("ab2_prune", lambda c: AlphaBetaPlayer(c, AlphaBetaPlayer.Params(prunning=True)))):
        ts = []
        for g in positions[:150]:
            if len(g.playable_actions) < 2: continue
            c = g.state.current_color(); h = g.copy(); h.random = h.state.random = random.Random(1)
            a = time.perf_counter(); mk(c).decide(h, h.playable_actions); ts.append(1000 * (time.perf_counter() - a))
        out[f"single_process_ms_{label}"] = dict(n=len(ts), mean=statistics.mean(ts), median=statistics.median(ts))
        print(label, out[f"single_process_ms_{label}"], flush=True)
    # feature extraction and world preparation
    names = get_feature_ordering(2, "BASE")
    ts = positions[:100]
    a = time.perf_counter()
    for g in ts: create_sample_vector(g, g.state.current_color(), names)
    out["python_features"] = dict(count=len(names), ms_per_vector=1000 * (time.perf_counter() - a) / len(ts))
    a = time.perf_counter()
    for i, g in enumerate(ts):
        w = sample_world(g, g.state.current_color(), random.Random(i)); snapshot(w)
    out["prepare_world_ms"] = 1000 * (time.perf_counter() - a) / len(ts)
    # Rust value function call through Python
    m = catan_rs.Game(snapshot(ts[0]))
    a = time.perf_counter()
    for _ in range(100000): m.value(0)
    out["rust_value_call_us_incl_python_overhead"] = 10 * (time.perf_counter() - a)
    print(json.dumps(out, indent=1))
    json.dump(out, open(os.path.join(HERE, "speed_measure.json"), "w"), indent=1)

if __name__ == "__main__":
    main()
