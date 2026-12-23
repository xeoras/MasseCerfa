"""Fenêtre principale : un seul écran pour tout le flux (Excel -> modèle -> profil -> sortie -> génération)."""
from __future__ import annotations

import os
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from .. import APP_NAME, __version__, batch, pdf_engine
from ..catalog import CatalogEntry, list_entries
from ..excel_reader import ExcelError, SheetData, list_sheets, read_sheet
from ..paths import user_catalog_dir
from ..profile import Profile, ProfileError, load_profile
from ..sample import SAMPLE_SHEET, write_sample_excel
from ..settings import load_settings, save_settings
from .calibration import CalibrationWindow
from .json_editor import JsonEditor
from .preview import PreviewWindow

OTHER_PDF = "Autre PDF…"
MODE_LABELS = {
    "Automatique (champs si présents, sinon coordonnées)": pdf_engine.MODE_AUTO,
    "Champs AcroForm uniquement": pdf_engine.MODE_ACROFORM,
    "Coordonnées uniquement (PDF aplatis)": pdf_engine.MODE_COORDS,
}
OK_COLOR = ("#1a7f37", "#3fb950")
ERR_COLOR = ("#cf222e", "#ff7b72")
WARN_COLOR = ("#9a6700", "#d29922")


class MainWindow(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title(f"{APP_NAME} {__version__} - Remplissage en masse du CERFA 13948")
        self.geometry("1000x860")
        self.minsize(940, 760)

        self.settings = load_settings()
        self.entries: list[CatalogEntry] = list_entries()
        self.entry: CatalogEntry | None = None
        self.template: bytes | None = None
        self.pdf_info: pdf_engine.PdfInfo | None = None
        self.profile: Profile | None = None
        self.profile_source = ""
        self.profile_modified = False
        self.excel_path = ""
        self.sheet_cache: tuple[tuple, SheetData] | None = None
        self.worker: threading.Thread | None = None
        self.cancel_event = threading.Event()
        self.events: queue.Queue = queue.Queue()
        self.last_summary: batch.BatchSummary | None = None
        self.last_out_dir: Path | None = None

        self.excel_var = tk.StringVar()
        self.sheet_var = tk.StringVar()
        self.model_var = tk.StringVar()
        self.mode_var = tk.StringVar(value=list(MODE_LABELS)[0])
        self.out_var = tk.StringVar(value=self.settings.get("out_dir", str(Path.home() / "Documents" / "CERFA")))
        self.pattern_var = tk.StringVar(value=self.settings.get("pattern", "CERFA_13948_{Nom}.pdf"))
        self.flatten_var = tk.BooleanVar(value=self.settings.get("flatten", False))
        self.overwrite_var = tk.BooleanVar(value=self.settings.get("overwrite", False))
        self.row_var = tk.StringVar(value=str(self.settings.get("row", 2)))

        self._build()
        self._init_model()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        last_excel = self.settings.get("excel", "")
        if last_excel and os.path.exists(last_excel):
            self._set_excel(last_excel, remember=False)

    # ------------------------------------------------------------------ layout
    def _section(self, title: str) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(self)
        frame.pack(fill="x", padx=12, pady=(8, 0))
        ctk.CTkLabel(frame, text=title, font=ctk.CTkFont(size=14, weight="bold")).grid(
            row=0, column=0, columnspan=6, sticky="w", padx=10, pady=(6, 2))
        frame.grid_columnconfigure(1, weight=1)
        return frame

    def _build(self) -> None:
        # 1. Excel
        s1 = self._section("1. Fichier Excel (.xlsx)")
        ctk.CTkEntry(s1, textvariable=self.excel_var, state="readonly").grid(row=1, column=0, columnspan=2, sticky="ew", padx=(10, 6), pady=3)
        self.btn_excel = ctk.CTkButton(s1, text="Choisir…", width=100, command=self._pick_excel)
        self.btn_excel.grid(row=1, column=2, padx=3)
        self.btn_sample = ctk.CTkButton(s1, text="Créer un Excel d'exemple…", width=190, command=self._make_sample)
        self.btn_sample.grid(row=1, column=3, padx=(3, 10))
        ctk.CTkLabel(s1, text="Onglet :").grid(row=2, column=0, sticky="w", padx=(10, 4), pady=(0, 6))
        self.sheet_menu = ctk.CTkOptionMenu(s1, values=["-"], variable=self.sheet_var, width=220, command=lambda _v: self._on_sheet_change())
        self.sheet_menu.grid(row=2, column=1, sticky="w", pady=(0, 6))
        self.excel_info = ctk.CTkLabel(s1, text="", anchor="w", justify="left", wraplength=880)
        self.excel_info.grid(row=3, column=0, columnspan=6, sticky="w", padx=10, pady=(0, 6))

        # 2. Modèle CERFA
        s2 = self._section("2. Modèle CERFA (PDF)")
        ctk.CTkLabel(s2, text="Modèle :").grid(row=1, column=0, sticky="w", padx=(10, 4), pady=3)
        labels = [e.label for e in self.entries] + [OTHER_PDF]
        self.model_menu = ctk.CTkOptionMenu(s2, values=labels, variable=self.model_var, command=self._on_model_change)
        self.model_menu.grid(row=1, column=1, sticky="ew", padx=(0, 6), pady=3)
        ctk.CTkLabel(s2, text="Remplissage :").grid(row=1, column=2, padx=(10, 4))
        self.mode_menu = ctk.CTkOptionMenu(s2, values=list(MODE_LABELS), variable=self.mode_var, width=330)
        self.mode_menu.grid(row=1, column=3, padx=(0, 10))
        self.pdf_info_label = ctk.CTkLabel(s2, text="", anchor="w")
        self.pdf_info_label.grid(row=2, column=0, columnspan=6, sticky="w", padx=10, pady=(0, 6))

        # 3. Profil
        s3 = self._section("3. Profil de mapping (colonnes Excel -> champs PDF)")
        self.profile_label = ctk.CTkLabel(s3, text="", anchor="w")
        self.profile_label.grid(row=1, column=0, columnspan=6, sticky="w", padx=10)
        bar = ctk.CTkFrame(s3, fg_color="transparent")
        bar.grid(row=2, column=0, columnspan=6, sticky="w", padx=6, pady=(2, 8))
        self.profile_buttons = []
        for text, cmd, width in (
            ("Charger…", self._load_profile, 90), ("Éditer (JSON)…", self._edit_profile, 120),
            ("Calibrage…", self._open_calibration, 100), ("Enregistrer sous…", self._save_profile, 140),
            ("Profil par défaut", self._reset_profile, 130), ("Dossier perso", self._open_user_dir, 110),
        ):
            btn = ctk.CTkButton(bar, text=text, width=width, command=cmd)
            btn.pack(side="left", padx=4)
            self.profile_buttons.append(btn)

        # 4. Sortie
        s4 = self._section("4. Sortie")
        ctk.CTkLabel(s4, text="Dossier :").grid(row=1, column=0, sticky="w", padx=(10, 4), pady=3)
        ctk.CTkEntry(s4, textvariable=self.out_var).grid(row=1, column=1, columnspan=2, sticky="ew", padx=(0, 6), pady=3)
        self.btn_out = ctk.CTkButton(s4, text="Choisir…", width=100, command=self._pick_out)
        self.btn_out.grid(row=1, column=3, padx=(3, 10))
        ctk.CTkLabel(s4, text="Nom des fichiers :").grid(row=2, column=0, sticky="w", padx=(10, 4), pady=3)
        ctk.CTkEntry(s4, textvariable=self.pattern_var).grid(row=2, column=1, columnspan=2, sticky="ew", padx=(0, 6), pady=3)
        ctk.CTkLabel(
            s4, text="Variables : {Nom}, {Prénom}, {ligne}… (tout en-tête de colonne Excel entre accolades)",
            text_color="gray50", anchor="w").grid(row=3, column=1, columnspan=3, sticky="w", pady=(0, 2))
        opts = ctk.CTkFrame(s4, fg_color="transparent")
        opts.grid(row=4, column=0, columnspan=6, sticky="w", padx=6, pady=(0, 6))
        self.chk_flatten = ctk.CTkCheckBox(opts, text="Aplatir les PDF en sortie (non modifiables)", variable=self.flatten_var)
        self.chk_flatten.pack(side="left", padx=6)
        self.chk_overwrite = ctk.CTkCheckBox(opts, text="Écraser les fichiers existants (sinon suffixe _2, _3…)", variable=self.overwrite_var)
        self.chk_overwrite.pack(side="left", padx=18)

        # 5. Aperçu + génération
        s5 = self._section("5. Aperçu et génération")
        ctk.CTkLabel(s5, text="Ligne Excel à tester :").grid(row=1, column=0, sticky="w", padx=(10, 4), pady=3)
        self.row_entry = ctk.CTkEntry(s5, textvariable=self.row_var, width=70)
        self.row_entry.grid(row=1, column=1, sticky="w", pady=3)
        self.btn_preview = ctk.CTkButton(s5, text="Aperçu de cette ligne", width=170, command=self._preview)
        self.btn_preview.grid(row=1, column=2, padx=6)
        self.btn_run = ctk.CTkButton(s5, text="Lancer la génération en masse", width=230, height=36,
                                     font=ctk.CTkFont(weight="bold"), command=self._start)
        self.btn_run.grid(row=1, column=3, padx=6)
        self.btn_cancel = ctk.CTkButton(s5, text="Annuler", width=100, height=36, fg_color="#b42318", hover_color="#912018",
                                        state="disabled", command=self._cancel)
        self.btn_cancel.grid(row=1, column=4, padx=(6, 10))
        self.progress = ctk.CTkProgressBar(s5)
        self.progress.set(0)
        self.progress.grid(row=2, column=0, columnspan=5, sticky="ew", padx=10, pady=(6, 2))
        self.status = ctk.CTkLabel(s5, text="Prêt.", anchor="w")
        self.status.grid(row=3, column=0, columnspan=5, sticky="w", padx=10, pady=(0, 6))

        # Résultats
        res = ctk.CTkFrame(self)
        res.pack(fill="both", expand=True, padx=12, pady=8)
        head = ctk.CTkFrame(res, fg_color="transparent")
        head.pack(fill="x", padx=6, pady=(4, 0))
        ctk.CTkLabel(head, text="Résultat / lignes en erreur", font=ctk.CTkFont(size=14, weight="bold")).pack(side="left", padx=4)
        self.btn_open_report = ctk.CTkButton(head, text="Ouvrir rapport_erreurs.csv", width=190, state="disabled", command=self._open_report)
        self.btn_open_report.pack(side="right", padx=4)
        self.btn_open_dir = ctk.CTkButton(head, text="Ouvrir le dossier", width=140, state="disabled", command=self._open_out_dir)
        self.btn_open_dir.pack(side="right", padx=4)
        self.log_box = ctk.CTkTextbox(res, height=120, font=ctk.CTkFont(family="Consolas", size=12), state="disabled")
        self.log_box.pack(fill="both", expand=True, padx=6, pady=6)

        self._locked = [
            self.btn_excel, self.btn_sample, self.sheet_menu, self.model_menu, self.mode_menu, self.btn_out,
            self.chk_flatten, self.chk_overwrite, self.btn_preview, self.btn_run, *self.profile_buttons,
        ]

    # ------------------------------------------------------------------ helpers
    def _log(self, text: str = "", clear: bool = False) -> None:
        self.log_box.configure(state="normal")
        if clear:
            self.log_box.delete("1.0", "end")
        if text:
            self.log_box.insert("end", text + "\n")
            self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _set_status(self, text: str, color=None) -> None:
        self.status.configure(text=text, text_color=color if color else ("gray10", "gray90"))

    def _lock(self, busy: bool) -> None:
        for widget in self._locked:
            widget.configure(state="disabled" if busy else "normal")
        self.btn_cancel.configure(state="normal" if busy else "disabled")

    def _refresh_profile_label(self) -> None:
        if self.profile is None:
            self.profile_label.configure(text="Aucun profil chargé.", text_color=ERR_COLOR)
            return
        mark = "  (modifié, non enregistré)" if self.profile_modified else ""
        self.profile_label.configure(
            text=f"Profil : {self.profile.name}  -  {len(self.profile.fields)} champs  -  source : {self.profile_source}{mark}",
            text_color=WARN_COLOR if self.profile_modified else ("gray10", "gray90"))

    def _set_profile(self, profile: Profile, source: str, modified: bool = False) -> None:
        self.profile = profile
        self.profile_source = source
        self.profile_modified = modified
        self._refresh_profile_label()
        self._refresh_pdf_info()
        self.sheet_cache = None
        self._update_excel_info()

    def _mark_modified(self) -> None:
        self.profile_modified = True
        self._refresh_profile_label()

    # ------------------------------------------------------------------ modèle CERFA
    def _init_model(self) -> None:
        if self.entries:
            wanted = self.settings.get("model")
            entry = next((e for e in self.entries if e.id == wanted), self.entries[0])
            self.model_var.set(entry.label)
            self._select_entry(entry)
        else:
            self.model_var.set(OTHER_PDF)
            self._refresh_profile_label()

    def _on_model_change(self, label: str) -> None:
        if label == OTHER_PDF:
            path = filedialog.askopenfilename(title="Choisir un modèle CERFA (PDF)", filetypes=[("PDF", "*.pdf")])
            if not path:
                self.model_var.set(self.entry.label if self.entry else OTHER_PDF)
                return
            try:
                data = Path(path).read_bytes()
                self.pdf_info = pdf_engine.inspect_pdf(data)
            except (OSError, pdf_engine.PdfError) as exc:
                messagebox.showerror("PDF illisible", str(exc))
                self.model_var.set(self.entry.label if self.entry else OTHER_PDF)
                return
            self.entry = None
            self.template = data
            self.model_var.set(f"PDF : {Path(path).name}")
            if self.profile is None:
                self._reset_profile(silent=True)
            self._refresh_pdf_info()
            return
        entry = next((e for e in self.entries if e.label == label), None)
        if entry is None:
            return
        if self.profile_modified and not messagebox.askyesno(
                "Profil modifié", "Changer de modèle remplace le profil actuel (modifications non enregistrées). Continuer ?"):
            self.model_var.set(self.entry.label if self.entry else label)
            return
        self._select_entry(entry)

    def _select_entry(self, entry: CatalogEntry) -> None:
        try:
            self.template = entry.read_pdf()
            self.pdf_info = pdf_engine.inspect_pdf(self.template)
            self.entry = entry
            profile = entry.load_profile()
        except (OSError, pdf_engine.PdfError, ProfileError) as exc:
            messagebox.showerror("Modèle indisponible", str(exc))
            return
        self._set_profile(profile, f"par défaut ({entry.profile_path.name if entry.profile_path else '-'})")

    def _refresh_pdf_info(self) -> None:
        if self.pdf_info is None:
            self.pdf_info_label.configure(text="")
            return
        self.pdf_info_label.configure(text=self.pdf_info.describe(self.profile))

    # ------------------------------------------------------------------ profil
    def _load_profile(self) -> None:
        path = filedialog.askopenfilename(title="Charger un profil", filetypes=[("Profil JSON", "*.json")])
        if not path:
            return
        try:
            profile = load_profile(path)
        except ProfileError as exc:
            messagebox.showerror("Profil invalide", str(exc))
            return
        self._set_profile(profile, path)

    def _reset_profile(self, silent: bool = False) -> None:
        entry = self.entry or (self.entries[0] if self.entries else None)
        if entry is None or entry.profile_path is None:
            if not silent:
                messagebox.showinfo("Profil par défaut", "Aucun profil par défaut pour ce modèle.")
            return
        if not silent and self.profile_modified and not messagebox.askyesno(
                "Profil par défaut", "Les modifications non enregistrées seront perdues. Continuer ?"):
            return
        try:
            self._set_profile(entry.load_profile(), f"par défaut ({entry.profile_path.name})")
        except ProfileError as exc:
            messagebox.showerror("Profil invalide", str(exc))

    def _edit_profile(self) -> None:
        if self.profile is None:
            return
        JsonEditor(self, self.profile.to_json(), lambda p: self._set_profile(p, self.profile_source, True))

    def _save_profile(self) -> None:
        if self.profile is None:
            return
        path = filedialog.asksaveasfilename(
            title="Enregistrer le profil", defaultextension=".json", initialfile="profil_13948.json",
            filetypes=[("Profil JSON", "*.json")])
        if not path:
            return
        try:
            self.profile.save(path)
        except OSError as exc:
            messagebox.showerror("Enregistrement impossible", str(exc))
            return
        self.profile_source = path
        self.profile_modified = False
        self._refresh_profile_label()

    def _open_calibration(self) -> None:
        if self.template is None or self.profile is None:
            messagebox.showinfo("Calibrage", "Choisissez d'abord un modèle PDF et un profil.")
            return
        CalibrationWindow(self, self.template, self.profile, self._calibration_values, self._mark_modified)

    def _calibration_values(self) -> dict | None:
        """Valeurs réelles de la ligne de test (aperçu du calibrage) ; None -> données factices."""
        if self.profile is None or not self.excel_path:
            return None
        try:
            sheet = self._read_sheet(silent=True)
            row = sheet.row(int(self.row_var.get())) if sheet else None
        except ValueError:
            return None
        if row is None:
            return None
        values, issues = batch.evaluate_row(self.profile, sheet, row)
        return None if issues else values

    def _open_user_dir(self) -> None:
        os.startfile(user_catalog_dir())  # type: ignore[attr-defined]

    # ------------------------------------------------------------------ Excel
    def _pick_excel(self) -> None:
        start = os.path.dirname(self.excel_path) if self.excel_path else None
        path = filedialog.askopenfilename(title="Choisir le fichier Excel", initialdir=start,
                                          filetypes=[("Classeur Excel", "*.xlsx *.xlsm")])
        if path:
            self._set_excel(path)

    def _set_excel(self, path: str, remember: bool = True) -> None:
        try:
            sheets = list_sheets(path)
        except ExcelError as exc:
            messagebox.showerror("Excel illisible", str(exc))
            return
        self.excel_path = path
        self.excel_var.set(path)
        self.sheet_menu.configure(values=sheets)
        preferred = self.settings.get("sheet") if self.settings.get("excel") == path else None
        self.sheet_var.set(preferred if preferred in sheets else (SAMPLE_SHEET if SAMPLE_SHEET in sheets else sheets[0]))
        self.sheet_cache = None
        self._on_sheet_change()

    def _on_sheet_change(self) -> None:
        self.sheet_cache = None
        self._update_excel_info()

    def _read_sheet(self, silent: bool = False) -> SheetData | None:
        if not self.excel_path or not self.sheet_var.get() or self.profile is None:
            return None
        try:
            stamp = os.path.getmtime(self.excel_path)
        except OSError:
            stamp = 0.0
        key = (self.excel_path, self.sheet_var.get(), self.profile.header_row, stamp)
        if self.sheet_cache and self.sheet_cache[0] == key:
            return self.sheet_cache[1]
        try:
            data = read_sheet(self.excel_path, self.sheet_var.get(), self.profile.header_row)
        except ExcelError as exc:
            if not silent:
                messagebox.showerror("Excel illisible", str(exc))
            return None
        self.sheet_cache = (key, data)
        return data

    def _update_excel_info(self) -> None:
        if not self.excel_path:
            self.excel_info.configure(text="Aucun fichier sélectionné. « Créer un Excel d'exemple » génère un modèle à remplir.",
                                      text_color="gray50")
            return
        sheet = self._read_sheet(silent=True)
        if sheet is None:
            self.excel_info.configure(text="Onglet illisible ou profil absent.", text_color=ERR_COLOR)
            return
        text = f"{len(sheet.rows)} ligne(s) de données, {len(sheet.headers)} colonne(s)."
        color = OK_COLOR
        if self.profile is not None:
            missing = batch.missing_columns(self.profile, sheet)
            if missing:
                text += f"  Colonnes manquantes ({len(missing)}) : " + ", ".join(missing)
                color = ERR_COLOR
        self.excel_info.configure(text=text, text_color=color)

    def _make_sample(self) -> None:
        if self.profile is None:
            messagebox.showinfo("Excel d'exemple", "Chargez d'abord un profil.")
            return
        path = filedialog.asksaveasfilename(
            title="Enregistrer l'Excel d'exemple", defaultextension=".xlsx", initialfile="exemple_clients_13948.xlsx",
            filetypes=[("Classeur Excel", "*.xlsx")])
        if not path:
            return
        try:
            write_sample_excel(self.profile, path)
        except (OSError, PermissionError) as exc:
            messagebox.showerror("Création impossible", str(exc))
            return
        if messagebox.askyesno("Excel d'exemple créé", f"{path}\n\nLe sélectionner comme fichier Excel de travail ?"):
            self._set_excel(path)

    # ------------------------------------------------------------------ sortie
    def _pick_out(self) -> None:
        path = filedialog.askdirectory(title="Dossier de sortie", initialdir=self.out_var.get() or None)
        if path:
            self.out_var.set(path)

    def _open_out_dir(self) -> None:
        if self.last_out_dir and self.last_out_dir.exists():
            os.startfile(self.last_out_dir)  # type: ignore[attr-defined]

    def _open_report(self) -> None:
        if self.last_summary and self.last_summary.report_path and self.last_summary.report_path.exists():
            os.startfile(self.last_summary.report_path)  # type: ignore[attr-defined]

    # ------------------------------------------------------------------ génération
    def _batch_options(self, need_out: bool) -> batch.BatchOptions | None:
        if not self.excel_path:
            messagebox.showwarning("Fichier Excel", "Choisissez d'abord un fichier Excel.")
            return None
        if self.template is None or self.profile is None:
            messagebox.showwarning("Modèle", "Choisissez un modèle PDF et un profil.")
            return None
        sheet = self._read_sheet()
        if sheet is None:
            return None
        out_dir = Path(self.out_var.get().strip() or ".")
        if need_out and not self.out_var.get().strip():
            messagebox.showwarning("Dossier de sortie", "Choisissez un dossier de sortie.")
            return None
        return batch.BatchOptions(
            sheet=sheet, template=self.template, profile=self.profile, out_dir=out_dir,
            name_pattern=self.pattern_var.get().strip() or "CERFA_{ligne}.pdf", flatten=self.flatten_var.get(),
            mode=MODE_LABELS[self.mode_var.get()], overwrite=self.overwrite_var.get(),
        )

    def _preview(self) -> None:
        opts = self._batch_options(need_out=False)
        if opts is None:
            return
        try:
            number = int(self.row_var.get())
        except ValueError:
            messagebox.showwarning("Ligne", "Saisissez un numéro de ligne Excel (ex. 2).")
            return
        row = opts.sheet.row(number)
        if row is None:
            messagebox.showwarning("Ligne", f"La ligne {number} est vide, hors plage ou correspond à l'en-tête.")
            return
        result, data = batch.generate_row(opts, row, write=False)
        if data is None:
            lines = "\n".join(f"- {i.field} : {i.reason}" for i in result.issues)
            self._log(f"Aperçu ligne {number} impossible :\n{lines}", clear=True)
            messagebox.showwarning("Ligne en erreur", f"La ligne {number} ne peut pas être générée :\n\n{lines}")
            return
        PreviewWindow(self, data, f"Aperçu - ligne {number}")

    def _start(self) -> None:
        if self.worker and self.worker.is_alive():
            return
        opts = self._batch_options(need_out=True)
        if opts is None:
            return
        if not opts.sheet.rows:
            messagebox.showinfo("Aucune donnée", "L'onglet ne contient aucune ligne de données.")
            return
        missing = batch.missing_columns(opts.profile, opts.sheet)
        if missing and not messagebox.askyesno(
                "Colonnes manquantes",
                "Colonnes absentes de l'Excel :\n- " + "\n- ".join(missing[:15]) + ("\n- …" if len(missing) > 15 else "")
                + "\n\nLes lignes concernées seront en erreur. Lancer quand même ?"):
            return
        unknown = batch.unknown_placeholders(opts.name_pattern, opts.profile, opts.sheet)
        if unknown and not messagebox.askyesno(
                "Nom de fichier", "Variables inconnues dans le nom : " + ", ".join("{%s}" % u for u in unknown)
                + "\nElles seront remplacées par du vide. Continuer ?"):
            return
        try:
            opts.out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror("Dossier de sortie", f"Création impossible : {exc}")
            return

        self.last_summary = None
        self.last_out_dir = opts.out_dir
        self.cancel_event = threading.Event()
        self.progress.set(0)
        self._log(clear=True)
        self._set_status(f"Génération de {len(opts.sheet.rows)} PDF…")
        self.btn_open_report.configure(state="disabled")
        self.btn_open_dir.configure(state="disabled")
        self._lock(True)
        self.worker = threading.Thread(target=self._work, args=(opts, self.cancel_event), daemon=True)
        self.worker.start()
        self.after(80, self._poll)

    def _work(self, opts: batch.BatchOptions, cancel: threading.Event) -> None:
        try:
            summary = batch.run_batch(opts, lambda d, t, r: self.events.put(("row", d, t, r)), cancel)
            self.events.put(("done", summary))
        except Exception as exc:
            self.events.put(("fatal", str(exc)))

    def _cancel(self) -> None:
        self.cancel_event.set()
        self._set_status("Annulation en cours (fin de la ligne courante)…", WARN_COLOR)
        self.btn_cancel.configure(state="disabled")

    def _poll(self) -> None:
        finished = False
        try:
            while True:
                event = self.events.get_nowait()
                kind = event[0]
                if kind == "row":
                    _, done, total, result = event
                    self.progress.set(done / max(total, 1))
                    if not self.cancel_event.is_set():
                        self._set_status(f"{done} / {total} ligne(s) traitée(s)…")
                    if not result.ok:
                        for issue in result.issues:
                            self._log(f"Ligne {result.row} - {issue.field} : {issue.reason}")
                elif kind == "done":
                    self._finish(event[1])
                    finished = True
                elif kind == "fatal":
                    self._lock(False)
                    self._set_status("Erreur fatale.", ERR_COLOR)
                    messagebox.showerror("Erreur", event[1])
                    finished = True
        except queue.Empty:
            pass
        if not finished:
            self.after(80, self._poll)

    def _finish(self, summary: batch.BatchSummary) -> None:
        self.last_summary = summary
        self._lock(False)
        self.btn_open_dir.configure(state="normal")
        self.btn_open_report.configure(state="normal")
        failed = len(summary.errors)
        head = "Génération annulée" if summary.cancelled else "Génération terminée"
        text = f"{head} : {summary.success} PDF généré(s), {failed} ligne(s) en erreur"
        text += f" sur {summary.done} traitée(s)" + (f" ({summary.total} au total)." if summary.cancelled else ".")
        self._set_status(text, OK_COLOR if not failed and not summary.cancelled else WARN_COLOR if not failed else ERR_COLOR)
        self._log("")
        self._log(text)
        if failed and summary.report_path:
            self._log(f"Détail des erreurs : {summary.report_path}")
        elif summary.report_path:
            self._log(f"Rapport : {summary.report_path} (aucune erreur)")

    # ------------------------------------------------------------------ fermeture
    def _on_close(self) -> None:
        if self.worker and self.worker.is_alive():
            if not messagebox.askyesno("Génération en cours", "Une génération est en cours. Annuler et quitter ?"):
                return
            self.cancel_event.set()
            self.worker.join(timeout=5)
        if self.profile_modified and not messagebox.askyesno(
                "Profil modifié", "Le profil a été modifié et non enregistré. Quitter quand même ?"):
            return
        self.settings.update(
            excel=self.excel_path, sheet=self.sheet_var.get(), out_dir=self.out_var.get(), pattern=self.pattern_var.get(),
            flatten=self.flatten_var.get(), overwrite=self.overwrite_var.get(), row=self.row_var.get(),
            model=self.entry.id if self.entry else self.settings.get("model"),
        )
        save_settings(self.settings)
        self.destroy()

