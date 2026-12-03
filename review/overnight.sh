#!/bin/bash
# Runs detached from Claude Code: finishes the 1v1 review and the benchmark,
# then copies the results to web/. Safe to start again: both steps resume.
cd "$(dirname "$0")"
PY=../.venv/bin/python
log() { echo "[$(date '+%F %T')] $*" >> overnight.log; }
log "start; waiting for running review (pid $1) if any"
if [ -n "$1" ]; then
  while kill -0 "$1" 2>/dev/null; do sleep 20; done
fi
valid() { $PY -c "import json,sys; json.load(open(sys.argv[1]))" "$1" 2>/dev/null; }
if ! valid review_1v1_103.json; then
  log "review missing: running it (with checkpoint)"
  $PY build.py --game games/1v1_103.pkl --worlds 64 --out review_1v1_103.json --checkpoint ck_1v1_103.pkl >> build_1v1_103.log 2>&1 || log "review FAILED"
fi
valid review_1v1_103.json && cp review_1v1_103.json ../web/games/1v1-103.json && log "review done, copied to web/games/1v1-103.json"
log "benchmark start"
$PY bench.py --out bench.json --checkpoint bench_ck.json >> bench.log 2>&1 || log "benchmark FAILED"
if valid bench.json && valid review_1v1_103.json; then
  $PY - <<'PY'
import json
b = json.load(open("bench.json")); r = json.load(open("review_1v1_103.json"))
b["fullReview"] = {"seconds": r["meta"]["seconds"], "moments": len(r["moments"]), "worlds": r["meta"]["worlds"]}
json.dump(b, open("../web/bench.json", "w"))
PY
  log "benchmark done, copied to web/bench.json"
fi
log "all done"
