"""Publish complete output in one operation, without implicit replacement."""
import os
from pathlib import Path
import tempfile


def publish_file(dest, writer, *, overwrite=False):
    dest = Path(dest)
    with tempfile.NamedTemporaryFile(dir=dest.parent, prefix=".tmcalc-",
                                     suffix=dest.suffix.lower(), delete=False) as handle:
        tmp = Path(handle.name)
    try:
        writer(tmp)
        if overwrite:
            os.replace(tmp, dest)
        elif os.name == "nt":
            os.rename(tmp, dest)
        else:
            os.link(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)
