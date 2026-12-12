"""Desktop entry point for the fixed-model validation report."""
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .validation import validate, write_report


def open_validation(app):
    dlg = tk.Toplevel(app.root)
    dlg.title(app.t("validation"))
    dlg.transient(app.root)
    panel = ttk.Frame(dlg, padding=18)
    panel.pack(fill="both", expand=True)
    panel.columnconfigure(1, weight=1)
    src, profile, status = (tk.StringVar(master=dlg) for _ in range(3))
    status.set(app.t("validation_hint"))
    jobs = queue.Queue()
    buttons = []

    def choose(var, types):
        file = filedialog.askopenfilename(parent=dlg, filetypes=types)
        if file:
            var.set(file)

    def add(row, key, var, types):
        button = ttk.Button(panel, text=app.t(key), command=lambda: choose(var, types))
        button.grid(row=row, column=0, sticky="ew", padx=(0, 8), pady=4)
        ttk.Entry(panel, textvariable=var, width=46).grid(row=row, column=1, sticky="ew")
        buttons.append(button)

    add(0, "validation_input", src, [("CSV / Excel", "*.csv *.xlsx")])
    add(1, "validation_profile", profile, [(app.t("params"), "*.csv *.dat")])
    ttk.Label(panel, textvariable=status, wraplength=480).grid(row=3, columnspan=2, sticky="w", pady=(9, 0))

    def finish():
        try:
            result, error = jobs.get_nowait()
        except queue.Empty:
            dlg.after(90, finish)
            return
        for button in buttons:
            button.state(["!disabled"])
        if error is not None:
            status.set(app.t("validation_hint"))
            messagebox.showerror(app.t("validation"), app.error_text(error), parent=dlg)
        else:
            summary = result.metrics[0]
            message = app.t("validation_done", n=summary.n, rmse=summary.rmse_c, mae=summary.mae_c)
            if result.profile_name:
                message += "\n" + app.t("validation_compare", rmse=result.metrics[1].rmse_c, mae=result.metrics[1].mae_c)
            status.set(message)

    def report():
        if not src.get().strip():
            messagebox.showinfo(app.t("validation"), app.t("validation_hint"), parent=dlg)
            return
        source = Path(src.get().strip())
        compare = Path(profile.get().strip()) if profile.get().strip() else None
        target = filedialog.asksaveasfilename(parent=dlg, title=app.t("validation_export"),
            initialdir=str(source.parent), initialfile=source.stem + "-validation.xlsx",
            defaultextension=".xlsx", filetypes=[("Excel", "*.xlsx")], confirmoverwrite=True)
        if not target:
            return
        for button in buttons:
            button.state(["disabled"])
        status.set(app.t("busy"))
        def worker():
            try:
                result = validate(source, compare)
                write_report(result, source, target, profile_path=compare, overwrite=True)
                jobs.put((result, None))
            except Exception as exc:
                jobs.put((None, exc.with_traceback(None)))
        threading.Thread(target=worker, daemon=True).start()
        dlg.after(90, finish)

    save = ttk.Button(panel, text=app.t("validation_export"), command=report, style="Accent.TButton")
    save.grid(row=2, columnspan=2, sticky="w", pady=(7, 0))
    buttons.append(save)
    dlg.wait_visibility()
    dlg.grab_set()
