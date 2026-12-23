"""Génération d'un fichier Excel d'exemple à partir des colonnes d'un profil."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from .profile import Profile

SAMPLE_SHEET = "Clients"
FORMATTED_ROWS = 500

_TEXT_SAMPLES = {
    "nom": ["DUPONT", "MARTIN", "BERNARD"],
    "prenom": ["Jean", "Claire", "Luc"],
    "adresse": ["12 rue des Lilas", "5 avenue de la République", "8 chemin du Moulin"],
    "code_postal": ["75011", "01000", "33000"],
    "commune": ["Paris", "Bourg-en-Bresse", "Bordeaux"],
    "adresse_travaux": ["12 rue des Lilas", "5 avenue de la République", "8 chemin du Moulin"],
    "commune_travaux": ["Paris", "Bourg-en-Bresse", "Bordeaux"],
    "code_postal_travaux": ["75011", "01000", "33000"],
    "lieu": ["Paris", "Bourg-en-Bresse", "Bordeaux"],
}
# Cases cochées pour les 3 clients d'exemple (le reste = Non) : climatisation, logement de plus de 2 ans.
_CHECKED = {
    "local_maison": [True, False, False],
    "local_appartement": [False, True, True],
    "dans_habitation": [True, True, False],
    "dans_pieces": [False, False, True],
    "qualite_proprietaire": [True, False, True],
    "qualite_locataire": [False, True, False],
    "t_gros_oeuvre": [True, True, True],
    "t_second_oeuvre": [True, True, True],
    "t_surface": [True, True, True],
    "t_surelevation": [True, True, True],
}


def sample_rows(profile: Profile, count: int = 3) -> list[dict[str, object]]:
    """Lignes d'exemple, indexées par id de champ."""
    rows: list[dict[str, object]] = []
    for i in range(count):
        row: dict[str, object] = {}
        for f in profile.fields:
            if f.type == "checkbox":
                row[f.id] = "Oui" if _CHECKED.get(f.id, [False] * 3)[i % 3] else "Non"
            elif f.type == "date":
                row[f.id] = date(2026, 1, 15 + i)
            else:
                row[f.id] = _TEXT_SAMPLES.get(f.id, [None] * 3)[i % 3]
        rows.append(row)
    return rows


def write_excel(profile: Profile, path: str | Path, rows: list[dict[str, object]], sheet_title: str = SAMPLE_SHEET) -> Path:
    """Écrit un .xlsx dont les en-têtes sont les colonnes du profil.

    Cases : liste déroulante Oui/Non ; textes/CP : format texte (zéros initiaux conservés) ; dates : JJ/MM/AAAA.
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_title
    columns = []
    seen: set[str] = set()
    for f in profile.fields:
        if f.column and f.fixed is None and f.column not in seen:
            seen.add(f.column)
            columns.append(f)

    hr = profile.header_row
    header_fill = PatternFill("solid", fgColor="1F4E79")
    yes_no = DataValidation(type="list", formula1='"Oui,Non"', allow_blank=True)
    ws.add_data_validation(yes_no)
    for idx, f in enumerate(columns, start=1):
        cell = ws.cell(row=hr, column=idx, value=f.column)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        ws.column_dimensions[get_column_letter(idx)].width = max(14, min(34, len(f.column) + 4))
        letter = get_column_letter(idx)
        if f.type == "checkbox":
            yes_no.add(f"{letter}{hr + 1}:{letter}{hr + FORMATTED_ROWS}")
        number_format = "DD/MM/YYYY" if f.type == "date" else "@"
        for r in range(hr + 1, hr + FORMATTED_ROWS + 1):
            ws.cell(row=r, column=idx).number_format = number_format
    ws.row_dimensions[hr].height = 42
    ws.freeze_panes = ws.cell(row=hr + 1, column=1)

    for r, row in enumerate(rows, start=hr + 1):
        for idx, f in enumerate(columns, start=1):
            ws.cell(row=r, column=idx, value=row.get(f.id))

    out = Path(path)
    wb.save(out)
    return out


def write_sample_excel(profile: Profile, path: str | Path) -> Path:
    return write_excel(profile, path, sample_rows(profile))
