"""E28: where does AlphaBeta's edge over the value bot come from — setup or mid-game?
Head-to-head vs plain VF, Colonist rules, seats alternate.
AB_MODE=setup: AB during the initial placement, VF afterwards; mid: VF in setup, AB afterwards;
full: AB throughout. usage: abtest.py N_GAMES [WORKERS] [SEED0]"""
import os, sys, multiprocessing as mp
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "review"))
import generate
from catanatron.game import Game, TURNS_LIMIT
from catanatron.models.player import Color, Player
from catanatron.players.value import ValueFunctionPlayer

MODE = os.environ.get("AB_MODE", "setup")  # env: forkserver workers re-import this module


class Hybrid(Player):
    def __init__(self, color):
        super().__init__(color)
        self.ab = generate.TradingAlphaBeta(color)
        self.vf = ValueFunctionPlayer(color)

    def decide(self, game, playable_actions):
        setup = game.state.is_initial_build_phase
        use_ab = MODE == "full" or (setup if MODE == "setup" else not setup)
        return (self.ab if use_ab else self.vf).decide(game, playable_actions)


def one(seed):
    spec = generate.MODES["colonist"]
    h_red = seed % 2 == 0
    ps = [Hybrid(Color.RED) if h_red else ValueFunctionPlayer(Color.RED),
          ValueFunctionPlayer(Color.BLUE) if h_red else Hybrid(Color.BLUE)]
    g = Game(ps, seed=seed, vps_to_win=spec["vps_to_win"], **spec["rules"])
    while g.winning_color() is None and g.state.num_turns < TURNS_LIMIT:
        g.play_tick()
    w = g.winning_color()
    if w is None:
        return 0.5
    return 1.0 if (w == Color.RED) == h_red else 0.0


if __name__ == "__main__":
    n = int(sys.argv[1]); k = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    s0 = int(sys.argv[3]) if len(sys.argv) > 3 else 7000
    with mp.Pool(k) as p:
        r = p.map(one, range(s0, s0 + n), chunksize=1)
    m = sum(r) / n; se = (m * (1 - m) / n) ** .5
    print(f"[{MODE}] Hybrid score vs VF: {m:.3f} ± {se:.3f} over {n} games")
