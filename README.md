# Tm Calculator

A desktop app and command-line tool for single and batch DNA/DNA duplex melting-temperature calculations. The original nearest-neighbor and salt-correction calculations are unchanged. Both default parameter files are bundled in `tmcalc/data`; the graphical app can load and save other parameter files from **Model parameters**.

## Run the graphical app

Double-click the standalone Windows executable. To run from source, open the directory as a PyCharm project or use a terminal:

```sh
python -m pip install -e .
python main.py
```

CPython 3.12 or 3.13 with Tkinter is recommended for building or running from source. On Debian/Ubuntu or Mint, install the system Tkinter package for your interpreter (usually `python3-tk`). If PyCharm cannot use Microsoft Store Python, try the installer from python.org. The built app does not require a separate Python installation.

Use **RU / EN** to switch the interface and displayed, copied, and exported text. Use **Light / Dark** to change the theme. Native file dialogs may follow the operating system.

## Command-line mode

Passing a file path runs a batch without opening a window. The file-to-file interface accepts CSV and XLSX, reads the first worksheet of XLSX files, and uses the bundled parameter files. It does not inherit GUI language, theme, or custom parameter settings.

Windows PowerShell:

```powershell
.\TMCalculator-v1.2.0-windows-x64.exe "C:\Pipeline\input1.csv"
.\TMCalculator-v1.2.0-windows-x64.exe "C:\Pipeline\input1.xlsx" -o "C:\Pipeline\next.xlsx"
if ($LASTEXITCODE -ne 0) { throw "Tm Calculator failed: $LASTEXITCODE" }
```

From source or on Linux:

```sh
python main.py input1.csv
./TMCalculator-v1.2.0-linux-x86_64 input1.xlsx --output next.xlsx --verbose
```

### CLI options

| Argument | Meaning |
| --- | --- |
| `INPUT` | Path to a CSV or XLSX file. Quote paths with spaces. |
| `-o PATH`, `--output PATH` | Write to this path, with the same extension as the input. Without this flag, `input1.csv` becomes `input1-out.csv` and `input1.xlsx` becomes `input1-out.xlsx`, next to the input. |
| `--overwrite` | Replace an existing output file only after a successful calculation and export. The input file itself cannot be overwritten. |
| `-v`, `--verbose` | Print one success line with the result count, skipped-row count, and output path. Success is silent by default. |
| `-h`, `--help` | Show command-line usage. |
| `--version` | Print the program version. |
| `--` | End option parsing. Use it before an input filename beginning with a hyphen, or pass an explicit path. |

With no arguments, the program opens the GUI. The standalone diagnostic switches `--self-test` and `--smoke-gui` run the checks described below.

### Contract for scripts

- Wait for the process to exit and pass the output to the next step **only** on exit code `0`. Code `1` means a file or runtime failure, `2` means invalid CLI arguments, and `3` means invalid input data. An error is reported to standard error; usage errors may also show a short usage line.
- Invalid rows fail the whole CLI run. The program reports the first offending file row and total error count. It does not publish partial results or replace an existing output on failure. The output is written to a temporary file alongside the target before being published; the destination directory must already exist. On Linux, no-overwrite mode requires a filesystem that supports hard links.
- CSV exports use comma separators, UTF-8, and decimal points. CLI output always uses the same English column names, order, units, and `yes`/`no` values. A localized GUI template is also accepted as input.

## Input and output data

English input headers: `name,sequence,CT_M,Na_M,Mg_M`. Only `name` is optional. Concentrations are in mol/L. Rows with neither a name nor a sequence are treated as unused even when concentration cells are prefilled. A named row without a sequence still fails validation.

The GUI additionally supports XLS input and DAT output. Unlike the CLI, the GUI displays partial batch results alongside a scrollable list of invalid rows. For GUI output with English headers, use English mode; Russian GUI CSV uses UTF-8 with a BOM.

## Build executables

Build separately on each target OS and architecture. PyInstaller does not cross-compile.

```sh
python -m pip install -e ".[build]"
```

Standalone Windows x64:

```powershell
python scripts/build.py --onefile --dist-dir dist/v1.2.0 --name TMCalculator-v1.2.0-windows-x64
```

Standalone Linux x86-64 (install `binutils` and `python3-tk` first if needed):

```sh
python scripts/build.py --onefile --dist-dir dist/v1.2.0-linux --name TMCalculator-v1.2.0-linux-x86_64
```

For a folder build (or a macOS app bundle), run `python scripts/build.py`. By default it writes to `dist/`; for Windows and Linux distribute the whole folder, including `_internal`. Use `--dist-dir` to keep different builds separate. Linux binaries depend on system libraries such as glibc; build on the oldest Linux distribution you intend to support. The macOS bundle is not signed with Developer ID or notarized.

## Run checks

```sh
python main.py --self-test
python main.py --smoke-gui
python -m unittest discover -s tests -v
```

`--self-test` checks the bundled parameters and finite Tm output. `--smoke-gui` exercises the result panel, language and theme switching, and batch processing in a graphical session. Tests use synthetic inputs. To run the CLI integration tests against a packaged executable, set `TM_CALCULATOR_EXE` to its full path before running unittest. To compare against the original model, set `TM_LEGACY_PY` to the original `tm_calculator_gui.py`, with both original parameter files next to it.
