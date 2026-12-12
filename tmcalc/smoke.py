"""Exercise the real GUI entry point using only synthetic batch data."""
import csv
import tempfile
import time
from pathlib import Path

from .gui import EXAMPLE


def smoke_gui(app):
    app.root.update()
    labels = app.result_panel.labels
    assert labels["length"].cget("text") == "Длина"
    assert labels["value_reference"].cget("text") == app.temperature(app.result.Tm_std)
    assert labels["value_adjusted"].cget("text") == app.temperature(app.result.Tm_salt)
    assert labels["ref_ks"].cget("text") == f"{app.result.KS_ref:.6e}"
    assert labels["salt_ks"].cget("text") == f"{app.result.KS_cond:.6e}"
    assert "Длина:" in app.details_text(app.result)
    old_inputs = [v.get() for v in app.inputs]
    app.toggle_language()
    assert labels["length"].cget("text") == "Length"
    assert "Length:" in app.details_text(app.result)
    assert [v.get() for v in app.inputs] == old_inputs
    color = labels["value_adjusted"].cget("background")
    app.toggle_theme()
    assert color != labels["value_adjusted"].cget("background")
    assert app.theme == "dark"
    app.toggle_theme()
    assert labels["value_adjusted"].cget("background") == color
    w, h = app.root.minsize()
    app.root.geometry(f"{w}x{h}")
    for _ in range(2):
        app.root.update()
        assert app.result_panel.winfo_y() + app.result_panel.winfo_height() <= app.single.winfo_height()
        for label in labels.values():
            assert label.winfo_reqwidth() <= label.winfo_width()
        app.toggle_language()
    reference = app.result.Tm_std
    app.clear()
    assert labels["value_reference"].cget("text") == "—"
    app.calc_single()
    assert app.result.Tm_std == reference
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "input.csv"
        with src.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([
                ["name", "sequence", "CT_M", "Na_M", "Mg_M"],
                ["ok", EXAMPLE, 1e-6, 0.05, 0.002],
                ["", "", 1e-6, 0.05, 0.002],
                ["", "", "", "", ""],
                ["missing", "", 1e-6, 0.05, 0.002],
            ])
        app.tabs.select(app.queue_tab)
        app.run_batch(src)
        deadline = time.monotonic() + 15
        while app.busy and time.monotonic() < deadline:
            app.root.update()
            time.sleep(0.02)
        assert not app.busy
        assert len(app.tree.get_children()) == 1
        assert app.batch_summary.get() == "Calculated: 1   |   Errors: 1   |   Skipped: 2"
        assert "Skipped: 2" in app.batch_summary.get()
        assert "File row 5: Sequence is missing." in app.logbox.get("1.0", "end")
        item = app.tree.get_children()[0]
        assert app.tree.heading("name", "text") == "Name"
        assert app.tree.set(item, "is_self_complementary") in ("yes", "no")
        app.toggle_language()
        item = app.tree.get_children()[0]
        assert app.tree.heading("name", "text") == "Имя"
        assert app.tree.set(item, "is_self_complementary") in ("да", "нет")
        assert "Пропущено: 2" in app.batch_summary.get()
        assert "Строка файла 5: Последовательность не указана." in app.logbox.get("1.0", "end")
