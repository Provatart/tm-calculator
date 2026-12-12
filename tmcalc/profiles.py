"""Strict import of named, complete salt-parameter profiles."""
import csv
from dataclasses import fields
import math
from pathlib import Path

from .model import SaltParams

KEYS = tuple(f.name for f in fields(SaltParams))
KNOWN = {key.casefold(): key for key in KEYS}
OCCUPANCY = {"dkNa0", "dkMg0", "dnNa0", "dnMg0"}
ASSOCIATION = {"KNa_ss", "KMg_ss", "KNa_ds", "KMg_ds"}


class ProfileError(ValueError):
    pass


def load_profile(path):
    path = Path(path)
    with path.open(encoding="utf-8-sig", newline="") as file:
        if path.suffix.lower() == ".csv":
            reader = csv.reader(file, strict=True)
            header = next(reader, [])
            if [s.strip().casefold() for s in header] != ["parameter", "value"]:
                raise ProfileError("CSV profile must start with Parameter,Value.")
            rows = [(reader.line_num, row) for row in reader if any(s.strip() for s in row)]
        elif path.suffix.lower() == ".dat":
            rows = []
            for i, line in enumerate(file, 1):
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                pair = line.split("=", 1)
                if [s.strip().casefold() for s in pair] == ["parameter", "value"] and not rows:
                    continue
                rows.append((i, pair))
        else:
            raise ProfileError("Profile must be .csv or .dat.")
    values = {}
    for line, row in rows:
        if len(row) != 2:
            raise ProfileError(f"Profile row {line}: expected one parameter and one value.")
        raw_key, raw_value = (s.strip() for s in row)
        key = KNOWN.get(raw_key.casefold())
        if key is None:
            raise ProfileError(f"Profile row {line}: unknown parameter {raw_key}.")
        if key in values:
            raise ProfileError(f"Profile row {line}: duplicate parameter {key}.")
        try:
            value = float(raw_value)
        except ValueError:
            raise ProfileError(f"Profile row {line}: {key} must be numeric.") from None
        if not math.isfinite(value):
            raise ProfileError(f"Profile row {line}: {key} must be finite.")
        if key in OCCUPANCY and value < 0.01:
            raise ProfileError(f"Profile row {line}: {key} must be ≥ 0.01.")
        if key in ASSOCIATION and value < 0:
            raise ProfileError(f"Profile row {line}: {key} cannot be negative.")
        values[key] = value
    missing = [key for key in KEYS if key not in values]
    if missing:
        raise ProfileError("Missing profile parameters: " + ", ".join(missing))
    return SaltParams(**values)
