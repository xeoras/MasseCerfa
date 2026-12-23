"""Lecture d'un classeur Excel (.xlsx) avec openpyxl."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import openpyxl


class ExcelError(Exception):
    """Fichier Excel illisible (message en français)."""


def normalize(name: Any) -> str:
    """Clé de comparaison d'en-têtes : sans accents, casse, espaces, apostrophes ni tirets bas."""
    text = unicodedata.normalize("NFKD", str(name))
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    text = text.replace("’", "'").replace("_", " ")
    return re.sub(r"\s+", " ", text).strip()


@dataclass
class ExcelRow:
    number: int                  # numéro de ligne dans Excel
    cells: dict[str, Any]        # clé = en-tête normalisé


@dataclass
class SheetData:
    headers: list[str]           # en-têtes d'origine
    rows: list[ExcelRow]

    @property
    def header_keys(self) -> set[str]:
        return {normalize(h) for h in self.headers}

    def row(self, number: int) -> ExcelRow | None:
        for item in self.rows:
            if item.number == number:
                return item
        return None


def _open(path: str | Path, **kwargs: Any) -> openpyxl.Workbook:
    try:
        return openpyxl.load_workbook(path, **kwargs)
    except PermissionError:
        raise ExcelError("Fichier Excel verrouillé : fermez-le dans Excel puis réessayez.") from None
    except FileNotFoundError:
        raise ExcelError(f"Fichier introuvable : {path}") from None
    except Exception as exc:  # zipfile.BadZipFile, InvalidFileException...
        raise ExcelError(f"Fichier .xlsx illisible : {exc}") from exc


def list_sheets(path: str | Path) -> list[str]:
    wb = _open(path, read_only=True)
    try:
        return list(wb.sheetnames)
    finally:
        wb.close()


def read_sheet(path: str | Path, sheet: str, header_row: int = 1) -> SheetData:
    wb = _open(path, read_only=True, data_only=True)
    try:
        if sheet not in wb.sheetnames:
            raise ExcelError(f"Onglet « {sheet} » introuvable.")
        ws = wb[sheet]
        headers: list[str] = []
        keys: list[str] = []
        rows: list[ExcelRow] = []
        for number, values in enumerate(ws.iter_rows(values_only=True), start=1):
            if number < header_row:
                continue
            if number == header_row:
                for value in values:
                    headers.append("" if value is None else str(value).strip())
                keys = [normalize(h) for h in headers]
                continue
            if all(v is None or (isinstance(v, str) and not v.strip()) for v in values):
                continue
            cells: dict[str, Any] = {}
            for key, value in zip(keys, values):
                if key and key not in cells:
                    cells[key] = value
            rows.append(ExcelRow(number=number, cells=cells))
        if not headers:
            raise ExcelError(f"La ligne d'en-têtes ({header_row}) est vide ou absente de l'onglet « {sheet} ».")
        return SheetData(headers=[h for h in headers if h], rows=rows)
    finally:
        wb.close()
