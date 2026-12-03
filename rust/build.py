"""Build the Rust engine and put it where review/ can import it.

    python rust/build.py        (run with the Python that will import it)
"""

import os
import shutil
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
cargo = shutil.which("cargo") or os.path.expanduser("~/.cargo/bin/cargo")
env = dict(os.environ, PYO3_PYTHON=sys.executable)
subprocess.check_call([cargo, "build", "--release", *sys.argv[1:]], cwd=here, env=env)
built, name = {
    "win32": ("catan_rs.dll", "catan_rs.pyd"),
    "darwin": ("libcatan_rs.dylib", "catan_rs.so"),
}.get(sys.platform, ("libcatan_rs.so", "catan_rs.so"))
target = os.path.join(here, os.pardir, "review", name)
shutil.copyfile(os.path.join(here, "target", "release", built), target)
print("installed", os.path.normpath(target))
