"""Backend of the Catan review desk. It reuses the review code in ../review
(rules, hidden-information sampling, labels) without changing it."""

import os
import sys

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(APP)
REVIEW = os.path.join(ROOT, "review")

if REVIEW not in sys.path:
    sys.path.insert(0, REVIEW)
