#!/bin/bash
# E23: is mid-game signal hidden by noise at 64 worlds? Same 15 games (vf50/vf/ab, seeds 931-935)
# reviewed at 64 and 256 worlds. Frozen copy of review/ at HEAD 64c3a45 in ~/ladder3_frozen.
OUT=$HOME/catan-review/night/ladder3
cd $HOME/ladder3_frozen/review
PY=$HOME/catan-review/.venv/bin/python
for w in 64 256; do for lvl in vf50 vf ab; do for s in 931 932 933 934 935; do
  out=$OUT/w$w/${lvl}_${s}.json; mkdir -p $OUT/w$w
  [ -f $out ] && continue
  $PY build.py --game games/ladder_${lvl}_${s}.pkl --worlds $w --candidates 8 --decisions all --engine rust --workers 6 --out $out 2>&1 | grep -v RuntimeWarning | tail -1
done; done; done
echo LADDER3 DONE
