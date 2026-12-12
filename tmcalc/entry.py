"""Dispatch CLI runs before importing Tkinter."""
import math
import sys

from .calculation import EXAMPLE, bundled_parameters, evaluate


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args == ["--smoke-gui"]:
        from .gui import main as start_gui

        return start_gui(smoke=bool(args))
    if args == ["--self-test"]:
        nn, salt = bundled_parameters()
        result = evaluate("smoke", EXAMPLE, "1e-6", "0.05", "0.002", nn, salt)
        return 0 if math.isfinite(result.Tm_std) and math.isfinite(result.Tm_salt) else 1
    if args[0] == "validate":
        from .validation_cli import run
        return run(args[1:])
    from .cli import run

    return run(args)
