"""Builds a copy of the page for each face in designs.py, to look at them side by side.

    python3 build/variants.py BASE.npz OUT [--bangs] [A B ...]        OUT/A/index.html?still, and so on
"""
import pathlib
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import designs
import head
import irises
import make

args = [a for a in sys.argv[1:] if a != "--bangs"]
base, out = args[0], pathlib.Path(args[1]).resolve()
sys.argv = ["make.py", base]
for key in args[2:] or designs.V:
    v, site = designs.V[key], out / key
    shutil.copytree(HERE.parent / "site", site, dirs_exist_ok=True)
    head.use(**v["design"])
    make.SITE, make.BANGS = site, "--bangs" in sys.orig_argv
    make.main()
    (out / f"{key}.svg").write_text(irises.svg(**v["iris"]))
    subprocess.run(["node", HERE / "svg.mjs", out / f"{key}.svg", site / "iris.webp"], check=True)
