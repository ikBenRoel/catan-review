#!/bin/bash
# E24: re-review the 15 ladder3 games (vf50/vf/ab seeds 931-935) at 64 worlds with noisy
# playouts. Frozen copy of review/ at the E24 commit in ~/e24_frozen (incl. .so files).
# Compare: .venv/bin/python night/ladder3/compare.py w64 e24_u10 e24_t25 e24_t50
OUT=$HOME/catan-review/night/ladder3
cd $HOME/e24_frozen/review
PY=$HOME/catan-review/.venv/bin/python
for cfg in "u10 uniform 0.10" "t25 top3 0.25" "t50 top3 0.50"; do
  set -- $cfg; name=e24_$1
  for lvl in vf50 vf ab; do for s in 931 932 933 934 935; do
    out=$OUT/$name/${lvl}_${s}.json; mkdir -p $OUT/$name
    [ -f $out ] && continue
    CATAN_PLAYOUT_NOISE=$2 CATAN_PLAYOUT_EPS=$3 $PY build.py --game $HOME/ladder3_frozen/review/games/ladder_${lvl}_${s}.pkl \
      --worlds 64 --candidates 8 --decisions all --engine rust --workers 6 --out $out 2>&1 | grep -v RuntimeWarning | tail -1
    echo "$(date +%T) $name $lvl $s"
  done; done
done
echo E24 DONE
