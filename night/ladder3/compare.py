"""E23: mid-game (turn > 1) loss and game accuracy per level at 64 vs 256 worlds.
usage: .venv/bin/python night/ladder3/compare.py [dir ...]   (default w64 w256; E24 adds e24_*)"""
import glob, os, statistics as st, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "ladder"))
from tune_setup import decisions, acc
from tune_acc import spearman

for w in sys.argv[1:] or ("w64", "w256"):
    xs, ys, mx, my = [], [], [], []
    for i, lv in enumerate(("vf50", "vf", "ab")):
        g = [decisions(p) for p in sorted(glob.glob(os.path.join(HERE, w, f"{lv}_*.json")))]
        if not g:
            continue
        mid = [d for ds, _ in g for d in ds if not d["setup"]]
        a = [v for ds, _ in g if (v := acc(ds, lambda d: d["spread"])) is not None]
        am = [v for ds, _ in g if (v := acc([d for d in ds if not d["setup"]], lambda d: d["spread"])) is not None]
        xs += [i] * len(a); ys += a; mx += [i] * len(am); my += am
        print(f"{w} {lv:5s} games {len(g)} mid moves {len(mid)} mean loss {st.mean(d['loss'] for d in mid):.3f} "
              f"loss-se {st.mean(max(0, d['loss'] - d['se']) for d in mid):.3f} se {st.median(d['se'] for d in mid):.3f} "
              f"acc {st.mean(a):5.1f} mid-only acc {st.mean(am):5.1f}")
    if len(set(xs)) > 1:
        print(f"{w} rho all {spearman(xs, ys):.2f} mid-only {spearman(mx, my):.2f}")
