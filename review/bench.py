"""Speed and accuracy of the review, in 1v1 games to 15.

Three experiments, all on positions where RED had a real choice:

1. Speed: time per simulated game by game phase, time per decision for
   different numbers of worlds, and how it scales with CPU cores.
2. Precision: for a set of positions, play every candidate in a large pool of
   worlds. Half of the pool is the reference; small reviews are drawn from the
   other half. How far off are the win chances, how often is the same best move
   found, and how often is the same label given? Also: what an adaptive review
   (more worlds only when the answer is unclear) would save.
3. Calibration: across many games, does a predicted 70% win chance actually
   win about 70% of the time? The real games are RED (value bot with random
   slips) against BLUE (AlphaBeta), while the simulations assume both play the
   value bot, so this also shows what that assumption costs.

    python bench.py --out bench.json
"""

import argparse
import json
import math
import multiprocessing
import os
import pickle
import random
import statistics
import time

from catanatron.models.player import Color

import generate
from analyze import (
    _one_world,
    estimate,
    label_for,
    normalize,
    pick_candidates,
    playout,
)
from infoset import sample_world

RED = Color.RED
MODE = "1v1"


def load(seed):
    with open(f"games/1v1_{seed}.pkl", "rb") as f:
        return pickle.load(f)["records"]


def decision_points(seed, records):
    """(game copy before the decision, action played) for each RED choice."""
    g = generate.new_game(seed, MODE)
    out = []
    for r in records:
        if r.action.color == RED and len(g.playable_actions) > 1:
            a = normalize(r.action, g.playable_actions)
            if a in g.playable_actions:
                out.append((g.copy(), a, r.action.action_type.name, g.state.num_turns))
        g.execute(r.action, validate_action=False, action_record=r)
    return out


def snapshot(seed, records, upto):
    g = generate.new_game(seed, MODE)
    for r in records[:upto]:
        g.execute(r.action, validate_action=False, action_record=r)
    return g


# ------------------------------------------------------------------ speed


def _timed_playout(args):
    game, seed = args
    t = time.perf_counter()
    playout(sample_world(game, RED, random.Random(seed)))
    return time.perf_counter() - t


def speed(points, pool, quick=False):
    by_phase = {}
    for game, _, _, turn in points:
        phase = "opening (turn < 10)" if turn < 10 else "early (10-39)" if turn < 40 else "mid (40-79)" if turn < 80 else "late (80+)"
        times = pool.map(_timed_playout, [(game, s) for s in range(2 if quick else 16)])
        by_phase.setdefault(phase, []).extend(times)
    phases = {
        k: {"median": statistics.median(v), "p90": sorted(v)[int(0.9 * len(v))], "n": len(v)}
        for k, v in by_phase.items()
    }

    # time per decision vs worlds (8 workers), on a mid-game position
    game, played, _, _ = points[len(points) // 3]
    rng = random.Random(5)
    cands = pick_candidates(game, RED, played, rng)
    per_worlds = []
    for w in ((16,) if quick else (16, 32, 64, 128, 256)):
        t = time.perf_counter()
        estimate(game, RED, cands, w, random.Random(w), workers=8)
        per_worlds.append({"worlds": w, "seconds": time.perf_counter() - t, "candidates": len(cands)})

    # scaling with cores, 64 worlds
    cores = []
    for n in ((8,) if quick else (1, 2, 4, 8)):
        with multiprocessing.get_context("fork" if "fork" in multiprocessing.get_all_start_methods() else "spawn").Pool(n) as p:
            jobs = [(game, RED, cands, s) for s in range(8 if quick else 64)]
            t = time.perf_counter()
            p.map(_one_world, jobs)
            cores.append({"cores": n, "seconds": time.perf_counter() - t})
    return {"playout_by_phase": phases, "decision_vs_worlds": per_worlds, "cores": cores}


# --------------------------------------------------------------- precision


def pool_results(game, played, n_worlds, pool, seed):
    rng = random.Random(seed)
    cands = pick_candidates(game, RED, played, rng)
    jobs = [(game, RED, cands, rng.getrandbits(64)) for _ in range(n_worlds)]
    res = pool.map(_one_world, jobs)
    return cands, res  # res[w][c] = won?


def judge(cands, played, rows):
    """Same rules as analyze.review, on a set of world results."""
    n = len(rows)
    rates = [sum(r[i] for r in rows) / n for i in range(len(cands))]
    pi = cands.index(played)
    order = sorted(range(len(cands)), key=lambda i: (rates[i], i == pi), reverse=True)
    bi = order[0]
    diffs = [r[bi] - r[pi] for r in rows]
    mean = sum(diffs) / n
    var = sum((d - mean) ** 2 for d in diffs) / max(1, n - 1)
    se_paired = math.sqrt(var / n)
    pb, pp = rates[bi], rates[pi]
    se_unpaired = math.sqrt((pb * (1 - pb) + pp * (1 - pp)) / n)
    decided = pb < 0.02 or pp > 0.98
    label = "Decided" if decided else label_for(pb - pp, se_paired)
    return {"rates": rates, "best": bi, "label": label, "se_paired": se_paired, "se_unpaired": se_unpaired}


def adaptive(cands, played, rows, start=32, step=32, cap=256, z=2.0):
    """Stop once the best move is clearly ahead of every other or the played
    move is clearly the best; otherwise add worlds."""
    n = start
    while True:
        sub = rows[:n]
        j = judge(cands, played, sub)
        r = j["rates"]
        order = sorted(range(len(cands)), key=lambda i: r[i], reverse=True)
        if len(order) < 2:
            return n, j
        b, second = order[0], order[1]
        diffs = [x[b] - x[second] for x in sub]
        m = sum(diffs) / n
        se = math.sqrt(sum((d - m) ** 2 for d in diffs) / max(1, n - 1) / n)
        clear = m > z * se or r[b] < 0.02 or r[b] > 0.98 or (abs(m) < 0.03 and se < 0.015)
        if clear or n + step > cap:
            return n, j
        n += step


def precision(points, pool, pool_size, reps, ck=None, save=lambda: None):
    ck = ck if ck is not None else {}
    out = []
    for k, (game, played, kind, turn) in enumerate(points):
        if str(k) in ck:
            out.append(ck[str(k)])
            continue
        t = time.perf_counter()
        cands, res = pool_results(game, played, pool_size, pool, seed=1000 + k)
        half = pool_size // 2
        ref = judge(cands, played, res[:half])
        held = res[half:]
        rng = random.Random(k)
        rows = []
        for w in (16, 32, 64, 128, 256):
            if w > len(held):
                continue
            errs, best_same, label_same, se_p, se_u = [], 0, 0, [], []
            for _ in range(reps):
                sub = rng.sample(held, w)
                j = judge(cands, played, sub)
                errs.append(statistics.mean(abs(a - b) for a, b in zip(j["rates"], ref["rates"])))
                # same best, or a best that the reference can't tell apart
                rb = ref["rates"]
                best_same += rb[j["best"]] >= rb[ref["best"]] - 0.02
                label_same += j["label"] == ref["label"]
                se_p.append(j["se_paired"])
                se_u.append(j["se_unpaired"])
            rows.append(
                {
                    "worlds": w,
                    "mae": statistics.mean(errs),
                    "best_agree": best_same / reps,
                    "label_agree": label_same / reps,
                    "se_paired": statistics.mean(se_p),
                    "se_unpaired": statistics.mean(se_u),
                }
            )
        ad_n, ad_lab, ad_best = [], 0, 0
        for _ in range(reps):
            shuffled = rng.sample(held, len(held))
            n, j = adaptive(cands, played, shuffled)
            ad_n.append(n)
            ad_lab += j["label"] == ref["label"]
            ad_best += ref["rates"][j["best"]] >= ref["rates"][ref["best"]] - 0.02
        out.append(
            {
                "kind": kind,
                "turn": turn,
                "candidates": len(cands),
                "ref_label": ref["label"],
                "ref_rates": ref["rates"],
                "by_worlds": rows,
                "adaptive": {"mean_worlds": statistics.mean(ad_n), "label_agree": ad_lab / reps, "best_agree": ad_best / reps},
                "seconds": time.perf_counter() - t,
            }
        )
        ck[str(k)] = out[-1]
        save()
        print(f"precision {k + 1}/{len(points)} {kind} turn {turn}: ref {ref['label']}, {time.perf_counter() - t:.0f}s", flush=True)
    return out


# ------------------------------------------------------------- calibration


def calibration(n_games, per_game, worlds, pool, ck=None, save=lambda: None):
    ck = ck if ck is not None else {}
    preds = []
    for gi in range(n_games):
        if str(gi) in ck:
            preds.extend(ck[str(gi)])
            continue
        start = len(preds)
        seed = 5000 + gi
        full = generate.play(seed, MODE)
        recs = list(full.state.action_records)
        red_won = full.winning_color() == RED
        # RED's turn starts, spread over the game
        starts = [i for i, r in enumerate(recs) if r.action.color == RED and r.action.action_type.name == "ROLL"]
        if not starts:
            continue
        picks = [starts[int(j * (len(starts) - 1) / max(1, per_game - 1))] for j in range(per_game)]
        for idx in sorted(set(picks)):
            g = snapshot(seed, recs, idx)
            if len(g.playable_actions) == 0:
                continue
            a = normalize(recs[idx].action, g.playable_actions)
            if a not in g.playable_actions:
                a = g.playable_actions[0]
            rng = random.Random(seed * 100 + idx)
            jobs = [(g, RED, [a], rng.getrandbits(64)) for _ in range(worlds)]
            res = pool.map(_one_world, jobs)
            p = sum(r[0] for r in res) / worlds
            preds.append({"game": seed, "turn": g.state.num_turns, "p": p, "won": red_won})
        ck[str(gi)] = preds[start:]
        save()
        print(f"calibration game {gi + 1}/{n_games}: red {'won' if red_won else 'lost'}", flush=True)
    return preds


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="bench.json")
    ap.add_argument("--pool", type=int, default=768)
    ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--positions", type=int, default=8)
    ap.add_argument("--cal-games", type=int, default=30)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--checkpoint", default=None)
    args = ap.parse_args()

    pool = multiprocessing.get_context("fork" if "fork" in multiprocessing.get_all_start_methods() else "spawn").Pool(8)
    t0 = time.time()

    # positions from games other than the demo, spread over types and phases
    pts = []
    for seed in (101, 105, 109, 110):
        pts += decision_points(seed, load(seed))
    rng = random.Random(3)
    # (decision type, opening only?) — opening placements matter most
    wanted = [("BUILD_SETTLEMENT", True), ("BUILD_ROAD", True), ("MOVE_ROBBER", False), ("MARITIME_TRADE", False),
              ("END_TURN", False), ("BUILD_CITY", False), ("REJECT_TRADE", False), ("BUILD_ROAD", False),
              ("BUILD_SETTLEMENT", False), ("BUY_DEVELOPMENT_CARD", False)]
    chosen = []
    for kind, opening in wanted[: args.positions]:
        options = [p for p in pts if p[2] == kind and p not in chosen and (p[3] < 4) == opening]
        if options:
            chosen.append(rng.choice(options))

    # Checkpoint: each finished part is saved right away; a restart skips it.
    ck = {}
    if args.checkpoint and os.path.exists(args.checkpoint):
        with open(args.checkpoint) as f:
            ck = json.load(f)
        print("resuming from", args.checkpoint, flush=True)
    ck.setdefault("precision", {})
    ck.setdefault("calibration", {})

    def save():
        if args.checkpoint:
            with open(args.checkpoint + ".tmp", "w") as f:
                json.dump(ck, f)
            os.replace(args.checkpoint + ".tmp", args.checkpoint)

    speed_points = rng.sample(pts, 12)
    if "speed" in ck:
        sp = ck["speed"]
    else:
        sp = speed(speed_points, pool, args.quick)
        ck["speed"] = sp
        save()
    print(f"speed done {time.time() - t0:.0f}s", flush=True)
    pr = precision(chosen, pool, args.pool, args.reps, ck["precision"], save)
    print(f"precision done {time.time() - t0:.0f}s", flush=True)
    ca = calibration(args.cal_games, 5, 64, pool, ck["calibration"], save)
    print(f"calibration done {time.time() - t0:.0f}s", flush=True)
    with open(args.out, "w") as f:
        json.dump({"speed": sp, "precision": pr, "calibration": ca, "pool": args.pool, "reps": args.reps, "seconds": time.time() - t0}, f, indent=1)
    print("wrote", args.out)


if __name__ == "__main__":
    main()
