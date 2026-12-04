#!/bin/bash
# E3 ladder: generate + review colonist games, RED = bot of known strength.
# Runs from a frozen copy of review/ at commit edb93bc (E1, pre-E2 candidate picker)
# in ~/ladder_frozen, so edits in the working tree can't break or mix the run.
OUT=$HOME/catan-review/night/ladder
cd $HOME/ladder_frozen/review
PY=$HOME/catan-review/.venv/bin/python
for lvl in random vf50 vf12 vf ab; do
  $PY ladder.py $lvl $(seq 901 910) 2>&1 | grep -v RuntimeWarning
  for s in $(seq 901 910); do
    out=$OUT/${lvl}_${s}.json
    [ -f $out ] && continue
    $PY build.py --game games/ladder_${lvl}_${s}.pkl --worlds 64 --candidates 8 --decisions all --engine rust --workers 6 --out $out 2>&1 | grep -v RuntimeWarning | tail -1
  done
done
echo LADDER DONE
