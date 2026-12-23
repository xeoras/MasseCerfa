"""Éditeur de profil JSON (validation avant application)."""
from __future__ import annotations

from tkinter import filedialog, messagebox
from typing import Callable

import customtkinter as ctk

from ..profile import Profile, ProfileError, profile_from_json


class JsonEditor(ctk.CTkToplevel):
    def __init__(self, master, text: str, on_apply: Callable[[Profile], None]) -> None:
        super().__init__(master)
        self.title("Éditer le profil JSON")
        self.geometry("900x700")
        self.on_apply = on_apply

        ctk.CTkLabel(
            self,
            text=("Chaque champ : « column » = en-tête Excel, « acro » = champ AcroForm, « rect » = [x0, y0, x1, y1] en points "
                  "(origine en haut à gauche) pour le mode coordonnées."),
            wraplength=860, justify="left",
        ).pack(anchor="w", padx=12, pady=(10, 4))
        self.box = ctk.CTkTextbox(self, font=ctk.CTkFont(family="Consolas", size=12), wrap="none")
        self.box.pack(fill="both", expand=True, padx=12, pady=4)
        self.box.insert("1.0", text)

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=12, pady=10)
        ctk.CTkButton(bar, text="Valider", width=110, command=self._validate).pack(side="left", padx=(0, 6))
        ctk.CTkButton(bar, text="Appliquer et fermer", width=160, command=self._apply).pack(side="left", padx=6)
        ctk.CTkButton(bar, text="Enregistrer sous…", width=150, command=self._save_as).pack(side="left", padx=6)
        ctk.CTkButton(bar, text="Annuler", width=100, fg_color="gray40", hover_color="gray30", command=self.destroy).pack(side="right")
        self.after(150, self.focus)

    def _parse(self) -> Profile | None:
        try:
            return profile_from_json(self.box.get("1.0", "end"))
        except ProfileError as exc:
            messagebox.showerror("Profil invalide", str(exc), parent=self)
            return None

    def _validate(self) -> None:
        if self._parse() is not None:
            messagebox.showinfo("Profil valide", "Le profil est valide.", parent=self)

    def _apply(self) -> None:
        profile = self._parse()
        if profile is not None:
            self.on_apply(profile)
            self.destroy()

    def _save_as(self) -> None:
        if self._parse() is None:
            return
        path = filedialog.asksaveasfilename(
            parent=self, defaultextension=".json", initialfile="profil_13948.json", filetypes=[("Profil JSON", "*.json")]
        )
        if path:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(self.box.get("1.0", "end").rstrip() + "\n")
