"""The one thread that simulates.

It works in small batches and picks anew before each one, so it follows the
person looking at the page: the position they are on comes first, then the games
queued for a full analysis.
"""

import threading
import time
import traceback
from collections import deque

from . import settings as store
from .analysis import COARSE, Analysis

BUNDLE = 10  # positions simulated together, to keep all threads busy
SAVE_EVERY = 5.0


class Engine:
    def __init__(self, library, publish):
        self.library = library
        self.publish = publish  # publish(message): to every connected page
        self.lock = threading.RLock()  # guards everything below
        self.wake = threading.Event()
        self.stopping = False
        self.settings = store.load()
        self.analyses = {}  # key -> Analysis
        self.focus = {}  # client -> (analysis key, position)
        self.queue = []  # keys of full analyses, first one runs
        self.paused = False
        self.working = None  # what the last batch was
        self.recent = deque()  # (time, simulated games)
        self.thread = threading.Thread(target=self._run, name="engine", daemon=True)

    def start(self):
        self.thread.start()

    def stop(self):
        self.stopping = True
        self.wake.set()
        self.thread.join(timeout=30)
        with self.lock:
            for a in self.analyses.values():
                a.save()

    # ------------------------------------------------------------ requests

    def analysis(self, gid, viewer_name):
        match = self.library.match(gid)
        viewer = match.color(viewer_name)
        with self.lock:
            key = (gid, viewer.value, self.settings["engine"], self.settings["seed"])
            if key not in self.analyses:
                self.analyses[key] = Analysis(match, viewer, key[2], key[3])
            return self.analyses[key]

    def watch(self, client, gid, viewer):
        a = self.analysis(gid, viewer)
        with self.lock:
            self.focus[client] = (a.key, None)
            return self.snapshot(a)

    def snapshot(self, a):
        with self.lock:
            with a.lock:
                data = a.snapshot(self.settings)
            return {"t": "snapshot", "game": a.match.id, "viewer": a.viewer.value, **data, "others": self.others(a)}

    def others(self, a):
        """Accuracy of the other seats, from their own analyses (if any)."""
        out = {}
        for c in a.match.colors():
            if c == a.viewer.value:
                continue
            b = self.analysis(a.match.id, c)
            with b.lock:
                out[c] = b.summary(self.settings)
        return out

    def look(self, client, i):
        with self.lock:
            if client in self.focus:
                key = self.focus[client][0]
                size = self.analyses[key].match.size
                self.focus[client] = (key, max(0, min(size, int(i))))
        self.wake.set()

    def leave(self, client):
        with self.lock:
            self.focus.pop(client, None)

    def enqueue(self, gid, viewer, first=False):
        a = self.analysis(gid, viewer)
        with self.lock:
            if not a.has_work(self.settings):
                return  # fully reviewed already: nothing to queue
            if a.key in self.queue:
                if not first:
                    return
                self.queue.remove(a.key)
            self.queue.insert(0 if first else len(self.queue), a.key)
            self.paused = False
        self.wake.set()
        self.publish(self.status())

    def precompute(self, gids):
        """Queues every seat of these games that still has work under the
        current settings, behind whatever is queued already."""
        for gid in gids:
            for c in self.library.match(gid).colors():
                a = self.analysis(gid, getattr(c, "value", c))
                with self.lock:
                    if a.key not in self.queue and a.has_work(self.settings):
                        self.queue.append(a.key)
        self.wake.set()
        self.publish(self.status())

    def dequeue(self, gid, viewer):
        with self.lock:
            self.queue = [k for k in self.queue if k[:2] != (gid, viewer)]
        self.publish(self.status())

    def set_paused(self, paused):
        with self.lock:
            self.paused = bool(paused)
        self.wake.set()
        self.publish(self.status())

    def deepen(self, gid, viewer, i):
        a = self.analysis(gid, viewer)
        with self.lock, a.lock:
            a.deepen(i, self.settings)
            report = a.moment_report(i, self.settings)
        if report:
            self.publish(self._update(a, {}, {i: report}))
        self.wake.set()

    def reset(self, gid, viewer):
        a = self.analysis(gid, viewer)
        with self.lock:
            a.clear()
        self.publish(self.snapshot(a))
        self.wake.set()

    def change_settings(self, raw, public=False):
        """Applies new settings. Pages then ask to watch again."""
        value = store.save(raw, public)
        with self.lock:
            old, self.settings = self.settings, value
            if (old["engine"], old["seed"]) != (value["engine"], value["seed"]):
                for a in self.analyses.values():
                    a.save()
                # Queued games carry on under the new engine or seed.
                queued = [k[:2] for k in self.queue]
                self.queue = []
                self.focus.clear()
                for gid, viewer in queued:
                    self.queue.append(self.analysis(gid, viewer).key)
            self.recent.clear()
        self.wake.set()
        self.publish({"t": "settings", "settings": value})
        self.publish(self.status())
        return value

    def forget(self, gid):
        with self.lock:
            self.queue = [k for k in self.queue if k[0] != gid]
            self.focus = {c: f for c, f in self.focus.items() if f[0][0] != gid}
            self.analyses = {k: a for k, a in self.analyses.items() if k[0] != gid}
        self.publish(self.status())

    # -------------------------------------------------------------- status

    def _rate(self):
        now = time.time()
        while self.recent and now - self.recent[0][0] > 15:
            self.recent.popleft()
        if len(self.recent) < 2:
            return 0.0
        span = now - self.recent[0][0]
        return sum(n for _, n in list(self.recent)[1:]) / span if span > 0 else 0.0

    def progress(self, a):
        """How far a full analysis of ``a`` is."""
        s = self.settings
        total = a.match.size + 1
        curve_have = sum(min(a.position_count(i), s["curveWorlds"]) for i in range(total))
        curve_left = total * s["curveWorlds"] - curve_have
        decisions = a.decisions(s)
        done = [i for i in decisions if a.next_batch(i, s) == 0]
        expected = s["worlds"] if s["method"] == "fixed" else min(s["cap"], s["start"] * 1.5)
        options = min(s["candidates"], 4)
        moment_left = 0
        for i in decisions:
            if i in done:
                continue
            m = a.moments.get(i)
            have = len(m["bits"][0]) if m else 0
            moment_left += max(16, expected - have) * (len(m["options"]) if m else options)
        rate = self._rate()
        whole = total * s["curveWorlds"] + len(decisions) * expected * options
        left = curve_left + moment_left
        return {
            "game": a.match.id,
            "viewer": a.viewer.value,
            "name": a.match.name,
            "decisions": [len(done), len(decisions)],
            "fraction": round(max(0.0, min(1.0, 1 - left / whole)), 4) if left else 1.0,
            "secondsLeft": round(left / rate) if rate > 0 and left else None,
        }

    def status(self):
        with self.lock:
            return {
                "t": "status",
                "paused": self.paused,
                "rate": round(self._rate()),
                "working": self.working,
                "queue": [self.progress(self.analyses[k]) for k in self.queue],
            }

    # ------------------------------------------------------------- the loop

    def _pick(self):
        """The next batch as (analysis, kind, argument), or None."""
        s = self.settings
        # 1. whatever someone is looking at
        for client, (key, i) in list(self.focus.items()):
            if i is None:
                continue
            a = self.analyses[key]
            size = a.match.size
            # Position i is shown together with the move that led to it.
            for d in (i - 1, i):
                if a.match.decision(d, a.viewer, s["decisions"] == "main") is not None and a.next_batch(d, s):
                    self.focus[client] = self.focus.pop(client)  # take turns
                    return a, "moment", d
            near = [j for j in (i, i - 1, i + 1, i + 2, i - 2, i + 3) if 0 <= j <= size]
            wanted = [j for j in near if a.position_count(j) < s["curveWorlds"]]
            if wanted:
                self.focus[client] = self.focus.pop(client)
                return a, "positions", (wanted, s["curveWorlds"])
        # 2. queued full analyses
        if self.paused:
            return None
        while self.queue:
            a = self.analyses[self.queue[0]]
            everything = range(a.match.size + 1)
            coarse = min(COARSE, s["curveWorlds"])
            wanted = [i for i in everything if a.position_count(i) < coarse]
            if wanted:
                return a, "positions", (wanted[:BUNDLE], coarse)
            for i in a.decisions(s):
                if a.next_batch(i, s):
                    return a, "moment", i
            wanted = [i for i in everything if a.position_count(i) < s["curveWorlds"]]
            if wanted:
                wanted.sort(key=a.position_count)
                return a, "positions", (wanted[:BUNDLE], s["curveWorlds"])
            a.save()
            self.queue.pop(0)
            # Then the other seats, at the back of the queue, so every
            # player gets an accuracy (only when there is work left: no loop).
            for c in a.match.colors():
                b = self.analysis(a.match.id, c)
                if b is not a and b.key not in self.queue and b.has_work(s):
                    self.queue.append(b.key)
            self.publish({"t": "finished", "game": a.match.id, "viewer": a.viewer.value, "name": a.match.name})
            self.publish(self.status())
        return None

    def _update(self, a, positions, moments):
        return {
            "t": "update",
            "game": a.match.id,
            "viewer": a.viewer.value,
            "positions": positions,
            "moments": moments,
        }

    def _step(self):
        with self.lock:
            task = self._pick()
            if task is None:
                return False
            a, kind, arg = task
            s = dict(self.settings)
            if kind == "moment":
                with a.lock:
                    a.moment(arg, s)
        # Simulating happens outside the lock so the page stays responsive; only
        # this thread adds results.
        if kind == "moment":
            games = a.run_moment(arg, s)
        else:
            wanted, upto = arg
            games = a.run_positions(wanted, upto, 16 if upto > COARSE else upto, s["threads"])
        with self.lock:
            if a.key not in self.analyses:
                return True  # the game was removed meanwhile
            self.recent.append((time.time(), games))
            self.working = {"game": a.match.id, "viewer": a.viewer.value, "kind": kind}
            seat = None
            if kind == "moment":
                report = a.moment_report(arg, self.settings)
                update = self._update(a, {}, {arg: report} if report else {})
                # Pages watching another seat of this game refresh its tile.
                with a.lock:
                    seat = {"t": "seat", "game": a.match.id, "viewer": a.viewer.value, "summary": a.summary(self.settings)}
            else:
                changed = {j for i in arg[0] for j in (i, i + 1) if j <= a.match.size}
                update = self._update(a, {j: r for j in sorted(changed) if (r := a.position_report(j))}, {})
        self.publish(update)
        if seat:
            self.publish(seat)
        return True

    def _run(self):
        saved = told = time.time()
        busy = False
        while not self.stopping:
            try:
                worked = self._step()
            except Exception as e:  # noqa: BLE001 - report it and keep serving
                traceback.print_exc()
                with self.lock:
                    self.paused = True
                    self.focus = {c: (k, None) for c, (k, _) in self.focus.items()}
                self.publish({"t": "error", "message": f"The simulation stopped: {e}"})
                worked = False
            now = time.time()
            if now - told > 1.0 or worked != busy:
                if not worked:
                    with self.lock:
                        self.working = None
                        self.recent.clear()
                self.publish(self.status())
                told, busy = now, worked
            if now - saved > SAVE_EVERY or not worked:
                with self.lock:
                    for a in list(self.analyses.values()):
                        a.save()
                saved = now
            if not worked:
                self.wake.wait(1.0)
                self.wake.clear()
