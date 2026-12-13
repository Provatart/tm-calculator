"""Exercise the CLI through either main.py or a packaged executable."""
import csv
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from openpyxl import Workbook, load_workbook

from tmcalc.batch import BATCH_COLUMNS, result_columns
from tmcalc.calculation import EXAMPLE, bundled_parameters, evaluate

ROOT = Path(__file__).resolve().parents[1]
EXE = os.environ.get("TM_CALCULATOR_EXE")
COMMAND = [str(Path(EXE).resolve())] if EXE else [sys.executable, str(ROOT / "main.py")]


class CliTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.input_dir = self.root / "in files"
        self.input_dir.mkdir()

    def run_cli(self, *args):
        return subprocess.run([*COMMAND, *map(str, args)], cwd=self.root,
                              encoding="utf-8", capture_output=True, timeout=45)

    def write_csv(self, *rows):
        path = self.input_dir / "input test.csv"
        with path.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([BATCH_COLUMNS, *rows])
        return path

    def test_no_args_dispatches_to_gui(self):
        from tmcalc.entry import main

        with patch("tmcalc.gui.main", return_value=0) as start:
            self.assertEqual(main([]), 0)
            start.assert_called_once_with(smoke=False)

    def test_help_and_version(self):
        help_run = self.run_cli("--help")
        self.assertEqual(help_run.returncode, 0, help_run.stderr)
        for flag in ("--output", "--overwrite", "--verbose", "--version"):
            self.assertIn(flag, help_run.stdout)
        version = self.run_cli("--version")
        self.assertEqual(version.returncode, 0, version.stderr)
        self.assertEqual(version.stdout.strip(), "TMCalculator 1.3.1")

    def test_csv_quiet_and_output_beside_input(self):
        src = self.write_csv(["example", EXAMPLE, 1e-6, 0.05, 0.002], ["", "", 1e-6, 0.05, 0.002])
        run = self.run_cli(src.relative_to(self.root))
        self.assertEqual((run.returncode, run.stdout, run.stderr), (0, "", ""))
        out = src.with_name("input test-out.csv")
        with out.open(encoding="utf-8", newline="") as f:
            row, = list(csv.DictReader(f))
        self.assertEqual(list(row), result_columns())
        expected = evaluate("example", EXAMPLE, 1e-6, 0.05, 0.002, *bundled_parameters())
        self.assertAlmostEqual(float(row["Tm_C_salt"]), expected.Tm_salt, places=4)
        self.assertFalse(list(self.input_dir.glob(".tmcalc-*")))

    def test_xlsx_quiet_and_output_beside_input(self):
        src = self.input_dir / "Пример.xlsx"
        book = Workbook()
        book.active.append(BATCH_COLUMNS)
        book.active.append(["example", EXAMPLE, 1e-6, 0.05, 0.002])
        book.save(src)
        run = self.run_cli(src)
        self.assertEqual((run.returncode, run.stdout, run.stderr), (0, "", ""))
        out = src.with_name("Пример-out.xlsx")
        book = load_workbook(out, read_only=True)
        try:
            headings, row = list(book.active.values)
            self.assertEqual(headings, tuple(result_columns()))
            self.assertEqual(row[1], EXAMPLE)
        finally:
            book.close()

    def test_overwrite_is_explicit_and_input_is_protected(self):
        src = self.write_csv(["example", EXAMPLE, 1e-6, 0.05, 0.002])
        out = self.root / "next.csv"
        out.write_text("existing", encoding="utf-8")
        run = self.run_cli(src, "-o", out)
        self.assertEqual(run.returncode, 1)
        self.assertIn("already exists", run.stderr)
        self.assertEqual(out.read_text(encoding="utf-8"), "existing")
        run = self.run_cli(src, "--output", out, "--overwrite", "-v")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("Calculated: 1", run.stdout)
        self.assertIn("Tm_C_salt", out.read_text(encoding="utf-8"))
        before = src.read_bytes()
        run = self.run_cli(src, "--output", src, "--overwrite")
        self.assertEqual(run.returncode, 2)
        self.assertEqual(src.read_bytes(), before)

    def test_bad_row_does_not_publish_partial_results(self):
        src = self.write_csv(["ok", EXAMPLE, 1e-6, 0.05, 0.002], ["missing", "", 1e-6, 0.05, 0.002])
        out = self.input_dir / "input test-out.csv"
        run = self.run_cli(src)
        self.assertEqual(run.returncode, 3, run.stderr)
        self.assertEqual(run.stdout, "")
        self.assertIn("file row 3", run.stderr)
        self.assertFalse(out.exists())
        out.write_text("previous successful output", encoding="utf-8")
        run = self.run_cli(src, "--overwrite")
        self.assertEqual(run.returncode, 3, run.stderr)
        self.assertEqual(out.read_text(encoding="utf-8"), "previous successful output")
        self.assertFalse(list(self.input_dir.glob(".tmcalc-*")))
