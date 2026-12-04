#!/bin/bash
cd "$(dirname "$0")/../.."
AB_MODE=setup .venv/bin/python night/e28/abtest.py 1200 6
AB_MODE=mid .venv/bin/python night/e28/abtest.py 420 6
AB_MODE=full .venv/bin/python night/e28/abtest.py 300 6
echo DONE
