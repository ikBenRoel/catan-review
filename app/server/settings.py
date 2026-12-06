"""Analysis settings: one set for the whole app, kept on disk."""

import json
import os
import threading

import analyze
import bots

from . import APP

DATA = os.environ.get("CATAN_DATA") or os.path.join(APP, "data")
PATH = os.path.join(DATA, "settings.json")
CORES = os.cpu_count() or 1
import planner_bridge  # noqa: E402

ENGINES = ["rust", "python"] if analyze.default_engine() == "rust" else ["python"]
if planner_bridge.available():
    # Default: PeterLP123's planner plays the simulations; other games than
    # 1 vs 1 fall back to the value bot.
    ENGINES.insert(0, "planner")

DEFAULTS = {
    "method": "adaptive",  # adaptive | fixed
    "worlds": 256,  # fixed: worlds per decision
    "start": 64,  # adaptive: worlds to start with
    "step": 64,  # adaptive: worlds added while unclear
    "cap": 512,  # adaptive: most worlds per decision
    "z": 2.0,  # adaptive: how clear the best move must be
    "candidates": 5,  # options compared per decision
    "decisions": "all",  # all | main
    "curveWorlds": 192,  # worlds per position on the win-chance line
    "threads": max(1, CORES - 2),
    "engine": ENGINES[0],
    "bot": bots.DEFAULT,  # who suggests a move
    "seed": 1,
}

LIMITS = {
    "worlds": (16, 4096),
    "start": (16, 4096),
    "step": (16, 4096),
    "cap": (16, 8192),
    "z": (0.5, 5.0),
    "candidates": (2, 12),
    "curveWorlds": (32, 2048),
    "threads": (1, CORES),
    "seed": (0, 2**31),
}
CHOICES = {"method": ("adaptive", "fixed"), "decisions": ("all", "main"), "engine": tuple(ENGINES), "bot": tuple(bots.BOTS)}

# The public demo shares one server (and one set of settings) among visitors:
# they change the analysis within these bounds; the threads stay the owner's
# and the slow reference engine isn't offered.
PUBLIC_FIXED = ("threads",)
PUBLIC_ENGINES = [e for e in ENGINES if e != "python"]
PUBLIC_LIMITS = {
    **{k: v for k, v in LIMITS.items() if k not in PUBLIC_FIXED},
    "worlds": (16, 1024),
    "start": (16, 512),
    "step": (16, 512),
    "cap": (16, 2048),
    "candidates": (2, 8),
    "curveWorlds": (32, 512),
}
PUBLIC_CHOICES = {**CHOICES, "engine": tuple(PUBLIC_ENGINES)}

_lock = threading.Lock()


def clean(raw, base=None, public=False):
    """``raw`` laid over ``base``, refusing anything out of range (of the
    public demo's ranges when ``public``)."""
    out = dict(base or DEFAULTS)
    choices, limits = (PUBLIC_CHOICES, PUBLIC_LIMITS) if public else (CHOICES, LIMITS)
    for key, value in (raw or {}).items():
        if public and key in out and str(value) == str(out[key]):
            continue  # unchanged, even where the owner went past the public bounds
        if public and key in PUBLIC_FIXED:
            if value != out[key]:
                raise ValueError(f"{key} can't be changed on the public demo")
            continue
        if key in choices:
            if value not in choices[key]:
                raise ValueError(f"{key} must be one of: {', '.join(choices[key])}")
            out[key] = value
        elif key in limits:
            lo, hi = limits[key]
            kind = float if key == "z" else int
            try:
                number = kind(value)
            except (TypeError, ValueError):
                raise ValueError(f"{key} must be a number") from None
            if not lo <= number <= hi:
                raise ValueError(f"{key} must be between {lo} and {hi}")
            out[key] = number
        else:
            raise ValueError(f"unknown setting {key!r}")
    if out["start"] > out["cap"]:
        raise ValueError("start can't be more than the maximum")
    return out


def load():
    try:
        with open(PATH) as f:
            saved = json.load(f)
        return clean({k: v for k, v in saved.items() if k in DEFAULTS})
    except (OSError, ValueError):
        return dict(DEFAULTS)


def save(raw, public=False):
    with _lock:
        value = clean(raw, load(), public)
        write_json(PATH, value)
        return value


def write_json(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(value, f, separators=(",", ":"))
    os.replace(tmp, path)
