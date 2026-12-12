"""Shared evaluation for the graphical and command-line entry points."""
import math
from pathlib import Path

from .model import NNParam, SaltParams, calculate_duplex, validate_sequence

DATA = Path(__file__).resolve().parent / "data"
EXAMPLE = "ATCGATCGATCG"


class InputError(ValueError):
    pass


def bundled_parameters():
    return (NNParam.from_file(DATA / "thermodynamic parameters.dat"),
            SaltParams.from_file(DATA / "optimized_parameters.dat"))


def evaluate(name, sequence, ct, na, mg, nn, salt):
    seq, error = validate_sequence("" if sequence is None else str(sequence))
    if error:
        raise InputError(error)
    try:
        ct, na, mg = (float(str(x).strip().replace(",", ".")) for x in (ct, na, mg))
    except (ValueError, TypeError):
        raise InputError("bad_number") from None
    if not all(map(math.isfinite, (ct, na, mg))) or ct <= 0 or na < 0 or mg < 0:
        raise InputError("bad_range")
    return calculate_duplex(name, seq, ct, na, mg, nn, salt)


def evaluate_batch(source, nn, salt, *, require_finite=False):
    results, errors = [], []
    for line, row in source.rows:
        try:
            name = row["name"] if row["name"] is not None else f"seq_{line}"
            result = evaluate(str(name), row["sequence"], row["CT_M"],
                              row["Na_M"], row["Mg_M"], nn, salt)
            if require_finite and any(not math.isfinite(value) for value in vars(result).values()
                                      if isinstance(value, float)):
                raise InputError("undefined_result")
            results.append(result)
        except (ValueError, ArithmeticError) as exc:
            errors.append((line, exc.with_traceback(None)))
    return results, errors
