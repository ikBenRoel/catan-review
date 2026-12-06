"""Compare playout settings against the strongest one (v2 for the whole game).

For each decision and setting: the move the setting recommends, judged in the
reference's own worlds. "Clearly worse" = the reference's best beats it by more
than 2 paired standard errors there.

    .venv/Scripts/python experiments/mixed-playouts/compare_multi.py multi_local.json multi_home.json
"""

import json
import math
import os
import sys

REF = "v2:250"
here = os.path.dirname(os.path.abspath(__file__))
rows = []
for name in sys.argv[1:]:
    with open(os.path.join(here, name), encoding="utf-8") as f:
        rows += json.load(f)["results"]
rows = [r for r in rows if REF in r["settings"]]
settings = [s for s in rows[0]["settings"]]


def bits(raw):
    return [[int(c) for c in s] for s in raw]


def paired(a, b):
    d = [x - y for x, y in zip(a, b)]
    n = len(d)
    m = sum(d) / n
    se = math.sqrt(sum((x - m) ** 2 for x in d) / max(1, n - 1) / n)
    return m, se


def noise_baseline(open_):
    """How far v2 is from itself: best picked on the reference's first half
    of worlds, judged on the second half. Any setting can't do better than
    this by more than chance."""
    worse = 0
    loss = 0.0
    for r in open_:
        rb = bits(r["settings"][REF]["raw"])
        h = len(rb[0]) // 2
        first = [sum(b[:h]) for b in rb]
        second = [b[h:] for b in rb]
        mine = max(range(len(rb)), key=lambda i: first[i])
        best = max(range(len(rb)), key=lambda i: sum(second[i]))
        m, se = paired(second[best], second[mine])
        loss += m
        worse += m > 2 * se
    return worse, loss / max(1, len(open_))


def table(subset, title):
    open_ = [r for r in subset if max(r["settings"][REF]["rates"]) >= 0.02 and min(r["settings"][REF]["rates"]) <= 0.98]
    print(f"\n{title}: {len(subset)} decisions, {len(open_)} not decided under {REF}")
    print(f"{'setting':>10} {'same best':>10} {'clearly worse':>14} {'mean loss':>10} {'RED win':>8} {'s/playout':>10}")
    for s in settings:
        same = worse = 0
        loss = 0.0
        for r in open_:
            ref = r["settings"][REF]
            rb = bits(ref["raw"])
            mine = r["settings"][s]["best"]
            best = ref["best"]
            same += mine == best
            m, se = paired(rb[best], rb[mine])
            loss += m
            worse += m > 2 * se
        win = sum(sum(r["settings"][s]["rates"]) / len(r["settings"][s]["rates"]) for r in subset) / len(subset)
        cpu = sum(r["settings"][s]["cpu_seconds_per_playout"] for r in subset) / len(subset)
        k = max(1, len(open_))
        print(f"{s:>10} {same:>5}/{len(open_):<4} {worse:>9}/{len(open_):<4} {loss / k:>10.3f} {win:>8.3f} {cpu:>10.2f}")
    worse, loss = noise_baseline(open_)
    print(f"{'noise':>10} {'':>10} {worse:>9}/{len(open_):<4} {loss:>10.3f}   (v2 vs v2, 32 worlds each half)")


games = sorted({r["game"] for r in rows})
print("games:", ", ".join(games))
table(rows, "All")
table([r for r in rows if r["opening"]], "Opening settlements")
table([r for r in rows if not r["opening"]], "Later decisions")
