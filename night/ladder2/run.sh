#!/bin/bash
# E7 held-out ladder: seeds 911-926, frozen copy of review/ at 23f6609 (WITH E2 candidates) in ~/ladder2_frozen.
OUT=$HOME/catan-review/night/ladder2
cd $HOME/ladder2_frozen/review
PY=$HOME/catan-review/.venv/bin/python
SEEDS=${SEEDS:-$(seq 911 926)}
for lvl in ${LEVELS:-random vf50 vf12 vf ab}; do
  $PY ladder.py $lvl $SEEDS 2>&1 | grep -v RuntimeWarning
  for s in $SEEDS; do
    out=$OUT/${lvl}_${s}.json
    [ -f $out ] && continue
    $PY build.py --game games/ladder_${lvl}_${s}.pkl --worlds 64 --candidates 8 --decisions all --engine rust --workers 6 --out $out 2>&1 | grep -v RuntimeWarning | tail -1
  done
done
echo LADDER2 DONE
