from argparse import ArgumentParser
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
parser = ArgumentParser(description="Build Tm Calculator for the current platform.")
parser.add_argument("--dist-dir", type=Path, default=root / "dist",
                    help="output directory (use a versioned path to keep previous builds)")
parser.add_argument("--onefile", action="store_true", help="build the portable GUI/CLI executable")
parser.add_argument("--name", default="TMCalculator", help="output file name for --onefile (without .exe)")
args = parser.parse_args()

base = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--distpath", str(args.dist_dir.resolve())]
if args.onefile:
    build_dir = root / "build" / "onefile"
    build_dir.mkdir(parents=True, exist_ok=True)
    mode = ["--console", "--hide-console", "hide-early"] if sys.platform == "win32" else ["--console"]
    data = str(root / "tmcalc" / "data" / "*.dat") + ":tmcalc/data"
    command = base + ["--onefile", *mode, "--name", args.name,
                      "--workpath", str(build_dir), "--specpath", str(build_dir),
                      "--paths", str(root), "--add-data", data,
                      "--hidden-import", "openpyxl", "--hidden-import", "xlrd",
                      str(root / "main.py")]
else:
    if args.name != "TMCalculator":
        parser.error("--name requires --onefile")
    command = base + ["--workpath", str(root / "build"), str(root / "TMCalculator.spec")]
subprocess.run(command, cwd=root, check=True)
