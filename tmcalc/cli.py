"""Strict file-to-file interface for automation."""
import argparse
import csv
import os
from pathlib import Path
import sys
import tempfile
from zipfile import BadZipFile

from . import __version__, batch
from .calculation import InputError, bundled_parameters, evaluate_batch
from .i18n import STRINGS, tr

INPUT_SUFFIXES = {".csv", ".xlsx"}
EXIT_IO = 1
EXIT_USAGE = 2
EXIT_DATA = 3


def _one_line(message):
    return " ".join(str(message).split())[:300]


def _fail(code, message):
    print(f"TMCalculator: {_one_line(message)}", file=sys.stderr)
    return code


def _row_error(exc):
    if isinstance(exc, InputError) and exc.args[0] in STRINGS:
        return tr("en", exc.args[0])
    return _one_line(exc)


def _atomic_write(results, dest, kind, overwrite):
    # An adjacent temp file keeps publishing on a single filesystem.
    with tempfile.NamedTemporaryFile(dir=dest.parent, prefix=".tmcalc-",
                                     suffix=dest.suffix.lower(), delete=False) as handle:
        tmp = Path(handle.name)
    try:
        if kind == ".csv":
            batch.write_batch_csv(results, tmp, "en")
        else:
            batch.write_batch_xlsx(results, tmp, "en")
        if overwrite:
            os.replace(tmp, dest)
        elif os.name == "nt":
            os.rename(tmp, dest)  # On Windows, this fails if the destination exists.
        else:
            os.link(tmp, dest)  # Atomic no-clobber publication on POSIX.
    finally:
        tmp.unlink(missing_ok=True)


def run(argv):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and not stream.isatty():
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(
        prog="TMCalculator", allow_abbrev=False,
        description="Calculate a CSV or XLSX file without opening the GUI.",
        epilog="Run without arguments to open the GUI.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("input", type=Path, help="path to a CSV or XLSX input file")
    parser.add_argument("-o", "--output", type=Path, metavar="PATH",
                        help="output path with the same extension as input (default: INPUT-stem-out.ext)")
    parser.add_argument("--overwrite", action="store_true", help="permit replacing an existing output file")
    parser.add_argument("-v", "--verbose", action="store_true", help="print one summary line on success")
    opts = parser.parse_args(argv)
    source = opts.input
    kind = source.suffix.lower()
    if kind not in INPUT_SUFFIXES:
        return _fail(EXIT_USAGE, "input must be a .csv or .xlsx file.")
    dest = opts.output if opts.output is not None else source.with_name(f"{source.stem}-out{source.suffix}")
    if dest.suffix.lower() != kind:
        return _fail(EXIT_USAGE, f"output must use the {kind} extension.")
    try:
        if source.resolve() == dest.resolve() or (source.exists() and dest.exists() and source.samefile(dest)):
            return _fail(EXIT_USAGE, "output must not be the input file.")
        if os.path.lexists(dest) and not opts.overwrite:
            return _fail(EXIT_IO, f"output already exists: {dest} (use --overwrite to replace it).")
        data = batch.load_batch(source)
        if not data.rows:
            return _fail(EXIT_DATA, "no input rows found.")
        nn, salt = bundled_parameters()
        results, errors = evaluate_batch(data, nn, salt, require_finite=True)
        if errors:
            line, exc = errors[0]
            return _fail(EXIT_DATA, f"file row {line}: {_row_error(exc)} "
                         f"({len(errors)} invalid row(s); no output written).")
        _atomic_write(results, dest, kind, opts.overwrite)
    except batch.BatchInputError as exc:
        if exc.args[0] == "missing_columns":
            return _fail(EXIT_DATA, f"missing columns: {', '.join(exc.args[1])}.")
        return _fail(EXIT_DATA, tr("en", exc.args[0]))
    except (ValueError, csv.Error, BadZipFile) as exc:
        return _fail(EXIT_DATA, f"invalid data: {exc}")
    except FileExistsError:
        return _fail(EXIT_IO, f"output already exists: {dest} (use --overwrite to replace it).")
    except (OSError, ImportError) as exc:
        return _fail(EXIT_IO, exc)
    except Exception as exc:
        return _fail(EXIT_IO, f"{type(exc).__name__}: {exc}")

    if opts.verbose:
        print(f"Calculated: {len(results)} | Skipped: {data.skipped} | Output: {dest}")
    return 0
