"""E10(c): is 'stakes' (best - worst option rate) mostly noise? Compare stakes variants
for the stakes-weighted game accuracy (k=1, s=0.08) on the ladder reviews.

usage: .venv/bin/python night/ladder/tune_stakes.py [dir]
"""
import glob, json, math, os, statistics as st, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tune_acc import LEVELS, spearman

HERE = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))


def pse(a, b):
    n = len(a)
    d = [int(x) - int(y) for x, y in zip(a, b)]
    m = sum(d) / n
    return math.sqrt(sum((v - m) ** 2 for v in d) / max(1, n - 1) / n)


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
        worst = min(range(len(rates)), key=lambda c: rates[c])
        se = pse(bits[best], bits[mine])
        decided = rates[best] < 0.02 or rates[mine] > 0.98
        spread = rates[best] - rates[worst]
        out.append({"loss": rates[best] - rates[mine], "se": se, "decided": decided,
                    "spread": spread, "spread_se": pse(bits[best], bits[worst]),
                    "median": rates[best] - st.median(rates), "n": n})
    won = doc["meta"]["winner"] == doc["meta"]["colors"][doc["meta"]["viewer"]]
    return out, won


VARIANTS = {
    "spread (now)": lambda d: d["spread"],
    "spread-1se": lambda d: max(0.0, d["spread"] - d["spread_se"]),
    "spread-2se": lambda d: max(0.0, d["spread"] - 2 * d["spread_se"]),
    "best-median": lambda d: d["median"],
    "uniform": lambda d: 1.0,
    "min(spread,.10)": lambda d: min(d["spread"], 0.10),
    "min(spread,.20)": lambda d: min(d["spread"], 0.20),
    "min(spread,.30)": lambda d: min(d["spread"], 0.30),
    "sqrt(spread)": lambda d: math.sqrt(d["spread"]),
}


def game_acc(ds, wfn, min_w):
    sc = []
    for d in ds:
        if d["decided"]:
            continue
        w = wfn(d)
        if w < min_w:
            continue
        adj = max(0.0, d["loss"] - d["se"])
        sc.append((100 * math.exp(-adj / 0.08), w))
    tot = sum(w for _, w in sc)
    return sum(a * w for a, w in sc) / tot if tot > 0 else None


def main():
    games = {lv: [decisions(p) for p in sorted(glob.glob(os.path.join(HERE, f"{lv}_*.json")))] for lv in LEVELS}
    print("games:", {lv: len(g) for lv, g in games.items()})
    alld = [d for g in games.values() for ds, _ in g for d in ds if not d["decided"]]
    print(f"decisions {len(alld)}; spread<0.02: {sum(d['spread']<0.02 for d in alld)/len(alld):.0%}; "
          f"spread<2se: {sum(d['spread']<2*d['spread_se'] for d in alld)/len(alld):.0%}; median spread {st.median(d['spread'] for d in alld):.3f}, median se {st.median(d['spread_se'] for d in alld):.3f}")
    for name, fn in VARIANTS.items():
        for min_w in ((0.0, 0.02) if name != "uniform" else (0.0,)):
            xs, ys, row = [], [], []
            for i, lv in enumerate(LEVELS):
                vals = [v for ds, _ in games[lv] if (v := game_acc(ds, fn, min_w)) is not None]
                xs += [i] * len(vals); ys += vals
                row.append(f"{lv}={st.mean(vals):5.1f}±{st.pstdev(vals):4.1f}" if vals else f"{lv}=  -  ")
            lost = [v for lv in ("vf", "ab") for ds, won in games[lv] if not won and (v := game_acc(ds, fn, min_w)) is not None]
            print(f"{name:14s} min={min_w:<4} rho={spearman(xs, ys):5.2f} " + " ".join(row) + f" lost={st.mean(lost):5.1f}")


if __name__ == "__main__":
    main()
