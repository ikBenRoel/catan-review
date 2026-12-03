"""Live progress of the review running on the local server.

    python progress.py          # refresh every 5 s until the review ends
    python progress.py --once   # print once
"""

import json
import os
import pickle
import sys
import time
import urllib.request

URL = "http://127.0.0.1:8766/api/jobs"
IMPORTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "review", "imports")


def span(seconds):
    s = int(max(0, seconds))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def decisions(job_id):
    """Finished decisions, from the review's checkpoint file."""
    out = []
    try:
        with open(os.path.join(IMPORTS, f"{job_id}.ck.pkl"), "rb") as f:
            while True:
                out.append(pickle.load(f))
    except (OSError, EOFError, pickle.UnpicklingError):
        pass  # not there yet, end of file, or a record still being written
    return out


def speed(moments):
    """Simulated games per second over these decisions."""
    sims = sum(m["worlds"] * len(m["candidates"]) for m in moments)
    seconds = sum(m["seconds"] for m in moments)
    return sims / seconds if seconds else 0


def render(job):
    done, total = job.get("done", 0), max(1, job.get("total", 0))
    if job["state"] == "done":
        done = total
    frac = min(1.0, done / total)
    bar = ("#" * int(frac * 40)).ljust(40, "-")
    lines = [f"{job['name']}  ({job['state']})", f"[{bar}] {frac:4.0%}  {done}/{total} decisions"]
    ms = decisions(job["id"])
    if job["state"] == "running" and job.get("elapsed"):
        left = f"   left ~{span(job['elapsed'] / done * (total - done))}" if done >= 3 else ""
        lines.append(f"elapsed {span(job['elapsed'])}{left}")
    if ms:
        last = ms[-1]
        recent = ms[-5:]
        lines.append(
            f"time per decision: average {sum(m['seconds'] for m in ms) / len(ms):.1f} s"
            f"   last 5: {sum(m['seconds'] for m in recent) / len(recent):.1f} s"
        )
        lines.append(
            f"sim/s:             current {speed(recent):.1f} (last 5)"
            f"   average {speed(ms):.1f}"
        )
        lines.append(
            f"last decision: turn {last['turn']}, {last['worlds']} worlds x {len(last['candidates'])} options"
            f" in {last['seconds']:.1f} s = {speed([last]):.1f} sim/s"
        )
    else:
        lines.append("time per decision and sim/s: waiting for the first finished decision")
    return lines


def main():
    once = "--once" in sys.argv
    os.system("")  # enables ANSI escape codes in the Windows console
    while True:
        job = None
        try:
            with urllib.request.urlopen(URL, timeout=10) as r:
                jobs = json.load(r)  # newest first
            job = next((j for j in jobs if j["state"] == "running"), jobs[0] if jobs else None)
            lines = render(job) if job else ["No reviews yet."]
        except OSError:
            lines = ["Server not reachable. Is the start.cmd window still open?"]
        if not once:
            print("\033[2J\033[H", end="")
        print("\n".join(lines), flush=True)
        if once or (job and job["state"] in ("done", "failed", "cancelled")):
            return
        print("\nupdates every 5 s, close the window to stop watching", flush=True)
        time.sleep(5)


if __name__ == "__main__":
    main()
