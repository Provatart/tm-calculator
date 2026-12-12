import sys
from pathlib import Path

root = Path(SPECPATH)
analysis = Analysis(
    [str(root / "main.py")],
    pathex=[str(root)],
    binaries=[],
    datas=[(str(root / "tmcalc" / "data" / "*.dat"), "tmcalc/data")],
    hiddenimports=["openpyxl", "xlrd"],
)
pyz = PYZ(analysis.pure)
exe = EXE(
    pyz, analysis.scripts, [],
    exclude_binaries=True,
    name="TMCalculator",
    debug=False,
    strip=False,
    upx=False,
    console=sys.platform != "darwin",
    hide_console="hide-early" if sys.platform == "win32" else None,
)
app = COLLECT(exe, analysis.binaries, analysis.datas, strip=False, upx=False, name="TMCalculator")
if sys.platform == "darwin":
    bundle = BUNDLE(app, name="TMCalculator.app", bundle_identifier="local.tmcalculator.desktop")