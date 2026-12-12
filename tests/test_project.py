import csv
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import unittest

from tmcalc import batch
from tmcalc.gui import bundled_parameters, evaluate

EXAMPLE = "ATCGATCGATCG"
SYNTHETIC_CASES = [
    (EXAMPLE, 1e-6, 0.05, 0.002),
    ("AT", 1e-6, 1.0, 0.0),
    ("AAAAACCCCC", 2e-6, 0.1, 0.0),
    ("GCGCATGCGC", 3e-6, 0.0, 0.005),
]

class CalculatorTests(unittest.TestCase):
    def setUp(self):
        self.nn, self.sp = bundled_parameters()

    def result(self, sequence=EXAMPLE, ct=1e-6, na=0.05, mg=0.002):
        return evaluate("example", sequence, ct, na, mg, self.nn, self.sp)

    def test_reference_and_normalization(self):
        r = self.result(EXAMPLE.lower(), "1e-6", "1,0", "0")
        self.assertEqual(r.sequence, EXAMPLE)
        self.assertEqual(r.KS_ref, r.KS_cond)
        self.assertAlmostEqual(r.Tm_std, r.Tm_salt)
        self.assertEqual(r.length, len(EXAMPLE))

    def test_invalid_inputs(self):
        for sequence, ct, na, mg in (
            ("AX", 1e-6, 0.05, 0.002),
            (EXAMPLE, "NaN", 0.05, 0.002),
            (EXAMPLE, 1e-6, -1, 0.0),
            (EXAMPLE, 0, 0.05, 0.002),
        ):
            with self.subTest(sequence=sequence, ct=ct, na=na):
                with self.assertRaises(ValueError):
                    self.result(sequence, ct, na, mg)

    def test_csv_and_dat(self):
        r = self.result()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            inp = tmp / "input.csv"
            inp.write_text(f"ID,SEQ,CT,Na,Mg\nx,{EXAMPLE},1e-6,0.05,0.002\n", encoding="utf-8")
            self.assertEqual(batch.read_batch(inp)[0]["sequence"], EXAMPLE)
            out = tmp / "result.csv"
            batch.write_batch_csv([r], out)
            with out.open(encoding="utf-8", newline="") as f:
                row = next(csv.DictReader(f))
            self.assertEqual(list(row), batch.result_columns())
            self.assertAlmostEqual(float(row["Tm_C_salt"]), r.Tm_salt, places=4)
            dat = tmp / "result.dat"
            batch.write_batch_dat([r], dat)
            self.assertIn(EXAMPLE, dat.read_text(encoding="utf-8"))

    @unittest.skipUnless(importlib.util.find_spec("pandas") and importlib.util.find_spec("openpyxl"), "Excel dependencies not installed")
    def test_xlsx(self):
        from openpyxl import Workbook, load_workbook

        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "in.xlsx"
            wb = Workbook()
            wb.active.append(batch.BATCH_COLUMNS)
            wb.active.append(["example", EXAMPLE, 1e-6, 0.05, 0.002])
            wb.save(src)
            self.assertEqual(batch.read_batch(src)[0]["sequence"], EXAMPLE)
            dst = Path(tmp) / "out.xlsx"
            batch.write_batch_xlsx([self.result()], dst)
            out = load_workbook(dst, read_only=True)
            try:
                self.assertEqual(next(out.active.values), tuple(batch.result_columns()))
            finally:
                out.close()

    def test_blank_and_prefilled_rows_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "input.csv"
            with p.open("w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(batch.BATCH_COLUMNS)
                w.writerow(["first", EXAMPLE, 1e-6, 0.05, 0.002])
                w.writerow([])
                w.writerow(["named,\nwrapped", "", 1e-6, 0.05, 0.002])
                w.writerow(["without sequence", "", 1e-6, 0.05, 0.002])
                w.writerows([[" ", "", 1e-6, 0.05, 0.002]] * 1516)
            src = batch.load_batch(p)
            self.assertEqual(src.skipped, 1517)
            self.assertEqual([line for line, _ in src.rows], [2, 4, 6])
            self.assertIsNone(src.rows[-1][1]["sequence"])

    def test_localized_exports_and_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.result()
            for ext in ("csv", "xlsx", "dat"):
                path = Path(tmp) / f"export.{ext}"
                getattr(batch, f"write_batch_{ext}")([r], path, "ru")
                if ext == "dat":
                    doc = path.read_text(encoding="utf-8")
                    self.assertIn("Результаты расчёта Tm", doc)
                    self.assertIn("Самокомплементарная", doc)
                else:
                    read = batch.read_batch(path)
                    self.assertEqual(read[0]["sequence"], EXAMPLE)
                    self.assertAlmostEqual(float(read[0]["Mg_M"]), r.Mg)
            path = Path(tmp) / "export.csv"
            with path.open(encoding="utf-8-sig", newline="") as f:
                row = next(csv.DictReader(f))
            self.assertEqual(row["Самокомплементарная"], "да" if r.is_self_comp else "нет")
            self.assertAlmostEqual(float(row["Tm с солями, °C"]), r.Tm_salt, places=4)

    def test_prefilled_blank_rows_xlsx(self):
        from openpyxl import Workbook

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "padded.xlsx"
            wb = Workbook()
            wb.active.append(batch.BATCH_COLUMNS)
            for i in range(822):
                wb.active.append([f"test_{i}", EXAMPLE, 1e-6, 0.05, 0.002])
            for _ in range(1516):
                wb.active.append(["", "   ", 1e-6, 0.05, 0.002])
            wb.active.append(["needs a sequence", None, 1e-6, 0.05, 0.002])
            wb.save(p)
            src = batch.load_batch(p)
            self.assertEqual(src.skipped, 1516)
            self.assertEqual(len(src.rows), 823)
            self.assertEqual(src.rows[-1][0], 2340)
            self.assertIsNone(src.rows[-1][1]["sequence"])

    @unittest.skipUnless(os.getenv("TM_LEGACY_PY"), "Original source path not supplied")
    def test_matches_original(self):
        path = Path(os.environ["TM_LEGACY_PY"])
        spec = importlib.util.spec_from_file_location("tm_legacy_reference", path)
        original = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = original
        spec.loader.exec_module(original)
        nn = original.NNParam.from_file(path.with_name("thermodynamic parameters.dat"))
        sp = original.SaltParams.from_file(path.with_name("optimized_parameters.dat"))
        for seq, ct, na, mg in SYNTHETIC_CASES:
            with self.subTest(seq=seq, na=na, mg=mg):
                expected = original.calculate_duplex("example", seq, ct, na, mg, nn, sp)
                self.assertEqual(vars(expected), vars(self.result(seq, ct, na, mg)))