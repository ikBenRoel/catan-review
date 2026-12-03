"""Which stopping rule works best? Replays the benchmark positions of bench.py,
stores the result of every world, and compares rules on those stored results:
the current adaptive rule against variants that drop clearly weaker options.

    python tune.py            # writes tune_pool.pkl, prints the comparison
"""

import json
import math
import multiprocessing
import os
import pickle
import random
import statistics
import time
import urllib.request

import bench

POOL, REPS = 768, 400
POOL_FILE = "tune_pool.pkl"


def positions():
    """The same eight positions bench.main() picks."""
    pts = []
    for seed in (101, 105, 109, 110):
        pts += bench.decision_points(seed, bench.load(seed))
    rng = random.Random(3)
    wanted = [("BUILD_SETTLEMENT", True), ("BUILD_ROAD", True), ("MOVE_ROBBER", False), ("MARITIME_TRADE", False),
              ("END_TURN", False), ("BUILD_CITY", False), ("REJECT_TRADE", False), ("BUILD_ROAD", False),
              ("BUILD_SETTLEMENT", False), ("BUY_DEVELOPMENT_CARD", False)]
    chosen = []
    for kind, opening in wanted[:8]:
        options = [p for p in pts if p[2] == kind and p not in chosen and (p[3] < 4) == opening]
        if options:
            chosen.append(rng.choice(options))
    return chosen


def wait_for_reviews():
    """Don't compete with a review that is running on the local server."""
    while True:
        try:
            jobs = json.load(urllib.request.urlopen("http://127.0.0.1:8766/api/jobs", timeout=30))
        except OSError:
            return
        if not any(j["state"] in ("queued", "running") for j in jobs):
            return
        time.sleep(30)


def collect():
    data = []
    if os.path.exists(POOL_FILE):
        with open(POOL_FILE, "rb") as f:
            data = pickle.load(f)
    chosen = positions()
    with multiprocessing.get_context("spawn").Pool(os.cpu_count()) as pool:
        for k in range(len(data), len(chosen)):
            game, played, kind, turn = chosen[k]
            t = time.time()
            cands, res = bench.pool_results(game, played, POOL, pool, seed=1000 + k)
            data.append({"kind": kind, "turn": turn, "played": cands.index(played), "n": len(cands), "res": res})
            with open(POOL_FILE, "wb") as f:
                pickle.dump(data, f)
            print(f"position {k + 1}/{len(chosen)} {kind} turn {turn}: {time.time() - t:.0f}s", flush=True)
    return data


def mean_se(rows, a, b):
    d = [r[a] - r[b] for r in rows]
    n = len(d)
    m = sum(d) / n
    return m, math.sqrt(sum((x - m) ** 2 for x in d) / max(1, n - 1) / n)


def run_rule(rows, ncand, played, cap, drop_z, start=32, step=32, z=2.0):
    """The rule of analyze.estimate_adaptive; with ``drop_z`` set, an option
    that trails the leader by more than that many standard errors gets no more
    worlds (the played move is always kept). Returns (best, label, playouts)."""
    alive = list(range(ncand))
    n, batch, playouts = 0, min(start, cap), 0
    while True:
        n += batch
        playouts += batch * len(alive)
        sub = rows[:n]
        rate = {i: sum(r[i] for r in sub) / n for i in alive}
        order = sorted(alive, key=lambda i: (rate[i], i == played), reverse=True)
        stop = len(order) < 2 or n >= cap
        if not stop:
            m, se = mean_se(sub, order[0], order[1])
            top = rate[order[0]]
            stop = m > z * se or top < 0.02 or top > 0.98 or (abs(m) < 0.03 and se < 0.015)
        if stop:
            break
        if drop_z is not None:
            keep = [order[0]]
            for i in order[1:]:
                m, se = mean_se(sub, order[0], i)
                if i == played or not m > drop_z * se:
                    keep.append(i)
            alive = sorted(keep)
            if len(alive) < 2:
                break
        batch = min(step, cap - n)
    best = order[0]
    m, se = mean_se(sub, best, played)
    decided = rate[best] < 0.02 or rate[played] > 0.98
    label = "Decided" if decided else bench.label_for(rate[best] - rate[played], se)
    return best, label, playouts


def compare(data):
    rules = [("current: adaptive, cap 256", 256, None), ("drop weak options (z=2.0)", 256, 2.0),
             ("drop weak options (z=2.5)", 256, 2.5), ("drop weak options (z=3.0)", 256, 3.0),
             ("adaptive, cap 128", 128, None), ("drop z=2.5, cap 128", 128, 2.5)]
    print(f"\n{'rule':<28}{'playouts':>9}{'same label':>12}{'good best':>11}")
    for name, cap, drop_z in rules:
        work, lab, good = [], [], []
        for k, p in enumerate(data):
            half = len(p["res"]) // 2
            ref = bench.judge(list(range(p["n"])), p["played"], p["res"][:half])
            held = p["res"][half:]
            rng = random.Random(k)  # every rule sees the same shuffles
            for _ in range(REPS):
                best, label, playouts = run_rule(rng.sample(held, len(held)), p["n"], p["played"], cap, drop_z)
                work.append(playouts)
                lab.append(label == ref["label"])
                good.append(ref["rates"][best] >= ref["rates"][ref["best"]] - 0.02)
        print(f"{name:<28}{statistics.mean(work):>9.0f}{statistics.mean(lab):>12.1%}{statistics.mean(good):>11.1%}")


if __name__ == "__main__":
    wait_for_reviews()
    compare(collect())
