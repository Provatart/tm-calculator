# Tm Calculator

A desktop app for single and batch DNA/DNA duplex melting-temperature calculations. The original nearest-neighbor and salt-correction calculations are unchanged. Both default parameter files are bundled in `tmcalc/data`; custom parameter files can be loaded and saved from **Model parameters**.

## Run from source

Use CPython 3.12 or 3.13 with Tkinter. On Debian or Ubuntu, install the system Tkinter package for your interpreter (usually `python3-tk`). If PyCharm cannot use your Microsoft Store Python installation, try the installer from python.org.

Open this directory as a PyCharm project, select the project virtual environment, and run `main.py`. From a terminal:

```sh
python -m pip install -e .
python main.py
```

No network connection is needed to run the installed app. Use **RU / EN** to switch the interface, the current results, and clipboard and batch export text. Use **Light / Dark** to change the app theme. Native file dialogs and window chrome may follow the operating system's language and theme.

## Batch files and exports

- Input: CSV, XLSX, or XLS. A template can be saved as CSV or XLSX.
- The English input headers are `name,sequence,CT_M,Na_M,Mg_M`; the Russian template uses translated headers. Either works regardless of the selected interface language. `name` is optional. Concentrations are in mol/L. The **Batch calculation** tab opens and calculates the file in one step.
- Rows with neither a name nor a sequence are treated as unused, even when concentration cells have been prefilled. A named row with no sequence, or a row with an invalid sequence or concentration, is still reported as an error. Errors use source file row numbers and appear in a separate scrollable panel.
- Output: CSV, XLSX, or tab-separated DAT. English export retains the original machine-readable column names; Russian export uses translated headers and yes/no values. Names, sequences and underlying numeric values are not translated or rescaled. Russian CSV uses UTF-8 with a BOM for Excel.

## Build executables

Build separately on each target OS and architecture. PyInstaller does not cross-compile.

```sh
python -m pip install -e ".[build]"
python scripts/build.py
```

| Platform | Output |
| --- | --- |
| Windows | `dist/TMCalculator/TMCalculator.exe` |
| Linux | `dist/TMCalculator/TMCalculator` |
| macOS | `dist/TMCalculator.app` |

To keep an older build, add `--dist-dir dist/v1.1.0` (or another versioned path) to the build command.

Distribute the whole `TMCalculator` folder on Windows and Linux, including its `_internal` folder. Build on the oldest Linux distribution you intend to support. The macOS build script does not sign the app with Developer ID or notarize it for distribution.

## Run checks

```sh
python main.py --self-test
python main.py --smoke-gui
python -m unittest discover -s tests -v
```

`--self-test` checks that both bundled parameter files load and produce finite outputs for a synthetic input. `--smoke-gui` opens the application and checks language switching, themes and batch processing with synthetic data. It requires a graphical session. To compare calculations against the original, set `TM_LEGACY_PY` to the original `tm_calculator_gui.py` file (with the two original parameter files next to it) before running the unit tests.
