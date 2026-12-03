"""Where does a Rust review spend its time? Re-runs one saved review in memory
(game 113, 1024 worlds, 16 threads) and splits Python world preparation from
Rust playouts. Writes only review_split.json next to this script."""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "review"))
import catan_rs
import analyze, gamefile, generate, rust_bridge
from catanatron.models.player import Color

T = dict(prepare=0.0, rust=0.0, sims=0, moves=0, worlds=0)

def wins(worlds, viewer, candidates, seeds, turn_cap, threads):
    t = time.perf_counter()
    jobs, seats = [], []
    for world, seed in zip(worlds, seeds):
        jobs.append((rust_bridge.snapshot(world), [rust_bridge.encode(world, a) for a in candidates], seed))
        seats.append(world.state.color_to_index[viewer])
    t1 = time.perf_counter()
    res = catan_rs.playouts(jobs, turn_cap, threads)
    t2 = time.perf_counter()
    T["prepare"] += t1 - t; T["rust"] += t2 - t1
    T["worlds"] += len(jobs); T["sims"] += sum(len(r) for r in res); T["moves"] += sum(m for r in res for _, m in r)
    return [[w == s for w, _ in r] for r, s in zip(res, seats)]

rust_bridge.wins = wins
path = os.path.join(ROOT, "web", "games", "import-20261203-221223-1v1-game-113.json")
doc = json.load(open(path, encoding="utf-8"))
g = gamefile.from_doc(doc["game"])
t = time.perf_counter()
moments = analyze.review(generate.new_game(g["seed"], g["mode"]), g["records"], Color[doc["meta"]["settings"]["viewer"]], 1024, analysis_seed=1, workers=16, engine="rust")
T["total"] = time.perf_counter() - t
T["decisions"] = len(moments)
T["sims_per_s_total"] = T["sims"] / T["total"]
T["sims_per_s_rust_only"] = T["sims"] / T["rust"]
T["moves_per_sim"] = T["moves"] / T["sims"]
print(T)
json.dump(T, open(os.path.join(HERE, "review_split.json"), "w"), indent=1)
