"""Tests du coeur (sans interface) : transformations, validation de lignes, noms de fichiers, génération PDF."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import pymupdf
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cerfa_masse import batch, excel_reader, pdf_engine  # noqa: E402
from cerfa_masse.catalog import list_entries  # noqa: E402
from cerfa_masse.sample import sample_rows, write_excel  # noqa: E402
from cerfa_masse.transform import DataError, to_bool, to_date, to_phone, to_zip  # noqa: E402
from tools.make_test_data import error_rows, make_flat_pdf  # noqa: E402


@pytest.fixture(scope="module")
def entry():
    return next(e for e in list_entries() if e.id == "13948_06")


def test_transforms():
    assert to_zip(1000) == "01000" and to_zip("75011") == "75011"
    assert to_phone(612345678.0) == "06 12 34 56 78"
    assert to_date("1/2/26") == "01/02/2026"
    assert to_bool("X") and to_bool("Oui") and not to_bool(0) and not to_bool("non")
    for bad in ("75A11", "123456"):
        with pytest.raises(DataError):
            to_zip(bad)
    with pytest.raises(DataError):
        to_date("31/02/2026")
    with pytest.raises(DataError):
        to_bool("peut-être")


def test_filenames():
    assert batch.sanitize_filename('A<>:"/\\|?*B. ') == "AB"
    assert batch.sanitize_filename("CON.pdf") == "_CON.pdf"
    used: set[str] = set()
    first = batch.unique_path(Path("."), "x_zz.pdf", used, True)
    second = batch.unique_path(Path("."), "x_zz.pdf", used, True)
    assert first.name == "x_zz.pdf" and second.name == "x_zz_2.pdf"


@pytest.mark.parametrize("flat", [False, True])
def test_batch_end_to_end(tmp_path, entry, flat):
    profile = entry.load_profile()
    rows = sample_rows(profile, 3) + error_rows(profile)
    rows[2]["nom"] = "DUPONT"
    xlsx = write_excel(profile, tmp_path / "t.xlsx", rows)
    template_path = tmp_path / "flat.pdf"
    if flat:
        make_flat_pdf(entry.pdf_path, template_path)
    else:
        template_path = entry.pdf_path
    sheet = excel_reader.read_sheet(xlsx, "Clients")
    opts = batch.BatchOptions(
        sheet=sheet, template=template_path.read_bytes(), profile=profile,
        out_dir=tmp_path / "out", name_pattern="CERFA_13948_{Nom}.pdf", flatten=flat,
    )
    assert pdf_engine.inspect_pdf(opts.template).has_acroform is not flat
    summary = batch.run_batch(opts)

    assert summary.total == len(rows) and summary.success == 5
    assert [r.row for r in summary.errors] == [7, 8, 9, 10, 11, 12]
    names = sorted(p.name for p in (tmp_path / "out").glob("*.pdf"))
    assert "CERFA_13948_DUPONT.pdf" in names and "CERFA_13948_DUPONT_2.pdf" in names
    assert "CERFA_13948_O'NEIL_Jr_Test.pdf" in names

    report = list(csv.reader((tmp_path / "out" / batch.REPORT_NAME).open(encoding="utf-8-sig"), delimiter=";"))
    assert report[0] == ["ligne", "champ", "colonne", "motif"]
    reasons = " | ".join(r[3] for r in report[1:])
    for expected in ("Date inexistante", "Donnée obligatoire absente", "2 case(s) cochée(s)", "Code postal invalide",
                     "valeur de case invalide"):
        assert expected.lower() in reasons.lower(), expected

    doc = pymupdf.open(tmp_path / "out" / "CERFA_13948_DUPONT.pdf")
    assert len(doc) == 2
    text = doc[0].get_text()
    assert "DUPONT" in text and "Jean" in text and "75011" in text
    if flat:
        assert not list(doc[0].widgets() or [])
    else:
        values = {w.field_name: w.field_value for w in doc[0].widgets()}
        assert values["a1"] == "DUPONT"
        # une seule case cochée dans le groupe « cac1 » (état visuel /AS de chaque widget)
        checked = [w for w in doc[0].widgets() if w.field_name == "cac1" and doc.xref_get_key(w.xref, "AS")[1] != "/Off"]
        assert len(checked) == 1


def test_missing_column(entry, tmp_path):
    profile = entry.load_profile()
    xlsx = write_excel(profile, tmp_path / "t.xlsx", sample_rows(profile, 1))
    sheet = excel_reader.read_sheet(xlsx, "Clients")
    sheet.headers.remove("Commune")
    sheet.rows[0].cells.pop("commune")
    assert "Commune" in batch.missing_columns(profile, sheet)
    _, issues = batch.evaluate_row(profile, sheet, sheet.rows[0])
    assert any("Colonne manquante" in i.reason for i in issues)
