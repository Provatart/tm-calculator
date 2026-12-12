"""Responsive single-calculation results, independent of the scientific model."""
import math
import tkinter as tk
from tkinter import font

from .i18n import tr

TEXT = {
    "reference": ("Reference Tm", "Стандартная Tm"),
    "reference_note": ("1 M NaCl · no Mg²⁺", "1 М NaCl · без Mg²⁺"),
    "adjusted": ("Salt-adjusted Tm", "Tm с поправкой на соли"),
    "against_ref": ("vs. reference", "к стандарту"),
    "length": ("Length", "Длина"),
    "gc": ("GC content", "Доля GC"),
    "self": ("Self-complementary", "Самокомплементарная"),
    "unit_nt": ("nt", "нт"),
    "metrics": ("THERMODYNAMICS", "ТЕРМОДИНАМИКА"),
    "ref_col": ("Reference", "Стандарт"),
    "salt_col": ("Working conditions", "Рабочие условия"),
    "dh": ("ΔH · kcal/mol", "ΔH · ккал/моль"),
    "ds": ("ΔS · cal/(mol·K)", "ΔS · кал/(моль·К)"),
    "dg": ("ΔG₃₇ · kcal/mol", "ΔG₃₇ · ккал/моль"),
    "ks": ("KS", "KS"),
}


class ResultPanel(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, borderwidth=0, highlightthickness=0)
        family = font.nametofont("TkDefaultFont", root=self).actual("family")
        self.fonts = {
            "small": font.Font(root=self, family=family, size=9),
            "label": font.Font(root=self, family=family, size=10, weight="bold"),
            "large": font.Font(root=self, family=family, size=27, weight="bold"),
            "number": font.Font(root=self, family=family, size=10),
        }
        self.paint = [(self, {"background": "page"})]
        self.labels = {}
        self.static = {}
        self.grid_columnconfigure((0, 1), weight=1, uniform="tm")

        for column, title, note, ink in (
            (0, "reference", "reference_note", "ink"),
            (1, "adjusted", "delta", "accent"),
        ):
            card = self.box(self, "card", border=True)
            card.grid(row=0, column=column, sticky="nsew", padx=(0, 5) if column == 0 else (5, 0))
            card.columnconfigure(0, weight=1)
            rule = self.box(card, "stripe" if column == 0 else "accent", height=3)
            rule.grid(row=0, column=0, sticky="ew")
            self.label(card, title, "label", "card", "muted", text_key=title).grid(row=1, column=0, sticky="w", padx=13, pady=(6, 0))
            self.label(card, "value_" + title, "large", "card", ink).grid(row=2, column=0, sticky="w", padx=13)
            self.label(card, note, "small", "card", "muted", text_key=note if column == 0 else None).grid(
                row=3, column=0, sticky="w", padx=13, pady=(0, 7))

        stats = self.box(self, "stripe", border=True)
        stats.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 8))
        stats.columnconfigure((0, 1, 2), weight=1, uniform="metadata")
        for column, key in enumerate(("length", "gc", "self")):
            cell = self.box(stats, "stripe")
            cell.grid(row=0, column=column, sticky="ew", padx=(12, 6), pady=5)
            self.label(cell, key, "small", "stripe", "muted", text_key=key).pack(anchor="w")
            self.label(cell, "value_" + key, "label", "stripe", "ink").pack(anchor="w")

        table = self.box(self, "card", border=True)
        table.grid(row=2, column=0, columnspan=2, sticky="ew")
        table.columnconfigure(0, weight=2, minsize=170)
        table.columnconfigure((1, 2), weight=1, uniform="conditions", minsize=145)
        for column, key in enumerate(("metrics", "ref_col", "salt_col")):
            self.label(table, key, "label", "stripe", "muted", text_key=key).grid(
                row=0, column=column, sticky="ew", ipady=5, ipadx=0)
        for row, key in enumerate(("dh", "ds", "dg", "ks"), 1):
            surface = "card" if row % 2 else "stripe"
            self.label(table, key, "number", surface, "ink", text_key=key).grid(row=row, column=0, sticky="ew", ipady=3)
            for column, prefix in enumerate(("ref_", "salt_"), 1):
                self.label(table, prefix + key, "number", surface, "ink").grid(row=row, column=column, sticky="ew", ipady=3)

    def box(self, parent, surface, border=False, **kwargs):
        widget = tk.Frame(parent, highlightthickness=1 if border else 0, borderwidth=0, **kwargs)
        colors = {"background": surface}
        if border:
            colors.update(highlightbackground="border", highlightcolor="border")
        self.paint.append((widget, colors))
        return widget

    def label(self, parent, key, size, surface, ink, text_key=None):
        widget = tk.Label(parent, font=self.fonts[size], anchor="w", padx=10 if key in ("metrics", "ref_col", "salt_col", "dh", "ds", "dg", "ks") or key.startswith(("ref_", "salt_")) else 0, pady=0, borderwidth=0)
        self.labels[key] = widget
        if text_key:
            self.static[key] = text_key
        self.paint.append((widget, {"background": surface, "foreground": ink}))
        return widget

    def apply_palette(self, *, page, card, ink, muted, border, stripe, accent):
        palette = {"page": page, "card": card, "ink": ink, "muted": muted,
                   "border": border, "stripe": stripe, "accent": accent}
        for widget, colors in self.paint:
            widget.configure(**{option: palette[value] for option, value in colors.items()})

    def render(self, result, language, temperature):
        def loc(key):
            return TEXT[key][language == "ru"]

        for key, text_key in self.static.items():
            self.labels[key].configure(text=loc(text_key))
        values = {}
        if result is not None:
            r = result
            delta = r.Tm_salt - r.Tm_std
            values = {
                "value_reference": temperature(r.Tm_std),
                "value_adjusted": temperature(r.Tm_salt),
                "delta": f"ΔTm  {f'{delta:+.2f} °C' if math.isfinite(delta) else temperature(delta)}  {loc('against_ref')}",
                "value_length": f"{r.length} {loc('unit_nt')}",
                "value_gc": f"{r.gc:.1%}",
                "value_self": tr(language, "yes" if r.is_self_comp else "no"),
                "ref_dh": f"{r.dH_std:.4f}", "salt_dh": f"{r.dH_std:.4f}",
                "ref_ds": f"{r.dS_std:.4f}", "salt_ds": f"{r.dS_salt:.4f}",
                "ref_dg": f"{r.dG37_std:.4f}", "salt_dg": f"{r.dG37_salt:.4f}",
                "ref_ks": f"{r.KS_ref:.6e}", "salt_ks": f"{r.KS_cond:.6e}",
            }
        for key, widget in self.labels.items():
            if key not in self.static:
                widget.configure(text=values.get(key, "—"))
