"""How much faster is Rust? Plays out sampled worlds of the timing positions in
both engines, in turns, and writes speed.json.

    python speed.py                 # per core, then Rust over more threads

The decision after step 4 asks for at least 10 times faster per core. Run it
on an otherwise idle machine; the "load" note in the result says if it wasn't.
The two engines roll different dice, so single games differ; over this many
games the lengths even out, and the time per move is reported too.
"""

import argparse
import json
import os
import random
import subprocess
import sys
import time

from common import HERE, load_positions

import catan_rs
from analyze import PLAYOUT_TURN_CAP, _policy_decide
from infoset import sample_world
from rust_bridge import snapshot

TARGET = 10


def worlds_for(positions, per_position, first=0):
    out = []
    for number, (_, game) in enumerate(positions):
        viewer = game.state.current_color()
        for seed in range(first, first + per_position):
            out.append((game, viewer, 10_000 * number + seed))
    return out


def python_games(worlds):
    seconds, moves = 0.0, 0
    for game, viewer, seed in worlds:
        world = sample_world(game, viewer, random.Random(seed))
        start = time.perf_counter()
        limit = world.state.num_turns + PLAYOUT_TURN_CAP
        while world.winning_color() is None and world.state.num_turns < limit:
            world.play_tick(decide_fn=_policy_decide)
            moves += 1
        seconds += time.perf_counter() - start
    return {"games": len(worlds), "moves": moves, "seconds": seconds}


def prepare(worlds):
    """Rust jobs: each sampled world with its first move as only candidate."""
    jobs = []
    for game, viewer, seed in worlds:
        world = sample_world(game, viewer, random.Random(seed))
        mirror = catan_rs.Game(snapshot(world))
        first = mirror.actions()[0]
        jobs.append((snapshot(world), [first], seed))
    return jobs


def rust_games(jobs, threads):
    start = time.perf_counter()
    results = catan_rs.playouts(jobs, PLAYOUT_TURN_CAP, threads)
    seconds = time.perf_counter() - start
    return {"games": len(jobs), "moves": sum(m for r in results for _, m in r), "seconds": seconds}


def rates(r):
    return r["games"] / r["seconds"], r["moves"] / r["seconds"]


def busy():
    """CPU load in percent just now (Windows and Linux), or None."""
    try:
        if os.name == "nt":
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command",
                 "(Get-CimInstance Win32_Processor | Measure-Object LoadPercentage -Average).Average"])
            return float(out.decode().strip().replace(",", "."))
        return 100 * os.getloadavg()[0] / os.cpu_count()
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--python-games", type=int, default=4, help="per position")
    ap.add_argument("--rust-games", type=int, default=100, help="per position")
    ap.add_argument("--threads", type=int, nargs="*", default=None)
    ap.add_argument("--out", default=os.path.join(HERE, "speed.json"))
    args = ap.parse_args()

    load = busy()
    positions = load_positions("timing")
    cores = os.cpu_count()
    threads = args.threads if args.threads is not None else sorted({1, cores // 2, cores})

    # In turns, so that a change in load hits both engines.
    py = {"games": 0, "moves": 0, "seconds": 0.0}
    rs = dict(py)
    for part in range(args.python_games):
        for total, piece in (
            (py, python_games(worlds_for(positions, 1, part))),
            (rs, rust_games(prepare(worlds_for(positions, args.rust_games // args.python_games, 1000 * part)), 1)),
        ):
            for key in total:
                total[key] += piece[key]
        print(f"round {part + 1}/{args.python_games}", flush=True)

    per_game = rates(rs)[0] / rates(py)[0]
    per_move = rates(rs)[1] / rates(py)[1]
    for name, r in (("Python", py), ("Rust", rs)):
        print(f"{name:<7} 1 core: {rates(r)[0]:8.1f} games/s {rates(r)[1]:10.0f} moves/s "
              f"({r['games']} games, {r['moves'] / r['games']:.0f} moves each)")
    print(f"Rust is {per_game:.0f}x faster per game, {per_move:.0f}x per move (target {TARGET}x)")

    jobs = prepare(worlds_for(positions, args.rust_games))
    scaling = []
    for n in threads:
        r = rust_games(jobs, n)
        scaling.append({"threads": n, **r})
        print(f"Rust {n:>2} threads: {rates(r)[0]:8.1f} games/s", flush=True)

    start = time.perf_counter()
    prepared = len(prepare(worlds_for(positions, 20, 5000)))
    sampling = (time.perf_counter() - start) / prepared
    print(f"preparing one world in Python (sample and hand over): {1000 * sampling:.2f} ms")

    with open(args.out, "w", newline="\n") as f:
        json.dump({"load_percent_before": load, "cores": cores, "python_1_core": py, "rust_1_core": rs,
                   "speedup_per_game": per_game, "speedup_per_move": per_move, "scaling": scaling,
                   "prepare_seconds_per_world": sampling}, f, indent=1)
    print("wrote", args.out)


if __name__ == "__main__":
    sys.exit(main())
