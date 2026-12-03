"""Build PeterLP123's planner and put it where review/ can import it.

    python third_party/catanatron_1v1/build.py   (run with the Python that will import it)
"""

import os
import shutil
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
crate = os.path.join(here, "catan_rs")
cargo = shutil.which("cargo") or os.path.expanduser("~/.cargo/bin/cargo")
# Its version of PyO3 is older than the newest Python.
env = dict(os.environ, PYO3_PYTHON=sys.executable, PYO3_USE_ABI3_FORWARD_COMPATIBILITY="1")
env.pop("CARGO_TARGET_DIR", None)
subprocess.check_call([cargo, "build", "--release", "--locked", *sys.argv[1:]], cwd=crate, env=env)
built, name = {
    "win32": ("catan_pl.dll", "catan_pl.pyd"),
    "darwin": ("libcatan_pl.dylib", "catan_pl.so"),
}.get(sys.platform, ("libcatan_pl.so", "catan_pl.so"))
target = os.path.join(here, os.pardir, os.pardir, "review", name)
shutil.copyfile(os.path.join(crate, "target", "release", built), target)
print("installed", os.path.normpath(target))
