"""Fenêtre d'aperçu d'un PDF généré (rendu image, aucun fichier écrit dans le dossier de sortie)."""
from __future__ import annotations

import io
import os
import tempfile

import customtkinter as ctk
from PIL import Image

from .. import pdf_engine

ZOOMS = {"75 %": 80, "100 %": 110, "150 %": 165}


class PreviewWindow(ctk.CTkToplevel):
    def __init__(self, master, pdf_data: bytes, title: str) -> None:
        super().__init__(master)
        self.title(title)
        self.geometry("960x860")
        self.pdf_data = pdf_data
        self.page_index = 0
        self.dpi = ZOOMS["100 %"]
        self._images: list[ctk.CTkImage] = []

        bar = ctk.CTkFrame(self)
        bar.pack(fill="x", padx=8, pady=(8, 0))
        self.prev_btn = ctk.CTkButton(bar, text="◀ Page précédente", width=140, command=lambda: self._go(-1))
        self.prev_btn.pack(side="left", padx=4, pady=6)
        self.page_label = ctk.CTkLabel(bar, text="")
        self.page_label.pack(side="left", padx=10)
        self.next_btn = ctk.CTkButton(bar, text="Page suivante ▶", width=140, command=lambda: self._go(1))
        self.next_btn.pack(side="left", padx=4)
        ctk.CTkButton(bar, text="Ouvrir dans le lecteur PDF", width=180, command=self._open_external).pack(side="right", padx=4)
        self.zoom_menu = ctk.CTkOptionMenu(bar, values=list(ZOOMS), width=90, command=self._set_zoom)
        self.zoom_menu.set("100 %")
        self.zoom_menu.pack(side="right", padx=4)
        ctk.CTkLabel(bar, text="Zoom").pack(side="right")

        self.scroll = ctk.CTkScrollableFrame(self)
        self.scroll.pack(fill="both", expand=True, padx=8, pady=8)
        self.image_label = ctk.CTkLabel(self.scroll, text="")
        self.image_label.pack()
        self._pages = pdf_engine.render_pages(pdf_data, self.dpi)
        self._show()
        self.after(150, self.focus)

    def _set_zoom(self, label: str) -> None:
        self.dpi = ZOOMS[label]
        self._pages = pdf_engine.render_pages(self.pdf_data, self.dpi)
        self._show()

    def _go(self, delta: int) -> None:
        self.page_index = max(0, min(len(self._pages) - 1, self.page_index + delta))
        self._show()

    def _show(self) -> None:
        image = Image.open(io.BytesIO(self._pages[self.page_index]))
        ctk_image = ctk.CTkImage(light_image=image, dark_image=image, size=image.size)
        self._images = [ctk_image]  # garde une référence
        self.image_label.configure(image=ctk_image)
        self.page_label.configure(text=f"Page {self.page_index + 1} / {len(self._pages)}")
        self.prev_btn.configure(state="normal" if self.page_index > 0 else "disabled")
        self.next_btn.configure(state="normal" if self.page_index < len(self._pages) - 1 else "disabled")

    def _open_external(self) -> None:
        handle = tempfile.NamedTemporaryFile(prefix="apercu_cerfa_", suffix=".pdf", delete=False)
        handle.write(self.pdf_data)
        handle.close()
        os.startfile(handle.name)  # type: ignore[attr-defined]
