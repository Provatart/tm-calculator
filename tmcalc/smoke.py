"""Exercise every Qt workspace with synthetic input through the real entry point."""
import csv
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QFileDialog
from openpyxl import load_workbook

from .calculation import EXAMPLE


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerows(rows)


def finish(working):
    deadline = time.monotonic() + 15
    while working() and time.monotonic() < deadline:
        QApplication.processEvents()
        time.sleep(0.015)
    assert not working(), "GUI background job timed out"


def smoke_gui(app):
    QApplication.processEvents()
    assert app.tabs.count() == 3
    first = app.result
    assert app.temperatures[0].text() == app.temperature(first.Tm_std)
    assert app.temperatures[1].text() == app.temperature(first.Tm_salt)
    assert app.metric_cells[-1][0].text() == f"{first.KS_ref:.6e}"
    assert app.metric_cells[-1][1].text() == f"{first.KS_cond:.6e}"
    app.copy()
    assert EXAMPLE in QApplication.clipboard().text()
    app.resize(app.minimumSize())
    inputs = [x.text() for x in app.inputs]
    app.toggle_language()
    assert app.tabs.tabText(0) == "Single calculation"
    assert "Length:" in app.details_text(first)
    assert [x.text() for x in app.inputs] == inputs
    css = QApplication.instance().styleSheet()
    app.toggle_theme()
    assert css != QApplication.instance().styleSheet()
    app.toggle_theme()
    assert css == QApplication.instance().styleSheet()
    app.clear()
    assert not app.copy_button.isEnabled()
    app.calc_single()
    assert app.result.Tm_std == first.Tm_std
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        src = folder / "input.csv"
        write_csv(src, [
            ["name", "sequence", "CT_M", "Na_M", "Mg_M"],
            ["ok", EXAMPLE, 1e-6, 0.05, 0.002],
            ["", "", 1e-6, 0.05, 0.002],
            ["", "", "", "", ""],
            ["missing", "", 1e-6, 0.05, 0.002],
        ])
        app.tabs.setCurrentIndex(1)
        with patch.object(QFileDialog, "getOpenFileName", return_value=(str(src), "")):
            app.open_button.click()
        finish(lambda: app.busy)
        assert app.table_model.rowCount() == 1
        assert app.batch_summary.text() == "Calculated: 1   |   Errors: 1   |   Skipped: 2"
        assert "File row 5: Sequence is missing." in app.logbox.toPlainText()
        assert app.table_model.headerData(0, Qt.Horizontal) == "Name"
        app.toggle_language()
        assert app.table_model.headerData(0, Qt.Horizontal) == "Имя"
        assert "Пропущено: 2" in app.batch_summary.text()
        assert "Строка файла 5:" in app.logbox.toPlainText()
        for ext in ("csv", "xlsx", "dat"):
            target = folder / f"result.{ext}"
            with patch.object(app, "save_path", return_value=target):
                app.export(ext)
            assert target.stat().st_size > 0
        for ext in ("csv", "xlsx"):
            target = folder / f"template.{ext}"
            with patch.object(app, "save_path", return_value=target):
                app.template()
            assert target.stat().st_size > 0
        nn, salt = folder / "nn.dat", folder / "profile.dat"
        app.nn.save_to_file(nn)
        app.salt.save_to_file(salt)
        app.load_parameter(nn, True)
        app.load_parameter(salt, False)
        assert app.salt_name == "profile.dat"
        assert app.table_model.rowCount() == 0
        app.calc_batch()
        finish(lambda: app.busy)
        assert app.table_model.rowCount() == 1

        source, report = folder / "measurements.csv", folder / "report.xlsx"
        write_csv(source, [
            ["name", "sequence", "CT_M", "Na_M", "Mg_M", "Tm_exp"],
            ["test", EXAMPLE, 1e-6, 0.05, 0.002, 50.0],
        ])
        app.tabs.setCurrentIndex(2)
        app.measurements.setText(str(source))
        app.compare_profile.setText(str(salt))
        with patch.object(app, "save_path", return_value=report):
            app.validation_button.click()
        finish(lambda: app.validation_busy)
        assert len(app.validation_result.metrics) == 2
        assert "Строк: 1" in app.validation_summary.text()
        book = load_workbook(report)
        try:
            assert book.sheetnames[:2] == ["Metrics", "Results"]
        finally:
            book.close()
        app.toggle_language()
        assert "Rows: 1" in app.validation_summary.text()
