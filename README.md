# Tm Calculator

A desktop app and command-line tool for single and batch DNA/DNA duplex melting-temperature calculations. The original nearest-neighbor and salt-correction calculations are unchanged. Both default parameter files are bundled in `tmcalc/data`; the graphical app can load and save other parameter files from **Model parameters**.

## Run the graphical app

Double-click the standalone Windows executable. To run from source, open the directory as a PyCharm project or use a terminal:

```sh
python -m pip install -e .
python main.py
```

CPython 3.12 or 3.13 is recommended. The GUI uses Qt Widgets through PySide6 Essentials, installed by pip. The packaged app does not require a separate Python installation.

Switch between the **Single calculation**, **Batch calculation**, and **Validation** workspaces from the top tab bar. Open **Model parameters** to load or save parameter files. Use **RU / EN** to switch the interface and displayed, copied, and exported text. Use **Light / Dark** to change the theme. Native file dialogs may follow the operating system.

## Command-line mode

Passing a file path runs a batch without opening a window. The file-to-file interface accepts CSV and XLSX, reads the first worksheet of XLSX files, and uses the bundled parameter files. It does not inherit GUI language, theme, or custom parameter settings.

Windows PowerShell:

```powershell
.\TMCalculator-v1.3.1-windows-x64.exe "C:\Pipeline\input1.csv"
.\TMCalculator-v1.3.1-windows-x64.exe "C:\Pipeline\input1.xlsx" -o "C:\Pipeline\next.xlsx"
if ($LASTEXITCODE -ne 0) { throw "Tm Calculator failed: $LASTEXITCODE" }
```

From source or on Linux:

```sh
python main.py input1.csv
./TMCalculator-v1.3.0-linux-x86_64 input1.xlsx --output next.xlsx --verbose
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

## Validate predictions against measurements

Use **Validation** in the GUI or the separate `validate` command. This mode evaluates fixed parameters; it does not optimize or change the current model. It always checks the bundled nearest-neighbor and salt parameters first. An optional imported salt profile is evaluated on the same rows, with the same bundled nearest-neighbor parameters.

```powershell
.\TMCalculator-v1.3.1-windows-x64.exe validate "C:\Pipeline\measurements.csv"
.\TMCalculator-v1.3.1-windows-x64.exe validate measurements.xlsx --profile optimized_parameters.csv -o comparison.xlsx --verbose
```

From source: `python main.py validate --help`.

- Input: CSV or the first worksheet of an XLSX, with `sequence,CT_M,Na_M,Mg_M,Tm_exp` and optional `name`. `Tm_exp` is measured in °C; `Tm_exp_C` is accepted too. Concentrations are in mol/L. Supply the actual experimental chain concentration in `CT_M`; the legacy fitting table may not contain it. Do not substitute a guessed value. A data or profile error stops the run without publishing a partial report.
- Default output: `<input-stem>-validation.xlsx` next to the input. **Metrics** includes row count, RMSE, MAE, mean signed error (calculated minus measured), R², and a scatter chart. R² is left blank if the measurements have no variance. **Results** includes measured Tm, predictions, and signed errors per row.
- This validates the standalone nearest-neighbor prediction plus salt correction. It does not reproduce the C++ method that starts from a measured reference Tm for each sequence, and it does not split or fit data.

| `validate` option | Meaning |
| --- | --- |
| `INPUT` | CSV or XLSX measurement file. |
| `--profile PATH` | Optional full salt profile to compare with the bundled model. |
| `-o PATH`, `--output PATH` | Explicit XLSX report path. |
| `--overwrite` | Replace an existing report only after a successful export. |
| `-v`, `--verbose` | Print a one-line summary on success. Default success is silent. |
| `-h`, `--help` | Show validation help. |
| `--` | End option parsing before an input filename beginning with a hyphen. |

Exit codes follow the batch CLI contract above. Without `validate`, the original 1.2.0 positional-file workflow, export columns, filenames, and default model continue to work.

### Import a salt profile

In **Model parameters**, choose **Load salt parameters**. Both `Parameter,Value` CSV files and `name = value` DAT files are accepted. Provide all 14 named coefficients. Unknown, missing, duplicate, or invalid values are rejected rather than replaced silently with defaults. The active profile filename is shown in the GUI; the bundled files are not modified. The validation dialog's comparison profile does not change the calculator's active profile.

## Build executables

Build separately on each target OS and architecture. PyInstaller does not cross-compile.

```sh
python -m pip install -e ".[build]"
```

Standalone Windows x64:

```powershell
python scripts/build.py --onefile --dist-dir dist/v1.3.1 --name TMCalculator-v1.3.1-windows-x64
```

Standalone Linux x86-64 (install `binutils` and the Qt platform dependencies for your distribution):

```sh
python scripts/build.py --onefile --dist-dir dist/v1.3.1-linux --name TMCalculator-v1.3.1-linux-x86_64
```

For a folder build (or a macOS app bundle), run `python scripts/build.py`. By default it writes to `dist/`; for Windows and Linux distribute the whole folder, including `_internal`. Use `--dist-dir` to keep different builds separate. Linux binaries depend on system libraries such as glibc; build on the oldest Linux distribution you intend to support. The macOS bundle is not signed with Developer ID or notarized.

## Run checks

```sh
python main.py --self-test
python main.py --smoke-gui
python -m unittest discover -s tests -v
```

`--self-test` checks the bundled parameters and finite Tm output. `--smoke-gui` exercises the result panel, language and theme switching, batch import and export, model parameters, and the validation report. Tests use synthetic inputs. To run the CLI integration tests against a packaged executable, set `TM_CALCULATOR_EXE` to its full path before running unittest. To compare against the original model, set `TM_LEGACY_PY` to the original `tm_calculator_gui.py`, with both original parameter files next to it.
