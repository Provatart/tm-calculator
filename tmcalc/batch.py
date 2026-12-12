"""Input normalization and language-aware result export."""
import csv
from dataclasses import dataclass
from pathlib import Path

from .model import TmResult

BATCH_COLUMNS = ["name", "sequence", "CT_M", "Na_M", "Mg_M"]

# English exports keep the original machine-readable schema.
RU_COLUMNS = {
    "name": "Имя", "sequence": "Последовательность", "length": "Длина, нт",
    "gc": "Доля GC", "is_self_complementary": "Самокомплементарная",
    "CT_M": "CT, моль/л", "Na_M": "Na⁺, моль/л", "Mg_M": "Mg²⁺, моль/л",
    "dH_kcal_mol": "ΔH, ккал/моль",
    "dS_cal_mol_K_std": "ΔS стандарт, кал/(моль·К)",
    "dG37_kcal_mol_std": "ΔG₃₇ стандарт, ккал/моль", "Tm_C_std": "Tm стандарт, °C",
    "dS_cal_mol_K_salt": "ΔS с солями, кал/(моль·К)",
    "dG37_kcal_mol_salt": "ΔG₃₇ с солями, ккал/моль", "Tm_C_salt": "Tm с солями, °C",
    "KS_cond": "KS (условия)", "KS_ref": "KS (стандарт)",
}
EN_HEADINGS = {
    "name": "Name", "sequence": "Sequence", "length": "Length, nt", "gc": "GC fraction",
    "is_self_complementary": "Self-complementary",
    "CT_M": "CT, mol/L", "Na_M": "Na⁺, mol/L", "Mg_M": "Mg²⁺, mol/L",
    "dH_kcal_mol": "ΔH, kcal/mol",
    "dS_cal_mol_K_std": "ΔS reference, cal/(mol·K)",
    "dG37_kcal_mol_std": "ΔG₃₇ reference, kcal/mol", "Tm_C_std": "Tm reference, °C",
    "dS_cal_mol_K_salt": "ΔS salt-adjusted, cal/(mol·K)",
    "dG37_kcal_mol_salt": "ΔG₃₇ salt-adjusted, kcal/mol", "Tm_C_salt": "Tm salt-adjusted, °C",
    "KS_cond": "KS (conditions)", "KS_ref": "KS (reference)",
}

ALIASES = {
    "name": ("name", "id", "label", "oligo"),
    "sequence": ("sequence", "seq", "dna"),
    "CT_M": ("ct_m", "ct", "conc_m", "concentration_m", "oligo_conc_m", "total_conc_m"),
    "Na_M": ("na_m", "na", "sodium_m", "[na+]"),
    "Mg_M": ("mg_m", "mg", "magnesium_m", "[mg2+]"),
}


def column_name(key, language, display=False):
    return RU_COLUMNS[key] if language == "ru" else EN_HEADINGS[key] if display else key


def result_columns():
    return list(RU_COLUMNS)


def result_to_dict(r: TmResult, language="en") -> dict:
    yes, no = ("да", "нет") if language == "ru" else ("yes", "no")
    return {
        "name": r.name, "sequence": r.sequence, "length": r.length,
        "gc": round(r.gc, 4), "is_self_complementary": yes if r.is_self_comp else no,
        "CT_M": r.CT, "Na_M": r.Na, "Mg_M": r.Mg,
        "dH_kcal_mol": round(r.dH_std, 4),
        "dS_cal_mol_K_std": round(r.dS_std, 4),
        "dG37_kcal_mol_std": round(r.dG37_std, 4), "Tm_C_std": round(r.Tm_std, 4),
        "dS_cal_mol_K_salt": round(r.dS_salt, 4),
        "dG37_kcal_mol_salt": round(r.dG37_salt, 4), "Tm_C_salt": round(r.Tm_salt, 4),
        "KS_cond": f"{r.KS_cond:.6e}", "KS_ref": f"{r.KS_ref:.6e}",
    }


class BatchInputError(ValueError):
    """Known import error, localized in the GUI."""


@dataclass(frozen=True)
class BatchInput:
    rows: list[tuple[int, dict]]
    skipped: int


def _label(value):
    return str(value).strip().casefold()


def _aliases(key):
    if key == "Tm_exp":
        return ("tm_exp", "tm_exp_c", "measured_tm_c", "tm эксперимент, °c")
    return (*ALIASES[key], _label(RU_COLUMNS[key]), _label(EN_HEADINGS[key]))


def _blank(value):
    return (value is None or isinstance(value, str) and not value.strip()
            or isinstance(value, float) and value != value)


def _collect(headers, rows, *, with_measurements=False):
    keys = [*BATCH_COLUMNS, "Tm_exp"] if with_measurements else BATCH_COLUMNS
    headers = {_label(value) for value in headers}
    missing = [key for key in keys[1:] if not headers.intersection(_aliases(key))]
    if missing:
        raise BatchInputError("missing_columns", missing)
    out, skipped = [], 0
    for line, row in rows:
        keyed = {_label(k): v for k, v in row.items() if k is not None}
        norm = {}
        for key in keys:
            norm[key] = next((keyed[a] for a in _aliases(key) if not _blank(keyed.get(a))), None)
        if norm["name"] is None and norm["sequence"] is None and not (with_measurements and norm["Tm_exp"] is not None):
            skipped += 1
            continue
        out.append((line, norm))
    return BatchInput(out, skipped)


def load_batch(path, *, with_measurements=False) -> BatchInput:
    p = Path(path)
    suf = p.suffix.lower()
    if suf in (".xlsx", ".xls"):
        import pandas as pd
        df = pd.read_excel(p, keep_default_na=False)
        return _collect(df.columns, enumerate(df.to_dict("records"), 2), with_measurements=with_measurements)
    if suf == ".csv":
        with p.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.reader(f)
            for headers in reader:
                if any(str(cell).strip() for cell in headers):
                    break
            else:
                raise BatchInputError("no_data")
            def rows():
                while True:
                    line = reader.line_num + 1
                    cells = next(reader, None)
                    if cells is None:
                        return
                    yield line, dict(zip(headers, cells))
            return _collect(headers, rows(), with_measurements=with_measurements)
    raise BatchInputError("unsupported", suf)


def read_batch(path) -> list[dict]:
    """Compatibility helper for callers that only need normalized data rows."""
    return [row for _, row in load_batch(path).rows]


def _values(r, language):
    record = result_to_dict(r, language)
    return [record[k] for k in result_columns()]


def _headers(language):
    return [column_name(k, language) for k in result_columns()]


def write_batch_csv(results, path, language="en"):
    with open(path, "w", encoding="utf-8-sig" if language == "ru" else "utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(_headers(language))
        w.writerows(_values(r, language) for r in results)


def write_batch_xlsx(results, path, language="en"):
    import pandas as pd
    pd.DataFrame((_values(r, language) for r in results), columns=_headers(language)).to_excel(path, index=False)


def write_batch_dat(results, path, language="en"):
    with open(path, "w", encoding="utf-8", newline="") as f:
        title = "Результаты расчёта Tm" if language == "ru" else "Tm calculation results"
        f.write("# " + title + "\n")
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        f.write("# ")
        w.writerow(_headers(language))
        w.writerows(_values(r, language) for r in results)
