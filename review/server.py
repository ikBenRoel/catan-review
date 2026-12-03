"""Serve the review page and run reviews of imported games.

    python server.py            # http://127.0.0.1:8765
    python server.py --port 9000 --host 0.0.0.0

The page works without this server (it then only shows the reviews in
web/games/index.json and can't start new ones). With it, the page can import
a game file, pick the review settings and follow the review while it runs.

API (JSON):
    GET  /api/status             server info (cores, defaults)
    POST /api/check              {game} -> summary of the game, or {error}
    POST /api/import             {game, settings} -> job
    GET  /api/jobs               all jobs, newest first
    POST /api/jobs/<id>/cancel   stop a queued or running job

Reviews run one at a time, each in its own build.py process. A job keeps a
checkpoint, so after a server restart a cut-off job resumes where it stopped.
"""

import argparse
import importlib.util
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import gamefile

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.normpath(os.path.join(HERE, "..", "web"))
GAMES = os.path.join(WEB, "games")
MANIFEST = os.path.join(GAMES, "index.json")
IMPORTS = os.path.join(HERE, "imports")
JOBS_FILE = os.path.join(IMPORTS, "jobs.json")
CORES = os.cpu_count() or 1
MAX_BODY = 20 * 1024 * 1024
# The Rust engine is offered when it has been built (python rust/build.py).
ENGINES = ["python"] + (["rust"] if importlib.util.find_spec("catan_rs") else [])

DEFAULTS = {
    "method": "adaptive",
    "worlds": 64,
    "adaptive": {"start": 32, "step": 32, "cap": 256, "z": 2.0},
    "candidates": 5,
    "decisions": "all",
    "viewer": None,  # the importer picks; RED if it plays
    "analysisSeed": 1,
    "workers": CORES,
    "engine": ENGINES[-1],  # Rust when it has been built
}

lock = threading.Lock()
wake = threading.Event()
jobs = []  # newest last
current = {"id": None, "proc": None}
stopping = threading.Event()


# ------------------------------------------------------------------ storage


def save_jobs():
    os.makedirs(IMPORTS, exist_ok=True)
    tmp = JOBS_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(jobs, f, indent=1)
    os.replace(tmp, JOBS_FILE)


def load_jobs():
    if os.path.exists(JOBS_FILE):
        with open(JOBS_FILE) as f:
            jobs.extend(json.load(f))
    for j in jobs:
        if j["state"] == "running":
            j["state"] = "queued"  # cut off by a restart: resume from its checkpoint
            j["note"] = "resumed after a server restart"


def add_to_manifest(entry):
    with lock:
        items = []
        if os.path.exists(MANIFEST):
            with open(MANIFEST) as f:
                items = json.load(f)
        items = [i for i in items if i["id"] != entry["id"]]
        items.insert(0, entry)
        tmp = MANIFEST + ".tmp"
        with open(tmp, "w") as f:
            json.dump(items, f, indent=1)
        os.replace(tmp, MANIFEST)


# ----------------------------------------------------------------- settings


def _num(v, kind, lo, hi, name):
    try:
        x = kind(v)
    except (TypeError, ValueError):
        raise gamefile.GameFileError(f"{name} must be a number")
    if not lo <= x <= hi:
        raise gamefile.GameFileError(f"{name} must be between {lo} and {hi}")
    return x


def clean_settings(raw, colors):
    raw = raw or {}
    ad = {**DEFAULTS["adaptive"], **(raw.get("adaptive") or {})}
    s = {
        "method": raw.get("method", DEFAULTS["method"]),
        "worlds": _num(raw.get("worlds", DEFAULTS["worlds"]), int, 2, 2048, "Worlds"),
        "adaptive": {
            "start": _num(ad["start"], int, 2, 2048, "Start worlds"),
            "step": _num(ad["step"], int, 1, 2048, "Worlds per step"),
            "cap": _num(ad["cap"], int, 2, 4096, "Maximum worlds"),
            "z": _num(ad["z"], float, 0.5, 5, "Certainty (z)"),
        },
        "candidates": _num(raw.get("candidates", DEFAULTS["candidates"]), int, 2, 12, "Options per decision"),
        "decisions": raw.get("decisions", DEFAULTS["decisions"]),
        "viewer": (raw.get("viewer") or ("RED" if "RED" in colors else colors[0])).upper(),
        "analysisSeed": _num(raw.get("analysisSeed", 1), int, 0, 2**31, "Analysis seed"),
        "workers": _num(raw.get("workers", DEFAULTS["workers"]), int, 1, CORES, "Cores"),
        "engine": raw.get("engine", DEFAULTS["engine"]),
    }
    if s["engine"] not in ENGINES:
        raise gamefile.GameFileError(f"engine must be one of: {', '.join(ENGINES)}")
    if s["method"] not in ("fixed", "adaptive"):
        raise gamefile.GameFileError("method must be fixed or adaptive")
    if s["decisions"] not in ("all", "main"):
        raise gamefile.GameFileError("decisions must be all or main")
    if s["viewer"] not in colors:
        raise gamefile.GameFileError(f"{s['viewer']} doesn't play in this game")
    if s["adaptive"]["start"] > s["adaptive"]["cap"]:
        raise gamefile.GameFileError("start worlds can't be more than the maximum")
    return s


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "game"


# ------------------------------------------------------------------- worker


def command(job):
    s = job["settings"]
    a = s["adaptive"]
    return [
        sys.executable, os.path.join(HERE, "build.py"),
        "--game", job["gameFile"],
        "--out", job["out"],
        "--status", job["statusFile"],
        "--checkpoint", job["checkpoint"],
        "--name", job["name"],
        "--method", s["method"],
        "--worlds", str(s["worlds"]),
        "--start", str(a["start"]), "--step", str(a["step"]), "--cap", str(a["cap"]), "--z", str(a["z"]),
        "--candidates", str(s["candidates"]),
        "--decisions", s["decisions"],
        "--viewer", s["viewer"],
        "--analysis-seed", str(s["analysisSeed"]),
        "--workers", str(s["workers"]),
        "--engine", s.get("engine", "python"),
    ]


def run_job(job):
    with open(job["logFile"], "a") as log:
        proc = subprocess.Popen(command(job), cwd=HERE, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    with lock:
        current.update(id=job["id"], proc=proc)
    code = proc.wait()
    with lock:
        current.update(id=None, proc=None)
        if job["state"] == "cancelled" or stopping.is_set():
            pass  # on shutdown the job stays "running" and resumes next start
        elif code == 0 and os.path.exists(job["out"]):
            job["state"] = "done"
            job["finished"] = time.time()
        else:
            job["state"] = "failed"
            job["error"] = last_lines(job["logFile"])
        save_jobs()
    if job["state"] == "done":
        add_to_manifest(
            {"id": job["id"], "file": f"games/{job['id']}.json", "label": job["name"], "mode": job["mode"], "seed": job["seed"], "imported": True}
        )


def last_lines(path, n=4):
    try:
        with open(path) as f:
            lines = [l.rstrip() for l in f if l.strip() and "RuntimeWarning" not in l]
        return "\n".join(lines[-n:]) or "the review stopped without a message"
    except OSError:
        return "the review stopped without a message"


def worker():
    while True:
        with lock:
            job = next((j for j in jobs if j["state"] == "queued"), None)
            if job:
                job["state"] = "running"
                job.setdefault("startedAt", time.time())
                save_jobs()
        if job:
            run_job(job)
        else:
            wake.wait(5)
            wake.clear()


def job_view(j):
    v = {k: j[k] for k in ("id", "name", "state", "settings", "created", "mode", "seed", "summary") if k in j}
    for k in ("error", "note", "finished"):
        if k in j:
            v[k] = j[k]
    if j["state"] == "done":
        v["file"] = f"games/{j['id']}.json"
    try:
        with open(j["statusFile"]) as f:
            st = json.load(f)
        v["done"], v["total"] = st.get("done", 0), st.get("total", 0)
        if j["state"] == "running" and st.get("started"):
            v["elapsed"] = round(time.time() - st["started"])
    except (OSError, ValueError):
        v["done"], v["total"] = 0, j.get("summary", {}).get("decisions", {}).get(j["settings"]["viewer"], 0)
    return v


# --------------------------------------------------------------------- http


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=WEB, **kw)

    def log_message(self, fmt, *args):
        if self.path.startswith("/api/") and "GET /api/jobs" not in (args[0] if args else ""):
            sys.stderr.write("%s %s\n" % (self.log_date_time_string(), fmt % args))

    def end_headers(self):
        if self.path.endswith(".json") or self.path.startswith("/api/"):
            self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def send_json(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            raise gamefile.GameFileError("file too large")
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            raise gamefile.GameFileError("not valid JSON")

    def do_GET(self):
        if self.path == "/api/status":
            running = None
            with lock:
                running = current["id"]
            return self.send_json({"server": True, "cores": CORES, "defaults": DEFAULTS, "running": running, "modes": list(gamefile.generate.MODES), "engines": ENGINES})
        if self.path == "/api/jobs":
            with lock:
                return self.send_json([job_view(j) for j in reversed(jobs)])
        if self.path.startswith("/api/"):
            return self.send_json({"error": "not found"}, 404)
        return super().do_GET()

    def do_POST(self):
        try:
            if self.path == "/api/check":
                body = self.read_json()
                info = gamefile.from_doc(body.get("game"))
                return self.send_json({"summary": gamefile.summary(info), "defaults": DEFAULTS, "cores": CORES})
            if self.path == "/api/import":
                return self.send_json(self.start_import(self.read_json()))
            m = re.fullmatch(r"/api/jobs/([a-z0-9-]+)/cancel", self.path)
            if m:
                return self.send_json(cancel(m.group(1)))
        except gamefile.GameFileError as e:
            return self.send_json({"error": str(e)}, HTTPStatus.BAD_REQUEST)
        return self.send_json({"error": "not found"}, 404)

    def start_import(self, body):
        doc = body.get("game")
        info = gamefile.from_doc(doc)
        summ = gamefile.summary(info)
        settings = clean_settings(body.get("settings"), summ["colors"])
        name = (body.get("name") or info["name"]).strip()[:80] or info["name"]
        os.makedirs(IMPORTS, exist_ok=True)
        with lock:
            base = f"import-{time.strftime('%Y%m%d-%H%M%S')}-{slug(name)}"
            jid, k = base, 2
            while any(j["id"] == jid for j in jobs):
                jid, k = f"{base}-{k}", k + 1
            game_file = os.path.join(IMPORTS, f"{jid}.game.json")
            with open(game_file, "w") as f:
                json.dump(gamefile.to_doc(info["seed"], info["mode"], info["records"], name), f)
            job = {
                "id": jid,
                "name": name,
                "state": "queued",
                "created": time.time(),
                "mode": info["mode"],
                "seed": info["seed"],
                "settings": settings,
                "summary": summ,
                "gameFile": game_file,
                "out": os.path.join(GAMES, f"{jid}.json"),
                "statusFile": os.path.join(IMPORTS, f"{jid}.status.json"),
                "checkpoint": os.path.join(IMPORTS, f"{jid}.ck.pkl"),
                "logFile": os.path.join(IMPORTS, f"{jid}.log"),
            }
            jobs.append(job)
            save_jobs()
            view = job_view(job)
        wake.set()
        return view


def kill_tree(proc):
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        os.killpg(proc.pid, signal.SIGTERM)


def cancel(jid):
    with lock:
        job = next((j for j in jobs if j["id"] == jid), None)
        if not job:
            raise gamefile.GameFileError("no such job")
        if job["state"] not in ("queued", "running"):
            raise gamefile.GameFileError(f"job is already {job['state']}")
        was_running = job["state"] == "running"
        job["state"] = "cancelled"
        save_jobs()
        proc = current["proc"] if current["id"] == jid else None
    if was_running and proc:
        try:
            kill_tree(proc)  # build.py and its worker pool
        except ProcessLookupError:
            pass
    return {"ok": True}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()
    load_jobs()
    threading.Thread(target=worker, daemon=True).start()
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Catan review on http://{args.host}:{args.port}  ({CORES} cores)", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stopping.set()
        with lock:
            proc = current["proc"]
        if proc:
            kill_tree(proc)  # the job resumes from its checkpoint next start


if __name__ == "__main__":
    main()
