#!/bin/bash
# waits for the E28 job, then runs E29 from a frozen copy (/home/roel/e29run) of commit b4d86cd
until grep -q DONE /home/roel/catan-review/night/e28/log.txt; do sleep 15; done
cd /home/roel/e29run && /home/roel/catan-review/.venv/bin/python night/e29/reviewbot.py 150 6
echo DONE
