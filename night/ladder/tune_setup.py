"""E22: how much do setup decisions (turn 1) weigh in game accuracy, and what if their
stakes weight is capped / they are excluded? usage: tune_setup.py dir [dir...]"""
import glob, json, math, os, statistics as st, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tune_acc import LEVELS, spearman
from tune_stakes import pse


def decisions(path):
    doc = json.load(open(path))
    out = []
    for m in doc["moments"]:
        raw = m.get("raw")
        if not raw or len(raw) < 2:
            continue
        bits = [[c == "1" for c in r] for r in raw]
        n = len(bits[0]); rates = [sum(b) / n for b in bits]
        mine = next(i for i, a in enumerate(m["alts"]) if a["played"])
        best = max(range(len(rates)), key=lambda c: (rates[c], c == mine))
        if rates[best] < 0.02 or rates[mine] > 0.98:
            continue
        out.append({"loss": rates[best] - rates[mine], "se": pse(bits[best], bits[mine]),
                    "spread": max(rates) - min(rates), "setup": m["turn"] <= 1})
    won = doc["meta"]["winner"] == doc["meta"]["colors"][doc["meta"]["viewer"]]
    return out, won


def acc(ds, wfn):
    sc = [(100 * math.exp(-max(0, d["loss"] - d["se"]) / 0.08), wfn(d)) for d in ds]
    sc = [(a, w) for a, w in sc if w >= 0.02]
    t = sum(w for _, w in sc)
    return sum(a * w for a, w in sc) / t if t else None


V = {"now": lambda d: d["spread"],
     "setup excluded": lambda d: 0 if d["setup"] else d["spread"],
     "setup cap .10": lambda d: min(d["spread"], .10) if d["setup"] else d["spread"],
     "setup cap .20": lambda d: min(d["spread"], .20) if d["setup"] else d["spread"],
     "setup x.25": lambda d: d["spread"] * .25 if d["setup"] else d["spread"]}

if __name__ == "__main__":
    for here in sys.argv[1:]:
        games = {lv: [decisions(p) for p in sorted(glob.glob(os.path.join(here, f"{lv}_*.json")))] for lv in LEVELS}
        shares = [sum(d["spread"] for d in ds if d["setup"]) / max(1e-9, sum(d["spread"] for d in ds)) for g in games.values() for ds, _ in g]
        sp = [d["spread"] for g in games.values() for ds, _ in g for d in ds if d["setup"]]
        sp2 = [d["spread"] for g in games.values() for ds, _ in g for d in ds if not d["setup"]]
        print(here, f"setup share of weight: median {st.median(shares):.0%} max {max(shares):.0%}; setup spread median {st.median(sp):.2f} vs rest {st.median(sp2):.2f}")
        for name, fn in V.items():
            xs, ys, row = [], [], []
            for i, lv in enumerate(LEVELS):
                vals = [v for ds, _ in games[lv] if (v := acc(ds, fn)) is not None]
                xs += [i] * len(vals); ys += vals; row.append(f"{lv}={st.mean(vals):5.1f}")
            lost = [v for lv in ("vf", "ab") for ds, won in games[lv] if not won and (v := acc(ds, fn)) is not None]
            print(f"  {name:15s} rho={spearman(xs, ys):5.2f} " + " ".join(row) + f" lost={st.mean(lost):5.1f}")
