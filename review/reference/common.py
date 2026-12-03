"""Shared by the reference scripts: paths and loading positions."""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REVIEW = os.path.dirname(HERE)
sys.path.insert(0, REVIEW)

import gamefile  # noqa: E402
import generate  # noqa: E402

POSITIONS = os.path.join(HERE, "positions.json")


def replay(path):
    """Yields (index, game before that action, record) through a saved game."""
    info = gamefile.load(os.path.join(REVIEW, path))
    game = generate.new_game(info["seed"], info["mode"])
    for i, rec in enumerate(info["records"]):
        yield i, game, rec
        game.execute(rec.action, validate_action=False, action_record=rec)


def load_positions(which=None):
    """[(entry, game)] for the stored positions; ``which`` filters on a flag."""
    with open(POSITIONS) as f:
        entries = json.load(f)["positions"]
    if which:
        entries = [e for e in entries if e.get(which)]
    wanted = {}
    for e in entries:
        wanted.setdefault(e["game"], {})[e["index"]] = e
    games = {}
    for path, by_index in wanted.items():
        for i, game, _ in replay(path):
            if i in by_index:
                games[path, i] = game.copy()
    return [(e, games[e["game"], e["index"]]) for e in entries]
