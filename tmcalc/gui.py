"""Desktop UI. Scientific calculations are kept in model.py."""
import csv
import math
import queue
import threading
import tkinter as tk
from dataclasses import fields
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import batch
from .i18n import STRINGS, tr
from .result_panel import ResultPanel
from .model import NNParam, SaltParams, calculate_duplex, validate_sequence

DATA = Path(__file__).resolve().parent / "data"
EXAMPLE = "ATCGATCGATCG"
PALETTES = {
    "light": ("#eff4fa", "#ffffff", "#18263d", "#4a5d76", "#2356aa", "#d4dfed", "#dce9fa", "#193e80", "#f1f6fd", "#2356aa"),
    "dark": ("#151c27", "#222d3d", "#eef3fb", "#b7c8dc", "#2f60ad", "#43556f", "#344762", "#254b88", "#283548", "#9bc3ff"),
}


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


class App:
    def __init__(self, root):
        self.root = root
        self.language, self.theme = "ru", "light"
        self.translatable = []
        self.nn, self.salt = bundled_parameters()
        self.salt_name = "optimized_parameters.dat"
        self.loaded = None
        self.results, self.errors = [], []
        self.batch_state = "ready"
        self.result = None
        self.jobs = queue.Queue()
        self.busy = False
        self.status_state = ("model_sources", {})
        root.title("Tm Calculator | DNA/DNA")
        root.geometry("1060x720")
        root.minsize(820, 650)
        root.option_add("*Font", "TkDefaultFont")
        self.styles = ttk.Style(root)
        self.styles.theme_use("clam")
        page = ttk.Frame(root, padding=(22, 17))
        page.pack(fill="both", expand=True)
        title = ttk.Frame(page)
        title.pack(fill="x", pady=(0, 14))
        controls = ttk.Frame(title)
        controls.pack(side="right", padx=(8, 0))
        self.labeled(ttk.Button, controls, "model", command=self.parameters).pack(side="right")
        self.theme_button = ttk.Button(controls, command=self.toggle_theme)
        self.theme_button.pack(side="right", padx=6)
        self.lang_button = ttk.Button(controls, text="RU / EN", width=8, command=self.toggle_language)
        self.lang_button.pack(side="right")
        ttk.Label(title, text="Tm Calculator", style="Title.TLabel").pack(anchor="w")
        self.labeled(ttk.Label, title, "subtitle", style="Muted.TLabel").pack(anchor="w")
        self.status = tk.StringVar()
        ttk.Label(page, textvariable=self.status, style="Muted.TLabel").pack(side="bottom", fill="x", pady=(8, 0))
        self.tabs = ttk.Notebook(page)
        self.tabs.pack(fill="both", expand=True)
        self.single = ttk.Frame(self.tabs, padding=15)
        self.queue_tab = ttk.Frame(self.tabs, padding=15)
        self.tabs.add(self.single)
        self.tabs.add(self.queue_tab)
        self.build_single()
        self.build_batch()
        self.apply_theme()
        self.refresh_language()
        self.calc_single()
        root.bind("<Control-Return>", lambda _e: self.calc_single() if self.tabs.index("current") == 0 else self.calc_batch())

    def t(self, key, **values):
        return tr(self.language, key, **values)

    def labeled(self, factory, parent, key, translations=None, **options):
        binding = (lambda: self.t(key)) if translations is None else translations
        widget = factory(parent, text=binding(), **options)
        self.translatable.append((widget, binding))
        return widget

    def set_status(self, key, **values):
        self.status_state = (key, values)
        self.refresh_status()

    def refresh_status(self):
        key, values = self.status_state
        if key == "model_sources":
            values = {"nn": self.nn.source, "salt": self.salt_name}
        self.status.set(self.t(key, **values))

    def toggle_language(self):
        self.language = "en" if self.language == "ru" else "ru"
        self.refresh_language()

    def refresh_language(self):
        for widget, binding in self.translatable:
            widget.configure(text=binding())
        self.tabs.tab(self.single, text=self.t("single"))
        self.tabs.tab(self.queue_tab, text=self.t("batch"))
        self.lang_button.configure(text="RU / EN" if self.language == "ru" else "EN / RU")
        self.theme_button.configure(text=self.t(self.theme))
        self.render_single()
        self.render_table()
        self.render_log()
        self.refresh_status()

    def toggle_theme(self):
        self.theme = "dark" if self.theme == "light" else "light"
        self.apply_theme()

    def apply_theme(self):
        bg, card, ink, muted, accent, border, hover, pressed, stripe, value = PALETTES[self.theme]
        s = self.styles
        self.root.configure(bg=bg)
        s.configure(".", background=bg, foreground=ink, bordercolor=border, lightcolor=border,
                    darkcolor=border, troughcolor=bg, arrowcolor=ink, font=("TkDefaultFont", 11))
        s.configure("Title.TLabel", font=("TkDefaultFont", 27, "bold"))
        s.configure("Muted.TLabel", foreground=muted)
        s.configure("TButton", background=card, padding=(12, 6), bordercolor=border)
        s.map("TButton", background=[("pressed", hover), ("active", hover)], foreground=[("disabled", muted), ("!disabled", ink)])
        s.configure("Accent.TButton", background=accent, foreground="#ffffff", bordercolor=accent)
        s.map("Accent.TButton", background=[("pressed", pressed), ("active", pressed)], foreground=[("!disabled", "#ffffff")])
        s.configure("TMenubutton", background=card)
        s.map("TMenubutton", background=[("active", hover)])
        s.configure("TNotebook", padding=0, borderwidth=0)
        s.configure("TNotebook.Tab", padding=(17, 8))
        s.map("TNotebook.Tab", background=[("selected", card), ("active", hover)], foreground=[("!disabled", ink)])
        s.configure("TEntry", padding=6, fieldbackground=card, foreground=ink, insertcolor=ink,
                    selectbackground=accent, selectforeground="#ffffff")
        s.configure("Treeview", background=card, fieldbackground=card, foreground=ink, rowheight=27)
        s.map("Treeview", background=[("selected", accent)], foreground=[("selected", "#ffffff")])
        s.configure("Treeview.Heading", background=card, font=("TkDefaultFont", 10, "bold"))
        s.map("Treeview.Heading", background=[("active", hover)])
        for direction in ("Vertical", "Horizontal"):
            style = direction + ".TScrollbar"
            s.configure(style, background=card)
            s.map(style, background=[("active", hover)])
        self.tree.tag_configure("odd", background=stripe)
        self.result_panel.apply_palette(page=bg, card=card, ink=ink, muted=muted, border=border, stripe=stripe, accent=value)
        self.logbox.configure(bg=card, fg=muted, selectbackground=accent, selectforeground="#ffffff")
        self.export_menu.configure(bg=card, fg=ink, activebackground=accent, activeforeground="#ffffff")
        self.theme_button.configure(text=self.t(self.theme))

    def build_single(self):
        box = self.single
        box.columnconfigure((0, 1, 2), weight=1, uniform="inputs")
        self.labeled(ttk.Label, box, "dna").grid(row=0, column=0, sticky="w")
        self.seq = tk.StringVar(value=EXAMPLE)
        ttk.Entry(box, textvariable=self.seq).grid(row=1, column=0, sticky="ew", columnspan=3, pady=(4, 10))
        self.inputs = [tk.StringVar(value=x) for x in ("1e-6", "0.05", "0.002")]
        for col, (ion, var) in enumerate(zip(("CT", "Na⁺", "Mg²⁺"), self.inputs)):
            self.labeled(ttk.Label, box, None, lambda ion=ion: f"{ion}, {self.t('unit')}").grid(row=2, column=col, sticky="w")
            ttk.Entry(box, textvariable=var).grid(row=3, column=col, sticky="ew", padx=(0, 8), pady=(4, 8))
        buttons = ttk.Frame(box)
        buttons.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        self.labeled(ttk.Button, buttons, "calculate", style="Accent.TButton", command=self.calc_single).pack(side="left")
        self.labeled(ttk.Button, buttons, "copy", command=self.copy).pack(side="left", padx=7)
        self.labeled(ttk.Button, buttons, "clear", command=self.clear).pack(side="left")
        self.result_panel = ResultPanel(box)
        self.result_panel.grid(row=5, column=0, columnspan=3, sticky="ew")

    @staticmethod
    def replace_text(widget, text):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.configure(state="disabled")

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
            self.result = evaluate("single", self.seq.get(), *(v.get() for v in self.inputs), self.nn, self.salt)
        except (ValueError, ArithmeticError) as exc:
            self.clear()
            messagebox.showerror(self.t("calc_error"), self.error_text(exc), parent=self.root)
            return
        self.render_single()
        self.set_status("model_sources")

    def render_single(self):
        self.result_panel.render(self.result, self.language, self.temperature)

    def details_text(self, r):
        return self.t("details", r=r, is_self=self.t("yes" if r.is_self_comp else "no"),
                      delta=self.temperature(r.Tm_salt - r.Tm_std))

    def copy(self):
        if self.result is not None:
            r = self.result
            text = self.t("copy_text", r=r, std=self.temperature(r.Tm_std), salt=self.temperature(r.Tm_salt))
            self.root.clipboard_clear()
            self.root.clipboard_append(text + self.details_text(r))
            self.set_status("copied")

    def build_batch(self):
        bar = ttk.Frame(self.queue_tab)
        bar.pack(fill="x", pady=(0, 10))
        self.labeled(ttk.Button, bar, "open", style="Accent.TButton", command=self.load_batch).pack(side="left")
        self.labeled(ttk.Button, bar, "recalc", command=self.calc_batch).pack(side="left", padx=5)
        self.labeled(ttk.Button, bar, "template", command=self.template).pack(side="left")
        export = self.labeled(ttk.Menubutton, bar, "export", padding=(10, 5))
        export.pack(side="right")
        self.export_menu = tk.Menu(export, tearoff=False)
        for ext in ("csv", "xlsx", "dat"):
            self.export_menu.add_command(label=ext.upper(), command=lambda ext=ext: self.export(ext))
        export["menu"] = self.export_menu
        table = ttk.Frame(self.queue_tab)
        table.pack(fill="both", expand=True)
        table.rowconfigure(0, weight=1)
        table.columnconfigure(0, weight=1)
        keys = batch.result_columns()
        order = ("name", "length", "Tm_C_std", "Tm_C_salt", "sequence")
        self.tree = ttk.Treeview(table, columns=keys, displaycolumns=order + tuple(k for k in keys if k not in order), show="headings")
        self.tree.grid(row=0, column=0, sticky="nsew")
        for orient, row, col, view in (("vertical", 0, 1, "y"), ("horizontal", 1, 0, "x")):
            scroll = ttk.Scrollbar(table, orient=orient, command=getattr(self.tree, view + "view"))
            scroll.grid(row=row, column=col, sticky="ns" if col else "ew")
            self.tree.configure(**{view + "scrollcommand": scroll.set})
        self.batch_summary = tk.StringVar()
        ttk.Label(self.queue_tab, textvariable=self.batch_summary, style="Muted.TLabel").pack(fill="x", pady=(9, 0))
        self.logframe = ttk.Frame(self.queue_tab)
        self.logbox = tk.Text(self.logframe, height=5, state="disabled", wrap="word", relief="flat", padx=8, pady=5)
        scroll = ttk.Scrollbar(self.logframe, orient="vertical", command=self.logbox.yview)
        scroll.pack(side="right", fill="y")
        self.logbox.configure(yscrollcommand=scroll.set)
        self.logbox.pack(side="left", fill="both", expand=True)

    def render_table(self):
        keys = batch.result_columns()
        for k in keys:
            heading = batch.column_name(k, self.language, display=True)
            self.tree.heading(k, text=heading)
            self.tree.column(k, width=220 if k == "sequence" else max(85, 8 * len(heading)), stretch=False)
        self.tree.delete(*self.tree.get_children())
        for i, r in enumerate(self.results):
            record = batch.result_to_dict(r, self.language)
            self.tree.insert("", "end", values=[record[k] for k in keys], tags=("odd",) if i % 2 else ())

    def counts(self):
        return {"ok": len(self.results), "errors": len(self.errors), "skipped": self.loaded.skipped if self.loaded else 0}

    def render_log(self):
        if self.batch_state == "summary":
            summary = self.t("summary", **self.counts())
        else:
            summary = self.t(self.batch_state)
        self.batch_summary.set(summary)
        if self.errors:
            self.replace_text(self.logbox, "\n".join(self.t("row_error", line=line, error=self.error_text(exc))
                                                     for line, exc in self.errors))
            self.logframe.pack(fill="x", pady=(4, 0))
        else:
            self.logframe.pack_forget()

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
                results, errors = [], []
                for line, row in source.rows:
                    try:
                        name = row["name"] if row["name"] is not None else f"seq_{line}"
                        results.append(evaluate(str(name), row["sequence"], row["CT_M"], row["Na_M"], row["Mg_M"], nn, salt))
                    except (ValueError, ArithmeticError) as exc:
                        errors.append((line, exc.with_traceback(None)))
                self.jobs.put((source, results, errors, None))
            except Exception as exc:
                self.jobs.put((None, [], [], exc.with_traceback(None)))

        threading.Thread(target=worker, daemon=True).start()
        self.root.after(60, self.finish_batch)

    def finish_batch(self):
        try:
            source, results, errors, error = self.jobs.get_nowait()
        except queue.Empty:
            self.root.after(60, self.finish_batch)
            return
        self.busy = False
        self.loaded, self.results, self.errors = source, results, errors
        self.batch_state = "summary" if error is None else "batch_fail"
        self.render_table()
        self.render_log()
        if error is not None:
            self.set_status("batch_fail")
            messagebox.showerror(self.t("batch_error"), self.error_text(error), parent=self.root)
        else:
            self.set_status("summary", **self.counts())

    def load_batch(self):
        if not self.busy:
            path = filedialog.askopenfilename(parent=self.root, filetypes=[("CSV / Excel", "*.csv *.xlsx *.xls"), (self.t("all_files"), "*")])
            if path:
                self.run_batch(path)

    def calc_batch(self):
        if self.loaded is not None:
            self.run_batch()
        elif not self.busy:
            messagebox.showinfo(self.t("batch"), self.t("ready"), parent=self.root)

    def export(self, ext):
        if self.busy or not self.results:
            return
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension="." + ext, filetypes=[(ext.upper(), "*." + ext)])
        if path:
            self.file_action(lambda: getattr(batch, "write_batch_" + ext)(self.results, path, self.language))

    def template(self):
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".csv", filetypes=[("CSV", "*.csv"), ("Excel", "*.xlsx")])
        if path:
            def write():
                headers = [batch.column_name(k, self.language) for k in batch.BATCH_COLUMNS]
                row = ["example" if self.language == "en" else "пример", EXAMPLE, "1e-6", "0.05", "0.002"]
                if Path(path).suffix.lower() == ".xlsx":
                    from openpyxl import Workbook
                    book = Workbook()
                    book.active.append(headers)
                    book.active.append(row)
                    book.save(path)
                else:
                    encoding = "utf-8-sig" if self.language == "ru" else "utf-8"
                    with open(path, "w", encoding=encoding, newline="") as f:
                        csv.writer(f).writerows([headers, row])
            self.file_action(write)

    def file_action(self, task):
        try:
            task()
            self.set_status("saved")
        except Exception as exc:
            messagebox.showerror(self.t("file_error"), self.error_text(exc), parent=self.root)

    def parameters(self):
        if self.busy:
            return
        dlg = tk.Toplevel(self.root)
        dlg.title(self.t("model"))
        dlg.transient(self.root)
        panel = ttk.Frame(dlg, padding=18)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text=self.t("model"), font=("TkDefaultFont", 16, "bold")).grid(row=0, columnspan=2, sticky="w")

        def source_text():
            return self.t("model_sources", nn=self.nn.source, salt=self.salt_name)

        source = tk.StringVar(value=source_text())
        ttk.Label(panel, textvariable=source).grid(row=1, columnspan=2, sticky="w", pady=7)

        def load(is_nn):
            path = filedialog.askopenfilename(parent=dlg, filetypes=[(self.t("params"), "*.dat *.csv"), (self.t("all_files"), "*")])
            if not path:
                return
            try:
                if is_nn:
                    value = NNParam.from_file(path)
                    if not value.nn_dH or not all(math.isfinite(x) for x in (*value.nn_dH.values(), *value.nn_dS.values(), value.init_dH, value.init_dS, value.term_at_dH, value.term_at_dS, value.sym_dS)):
                        raise InputError("bad_nn")
                    self.nn = value
                else:
                    value = SaltParams.from_file(path)
                    numbers = [getattr(value, f.name) for f in fields(value)]
                    if not all(math.isfinite(x) for x in numbers) or min(value.dkNa0, value.dkMg0, value.dnNa0, value.dnMg0) < 0.01:
                        raise InputError("bad_salt")
                    self.salt, self.salt_name = value, Path(path).name
                source.set(source_text())
                self.clear()
                self.results, self.errors = [], []
                self.batch_state = "invalidated"
                self.render_table()
                self.render_log()
                self.set_status("invalidated")
            except Exception as exc:
                messagebox.showerror(self.t("params_error"), self.error_text(exc), parent=dlg)

        def save(value):
            path = filedialog.asksaveasfilename(parent=dlg, defaultextension=".dat")
            if path:
                self.file_action(lambda: value().save_to_file(path))

        for row, label, arg, obj in ((2, "NN", True, lambda: self.nn), (3, self.t("salt"), False, lambda: self.salt)):
            ttk.Button(panel, text=self.t("load_param", label=label), command=lambda arg=arg: load(arg)).grid(row=row, column=0, sticky="ew", padx=(0, 8), pady=4)
            ttk.Button(panel, text=self.t("save_param", label=label), command=lambda obj=obj: save(obj)).grid(row=row, column=1, sticky="ew", pady=4)
        dlg.bind("<Escape>", lambda _event: dlg.destroy())
        dlg.wait_visibility()
        dlg.grab_set()


def main():
    import sys

    if "--self-test" in sys.argv:
        nn, salt = bundled_parameters()
        r = evaluate("smoke", EXAMPLE, "1e-6", "0.05", "0.002", nn, salt)
        return 0 if math.isfinite(r.Tm_std) and math.isfinite(r.Tm_salt) else 1
    root = tk.Tk()
    app = App(root)
    if "--smoke-gui" in sys.argv:
        from .smoke import smoke_gui
        try:
            smoke_gui(app)
        finally:
            root.destroy()
        return 0
    root.mainloop()
    return 0
