from argparse import ArgumentParser
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
parser = ArgumentParser(description="Build Tm Calculator for the current platform.")
parser.add_argument("--dist-dir", type=Path, default=root / "dist",
                    help="Output directory; use a versioned path to keep previous builds.")
args = parser.parse_args()
subprocess.run(
    [sys.executable, "-m", "PyInstaller", "--noconfirm",
     "--distpath", str(args.dist_dir.resolve()),
     "--workpath", str(root / "build"),
     str(root / "TMCalculator.spec")],
    cwd=root,
    check=True,
)
