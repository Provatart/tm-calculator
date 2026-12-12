"""Evaluate fixed models against measured Tm; no fitting or parameter changes."""
from dataclasses import asdict, dataclass
import math
from pathlib import Path

from . import batch
from .calculation import bundled_parameters, evaluate, InputError
from .files import publish_file
from .i18n import STRINGS, tr
from .profiles import load_profile


class ValidationError(ValueError):
    pass


@dataclass
class Statistics:
    n: int
    rmse_c: float
    mae_c: float
    bias_c: float
    r2: float | None


@dataclass
class ValidationReport:
    input_name: str
    profile_name: str | None
    rows: list
    metrics: list
    skipped: int


def metrics(observed, predicted):
    n = len(observed)
    error = [p - o for o, p in zip(observed, predicted)]
    mse = math.fsum(x * x for x in error) / n
    mean = math.fsum(observed) / n
    sst = math.fsum((x - mean) ** 2 for x in observed)
    return Statistics(n, math.sqrt(mse), math.fsum(map(abs, error)) / n,
                      math.fsum(error) / n, None if sst == 0 else 1 - n * mse / sst)


def validate(source_path, profile_path=None):
    source = Path(source_path)
    if source.suffix.lower() not in (".csv", ".xlsx"):
        raise ValidationError("Validation input must be .csv or .xlsx.")
    profile = load_profile(profile_path) if profile_path else None
    dataset = batch.load_batch(source, with_measurements=True)
    if not dataset.rows:
        raise ValidationError("No measurement rows found.")
    nn, bundled = bundled_parameters()
    alternatives = (bundled, profile) if profile is not None else (bundled,)
    rows, observed, predicted = [], [], [[] for _ in alternatives]
    for line, row in dataset.rows:
        try:
            raw = row["Tm_exp"]
            if raw is None:
                raise ValueError("measured Tm (Tm_exp) is required.")
            measured = float(str(raw).strip().replace(",", "."))
            if not math.isfinite(measured):
                raise ValueError("measured Tm (Tm_exp) must be finite.")
            name = str(row["name"]) if row["name"] is not None else f"seq_{line}"
            outputs = [evaluate(name, row["sequence"], row["CT_M"], row["Na_M"], row["Mg_M"], nn, params)
                       for params in alternatives]
            values = [r.Tm_salt for r in outputs]
            if not all(map(math.isfinite, values)):
                raise ValueError("non-finite prediction.")
            if not all(math.isfinite((value - measured) ** 2) for value in values):
                raise ValueError("temperature error is out of range.")
        except (ValueError, ArithmeticError) as exc:
            msg = tr("en", exc.args[0]) if isinstance(exc, InputError) and exc.args[0] in STRINGS else str(exc)
            raise ValidationError(f"File row {line}: {msg}") from None
        r = outputs[0]
        rows.append([line, name, r.sequence, r.CT, r.Na, r.Mg, measured,
                     *[x for value in values for x in (value, value - measured)]])
        observed.append(measured)
        for vector, value in zip(predicted, values):
            vector.append(value)
    stats = [metrics(observed, vector) for vector in predicted]
    for stat in stats:
        if any(not math.isfinite(x) for x in asdict(stat).values() if x is not None):
            raise ValidationError("Validation statistics are not finite.")
    return ValidationReport(source.name, Path(profile_path).name if profile_path else None,
                            rows, stats, dataset.skipped)


def write_report(report, source, dest, *, profile_path=None, overwrite=False):
    from openpyxl import Workbook
    from openpyxl.chart import Reference, ScatterChart, Series
    from openpyxl.styles import Font

    dest = Path(dest)
    if dest.suffix.lower() != ".xlsx":
        raise ValidationError("Validation report must have an .xlsx extension.")
    for original in (source, profile_path):
        if original is not None:
            original = Path(original)
            if dest.resolve() == original.resolve() or (dest.exists() and original.samefile(dest)):
                raise ValidationError("Report path cannot overwrite an input or profile.")

    def write(tmp):
        book = Workbook()
        summary = book.active
        summary.title = "Metrics"
        summary.append(["Model", "n", "RMSE_C", "MAE_C", "Bias_C", "R2"])
        labels = ["Bundled"] + (["Imported profile"] if report.profile_name else [])
        for label, stats in zip(labels, report.metrics):
            summary.append([label, *asdict(stats).values()])
        summary.append([])
        summary.append(["Input file", report.input_name])
        summary.cell(summary.max_row, 2).data_type = "s"
        if report.profile_name:
            summary.append(["Profile file", report.profile_name])
            summary.cell(summary.max_row, 2).data_type = "s"
        summary.append(["Skipped rows", report.skipped])
        summary.append(["Residual", "Tm calculated minus Tm measured"])
        summary.freeze_panes = "B2"
        results = book.create_sheet("Results")
        headers = ["file_row", "name", "sequence", "CT_M", "Na_M", "Mg_M", "Tm_exp_C",
                   "Tm_bundled_C", "error_bundled_C"]
        if report.profile_name:
            headers.extend(["Tm_profile_C", "error_profile_C"])
        results.append(headers)
        for row in report.rows:
            results.append(row)
            for col in (2, 3):
                results.cell(results.max_row, col).data_type = "s"
        results.freeze_panes = "D2"
        results.auto_filter.ref = results.dimensions
        for sheet in (summary, results):
            for col in sheet.columns:
                sheet.column_dimensions[col[0].column_letter].width = max(12, min(48, len(str(col[0].value)) + 4))
            for cell in sheet[1]:
                cell.font = Font(bold=True)
        chart = ScatterChart()
        chart.title = "Calculated vs measured Tm"
        chart.x_axis.title, chart.y_axis.title = "Measured Tm (°C)", "Calculated Tm (°C)"
        x = Reference(results, min_col=7, min_row=2, max_row=results.max_row)
        for label, col, color in zip(labels, (8, 10), ("2757AD", "A44919")):
            series = Series(Reference(results, min_col=col, min_row=2, max_row=results.max_row), x, title=label)
            series.marker.symbol, series.marker.size = "circle", 5
            series.marker.graphicalProperties.solidFill = color
            series.marker.graphicalProperties.line.solidFill = color
            series.graphicalProperties.line.noFill = True
            chart.series.append(series)
        summary.add_chart(chart, "H2")
        book.save(tmp)

    publish_file(dest, write, overwrite=overwrite)
