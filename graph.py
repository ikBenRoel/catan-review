"""Graphs of a review's speed over time.

    python graph.py            # newest review
    python graph.py <job id>

Writes <job id>.speed.csv and <job id>.speed.html next to the review's
checkpoint and opens the page (--no-open to skip that).
"""

import csv
import glob
import os
import sys
import webbrowser

from progress import IMPORTS, decisions, span

W, H, LEFT, RIGHT, TOP, BOTTOM = 960, 260, 56, 16, 12, 36


def nice_top(v):
    step = 10 ** (len(str(int(v))) - 1)
    for m in (1, 2, 2.5, 5, 10):
        if m * step >= v:
            return m * step
    return v


def chart(title, rows, key, unit, average=False):
    top = nice_top(max(r[key] for r in rows) or 1)
    end = max(rows[-1]["minutes"], 0.01)
    x = lambda m: LEFT + m / end * (W - LEFT - RIGHT)
    y = lambda v: H - BOTTOM - v / top * (H - TOP - BOTTOM)
    s = [f'<h2>{title}</h2><svg viewBox="0 0 {W} {H}" role="img" aria-label="{title}">']
    for i in range(5):
        v = top * i / 4
        s.append(f'<line class="grid" x1="{LEFT}" x2="{W - RIGHT}" y1="{y(v)}" y2="{y(v)}"/>')
        s.append(f'<text x="{LEFT - 8}" y="{y(v) + 4}" text-anchor="end">{v:g}</text>')
    for i in range(7):
        m = end * i / 6
        s.append(f'<text x="{x(m)}" y="{H - 18}" text-anchor="middle">{m:.0f}</text>')
    s.append(f'<text x="{(LEFT + W - RIGHT) / 2}" y="{H - 3}" text-anchor="middle">minuten rekentijd</text>')
    for r in rows:
        tip = f"beslissing {r['decision']}, beurt {r['turn']}: {r[key]:.1f} {unit}"
        s.append(f'<circle cx="{x(r["minutes"]):.1f}" cy="{y(r[key]):.1f}" r="3"><title>{tip}</title></circle>')
    if average:
        pts = []
        for i in range(len(rows)):
            near = rows[max(0, i - 4) : i + 5]
            pts.append(f"{x(rows[i]['minutes']):.1f},{y(sum(r[key] for r in near) / len(near)):.1f}")
        s.append(f'<polyline points="{" ".join(pts)}"/>')
    return "".join(s) + "</svg>"


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if args:
        job = args[0]
    else:
        found = glob.glob(os.path.join(IMPORTS, "*.ck.pkl"))
        if not found:
            sys.exit("no review with saved decisions yet")
        job = os.path.basename(max(found, key=os.path.getmtime))[: -len(".ck.pkl")]
    moments = decisions(job)
    if not moments:
        sys.exit(f"no saved decisions for {job}")

    rows, total = [], 0.0
    for n, m in enumerate(moments, 1):
        sims = m["worlds"] * len(m["candidates"])
        total += m["seconds"]
        rows.append(
            {
                "decision": n,
                "turn": m["turn"],
                "minutes": round(total / 60, 2),
                "seconds": m["seconds"],
                "worlds": m["worlds"],
                "options": len(m["candidates"]),
                "simulations": sims,
                "sims_per_s": round(sims / max(m["seconds"], 0.1), 2),
            }
        )

    base = os.path.join(IMPORTS, f"{job}.speed")
    with open(base + ".csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

    sims = sum(r["simulations"] for r in rows)
    summary = (
        f"{len(rows)} beslissingen in {span(total)}, gemiddeld {total / len(rows):.1f} s per beslissing, "
        f"{sims} simulaties ({sims / total:.1f} per seconde)"
    )
    page = (
        '<!doctype html><html lang="nl"><meta charset="utf-8"><title>Snelheid van de review</title>'
        "<style>:root{color-scheme:light dark}body{font:15px system-ui,sans-serif;max-width:1000px;margin:24px auto;padding:0 16px}"
        "h1{font-size:20px}h2{font-size:16px;margin:28px 0 8px}svg{width:100%;height:auto}text{fill:currentColor;font-size:12px;opacity:.75}"
        ".grid{stroke:currentColor;opacity:.15}circle{fill:#3b82f6;opacity:.65}polyline{fill:none;stroke:#ea580c;stroke-width:2}</style>"
        f"<h1>Snelheid van de review: {job}</h1><p>{summary}</p>"
        "<p>Elke stip is een beslissing. De oranje lijn is het voortschrijdend gemiddelde.</p>"
        + chart("Simulaties per seconde", rows, "sims_per_s", "sim/s", average=True)
        + chart("Seconden per beslissing", rows, "seconds", "s", average=True)
        + chart("Werelden per beslissing", rows, "worlds", "werelden")
        + "</html>"
    )
    with open(base + ".html", "w", encoding="utf-8") as f:
        f.write(page)
    print(summary)
    print(base + ".html")
    print(base + ".csv")
    if "--no-open" not in sys.argv:
        webbrowser.open("file:///" + os.path.abspath(base + ".html").replace("\\", "/"))


if __name__ == "__main__":
    main()
