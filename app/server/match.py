"""One game, replayed: the position before every action, and what the page
needs to draw and describe it from either player's seat."""

import threading

import analyze
import build
import generate
from catanatron.models.player import Color
from catanatron.state_functions import player_key

# build.py words everything from the seat in its module-wide VIEWER.
_words = threading.RLock()


class Match:
    def __init__(self, gid, info):
        self.id = gid
        self.seed = info["seed"]
        self.mode = info["mode"]
        self.name = info["name"]
        self.records = list(info["records"])
        self.lock = threading.RLock()
        self._positions = None
        self._views = {}
        self._summary = None

    # -------------------------------------------------------------- replay

    @property
    def size(self):
        return len(self.records)

    def positions(self):
        """positions()[i] is the game before record i; the last one is the
        finished game. Treat them as read-only: copy before playing on."""
        with self.lock:
            if self._positions is None:
                game = generate.new_game(self.seed, self.mode)
                out = [game.copy()]
                for record in self.records:
                    game.execute(record.action, validate_action=False, action_record=record)
                    out.append(game.copy())
                self._positions = out
            return self._positions

    def _finished(self):
        game = generate.new_game(self.seed, self.mode)
        for record in self.records:
            game.execute(record.action, validate_action=False, action_record=record)
        return game

    def colors(self):
        return [c.value for c in self.positions()[0].state.colors]

    def summary(self):
        with self.lock:
            if self._summary is None:
                final = self._positions[-1] if self._positions else self._finished()
                state = final.state
                winner = final.winning_color()
                self._summary = {
                    "name": self.name,
                    "mode": self.mode,
                    "seed": self.seed,
                    "vpsToWin": generate.MODES[self.mode]["vps_to_win"],
                    "colors": [c.value for c in state.colors],
                    "winner": winner.value if winner else None,
                    "turns": state.num_turns,
                    "actions": self.size,
                    "finalVP": {
                        c.value: state.player_state[f"{player_key(state, c)}_ACTUAL_VICTORY_POINTS"]
                        for c in state.colors
                    },
                }
            return self._summary

    # ----------------------------------------------------------- decisions

    def decision(self, i, viewer, main_only=False):
        """The move ``viewer`` made at position ``i`` if it was a real choice
        (the same test review() uses), else None."""
        if not 0 <= i < self.size:
            return None
        action = self.records[i].action
        game = self.positions()[i]
        if action.color != viewer or len(game.playable_actions) <= 1:
            return None
        if main_only and not analyze.is_main(action, game.playable_actions):
            return None
        action = analyze.normalize(action, game.playable_actions)
        return action if action in game.playable_actions else None

    def describe_choices(self, i, viewer, actions):
        """Text and board target of each option at position ``i``."""
        with _words:
            build.VIEWER = viewer
            game = self.positions()[i]
            return [{"text": build.choice_text(game, a), "target": build.target(game, a)} for a in actions]

    def describe_plan(self, i, viewer, action, seed):
        """Text of ``action`` and the rest of the viewer's turn after it, each
        step described where it is played (a world sampled for the viewer),
        and the board targets of the plan's builds in order (empty without one)."""
        with _words:
            build.VIEWER = viewer
            game = self.positions()[i]
            steps, texts = analyze.plan_for(game, viewer, action, seed, describe=build.choice_text)
            ats = [t for a in steps if build.kind(a) == "build" for t in [build.target(game, a)] if t]
            return texts, ats

    # ---------------------------------------------------------------- view

    def view(self, viewer):
        with self.lock:
            if viewer not in self._views:
                self._views[viewer] = self._build_view(viewer)
            return self._views[viewer]

    def _build_view(self, viewer):
        positions = self.positions()
        with _words:
            build.VIEWER = viewer
            colors = self.colors()
            frames = [build.frame(g) for g in positions]
            log, decisions = [], []
            for i, record in enumerate(self.records):
                game = positions[i]
                action = record.action
                kind = build.kind(action)
                rolled = action.action_type.value == "ROLL" and record.result
                log.append(
                    {
                        "text": build.describe(game, action, record.result),
                        "by": colors.index(action.color.value),
                        "turn": game.state.num_turns,
                        "type": action.action_type.value,
                        "kind": kind,
                        "dice": list(record.result) if rolled else None,
                        "target": build.target(game, action),
                    }
                )
                played = self.decision(i, viewer)
                if played is not None:
                    shown = self.describe_choices(i, viewer, [played])[0]
                    decisions.append(
                        {
                            "i": i,
                            "turn": game.state.num_turns,
                            "kind": kind,
                            "text": shown["text"],
                            "target": shown["target"],
                            "main": analyze.is_main(played, game.playable_actions),
                            "options": len(game.playable_actions),
                        }
                    )
            return {
                **self.summary(),
                "id": self.id,
                "viewer": viewer.value,
                "board": build.layout(positions[0]),
                "frames": frames,
                "log": log,
                "decisions": decisions,
            }

    def color(self, name):
        """The seat colour for ``name``; RED, else the first seat, if empty."""
        colors = self.colors()
        name = (name or ("RED" if "RED" in colors else colors[0])).upper()
        if name not in colors:
            raise ValueError(f"{name} doesn't play in this game")
        return Color[name]
