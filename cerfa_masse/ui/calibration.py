"""Mode Calibrage : règle les positions (x, y) des champs sur le PDF, sans recompiler l'application.

Les positions modifiées ici sont celles du mode « coordonnées » (PDF aplatis). Elles sont conservées dans le
profil ; il suffit ensuite de l'enregistrer (JSON) pour les réutiliser.
"""
from __future__ import annotations

import dataclasses
import io
import tkinter as tk
from tkinter import messagebox
from typing import Callable

import customtkinter as ctk
from PIL import Image, ImageTk

from .. import pdf_engine
from ..profile import Field, Profile

ZOOMS = {"75 %": 0.75, "100 %": 1.0, "125 %": 1.25, "150 %": 1.5, "200 %": 2.0}
STEPS = ["0.1", "0.5", "1", "5"]
COLOR_TEXT = "#1f6feb"
COLOR_BOX = "#1a7f37"
COLOR_SELECTED = "#d1242f"


def _num(text: str) -> float:
    return float(text.strip().replace(",", "."))


class CalibrationWindow(ctk.CTkToplevel):
    def __init__(
        self,
        master,
        template: bytes,
        profile: Profile,
        get_values: Callable[[], dict | None],
        on_change: Callable[[], None],
    ) -> None:
        super().__init__(master)
        self.title("Calibrage - positions des champs")
        self.geometry("1280x900")
        self.template = template
        self.profile = profile
        self.get_values = get_values
        self.on_change = on_change
        self.page = 0
        self.zoom = 1.25
        self.selected: Field | None = None
        self.show_text = tk.BooleanVar(value=False)
        self.show_grid = tk.BooleanVar(value=True)
        self.step_var = tk.StringVar(value="0.5")
        self.pos_vars = {k: tk.StringVar() for k in ("x", "y", "w", "h", "size")}
        self.mouse_var = tk.StringVar(value="x = -   y = -")
        self._photo: ImageTk.PhotoImage | None = None
        self._render_job: str | None = None
        self._drag_last: tuple[float, float] | None = None
        self._page_size = (595.0, 842.0)
        self._buttons: dict[str, ctk.CTkButton] = {}
        doc = pdf_engine.open_pdf(template)
        self.page_count = len(doc)
        doc.close()

        self._build()
        self._refresh_list()
        self._render()
        self.after(150, self.focus)

    # ------------------------------------------------------------------ UI
    def _build(self) -> None:
        left = ctk.CTkFrame(self, width=330)
        left.pack(side="left", fill="y", padx=(8, 4), pady=8)
        left.pack_propagate(False)

        top = ctk.CTkFrame(left, fg_color="transparent")
        top.pack(fill="x", padx=6, pady=(8, 2))
        ctk.CTkLabel(top, text="Page").pack(side="left")
        self.page_menu = ctk.CTkOptionMenu(
            top, values=[str(i + 1) for i in range(self.page_count)], width=70, command=self._set_page
        )
        self.page_menu.pack(side="left", padx=6)
        ctk.CTkLabel(top, text="Zoom").pack(side="left", padx=(8, 0))
        zoom_menu = ctk.CTkOptionMenu(top, values=list(ZOOMS), width=90, command=self._set_zoom)
        zoom_menu.set("125 %")
        zoom_menu.pack(side="left", padx=6)

        ctk.CTkLabel(left, text="Champs de la page (cliquer pour choisir)", anchor="w").pack(fill="x", padx=8, pady=(6, 0))
        self.list_frame = ctk.CTkScrollableFrame(left, height=330)
        self.list_frame.pack(fill="x", padx=6, pady=4)

        box = ctk.CTkFrame(left)
        box.pack(fill="x", padx=6, pady=6)
        self.sel_label = ctk.CTkLabel(box, text="Aucun champ sélectionné", anchor="w", wraplength=290, justify="left")
        self.sel_label.grid(row=0, column=0, columnspan=4, sticky="w", padx=8, pady=(6, 4))
        for i, (key, text) in enumerate((("x", "X"), ("y", "Y"), ("w", "Larg."), ("h", "Haut."), ("size", "Taille"))):
            r, c = 1 + i // 2, (i % 2) * 2
            ctk.CTkLabel(box, text=text, width=40, anchor="e").grid(row=r, column=c, padx=(6, 2), pady=2)
            entry = ctk.CTkEntry(box, textvariable=self.pos_vars[key], width=70)
            entry.grid(row=r, column=c + 1, padx=(0, 6), pady=2)
            entry.bind("<Return>", lambda _e: self._apply_entries())
        ctk.CTkButton(box, text="Appliquer", width=80, command=self._apply_entries).grid(row=3, column=2, columnspan=2, pady=4)

        pad = ctk.CTkFrame(box, fg_color="transparent")
        pad.grid(row=4, column=0, columnspan=4, pady=(4, 8))
        ctk.CTkButton(pad, text="▲", width=40, command=lambda: self._nudge(0, -1)).grid(row=0, column=1)
        ctk.CTkButton(pad, text="◀", width=40, command=lambda: self._nudge(-1, 0)).grid(row=1, column=0)
        ctk.CTkButton(pad, text="▼", width=40, command=lambda: self._nudge(0, 1)).grid(row=1, column=1, padx=2, pady=2)
        ctk.CTkButton(pad, text="▶", width=40, command=lambda: self._nudge(1, 0)).grid(row=1, column=2)
        ctk.CTkLabel(pad, text="Pas (pt)").grid(row=0, column=3, padx=(14, 4))
        ctk.CTkOptionMenu(pad, values=STEPS, variable=self.step_var, width=70).grid(row=1, column=3, padx=(14, 4))

        ctk.CTkSwitch(left, text="Aperçu du texte / des croix (mode coordonnées)", variable=self.show_text,
                      command=self._render).pack(anchor="w", padx=10, pady=(6, 2))
        ctk.CTkSwitch(left, text="Grille (10 pt / 50 pt)", variable=self.show_grid, command=self._draw_overlay).pack(
            anchor="w", padx=10, pady=2)
        ctk.CTkLabel(
            left, anchor="w", justify="left", wraplength=300, text_color="gray40",
            text=("Clic sur un cadre : le sélectionne. Clic dans le vide : place le champ sélectionné à cet endroit. "
                  "Glisser : déplace. Flèches du clavier : ajustement fin (Maj : ×5)."),
        ).pack(fill="x", padx=10, pady=6)
        ctk.CTkButton(left, text="Fermer", command=self.destroy, fg_color="gray40", hover_color="gray30").pack(
            side="bottom", pady=10)
        ctk.CTkLabel(left, textvariable=self.mouse_var, font=ctk.CTkFont(family="Consolas", size=12)).pack(
            side="bottom", pady=2)

        right = ctk.CTkFrame(self)
        right.pack(side="left", fill="both", expand=True, padx=(4, 8), pady=8)
        self.canvas = tk.Canvas(right, bg="#808080", highlightthickness=0)
        vbar = tk.Scrollbar(right, orient="vertical", command=self.canvas.yview)
        hbar = tk.Scrollbar(right, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=vbar.set, xscrollcommand=hbar.set)
        vbar.pack(side="right", fill="y")
        hbar.pack(side="bottom", fill="x")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<Button-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", lambda _e: setattr(self, "_drag_last", None))
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(-1 * (e.delta // 120), "units"))
        self.canvas.bind("<Shift-MouseWheel>", lambda e: self.canvas.xview_scroll(-1 * (e.delta // 120), "units"))
        for key, dx, dy in (("Left", -1, 0), ("Right", 1, 0), ("Up", 0, -1), ("Down", 0, 1)):
            self.bind(f"<{key}>", lambda e, dx=dx, dy=dy: self._key_nudge(dx, dy))
            self.bind(f"<Shift-{key}>", lambda e, dx=dx, dy=dy: self._key_nudge(dx * 5, dy * 5))

    # ------------------------------------------------------------ list/selection
    def _page_fields(self) -> list[Field]:
        return [f for f in self.profile.fields if f.page == self.page]

    def _refresh_list(self) -> None:
        for child in self.list_frame.winfo_children():
            child.destroy()
        self._buttons.clear()
        for f in self._page_fields():
            btn = ctk.CTkButton(
                self.list_frame, text=f"{'☐' if f.type == 'checkbox' else '✎'} {f.label}", anchor="w", height=26,
                fg_color="transparent", text_color=("gray10", "gray90"), hover_color=("gray80", "gray30"),
                command=lambda f=f: self._select(f),
            )
            btn.pack(fill="x", pady=1)
            self._buttons[f.id] = btn
        self._highlight_button()

    def _highlight_button(self) -> None:
        for fid, btn in self._buttons.items():
            on = self.selected is not None and self.selected.id == fid
            btn.configure(fg_color=("#cfe3ff", "#1f538d") if on else "transparent")

    def _select(self, field: Field | None) -> None:
        self.selected = field
        self._highlight_button()
        self._load_entries()
        self._draw_overlay()

    def _load_entries(self) -> None:
        f = self.selected
        if f is None:
            self.sel_label.configure(text="Aucun champ sélectionné")
            for var in self.pos_vars.values():
                var.set("")
            return
        x0, y0, x1, y1 = f.rect
        self.sel_label.configure(text=f"{f.label}\n(id : {f.id}, colonne : {f.column or '-'})")
        self.pos_vars["x"].set(f"{x0:.1f}")
        self.pos_vars["y"].set(f"{y0:.1f}")
        self.pos_vars["w"].set(f"{x1 - x0:.1f}")
        self.pos_vars["h"].set(f"{y1 - y0:.1f}")
        self.pos_vars["size"].set("" if f.size is None else f"{f.size:g}")

    def _apply_entries(self) -> None:
        f = self.selected
        if f is None:
            return
        try:
            x, y, w, h = (_num(self.pos_vars[k].get()) for k in ("x", "y", "w", "h"))
            size_text = self.pos_vars["size"].get().strip()
            size = _num(size_text) if size_text else None
        except ValueError:
            messagebox.showerror("Valeur invalide", "Saisissez des nombres (ex. 120.5).", parent=self)
            return
        f.rect = [x, y, x + max(w, 1.0), y + max(h, 1.0)]
        f.size = size
        self._changed()

    def _changed(self) -> None:
        self.on_change()
        self._load_entries()
        self._draw_overlay()
        if self.show_text.get():
            if self._render_job:
                self.after_cancel(self._render_job)
            self._render_job = self.after(350, self._render)

    # ------------------------------------------------------------ moves
    def _move(self, dx: float, dy: float) -> None:
        f = self.selected
        if f is None:
            return
        x0, y0, x1, y1 = f.rect
        f.rect = [x0 + dx, y0 + dy, x1 + dx, y1 + dy]
        self._changed()

    def _nudge(self, sx: float, sy: float) -> None:
        try:
            step = _num(self.step_var.get())
        except ValueError:
            step = 0.5
        self._move(sx * step, sy * step)

    def _key_nudge(self, sx: float, sy: float) -> None:
        if isinstance(self.focus_get(), (tk.Entry, tk.Text)):
            return
        self._nudge(sx, sy)

    # ------------------------------------------------------------ canvas
    def _pt(self, event) -> tuple[float, float]:
        return self.canvas.canvasx(event.x) / self.zoom, self.canvas.canvasy(event.y) / self.zoom

    def _on_motion(self, event) -> None:
        x, y = self._pt(event)
        self.mouse_var.set(f"x = {x:6.1f}   y = {y:6.1f}")

    def _on_press(self, event) -> None:
        self.canvas.focus_set()
        x, y = self._pt(event)
        hits = [f for f in self._page_fields() if f.rect[0] - 1 <= x <= f.rect[2] + 1 and f.rect[1] - 1 <= y <= f.rect[3] + 1]
        if hits:
            hits.sort(key=lambda f: (f.rect[2] - f.rect[0]) * (f.rect[3] - f.rect[1]))
            self._select(hits[0])
        elif self.selected is not None and self.selected.page == self.page:
            x0, y0, x1, y1 = self.selected.rect
            self._move(x - (x0 + x1) / 2, y - (y0 + y1) / 2)
        self._drag_last = (x, y)

    def _on_drag(self, event) -> None:
        if self._drag_last is None or self.selected is None:
            return
        x, y = self._pt(event)
        self._move(x - self._drag_last[0], y - self._drag_last[1])
        self._drag_last = (x, y)
        self._on_motion(event)

    def _set_page(self, value: str) -> None:
        self.page = int(value) - 1
        self.selected = None
        self._refresh_list()
        self._load_entries()
        self._render()

    def _set_zoom(self, label: str) -> None:
        self.zoom = ZOOMS[label]
        self._render()

    def _dummy_values(self) -> dict:
        values: dict = {}
        for f in self.profile.fields:
            if f.type == "checkbox":
                values[f.id] = True
            elif f.type == "zip":
                values[f.id] = "75011"
            elif f.type == "date":
                values[f.id] = "15/01/2026"
            else:
                values[f.id] = f.label[:28]
        return values

    def _render(self) -> None:
        self._render_job = None
        data = self.template
        if self.show_text.get():
            values = self.get_values() or self._dummy_values()
            try:
                data = pdf_engine.fill_pdf(
                    self.template, dataclasses.replace(self.profile, pages=[]), values, pdf_engine.MODE_COORDS, False
                )
            except Exception as exc:
                messagebox.showerror("Aperçu impossible", str(exc), parent=self)
        png, width, height = pdf_engine.render_page(data, self.page, dpi=int(72 * self.zoom))
        self._photo = ImageTk.PhotoImage(Image.open(io.BytesIO(png)))
        self.canvas.delete("bg")
        self.canvas.create_image(0, 0, anchor="nw", image=self._photo, tags="bg")
        self.canvas.tag_lower("bg")
        self.canvas.configure(scrollregion=(0, 0, width * self.zoom, height * self.zoom))
        self._page_size = (width, height)
        self._draw_overlay()

    def _draw_overlay(self) -> None:
        z = self.zoom
        self.canvas.delete("overlay")
        if self.show_grid.get():
            width, height = self._page_size
            for v in range(0, int(width) + 1, 10):
                major = v % 50 == 0
                self.canvas.create_line(v * z, 0, v * z, height * z, fill="#5b8def" if major else "#a9c0f0",
                                        tags="overlay", stipple="" if major else "gray25")
                if major:
                    self.canvas.create_text(v * z + 2, 2, text=str(v), anchor="nw", fill="#2a4fb0",
                                            font=("Segoe UI", 7), tags="overlay")
            for v in range(0, int(height) + 1, 10):
                major = v % 50 == 0
                self.canvas.create_line(0, v * z, width * z, v * z, fill="#5b8def" if major else "#a9c0f0",
                                        tags="overlay", stipple="" if major else "gray25")
                if major:
                    self.canvas.create_text(2, v * z + 1, text=str(v), anchor="nw", fill="#2a4fb0",
                                            font=("Segoe UI", 7), tags="overlay")
        for f in self._page_fields():
            x0, y0, x1, y1 = (v * z for v in f.rect)
            selected = self.selected is not None and self.selected.id == f.id
            color = COLOR_SELECTED if selected else (COLOR_BOX if f.type == "checkbox" else COLOR_TEXT)
            self.canvas.create_rectangle(x0, y0, x1, y1, outline=color, width=2 if selected else 1, tags="overlay")
            if selected or f.type != "checkbox":
                self.canvas.create_text(x0, y0 - 1, text=f.id, anchor="sw", fill=color, font=("Segoe UI", 7), tags="overlay")
