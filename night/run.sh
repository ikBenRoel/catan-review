#!/bin/bash
# Night loop: runs fresh headless Claude iterations until the deadline or until
# night/STOP exists. Survives SSH drops when started via systemd-run (see README in NIGHT.md).
# usage: night/run.sh [deadline, default "07:45 tomorrow"]
cd "$(dirname "$0")/.."
export PATH=$HOME/.cargo/bin:$PATH
exec 9>night/.lock
flock -n 9 || { echo "already running"; exit 1; }
DEADLINE=$(date -d "${1:-07:45 tomorrow}" +%s)
LOG=night/logs/run.log
log() { echo "[$(date '+%F %T')] $*" >> $LOG; }
log "loop start, deadline $(date -d @$DEADLINE '+%F %T')"
i=0
while [ ! -f night/STOP ] && [ "$(date +%s)" -lt "$DEADLINE" ]; do
  i=$((i+1))
  N=$(printf '%03d' $(ls night/logs/iter-*.jsonl 2>/dev/null | wc -l | xargs -I{} expr {} + 1))
  log "iteration $N start"
  t0=$(date +%s)
  timeout 75m claude -p "$(cat night/prompt.md)" \
      --model opus --permission-mode auto --permission-prompts none \
      --output-format stream-json --verbose \
      > night/logs/iter-$N.jsonl 2> night/logs/iter-$N.err
  rc=$?
  dt=$(( $(date +%s) - t0 ))
  log "iteration $N end rc=$rc after ${dt}s"
  if [ $dt -lt 180 ]; then
    log "short iteration (rate limit or error?) — backing off 10 min"; sleep 600
  else
    sleep 20
  fi
done
log "loop end (STOP file or deadline)"
