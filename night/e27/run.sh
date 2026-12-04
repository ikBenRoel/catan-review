#!/bin/bash
# waits for E29, then runs E27c from a frozen copy (/home/roel/e27run)
until grep -q DONE /home/roel/catan-review/night/e29/log.txt; do sleep 15; done
cd /home/roel/e27run && /home/roel/catan-review/.venv/bin/python night/e27/tradebuild.py 1200 6
echo DONE
