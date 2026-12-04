"""E27c: is 'bank/port trade, then build' advice real?
Head-to-head, Colonist rules: plain value bot vs the same bot that, whenever it would end its
turn, first looks for one bank/port trade after which a city or settlement becomes buildable;
if found it makes that trade and then builds (best spot per the value function, city first).
Seats alternate. usage: tradebuild.py N_GAMES [WORKERS]"""
import os, sys, multiprocessing as mp
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "review"))
import generate
from catanatron.game import Game, TURNS_LIMIT
from catanatron.models.player import Color
from catanatron.models.enums import ActionType
from catanatron.players.value import ValueFunctionPlayer

BUILDS = (ActionType.BUILD_CITY, ActionType.BUILD_SETTLEMENT)


class TradeBuildVF(ValueFunctionPlayer):
    pending = None
    trades = 0

    def decide(self, game, playable_actions):
        if self.pending is not None:
            want, self.pending = self.pending, None
            opts = [a for a in playable_actions if a.action_type == want]
            if opts:
                return opts[0] if len(opts) == 1 else super().decide(game, opts)
        a = super().decide(game, playable_actions)
        if a.action_type != ActionType.END_TURN:
            return a
        for want in BUILDS:
            for t in playable_actions:
                if t.action_type != ActionType.MARITIME_TRADE:
                    continue
                g = game.copy()
                g.execute(t)
                if any(b.action_type == want for b in g.playable_actions):
                    self.pending = want
                    self.trades += 1
                    return t
        return a


def one(seed):
    spec = generate.MODES["colonist"]
    tb_red = seed % 2 == 0
    me = TradeBuildVF(Color.RED if tb_red else Color.BLUE)
    other = ValueFunctionPlayer(Color.BLUE if tb_red else Color.RED)
    ps = [me, other] if tb_red else [other, me]
    g = Game(ps, seed=seed, vps_to_win=spec["vps_to_win"], **spec["rules"])
    while g.winning_color() is None and g.state.num_turns < TURNS_LIMIT:
        g.play_tick()
    w = g.winning_color()
    r = 0.5 if w is None else (1.0 if w == me.color else 0.0)
    return r, me.trades


if __name__ == "__main__":
    n = int(sys.argv[1]); k = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    with mp.Pool(k) as p:
        out = p.map(one, range(7000, 7000 + n))
    r = [x for x, _ in out]
    m = sum(r) / n; se = (m * (1 - m) / n) ** .5
    print(f"[tradebuild] TradeBuildVF score vs VF: {m:.3f} ± {se:.3f} over {n} games; "
          f"swaps/game {sum(t for _, t in out) / n:.1f}")
