"""The games that can be reviewed: uploaded ones, the saved games under
Colonist's rules in review/games and the games inside the reviews in
web/games."""

import glob
import hashlib
import json
import os
import threading

import gamefile

from . import REVIEW, ROOT
from .match import Match
from .settings import DATA, write_json

UPLOADS = os.path.join(DATA, "games")
OLD_REVIEWS = os.path.join(ROOT, "web", "games")
# Older saved games (other rules) stay on disk for the tests, but aren't listed.
SAVED_GAMES = os.environ.get("CATAN_SAVED", "colonist_*.pkl")


def game_id(doc):
    text = json.dumps([doc["seed"], doc["mode"], doc["records"]], sort_keys=True)
    return hashlib.sha1(text.encode()).hexdigest()[:12]


class Library:
    def __init__(self):
        self.lock = threading.RLock()
        self.entries = {}  # id -> {"doc", "source", "added"}
        self.matches = {}  # id -> Match
        self.seen = {}  # path -> modification time
        self.problems = []

    def scan(self):
        """Picks up files that appeared since the last look."""
        with self.lock:
            sources = [
                ("upload", glob.glob(os.path.join(UPLOADS, "*.json"))),
                ("saved", glob.glob(os.path.join(REVIEW, "games", SAVED_GAMES))),
                ("review", glob.glob(os.path.join(OLD_REVIEWS, "*.json"))),
            ]
            for source, paths in sources:
                for path in sorted(paths):
                    try:
                        mtime = os.path.getmtime(path)
                        if self.seen.get(path) == mtime:
                            continue
                        doc = self._read(source, path)
                        self.seen[path] = mtime
                        if doc is None:
                            continue
                        gid = game_id(doc)
                        if gid not in self.entries:
                            self.entries[gid] = {"doc": doc, "source": source, "path": path, "added": mtime}
                    except Exception as e:  # noqa: BLE001 - one bad file must not hide the rest
                        self.problems.append(f"{os.path.basename(path)}: {e}")
                        self.seen[path] = os.path.getmtime(path)

    @staticmethod
    def _read(source, path):
        if source == "saved":
            g = gamefile.load(path)  # a pickle of our own, from save_games.py
            return gamefile.to_doc(g["seed"], g["mode"], g["records"], g["name"])
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if source == "upload":
            return data
        return data.get("game") if isinstance(data, dict) else None

    def match(self, gid):
        with self.lock:
            if gid not in self.matches:
                entry = self.entries.get(gid)
                if not entry:
                    raise KeyError(gid)
                self.matches[gid] = Match(gid, gamefile.from_doc(entry["doc"]))
            return self.matches[gid]

    def list(self):
        self.scan()
        with self.lock:
            entries = list(self.entries.items())
        out = []
        for gid, entry in entries:
            try:
                info = self.match(gid).summary()
            except Exception as e:  # noqa: BLE001
                self.problems.append(f"{os.path.basename(entry['path'])}: {e}")
                with self.lock:
                    self.entries.pop(gid, None)
                continue
            out.append({**info, "id": gid, "source": entry["source"], "added": entry["added"]})
        out.sort(key=lambda g: (g["source"] != "upload", -g["added"] if g["source"] == "upload" else 0, g["mode"], g["seed"]))
        return out

    def add(self, data):
        """A game file, or a review file that carries its game. Returns the id."""
        if isinstance(data, dict) and data.get("format") != gamefile.FORMAT and isinstance(data.get("game"), dict):
            data = data["game"]
        info = gamefile.from_doc(data)  # replays it: a bad file stops here
        doc = gamefile.to_doc(info["seed"], info["mode"], info["records"], str(info["name"])[:80])
        gid = game_id(doc)
        with self.lock:
            if gid not in self.entries:
                path = os.path.join(UPLOADS, f"{gid}.json")
                write_json(path, doc)
                self.entries[gid] = {"doc": doc, "source": "upload", "path": path, "added": os.path.getmtime(path)}
                self.seen[path] = os.path.getmtime(path)
        return gid

    def remove(self, gid):
        with self.lock:
            entry = self.entries.get(gid)
            if not entry:
                raise KeyError(gid)
            if entry["source"] != "upload":
                raise ValueError("only games you added here can be removed")
            os.remove(entry["path"])
            self.entries.pop(gid)
            self.matches.pop(gid, None)
