import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
# Set before the app is imported: tests never touch the real data folder.
os.environ["CATAN_DATA"] = tempfile.mkdtemp(prefix="catan-test-")
os.environ["CATAN_SAVED"] = "*.pkl"  # the older saved games too
