"""Unloaded time per decision of the rollout player (1 Rust thread, one process)."""
import os, sys, time, random, json, statistics
HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
from duel import Rollout, BOTS
from catanatron.game import Game
from catanatron.models.player import Color

def main():
    positions = []
    r = random.Random(0)
    for s in range(8):
        g = Game([BOTS["waardebot"](Color.RED), BOTS["waardebot"](Color.BLUE)], seed=50000 + s, vps_to_win=15)
        while g.winning_color() is None and g.state.num_turns < 1000:
            if len(g.playable_actions) > 1 and r.random() < 0.02:
                positions.append(g.copy())
            g.play_tick()
    positions = positions[:30]
    out = {"positions": len(positions)}
    for n in (32,):
        ts = []
        for p in positions:
            h = p.copy(); h.random = h.state.random = random.Random(1)
            bot = Rollout(h.state.current_color(), n)
            t = time.perf_counter(); bot.decide(h, h.playable_actions); ts.append(1000 * (time.perf_counter() - t))
        out[f"rollout{n}_ms"] = {"mean": statistics.mean(ts), "median": statistics.median(ts)}
    print(out)
    json.dump(out, open(os.path.join(HERE, "rollout_time.json"), "w"))

if __name__ == "__main__":
    main()
