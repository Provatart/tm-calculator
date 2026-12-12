"""Command line for fixed-model validation reports."""
import argparse
import csv
from pathlib import Path
from zipfile import BadZipFile

from . import batch
from .cli import _fail, _prepare_streams, EXIT_DATA, EXIT_IO, EXIT_USAGE
from .validation import validate, write_report, ValidationError


def run(argv):
    _prepare_streams()
    parser = argparse.ArgumentParser(prog="TMCalculator validate", allow_abbrev=False,
        description="Compare fixed-model predictions with measured Tm and write an XLSX report.")
    parser.add_argument("input", type=Path, help="CSV or XLSX with measured Tm and CT")
    parser.add_argument("-o", "--output", metavar="PATH", type=Path,
                        help="XLSX report path (default: INPUT-stem-validation.xlsx next to input)")
    parser.add_argument("--profile", metavar="PATH", type=Path,
                        help="also evaluate this complete CSV or DAT salt profile")
    parser.add_argument("--overwrite", action="store_true", help="replace an existing report on success")
    parser.add_argument("-v", "--verbose", action="store_true", help="print a single line with summary metrics")
    opts = parser.parse_args(argv)
    source = opts.input
    if source.suffix.lower() not in (".csv", ".xlsx"):
        return _fail(EXIT_USAGE, "validation input must be a .csv or .xlsx file.")
    dest = opts.output or source.with_name(f"{source.stem}-validation.xlsx")
    if dest.suffix.lower() != ".xlsx":
        return _fail(EXIT_USAGE, "validation output must use the .xlsx extension.")
    try:
        report = validate(source, opts.profile)
        write_report(report, source, dest, profile_path=opts.profile, overwrite=opts.overwrite)
    except FileExistsError:
        return _fail(EXIT_IO, f"output already exists: {dest} (use --overwrite to replace it).")
    except batch.BatchInputError as exc:
        detail = ", ".join(exc.args[1]) if exc.args[0] == "missing_columns" else exc.args[0]
        return _fail(EXIT_DATA, f"invalid validation input: {detail}")
    except (ValidationError, ValueError, ArithmeticError, csv.Error, BadZipFile) as exc:
        return _fail(EXIT_DATA, exc)
    except (OSError, ImportError) as exc:
        return _fail(EXIT_IO, exc)
    if opts.verbose:
        baseline = report.metrics[0]
        extra = f" | Profile RMSE: {report.metrics[1].rmse_c:.4f} C" if report.profile_name else ""
        print(f"Rows: {baseline.n} | Bundled RMSE: {baseline.rmse_c:.4f} C{extra} | Output: {dest}")
    return 0
