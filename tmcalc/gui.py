"""Qt desktop workspace. The command-line paths never import this module."""
import csv
import math
import queue
import threading
from dataclasses import fields
from pathlib import Path

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, QTimer
from PySide6.QtGui import QColor, QKeySequence, QPalette, QShortcut
from PySide6.QtWidgets import (
    QApplication, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox,
    QPlainTextEdit, QPushButton, QScrollArea, QSplitter, QTabWidget, QTableView,
    QVBoxLayout, QWidget,
)

from . import batch
from .calculation import EXAMPLE, InputError, bundled_parameters, evaluate, evaluate_batch
from .i18n import STRINGS, tr
from .model import NNParam
from .profiles import load_profile
from .validation import validate, write_report


UI = {
    "inputs": ("INPUT", "ВВОД"), "results": ("RESULTS", "РЕЗУЛЬТАТЫ"),
    "thermo": ("THERMODYNAMICS", "ТЕРМОДИНАМИКА"),
    "reference": ("Reference", "Стандарт"),
    "working": ("Working conditions", "Рабочие условия"),
    "close": ("Close", "Закрыть"),
    "validation_running": ("Preparing validation report…", "Готовится отчёт валидации…"),
    "validation_description": ("Compare calculated and measured Tm without changing the active calculation model.",
       "Сравни рассчитанную и измеренную Tm, не меняя текущую модель расчёта."),
    "not_set": ("Not selected", "Не выбрано"),
    "length": ("Length", "Длина"), "gc": ("GC content", "Доля GC"),
    "self": ("Self-complementary", "Самокомплементарная"),
    "nt": ("nt", "нт"), "logs": ("ROW ERRORS", "ОШИБКИ В СТРОКАХ"),
    "dh": ("ΔH · kcal/mol", "ΔH · ккал/моль"),
    "ds": ("ΔS · cal/(mol·K)", "ΔS · кал/(моль·К)"),
    "dg": ("ΔG₃₇ · kcal/mol", "ΔG₃₇ · ккал/моль"),
}

PALETTES = {
    "dark": ("#232428", "#2d2f34", "#1e1f23", "#3d4148", "#ebedf0", "#b6bac2",
             "#f6a352", "#ffc07e", "#3b332d", "#32343a", "#24170b"),
    "light": ("#eeefef", "#ffffff", "#f8f8f8", "#d1d3d6", "#202329", "#525963",
              "#a94a16", "#89390c", "#ffe5d3", "#f2f2f2", "#ffffff"),
}


def set_theme(app, theme):
    bg, card, well, edge, fg, muted, accent, hover, selected, stripe, button_ink = PALETTES[theme]
    palette = QPalette()
    for role, color in {
        QPalette.Window: bg, QPalette.WindowText: fg, QPalette.Base: well,
        QPalette.AlternateBase: stripe, QPalette.Text: fg, QPalette.Button: card,
        QPalette.ButtonText: fg, QPalette.Highlight: selected,
        QPalette.HighlightedText: fg, QPalette.PlaceholderText: muted,
    }.items():
        palette.setColor(role, QColor(color))
    for role in (QPalette.Text, QPalette.WindowText, QPalette.ButtonText):
        palette.setColor(QPalette.Disabled, role, QColor(muted))
    app.setPalette(palette)
    app.setStyleSheet(f"""
    QWidget {{ font-size: 13px; }}
    QMainWindow, QDialog, QWidget#workspace, QTabWidget::pane {{ background: {bg}; }}
    QFrame[panel="true"] {{ background: {card}; border: 1px solid {edge}; border-radius: 7px; }}
    QFrame#header {{ background: {card}; border-bottom: 1px solid {edge}; }}
    QLabel {{ background: transparent; }}
    QLabel[muted="true"] {{ color: {muted}; }}
    QLabel[role="brand"] {{ font-size: 25px; font-weight: 700; }}
    QLabel[role="section"] {{ font-size: 11px; font-weight: 700; color: {muted}; }}
    QLabel[role="metric"] {{ font-size: 28px; font-weight: 700; }}
    QLabel[role="accentMetric"] {{ font-size: 28px; font-weight: 700; color: {accent}; }}
    QLabel[role="stat"] {{ font-size: 15px; font-weight: 700; }}
    QLabel[role="cell"] {{ background: {well}; padding: 7px 9px; border-radius: 2px; }}
    QPushButton, QLineEdit, QPlainTextEdit {{
        border: 1px solid {edge}; border-radius: 5px; padding: 7px 10px;
    }}
    QPushButton {{ background: {card}; }}
    QPushButton:hover {{ border-color: {accent}; }}
    QPushButton:disabled {{ color: {muted}; border-color: {edge}; background: {well}; }}
    QPushButton:focus, QLineEdit:focus {{ border-color: {accent}; }}
    QPushButton[primary="true"]:enabled {{ background: {accent}; color: {button_ink}; font-weight: 700; }}
    QPushButton[primary="true"]:hover:enabled {{ background: {hover}; }}
    QLineEdit, QPlainTextEdit {{ background: {well}; selection-background-color: {accent}; selection-color: {button_ink}; }}
    QTabWidget::pane {{ border: none; border-top: 1px solid {edge}; }}
    QTabBar::tab {{ background: {bg}; color: {muted}; padding: 10px 18px; border-bottom: 2px solid transparent; }}
    QTabBar::tab:selected {{ background: {card}; color: {fg}; border-bottom-color: {accent}; }}
    QTabBar::tab:hover {{ color: {fg}; }}
    QSplitter::handle {{ background: {bg}; }}
    QTableView {{ border: 1px solid {edge}; border-radius: 4px; gridline-color: {edge}; }}
    QHeaderView::section {{ border: 0; border-right: 1px solid {edge}; border-bottom: 1px solid {edge};
                            background: {card}; color: {fg}; padding: 6px; font-weight: 600; }}
    QStatusBar {{ background: {card}; border-top: 1px solid {edge}; color: {muted}; }}
    QMenu {{ background: {card}; color: {fg}; }}
    QMenu::item:selected {{ background: {selected}; }}
    """)


def label(text="", *, role=None, muted=False, wrap=False):
    w = QLabel(text)
    if role:
        w.setProperty("role", role)
    if muted:
        w.setProperty("muted", True)
    if wrap:
        w.setWordWrap(True)
    return w


def box(*, margins=15):
    w = QFrame()
    w.setProperty("panel", True)
    layout = QVBoxLayout(w)
    layout.setContentsMargins(margins, margins, margins, margins)
    layout.setSpacing(9)
    return w, layout


class BatchTable(QAbstractTableModel):
    def __init__(self, parent):
        super().__init__(parent)
        first = ("name", "length", "Tm_C_std", "Tm_C_salt", "sequence")
        self.keys = first + tuple(k for k in batch.result_columns() if k not in first)
        self.records = []
        self.language = "ru"

    def change(self, results, language):
        self.beginResetModel()
        self.records = [batch.result_to_dict(r, language) for r in results]
        self.language = language
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.records)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.keys)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole:
            if orientation == Qt.Horizontal:
                return batch.column_name(self.keys[section], self.language, display=True)
            return str(section + 1)
        return None

    def data(self, index, role=Qt.DisplayRole):
        if index.isValid():
            value = self.records[index.row()][self.keys[index.column()]]
            if role in (Qt.DisplayRole, Qt.ToolTipRole):
                return str(value)
            if role == Qt.TextAlignmentRole and isinstance(value, (int, float)):
                return Qt.AlignRight | Qt.AlignVCenter
        return None


class App(QMainWindow):
    def __init__(self):
        super().__init__()
        self.language, self.theme = "ru", "dark"
        self.translatable = []
        self.nn, self.salt = bundled_parameters()
        self.salt_name = "optimized_parameters.dat"
        self.loaded = None
        self.results, self.errors = [], []
        self.batch_state = "ready"
        self.result = None
        self.jobs = queue.Queue()
        self.validation_jobs = queue.Queue()
        self.busy = self.validation_busy = False
        self.validation_result = None
        self.status_state = ("model_sources", {})
        self.setWindowTitle("Tm Calculator | DNA/DNA")
        self.resize(1100, 700)
        self.setMinimumSize(810, 562)
        page = QWidget(objectName="workspace")
        self.setCentralWidget(page)
        column = QVBoxLayout(page)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        header = QFrame(objectName="header")
        row = QHBoxLayout(header)
        row.setContentsMargins(18, 10, 18, 10)
        brand = QVBoxLayout()
        brand.setSpacing(2)
        brand.addWidget(label("Tm Calculator", role="brand"))
        brand.addWidget(self.localized("subtitle", muted=True))
        row.addLayout(brand, 1)
        self.lang_button = QPushButton(clicked=self.toggle_language)
        self.theme_button = QPushButton(clicked=self.toggle_theme)
        row.addWidget(self.lang_button)
        row.addWidget(self.theme_button)
        self.model_button = self.button("model", self.parameters)
        row.addWidget(self.model_button)
        column.addWidget(header)
        self.tabs = QTabWidget()
        column.addWidget(self.tabs, 1)
        self.build_single()
        self.build_batch()
        self.build_validation()
        self.batch_timer = QTimer(self, interval=60, timeout=self.finish_batch)
        self.validation_timer = QTimer(self, interval=70, timeout=self.finish_validation)
        self.source_status = label(muted=True)
        self.statusBar().addPermanentWidget(self.source_status)
        self.keyboard = QShortcut(QKeySequence("Ctrl+Return"), self)
        self.keyboard.activated.connect(lambda: (self.calc_single, self.calc_batch, self.validation_report)[self.tabs.currentIndex()]())
        self.apply_theme()
        self.refresh_language()
        self.calc_single()

    def t(self, key, **values):
        if key in UI:
            return UI[key][self.language == "ru"].format(**values)
        return tr(self.language, key, **values)

    def bind(self, w, key):
        f = key if callable(key) else lambda: self.t(key)
        self.translatable.append((w, f))
        w.setText(f())
        return w

    def localized(self, key, **kw):
        return self.bind(label(**kw), key)

    def button(self, key, action, primary=False):
        w = QPushButton()
        if primary:
            w.setProperty("primary", True)
        w.clicked.connect(action)
        return self.bind(w, key)

    def set_status(self, key, **values):
        self.status_state = (key, values)
        self.refresh_status()

    def sources(self):
        return self.t("model_sources", nn=self.nn.source, salt=self.salt_name)

    def refresh_status(self):
        key, values = self.status_state
        self.source_status.setText(self.sources())
        self.statusBar().showMessage("" if key == "model_sources" else self.t(key, **values))

    def toggle_language(self):
        self.language = "en" if self.language == "ru" else "ru"
        self.refresh_language()

    def refresh_language(self):
        for widget, binding in self.translatable:
            widget.setText(binding())
        for index, key in enumerate(("single", "batch", "validation")):
            self.tabs.setTabText(index, self.t(key))
        self.lang_button.setText("RU / EN" if self.language == "ru" else "EN / RU")
        self.theme_button.setText(self.t(self.theme))
        self.measurements.setPlaceholderText(self.t("not_set"))
        self.compare_profile.setPlaceholderText(self.t("not_set"))
        self.render_single()
        self.render_table()
        self.render_log()
        self.render_validation()
        self.refresh_status()

    def toggle_theme(self):
        self.theme = "dark" if self.theme == "light" else "light"
        self.apply_theme()

    def apply_theme(self):
        set_theme(QApplication.instance(), self.theme)
        self.theme_button.setText(self.t(self.theme))

    def build_single(self):
        page = QWidget(objectName="workspace")
        pane = QHBoxLayout(page)
        pane.setContentsMargins(14, 14, 14, 14)
        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        pane.addWidget(split)
        inputs, form = box()
        inputs.setMinimumWidth(252)
        split.addWidget(inputs)
        form.addWidget(self.localized("inputs", role="section"))
        self.seq = QLineEdit(EXAMPLE)
        dna = self.localized("dna")
        dna.setBuddy(self.seq)
        form.addWidget(dna)
        form.addWidget(self.seq)
        self.inputs = []
        for ion, default in zip(("CT", "Na⁺", "Mg²⁺"), ("1e-6", "0.05", "0.002")):
            caption = self.localized(lambda ion=ion: f"{ion}, {self.t('unit')}", muted=True)
            edit = QLineEdit(default)
            caption.setBuddy(edit)
            form.addWidget(caption)
            form.addWidget(edit)
            self.inputs.append(edit)
        form.addSpacing(5)
        form.addWidget(self.button("calculate", self.calc_single, primary=True))
        self.copy_button = self.button("copy", self.copy)
        self.clear_button = self.button("clear", self.clear)
        form.addWidget(self.copy_button)
        form.addWidget(self.clear_button)
        form.addStretch()

        scroller = QScrollArea()
        scroller.setFrameShape(QFrame.NoFrame)
        scroller.setWidgetResizable(True)
        scroller.setMinimumWidth(425)
        split.addWidget(scroller)
        right = QWidget(objectName="workspace")
        result = QVBoxLayout(right)
        result.setContentsMargins(7, 0, 1, 0)
        result.setSpacing(10)
        result.addWidget(self.localized("results", role="section"))
        cards = QHBoxLayout()
        self.temperatures = []
        for key, accent in (("tm_ref", False), ("tm_salt", True)):
            card, inner = box()
            inner.addWidget(self.localized(key, muted=True, wrap=True))
            metric = label(role="accentMetric" if accent else "metric")
            metric.setTextInteractionFlags(Qt.TextSelectableByMouse)
            inner.addWidget(metric)
            self.temperatures.append(metric)
            cards.addWidget(card, 1)
        result.addLayout(cards)
        self.delta = label(muted=True)
        result.addWidget(self.delta)
        stat_card, stat_layout = box(margins=11)
        stats = QHBoxLayout()
        self.stats = []
        for key in ("length", "gc", "self"):
            cell = QVBoxLayout()
            cell.addWidget(self.localized(key, wrap=True, muted=True))
            w = label(role="stat")
            cell.addWidget(w)
            self.stats.append(w)
            stats.addLayout(cell, 1)
        stat_layout.addLayout(stats)
        result.addWidget(stat_card)
        metrics_card, metrics_layout = box(margins=11)
        grid = QGridLayout()
        grid.setSpacing(3)
        self.metric_cells = []
        for idx, key in enumerate(("thermo", "reference", "working")):
            grid.addWidget(self.localized(key, role="section", wrap=True), 0, idx)
        for row_index, key in enumerate(("dh", "ds", "dg", "KS"), 1):
            grid.addWidget(label("KS", role="cell") if key == "KS" else self.localized(key, role="cell"), row_index, 0)
            pair = [label(role="cell"), label(role="cell")]
            for col, w in enumerate(pair, 1):
                w.setTextInteractionFlags(Qt.TextSelectableByMouse)
                grid.addWidget(w, row_index, col)
            self.metric_cells.append(pair)
        for col in range(3):
            grid.setColumnStretch(col, 1)
        metrics_layout.addLayout(grid)
        result.addWidget(metrics_card)
        result.addStretch()
        scroller.setWidget(right)
        split.setSizes([285, 750])
        split.setStretchFactor(1, 1)
        self.tabs.addTab(page, "")

    def clear(self):
        self.result = None
        self.render_single()

    def temperature(self, value):
        return f"{value:.2f} °C" if math.isfinite(value) else self.t("undefined")

    def error_text(self, exc):
        if isinstance(exc, InputError) and exc.args[0] in STRINGS:
            return self.t(exc.args[0])
        if isinstance(exc, batch.BatchInputError):
            key, *args = exc.args
            if key == "missing_columns":
                return self.t(key, columns=", ".join(batch.column_name(k, self.language) for k in args[0]))
            if key == "unsupported":
                return self.t(key, suffix=args[0])
            return self.t(key)
        if str(exc).startswith("NN pair ") and str(exc).endswith(" not found in table"):
            return self.t("nn_pair", pair=str(exc)[8:-19])
        return self.t("unexpected", detail=str(exc))

    def calc_single(self):
        try:
            self.result = evaluate("single", self.seq.text(), *(w.text() for w in self.inputs), self.nn, self.salt)
        except (ValueError, ArithmeticError) as exc:
            self.clear()
            QMessageBox.critical(self, self.t("calc_error"), self.error_text(exc))
            return
        self.render_single()
        self.set_status("model_sources")

    def render_single(self):
        r = self.result
        self.copy_button.setEnabled(r is not None)
        self.clear_button.setEnabled(r is not None)
        values = ("—",) * 2 if r is None else tuple(map(self.temperature, (r.Tm_std, r.Tm_salt)))
        for w, value in zip(self.temperatures, values):
            w.setText(value)
        delta = r.Tm_salt - r.Tm_std if r else math.nan
        self.delta.setText("ΔTm  " + ("—" if r is None else (f"{delta:+.2f} °C" if math.isfinite(delta) else self.temperature(delta))))
        stats = ("—",) * 3 if r is None else (
            f"{r.length} {self.t('nt')}", f"{r.gc:.1%}", self.t("yes" if r.is_self_comp else "no"))
        for w, value in zip(self.stats, stats):
            w.setText(value)
        pairs = (
            (r.dH_std, r.dH_std), (r.dS_std, r.dS_salt),
            (r.dG37_std, r.dG37_salt), (r.KS_ref, r.KS_cond),
        ) if r else ((None, None),) * 4
        for index, (widgets, pair) in enumerate(zip(self.metric_cells, pairs)):
            for w, value in zip(widgets, pair):
                w.setText("—" if value is None else format(value, ".6e" if index == 3 else ".4f"))

    def details_text(self, r):
        return self.t("details", r=r, is_self=self.t("yes" if r.is_self_comp else "no"),
                      delta=self.temperature(r.Tm_salt - r.Tm_std))

    def copy(self):
        if self.result is not None:
            r = self.result
            text = self.t("copy_text", r=r, std=self.temperature(r.Tm_std), salt=self.temperature(r.Tm_salt))
            QApplication.clipboard().setText(text + self.details_text(r))
            self.set_status("copied")

    def build_batch(self):
        page = QWidget(objectName="workspace")
        col = QVBoxLayout(page)
        col.setContentsMargins(14, 14, 14, 14)
        bar = QHBoxLayout()
        self.open_button = self.button("open", self.load_batch, primary=True)
        self.recalc_button = self.button("recalc", self.calc_batch)
        bar.addWidget(self.open_button)
        bar.addWidget(self.recalc_button)
        bar.addWidget(self.button("template", self.template))
        bar.addStretch()
        self.export_button = self.bind(QPushButton(), lambda: self.t("export").rstrip(" ▾"))
        menu = QMenu(self.export_button)
        for ext in ("csv", "xlsx", "dat"):
            menu.addAction(ext.upper(), lambda ext=ext: self.export(ext))
        self.export_button.setMenu(menu)
        bar.addWidget(self.export_button)
        col.addLayout(bar)
        self.table = QTableView()
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableView.SelectRows)
        self.table.setWordWrap(False)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setDefaultSectionSize(27)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.horizontalHeader().setMinimumSectionSize(70)
        self.table_model = BatchTable(self.table)
        self.table.setModel(self.table_model)
        col.addWidget(self.table, 1)
        self.batch_summary = label(muted=True, wrap=True)
        col.addWidget(self.batch_summary)
        self.log_panel, log = box(margins=9)
        log.addWidget(self.localized("logs", role="section"))
        self.logbox = QPlainTextEdit(readOnly=True)
        self.logbox.setMaximumHeight(103)
        log.addWidget(self.logbox)
        col.addWidget(self.log_panel)
        self.tabs.addTab(page, "")

    def render_table(self):
        self.table_model.change(self.results, self.language)
        for index, key in enumerate(self.table_model.keys):
            title = self.table_model.headerData(index, Qt.Horizontal)
            size = self.table.fontMetrics().horizontalAdvance(title)
            self.table.setColumnWidth(index, max(220 if key == "sequence" else 100, size + 27))

    def counts(self):
        return {"ok": len(self.results), "errors": len(self.errors), "skipped": self.loaded.skipped if self.loaded else 0}

    def render_log(self):
        msg = self.t("summary", **self.counts()) if self.batch_state == "summary" else self.t(self.batch_state)
        self.batch_summary.setText(msg)
        self.logbox.setPlainText("\n".join(self.t("row_error", line=line, error=self.error_text(exc))
                                    for line, exc in self.errors))
        self.log_panel.setVisible(bool(self.errors))
        self.open_button.setEnabled(not self.busy)
        self.recalc_button.setEnabled(not self.busy and self.loaded is not None)
        self.export_button.setEnabled(not self.busy and bool(self.results))
        self.model_button.setEnabled(not self.busy)

    def run_batch(self, path=None):
        if self.busy:
            return
        self.busy = True
        self.batch_state = "busy"
        self.set_status("busy")
        self.render_log()
        nn, salt, old = self.nn, self.salt, self.loaded

        def worker():
            try:
                source = batch.load_batch(path) if path else old
                results, errors = evaluate_batch(source, nn, salt)
                self.jobs.put((source, results, errors, None))
            except Exception as exc:
                self.jobs.put((None, [], [], exc.with_traceback(None)))

        threading.Thread(target=worker, daemon=True).start()
        self.batch_timer.start()

    def finish_batch(self):
        try:
            source, results, errors, error = self.jobs.get_nowait()
        except queue.Empty:
            return
        self.batch_timer.stop()
        self.busy = False
        self.loaded, self.results, self.errors = source, results, errors
        self.batch_state = "summary" if error is None else "batch_fail"
        self.render_table()
        self.render_log()
        if error is not None:
            self.set_status("batch_fail")
            QMessageBox.critical(self, self.t("batch_error"), self.error_text(error))
        else:
            self.set_status("summary", **self.counts())

    def all_files(self):
        return f"{self.t('all_files')} (*)"

    def load_batch(self):
        if not self.busy:
            path, _ = QFileDialog.getOpenFileName(self, self.t("open"), "", f"CSV / Excel (*.csv *.xlsx *.xls);;{self.all_files()}")
            if path:
                self.run_batch(path)

    def calc_batch(self):
        if self.loaded is not None:
            self.run_batch()
        elif not self.busy:
            QMessageBox.information(self, self.t("batch"), self.t("ready"))

    @staticmethod
    def save_path(parent, title, initial, filters, default):
        dlg = QFileDialog(parent, title, initial, filters)
        dlg.setAcceptMode(QFileDialog.AcceptSave)
        dlg.setDefaultSuffix(default or "csv")
        if not default:
            dlg.filterSelected.connect(lambda selected: dlg.setDefaultSuffix("xlsx" if "*.xlsx" in selected else "csv"))
        if dlg.exec():
            path = Path(dlg.selectedFiles()[0])
            return path
        return None

    def export(self, ext):
        if self.busy or not self.results:
            return
        path = self.save_path(self, self.t("export"), "", f"{ext.upper()} (*.{ext})", ext)
        if path:
            self.file_action(lambda: getattr(batch, "write_batch_" + ext)(self.results, path, self.language))

    def template(self):
        path = self.save_path(self, self.t("template"), "", "CSV (*.csv);;Excel (*.xlsx)", "")
        if path:
            self.file_action(lambda: self.write_template(path))

    def write_template(self, path):
        headers = [batch.column_name(k, self.language) for k in batch.BATCH_COLUMNS]
        row = ["example" if self.language == "en" else "пример", EXAMPLE, "1e-6", "0.05", "0.002"]
        if path.suffix.lower() == ".xlsx":
            from openpyxl import Workbook
            book = Workbook()
            book.active.append(headers)
            book.active.append(row)
            book.save(path)
        else:
            encoding = "utf-8-sig" if self.language == "ru" else "utf-8"
            with path.open("w", encoding=encoding, newline="") as f:
                csv.writer(f).writerows([headers, row])

    def file_action(self, task, parent=None):
        try:
            task()
            self.set_status("saved")
        except Exception as exc:
            QMessageBox.critical(parent or self, self.t("file_error"), self.error_text(exc))

    def build_validation(self):
        page = QWidget(objectName="workspace")
        col = QVBoxLayout(page)
        col.setContentsMargins(14, 14, 14, 14)
        panel, inner = box()
        heading = self.localized("validation", role="brand")
        inner.addWidget(heading)
        inner.addWidget(self.localized("validation_description", muted=True, wrap=True))
        inner.addSpacing(6)
        grid = QGridLayout()
        grid.setColumnStretch(1, 1)
        self.measurements, self.compare_profile = QLineEdit(), QLineEdit()
        self.measurements_button = self.button("validation_input", lambda: self.select_validation(False))
        self.compare_button = self.button("validation_profile", lambda: self.select_validation(True))
        for i, (button, edit) in enumerate(((self.measurements_button, self.measurements),
                                           (self.compare_button, self.compare_profile))):
            grid.addWidget(button, i, 0)
            grid.addWidget(edit, i, 1)
        inner.addLayout(grid)
        self.validation_button = self.button("validation_export", self.validation_report, primary=True)
        inner.addWidget(self.validation_button, alignment=Qt.AlignLeft)
        col.addWidget(panel)
        summary, layout = box()
        self.validation_summary = label(muted=True, wrap=True)
        self.validation_summary.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.validation_summary)
        col.addWidget(summary)
        col.addStretch()
        self.tabs.addTab(page, "")

    def select_validation(self, compare):
        w, key, filters = ((self.compare_profile, "validation_profile", f"{self.t('params')} (*.csv *.dat)")
                           if compare else (self.measurements, "validation_input", "CSV / Excel (*.csv *.xlsx)"))
        path, _ = QFileDialog.getOpenFileName(self, self.t(key), "", filters)
        if path:
            w.setText(path)

    def validation_report(self):
        if self.validation_busy:
            return
        if not self.measurements.text().strip():
            QMessageBox.information(self, self.t("validation"), self.t("validation_hint"))
            return
        source = Path(self.measurements.text().strip())
        compare = Path(self.compare_profile.text().strip()) if self.compare_profile.text().strip() else None
        default = source.with_name(source.stem + "-validation.xlsx")
        target = self.save_path(self, self.t("validation_export"), str(default), "Excel (*.xlsx)", "xlsx")
        if target:
            self.run_validation(source, compare, target)

    def run_validation(self, source, compare, target):
        self.validation_busy = True
        self.validation_result = None
        self.render_validation()

        def worker():
            try:
                result = validate(source, compare)
                write_report(result, source, target, profile_path=compare, overwrite=True)
                self.validation_jobs.put((result, None))
            except Exception as exc:
                self.validation_jobs.put((None, exc.with_traceback(None)))

        threading.Thread(target=worker, daemon=True).start()
        self.validation_timer.start()

    def finish_validation(self):
        try:
            self.validation_result, error = self.validation_jobs.get_nowait()
        except queue.Empty:
            return
        self.validation_timer.stop()
        self.validation_busy = False
        self.render_validation()
        if error is not None:
            QMessageBox.critical(self, self.t("validation"), self.error_text(error))

    def render_validation(self):
        for w in (self.measurements_button, self.compare_button, self.validation_button, self.measurements, self.compare_profile):
            w.setEnabled(not self.validation_busy)
        result = self.validation_result
        if self.validation_busy:
            msg = self.t("validation_running")
        elif result is None:
            msg = self.t("validation_hint")
        else:
            summary = result.metrics[0]
            msg = self.t("validation_done", n=summary.n, rmse=summary.rmse_c, mae=summary.mae_c)
            if result.profile_name:
                msg += "\n" + self.t("validation_compare", rmse=result.metrics[1].rmse_c, mae=result.metrics[1].mae_c)
        self.validation_summary.setText(msg)

    def load_parameter(self, path, is_nn):
        if is_nn:
            value = NNParam.from_file(path)
            if not value.nn_dH or not all(math.isfinite(x) for x in (*value.nn_dH.values(), *value.nn_dS.values(), value.init_dH, value.init_dS, value.term_at_dH, value.term_at_dS, value.sym_dS)):
                raise InputError("bad_nn")
            self.nn = value
        else:
            value = load_profile(path)
            numbers = [getattr(value, f.name) for f in fields(value)]
            if not all(math.isfinite(x) for x in numbers) or min(value.dkNa0, value.dkMg0, value.dnNa0, value.dnMg0) < 0.01:
                raise InputError("bad_salt")
            self.salt, self.salt_name = value, Path(path).name
        self.clear()
        self.results, self.errors = [], []
        self.batch_state = "invalidated"
        self.render_table()
        self.render_log()
        self.set_status("invalidated")

    def parameters(self):
        if self.busy:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle(self.t("model"))
        dlg.setMinimumWidth(475)
        panel = QVBoxLayout(dlg)
        panel.addWidget(label(self.t("model"), role="brand"))
        source = label(self.sources(), muted=True, wrap=True)
        panel.addWidget(source)

        def load(is_nn):
            path, _ = QFileDialog.getOpenFileName(dlg, self.t("params"), "", f"{self.t('params')} (*.dat *.csv);;{self.all_files()}")
            if path:
                try:
                    self.load_parameter(path, is_nn)
                    source.setText(self.sources())
                except Exception as exc:
                    QMessageBox.critical(dlg, self.t("params_error"), self.error_text(exc))

        def save(is_nn):
            path = self.save_path(dlg, self.t("params"), "", "DAT (*.dat)", "dat")
            if path:
                self.file_action(lambda: (self.nn if is_nn else self.salt).save_to_file(path), dlg)

        grid = QGridLayout()
        for row, (name, is_nn) in enumerate((("NN", True), (self.t("salt"), False))):
            for col, (key, action) in enumerate((("load_param", load), ("save_param", save))):
                button = QPushButton(self.t(key, label=name))
                button.clicked.connect(lambda _checked, flag=is_nn, fn=action: fn(flag))
                grid.addWidget(button, row, col)
        panel.addLayout(grid)
        close = QPushButton(self.t("close"), clicked=dlg.accept)
        panel.addWidget(close, alignment=Qt.AlignRight)
        dlg.exec()


def main(*, smoke=False):
    qt = QApplication.instance() or QApplication([])
    qt.setStyle("Fusion")
    qt.setApplicationName("Tm Calculator")
    window = App()
    window.show()
    if smoke:
        from .smoke import smoke_gui
        try:
            smoke_gui(window)
        finally:
            window.close()
        return 0
    return qt.exec()
