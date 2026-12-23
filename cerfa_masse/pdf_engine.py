"""Moteur PDF (PyMuPDF) : détection AcroForm, remplissage, superposition aux coordonnées, aplatissement, aperçu."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pymupdf

from .profile import Field, Profile

MODE_AUTO = "auto"
MODE_ACROFORM = "acroform"
MODE_COORDS = "coords"
MODES = (MODE_AUTO, MODE_ACROFORM, MODE_COORDS)

_CHECKABLE = (pymupdf.PDF_WIDGET_TYPE_CHECKBOX, pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON)
_REPLACEMENTS = {"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "\u00a0": " ", "…": "..."}


class PdfError(Exception):
    """Erreur de génération PDF."""


@dataclass
class PdfInfo:
    page_count: int
    widget_names: set[str]
    widget_count: int

    @property
    def has_acroform(self) -> bool:
        return self.widget_count > 0

    def describe(self, profile: Profile | None = None) -> str:
        if not self.has_acroform:
            return f"{self.page_count} page(s) - PDF aplati (sans champs) : remplissage par coordonnées."
        text = f"{self.page_count} page(s) - {self.widget_count} champs AcroForm détectés"
        if profile is not None:
            wanted = {f.acro for f in profile.fields if f.acro}
            found = len(wanted & self.widget_names)
            text += f" ({found}/{len(wanted)} utilisés par le profil)"
        return text + "."


def open_pdf(data: bytes) -> pymupdf.Document:
    try:
        return pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise PdfError(f"PDF illisible : {exc}") from exc


def inspect_pdf(data: bytes) -> PdfInfo:
    doc = open_pdf(data)
    try:
        names: set[str] = set()
        count = 0
        for page in doc:
            for widget in page.widgets() or []:
                names.add(widget.field_name)
                count += 1
        return PdfInfo(page_count=len(doc), widget_names=names, widget_count=count)
    finally:
        doc.close()


def _clean(text: str) -> str:
    for src, dst in _REPLACEMENTS.items():
        text = text.replace(src, dst)
    return text


def _fit_size(text: str, width: float, size: float, min_size: float = 5.0) -> float:
    while size > min_size and pymupdf.get_text_length(text, fontname="helv", fontsize=size) > width:
        size -= 0.5
    return size


def _fill_acro_text(widget: pymupdf.Widget, field: Field, text: str, base_size: float) -> None:
    size = field.size or base_size
    width = widget.rect.width - 4
    widget.field_value = _clean(text)
    widget.text_font = "Helv"
    widget.text_fontsize = _fit_size(widget.field_value, width, size)
    widget.text_color = (0, 0, 0)
    widget.update()


def _draw_text(page: pymupdf.Page, field: Field, text: str, base_size: float) -> None:
    x0, y0, x1, y1 = field.rect
    size = _fit_size(_clean(text), max(x1 - x0 - 4, 10), field.size or base_size)
    baseline = y0 + (y1 - y0) / 2 + size * 0.34
    page.insert_text((x0 + 2, baseline), _clean(text), fontname="helv", fontsize=size, color=(0, 0, 0))


def _draw_cross(page: pymupdf.Page, field: Field) -> None:
    x0, y0, x1, y1 = field.rect
    m = 0.9
    shape = page.new_shape()
    shape.draw_line((x0 + m, y0 + m), (x1 - m, y1 - m))
    shape.draw_line((x0 + m, y1 - m), (x1 - m, y0 + m))
    shape.finish(color=(0, 0, 0), width=1.2)
    shape.commit()


def fill_pdf(
    template: bytes,
    profile: Profile,
    values: dict[str, Any],
    mode: str = MODE_AUTO,
    flatten: bool = False,
) -> bytes:
    """Remplit le modèle avec `values` (id de champ -> texte ou booléen) et retourne le PDF."""
    if mode not in MODES:
        raise PdfError(f"Mode de remplissage inconnu : {mode}")
    doc = open_pdf(template)
    try:
        widgets: dict[str, list[pymupdf.Widget]] = {}
        pages = [doc[i] for i in range(len(doc))]  # les widgets exigent que leur page reste référencée
        if mode != MODE_COORDS:
            for page in pages:
                for widget in page.widgets() or []:
                    widgets.setdefault(widget.field_name, []).append(widget)

        for field in profile.fields:
            value = values.get(field.id)
            if value is None or value is False or value == "":
                continue
            if field.page >= len(doc):
                raise PdfError(f"Champ « {field.id} » : la page {field.page + 1} n'existe pas dans ce PDF.")

            candidates = widgets.get(field.acro, []) if field.acro else []
            if field.type == "checkbox" and field.acro_on is not None and len(candidates) > 1:
                matching = [w for w in candidates if str(w.on_state()) == field.acro_on]
                candidates = matching
            if mode == MODE_ACROFORM and not candidates:
                raise PdfError(f"Champ AcroForm « {field.acro} » introuvable dans ce PDF (champ « {field.id} »).")

            if candidates:
                widget = candidates[0]
                if field.type == "checkbox":
                    if widget.field_type not in _CHECKABLE:
                        raise PdfError(f"Le champ « {field.acro} » n'est pas une case à cocher.")
                    widget.field_value = widget.on_state()
                    widget.update()
                else:
                    _fill_acro_text(widget, field, str(value), profile.font_size)
            else:
                page = doc[field.page]
                if field.type == "checkbox":
                    _draw_cross(page, field)
                else:
                    _draw_text(page, field, str(value), profile.font_size)

        if profile.pages:
            keep = [p for p in profile.pages if 0 <= p < len(doc)]
            if not keep:
                raise PdfError("Aucune des pages demandées (output.pages) n'existe dans ce PDF.")
            doc.select(keep)
        if flatten:
            doc.bake(annots=True, widgets=True)
        return doc.tobytes(garbage=3, deflate=True)
    finally:
        doc.close()


def render_pages(data: bytes, dpi: int = 110) -> list[bytes]:
    """Retourne chaque page en PNG."""
    doc = open_pdf(data)
    try:
        return [page.get_pixmap(dpi=dpi).tobytes("png") for page in doc]
    finally:
        doc.close()


def render_page(data: bytes, page_number: int, dpi: int = 110) -> tuple[bytes, float, float]:
    """PNG d'une page + dimensions de la page en points."""
    doc = open_pdf(data)
    try:
        page = doc[page_number]
        return page.get_pixmap(dpi=dpi).tobytes("png"), page.rect.width, page.rect.height
    finally:
        doc.close()
