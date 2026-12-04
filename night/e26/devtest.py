"""E26: is 'buy a development card instead of ending the turn' real or a playout artefact?
Head-to-head, Colonist rules: plain value bot vs the same bot that buys a dev card whenever
it would otherwise end its turn (mode end) or make a bank/port trade (mode trade, E27a).
Seats alternate. usage: devtest.py N_GAMES [WORKERS], env DEVTEST_MODE=end|trade"""
import os, sys, multiprocessing as mp
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "review"))
import generate
from catanatron.game import Game, TURNS_LIMIT
from catanatron.models.player import Color
from catanatron.models.enums import ActionType
from catanatron.players.value import ValueFunctionPlayer


MODE = os.environ.get("DEVTEST_MODE", "end")  # env: forkserver workers re-import this module
SWAP = {"end": {ActionType.END_TURN}, "trade": {ActionType.MARITIME_TRADE}}[MODE]


class DevVF(ValueFunctionPlayer):
    def decide(self, game, playable_actions):
        a = super().decide(game, playable_actions)
        if a.action_type in SWAP:
            for b in playable_actions:
                if b.action_type == ActionType.BUY_DEVELOPMENT_CARD:
                    return b
        return a


def one(seed):
    spec = generate.MODES["colonist"]
    dev_red = seed % 2 == 0
    ps = [DevVF(Color.RED) if dev_red else ValueFunctionPlayer(Color.RED),
          ValueFunctionPlayer(Color.BLUE) if dev_red else DevVF(Color.BLUE)]
    g = Game(ps, seed=seed, vps_to_win=spec["vps_to_win"], **spec["rules"])
    while g.winning_color() is None and g.state.num_turns < TURNS_LIMIT:
        g.play_tick()
    w = g.winning_color()
    if w is None:
        return 0.5
    return 1.0 if (w == Color.RED) == dev_red else 0.0


if __name__ == "__main__":
    n = int(sys.argv[1]); k = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    with mp.Pool(k) as p:
        r = p.map(one, range(5000, 5000 + n))
    m = sum(r) / n; se = (m * (1 - m) / n) ** .5
    print(f"[{MODE}] DevVF score vs VF: {m:.3f} ± {se:.3f} over {n} games")
