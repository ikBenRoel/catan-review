"""Portable game files: export a game to JSON, import it again.

A game file holds everything needed to replay a game exactly:

    {
      "format": "catan-review/game", "version": 1,
      "name": "...", "seed": 103, "mode": "1v1",
      "vpsToWin": 15, "colors": ["BLUE", "RED"],
      "map": {...},            # check only: must match the map the seed builds
      "records": [[action, result], ...]
    }

``records`` is Catanatron's own action-record JSON (``action_record_to_json``):
every action plus what the engine rolled, drew or stole for it, so a replay
never needs the game's random stream. The seed and mode rebuild the map and
the seating; the stored map and colors are checked against them on import, so
a file that doesn't belong to its seed is refused instead of replayed wrongly.

    python gamefile.py export games/1v1_103.pkl game_103.json
    python gamefile.py check game_103.json
"""

import json
import pickle
import sys

from catanatron.models.enums import ActionType as T
from catanatron.serialization import (
    action_record_from_json,
    action_record_to_json,
    map_to_json,
)
from catanatron.state_functions import player_key

import generate

FORMAT = "catan-review/game"
VERSION = 1


class GameFileError(ValueError):
    pass


def to_doc(seed, mode, records, name=None):
    game = generate.new_game(seed, mode)
    return {
        "format": FORMAT,
        "version": VERSION,
        "name": name or f"{mode} game {seed}",
        "seed": seed,
        "mode": mode,
        "vpsToWin": generate.MODES[mode]["vps_to_win"],
        "colors": [c.value for c in game.state.colors],
        "map": map_to_json(game.state.board.map),
        "records": [action_record_to_json(r) for r in records],
    }


def _replay(seed, mode, records):
    game = generate.new_game(seed, mode)
    for i, rec in enumerate(records):
        try:
            game.execute(rec.action, validate_action=False, action_record=rec)
        except Exception as e:  # noqa: BLE001 - any engine error means a bad file
            raise GameFileError(f"action {i + 1} ({rec.action.action_type.value}) can't be replayed: {e}") from e
    return game


def from_doc(doc):
    """Validate a game file. Returns {"seed", "mode", "records", "name"}."""
    if not isinstance(doc, dict) or doc.get("format") != FORMAT:
        raise GameFileError("not a Catan review game file (format field missing or wrong)")
    if doc.get("version") != VERSION:
        raise GameFileError(f"unsupported version {doc.get('version')!r}, expected {VERSION}")
    mode = doc.get("mode")
    if mode not in generate.MODES:
        raise GameFileError(f"unknown mode {mode!r}; known: {', '.join(generate.MODES)}")
    seed = doc.get("seed")
    if not isinstance(seed, int):
        raise GameFileError("seed must be a whole number")
    fresh = generate.new_game(seed, mode)
    if "colors" in doc and doc["colors"] != [c.value for c in fresh.state.colors]:
        raise GameFileError("seating doesn't match the seed: this file was made with a different engine or seed")
    if "map" in doc and doc["map"] != json.loads(json.dumps(map_to_json(fresh.state.board.map))):
        raise GameFileError("board doesn't match the seed: this file was made with a different engine or seed")
    raw = doc.get("records")
    if not isinstance(raw, list) or not raw:
        raise GameFileError("the game has no actions")
    try:
        records = [action_record_from_json(r) for r in raw]
    except Exception as e:  # noqa: BLE001
        raise GameFileError(f"an action couldn't be read: {e}") from e
    _replay(seed, mode, records)
    return {"seed": seed, "mode": mode, "records": records, "name": doc.get("name") or f"{mode} game {seed}"}


def summary(game_info):
    """What the import screen shows before a review starts."""
    seed, mode, records = game_info["seed"], game_info["mode"], game_info["records"]
    game = _replay(seed, mode, records)
    s = game.state
    winner = game.winning_color()
    # Decisions per seat with a real choice, as review() counts them.
    from analyze import normalize

    counts = {c.value: 0 for c in s.colors}
    g = generate.new_game(seed, mode)
    for rec in records:
        a = rec.action
        if len(g.playable_actions) > 1 and normalize(a, g.playable_actions) in g.playable_actions:
            counts[a.color.value] += 1
        g.execute(a, validate_action=False, action_record=rec)
    return {
        "name": game_info["name"],
        "seed": seed,
        "mode": mode,
        "vpsToWin": generate.MODES[mode]["vps_to_win"],
        "colors": [c.value for c in s.colors],
        "winner": winner.value if winner else None,
        "turns": s.num_turns,
        "actions": len(records),
        "finalVP": {c.value: s.player_state[f"{player_key(s, c)}_ACTUAL_VICTORY_POINTS"] for c in s.colors},
        "decisions": counts,
        "trades": sum(1 for r in records if r.action.action_type == T.OFFER_TRADE),
    }


def load(path):
    """A game from a .pkl (save_games.py) or a .json game file."""
    if str(path).endswith(".pkl"):
        with open(path, "rb") as f:
            saved = pickle.load(f)
        return {
            "seed": saved["seed"],
            "mode": saved.get("mode", "4p"),
            "records": list(saved["records"]),
            "name": saved.get("name"),
        }
    with open(path) as f:
        return from_doc(json.load(f))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "export" and len(sys.argv) == 4:
        g = load(sys.argv[2])
        with open(sys.argv[3], "w") as f:
            json.dump(to_doc(g["seed"], g["mode"], g["records"], g["name"]), f)
        print(f"wrote {sys.argv[3]}: {len(g['records'])} actions")
    elif cmd == "check" and len(sys.argv) == 3:
        print(json.dumps(summary(load(sys.argv[2])), indent=2))
    else:
        sys.exit("usage: gamefile.py export GAME.pkl|GAME.json OUT.json | gamefile.py check GAME.json")


if __name__ == "__main__":
    main()
