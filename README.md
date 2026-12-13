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

### Run the standalone Linux binary (Linux Mint, x86-64)

The single-file build is intended for a 64-bit Linux Mint 22.x desktop. It bundles Python and PySide6. You do not need Python, `pip`, `venv`, PyInstaller, `python3-tk`, or build tools to run it.

1. Open [install-linux-deps.sh](bin/install-linux-deps.sh) and use **Download raw file** on GitHub. From the folder where you saved it, run the script once:

   ```sh
   bash install-linux-deps.sh
   ```

   The script accepts **Linux Mint 22.x** and **Ubuntu 24.04**, both x86-64. It lists missing Qt packages and asks before calling `sudo`. To check without installing anything, run `bash install-linux-deps.sh --check`.

   To install the packages manually instead, use:

   ```sh
   sudo apt update
   sudo apt install -y libgl1 libegl1 libdbus-1-3 libx11-xcb1 \
     libxcb-cursor0 libxkbcommon-x11-0 libxcb-icccm4 libxcb-image0 \
     libxcb-keysyms1 libxcb-render-util0 libxcb-xinerama0 libxcb-xkb1
   ```

2. Open [TMCalculator-v1.3.1-linux-x86_64](bin/TMCalculator-v1.3.1-linux-x86_64) in `bin/` and use **Download raw file** on GitHub.

3. In a terminal in the folder where you saved the file, make it executable and start it:

   ```sh
   chmod +x TMCalculator-v1.3.1-linux-x86_64
   ./TMCalculator-v1.3.1-linux-x86_64
   ```

   To check the version without opening a window, run `./TMCalculator-v1.3.1-linux-x86_64 --version`.

On other distributions, use their equivalent [Qt runtime libraries](https://doc.qt.io/qtforpython-6/overviews/qtdoc-linux-requirements.html). Compatibility with older Linux systems is not guaranteed: the build still depends on system libraries such as glibc. If Qt reports that it cannot load the `xcb` platform plugin, run `QT_DEBUG_PLUGINS=1 ./TMCalculator-v1.3.1-linux-x86_64` in a desktop terminal to see which library is missing.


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
./TMCalculator-v1.3.1-linux-x86_64 input1.xlsx --output next.xlsx --verbose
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

### Build a single-file Linux binary on Mint (x86-64)

These steps are for Linux Mint 22.x on x86-64, using its stock Python 3.12. Run them in a terminal **inside Mint**. If you only want to run a downloaded binary, use [the runtime instructions above](#run-the-standalone-linux-binary-linux-mint-x86-64) instead.

1. Install the Qt runtime libraries listed above, then install the build prerequisites:

   ```sh
   sudo apt update
   sudo apt install -y git python3-venv binutils file
   ```

2. Get the PySide6 source branch. The fresh clone uses a new directory so it does not affect an existing checkout:

   ```sh
   git clone --single-branch --branch pyside-ver https://github.com/Provatart/tm-calculator.git tm-calculator-qt
   cd tm-calculator-qt
   ```

   If you already have the correct `pyside-ver` checkout, skip the clone and open its repository root instead. It must contain `pyproject.toml` and `scripts/build.py`. Commit or stash local edits before switching branches.

3. Create an isolated environment and install the project with its build dependencies. Use the environment’s Python directly; there is no need to activate it.

   ```sh
   python3 -m venv .venv-qt &&
   .venv-qt/bin/python -m pip install -e '.[build]' &&
   .venv-qt/bin/python -m PyInstaller --version &&
   .venv-qt/bin/python main.py --version
   ```

   The last command should print `TMCalculator 1.3.1`. If it prints another version, check which source branch you opened before building.

4. Build the executable. Both the output directory and the name are literal arguments, so this also works from a new terminal opened in the repository:

   ```sh
   .venv-qt/bin/python scripts/build.py --onefile \
     --dist-dir dist/v1.3.1-linux \
     --name TMCalculator-v1.3.1-linux-x86_64
   ```

5. Verify the result inside your Mint desktop session:

   ```sh
   file dist/v1.3.1-linux/TMCalculator-v1.3.1-linux-x86_64
   ./dist/v1.3.1-linux/TMCalculator-v1.3.1-linux-x86_64 --version &&
   ./dist/v1.3.1-linux/TMCalculator-v1.3.1-linux-x86_64 --self-test &&
   ./dist/v1.3.1-linux/TMCalculator-v1.3.1-linux-x86_64 --smoke-gui
   ```

   `file` should identify a 64-bit x86-64 ELF executable. The version command prints `TMCalculator 1.3.1`; the self-test and GUI smoke test exit silently on success. Run the same path with no flags to open the app. Distribute just the executable, without `.venv-qt` or any build folder. The destination system still needs the Qt runtime libraries described above.

**Common build errors**

- `No module named PyInstaller`: use `.venv-qt/bin/python`, not `/usr/bin/python3`. Rerun step 3 if PyInstaller is missing from that environment.
- `FileExistsError` ending in `build/onefile/.spec`: check that `--name` is not empty. Rerun step 4 with the literal name; the previous `.spec` file does not need to be deleted.
- Qt cannot load `xcb` or connect to the display: check the runtime packages and run the GUI check from the Mint desktop, not from a text console or a headless SSH session.

### Folder builds and macOS

For a folder build (or a macOS app bundle), run `python scripts/build.py`. By default it writes to `dist/`; for Windows and Linux distribute the whole folder, including `_internal`. Use `--dist-dir` to keep different builds separate. Linux binaries depend on system libraries such as glibc; build on the oldest Linux distribution you intend to support. The macOS bundle is not signed with Developer ID or notarized.

## Run checks

```sh
python main.py --self-test
python main.py --smoke-gui
python -m unittest discover -s tests -v
```

`--self-test` checks the bundled parameters and finite Tm output. `--smoke-gui` exercises the result panel, language and theme switching, batch import and export, model parameters, and the validation report. Tests use synthetic inputs. To run the CLI integration tests against a packaged executable, set `TM_CALCULATOR_EXE` to its full path before running unittest. To compare against the original model, set `TM_LEGACY_PY` to the original `tm_calculator_gui.py`, with both original parameter files next to it.
