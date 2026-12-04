"""E4: tune the accuracy formula offline on the ladder reviews (raw per-world bits).

usage: .venv/bin/python night/ladder/tune_acc.py [dir]
Per decision: rates from raw bits, loss = best - played, paired stderr.
  loss_adj = max(0, loss - k*se)          (the max of noisy rates is biased up)
  score    = 100*exp(-loss_adj/s)
  stakes   = spread of option rates (max - min), decisions with no stakes skipped
Game accuracy variants: plain mean (old), stakes-weighted mean, harmonic,
and "cc" = (weighted + harmonic)/2 (chess.com style).
"""

import glob
import json
import math
import os
import statistics as st
import sys

LEVELS = ["random", "vf50", "vf12", "vf", "ab"]
HERE = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))


def decisions(path):
    doc = json.load(open(path))
    out = []
    for m in doc["moments"]:
        raw = m.get("raw")
        if not raw or len(raw) < 2:
            continue
        bits = [[c == "1" for c in r] for r in raw]
        n = len(bits[0])
        rates = [sum(b) / n for b in bits]
        mine = next(i for i, a in enumerate(m["alts"]) if a["played"])
        best = max(range(len(rates)), key=lambda c: (rates[c], c == mine))
        diffs = [int(b) - int(p) for b, p in zip(bits[best], bits[mine])]
        mean = sum(diffs) / n
        se = math.sqrt(sum((d - mean) ** 2 for d in diffs) / max(1, n - 1) / n)
        decided = rates[best] < 0.02 or rates[mine] > 0.98
        out.append({"loss": rates[best] - rates[mine], "se": se, "stakes": max(rates) - min(rates),
                    "decided": decided, "old": m["acc"]})
    won = doc["meta"]["winner"] == doc["meta"]["colors"][doc["meta"]["viewer"]]
    return out, won


def game_acc(ds, k, s, agg, min_stakes=0.02):
    sc = []
    for d in ds:
        if d["decided"] or d["stakes"] < min_stakes:
            continue
        adj = max(0.0, d["loss"] - k * d["se"])
        sc.append((100 * math.exp(-adj / s), d["stakes"]))
    if not sc:
        return None
    w = sum(x * st for x, st in sc) / sum(st for _, st in sc)
    h = len(sc) / sum(1 / max(x, 1.0) for x, _ in sc)
    m = sum(x for x, _ in sc) / len(sc)
    return {"mean": m, "w": w, "h": h, "cc": (w + h) / 2}[agg]


def old_acc(ds):
    xs = [d["old"] for d in ds if d["old"] is not None]
    return sum(xs) / len(xs) if xs else None


def spearman(xs, ys):
    def rank(v):
        o = sorted(range(len(v)), key=lambda i: v[i])
        r = [0] * len(v)
        for pos, i in enumerate(o):
            r[i] = pos
        return r
    rx, ry = rank(xs), rank(ys)
    return st.correlation(rx, ry)


def main():
    games = {lv: [] for lv in LEVELS}
    for lv in LEVELS:
        for p in sorted(glob.glob(os.path.join(HERE, f"{lv}_*.json"))):
            games[lv].append(decisions(p))
    print("games per level:", {lv: len(g) for lv, g in games.items()})
    print("RED win rate:", {lv: round(sum(w for _, w in g) / len(g), 2) for lv, g in games.items() if g})

    def table(fn, label):
        row = {}
        xs, ys = [], []
        for i, lv in enumerate(LEVELS):
            vals = [v for ds, _ in games[lv] if (v := fn(ds)) is not None]
            if vals:
                row[lv] = (st.mean(vals), st.pstdev(vals))
                xs += [i] * len(vals); ys += vals
        rho = spearman(xs, ys) if len(set(xs)) > 1 else float("nan")
        lost_ab = [fn(ds) for ds, won in games["ab"] + games["vf"] if not won]
        lost_ab = [v for v in lost_ab if v is not None]
        print(f"{label:32s} rho={rho:5.2f} " + " ".join(f"{lv}={m:5.1f}±{sd:4.1f}" for lv, (m, sd) in row.items())
              + (f"  lost(vf/ab)={st.mean(lost_ab):5.1f}" if lost_ab else ""))
        return rho

    table(old_acc, "old (Good->0, chess.com, mean)")
    best = []
    for k in (0, 1, 2):
        for s in (0.02, 0.03, 0.05, 0.08, 0.12):
            for agg in ("mean", "w", "cc"):
                rho = table(lambda ds: game_acc(ds, k, s, agg), f"k={k} s={s} {agg}")
                best.append((rho, k, s, agg))
    best.sort(reverse=True)
    print("top by rank correlation:", best[:5])


if __name__ == "__main__":
    main()
