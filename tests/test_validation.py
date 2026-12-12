"""Tests for fixed-profile validation and backward compatibility."""
from dataclasses import asdict
import csv
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from openpyxl import load_workbook

from test_cli import COMMAND
from tmcalc.calculation import EXAMPLE, bundled_parameters
from tmcalc.profiles import ProfileError, load_profile
from tmcalc.validation import metrics


class ValidationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.profile = self.folder / "test-profile.csv"
        _, params = bundled_parameters()
        self.params = asdict(params)
        self.write_profile(list(self.params.items()))

    def write_profile(self, rows):
        with self.profile.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([("Parameter", "Value"), *rows])

    def measured(self, *, include_ct=True, invalid=False):
        path = self.folder / "test measurements.csv"
        columns = ["name", "sequence", "CT_M", "Na_M", "Mg_M", "Tm_exp"]
        rows = [["=1+1", EXAMPLE, 1e-6, .05, .002, 52.0],
                ["sample B", EXAMPLE, 1e-6, .1, .003, "nan" if invalid else 55.0]]
        if not include_ct:
            columns.pop(2)
            for row in rows:
                row.pop(2)
        with path.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([columns, *rows])
        return path

    def run_cli(self, *args, command=COMMAND):
        return subprocess.run([*command, *map(str, args)], cwd=self.folder, capture_output=True,
                              encoding="utf-8", timeout=45)

    def test_profiles_are_strict(self):
        self.assertEqual(asdict(load_profile(self.profile)), self.params)
        dat = self.profile.with_suffix(".dat")
        _, params = bundled_parameters()
        params.save_to_file(dat)
        self.assertEqual(asdict(load_profile(dat)), self.params)
        original = list(self.params.items())
        for rows in (original[:-1], original + [original[0]], original + [("unknown", 1)],
                     [("dkNa0", float("nan")), *original[1:]]):
            with self.subTest(rows=len(rows)):
                self.write_profile(rows)
                with self.assertRaises(ProfileError):
                    load_profile(self.profile)

    def test_metrics_constant_series(self):
        s = metrics([50, 50], [49, 51])
        self.assertEqual((s.rmse_c, s.mae_c, s.bias_c, s.r2), (1, 1, 0, None))

    def test_report_with_profile_quiet_and_no_implicit_replacement(self):
        src = self.measured()
        run = self.run_cli("validate", src, "--profile", self.profile)
        self.assertEqual((run.returncode, run.stdout, run.stderr), (0, "", ""))
        out = src.with_name(src.stem + "-validation.xlsx")
        book = load_workbook(out)
        try:
            self.assertEqual(book.sheetnames, ["Metrics", "Results"])
            self.assertEqual(book["Metrics"]["C2"].value, book["Metrics"]["C3"].value)
            self.assertEqual(book["Results"]["B2"].data_type, "s")
            self.assertEqual(book["Results"]["H2"].value, book["Results"]["J2"].value)
            self.assertEqual(len(book["Metrics"]._charts), 1)
        finally:
            book.close()
        before = out.read_bytes()
        run = self.run_cli("validate", src)
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertEqual(out.read_bytes(), before)

    def test_validation_accepts_xlsx(self):
        from openpyxl import Workbook
        sheet = self.folder / "measurements.xlsx"
        book = Workbook()
        book.active.append(["sequence", "CT_M", "Na_M", "Mg_M", "Tm_exp_C"])
        book.active.append([EXAMPLE, 1e-6, .05, .002, 51.0])
        book.save(sheet)
        run = self.run_cli("validate", sheet, "--verbose")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("Rows: 1", run.stdout)
        self.assertTrue(sheet.with_name("measurements-validation.xlsx").exists())

    def test_measurement_errors_leave_no_report(self):
        for settings, diagnostic in (({"include_ct": False}, "CT_M"), ({"invalid": True}, "File row 3")):
            src = self.measured(**settings)
            run = self.run_cli("validate", src)
            self.assertEqual(run.returncode, 3, run.stderr)
            self.assertIn(diagnostic, run.stderr)
            self.assertFalse(src.with_name(src.stem + "-validation.xlsx").exists())

    @unittest.skipUnless(os.getenv("TM_REFERENCE_EXE"), "Version 1.2.0 executable not supplied")
    def test_batch_output_matches_1_2_0(self):
        old = [str(Path(os.environ["TM_REFERENCE_EXE"]).resolve())]
        src = self.measured()
        cols = [["name", "sequence", "CT_M", "Na_M", "Mg_M", "Tm_exp"],
                ["batch", EXAMPLE, 1e-6, .05, .002, 52]]
        from openpyxl import Workbook
        xlsx = src.with_suffix(".xlsx")
        book = Workbook()
        for row in cols:
            book.active.append(row)
        book.save(xlsx)
        for path in (src, xlsx):
            out_old = self.folder / ("old" + path.suffix)
            out_new = self.folder / ("new" + path.suffix)
            before = self.run_cli(path, "-o", out_old, command=old)
            after = self.run_cli(path, "-o", out_new)
            self.assertEqual((before.returncode, before.stdout, before.stderr), (0, "", ""))
            self.assertEqual((after.returncode, after.stdout, after.stderr), (0, "", ""))
            if path.suffix == ".csv":
                self.assertEqual(out_old.read_bytes(), out_new.read_bytes())
            else:
                def contents(path):
                    wb = load_workbook(path, read_only=True)
                    try:
                        return list(wb.active.values)
                    finally:
                        wb.close()
                self.assertEqual(contents(out_old), contents(out_new))
