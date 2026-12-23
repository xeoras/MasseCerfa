"""Génère un jeu de test : Excel d'exemple (lignes valides + lignes volontairement en erreur) et PDF vierge aplati.

Usage : python tools/make_test_data.py [dossier_de_sortie]      (défaut : ./jeu_de_test)
Produit :
  - clients_test.xlsx          3 lignes valides + lignes en erreur (date invalide, nom absent, 2 cases exclusives...)
  - cerfa_13948_aplati.pdf     CERFA sans champs AcroForm (teste le mode « coordonnées »)
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cerfa_masse.catalog import list_entries  # noqa: E402
from cerfa_masse.profile import Profile  # noqa: E402
from cerfa_masse.sample import sample_rows, write_excel  # noqa: E402


def make_flat_pdf(source: Path, target: Path) -> None:
    """Copie le CERFA en supprimant les champs AcroForm (apparence conservée)."""
    doc = pymupdf.open(source)
    doc.bake(annots=True, widgets=True)
    doc.save(target, garbage=3, deflate=True)


def error_rows(profile: Profile) -> list[dict[str, object]]:
    """Lignes de test : 2 valides (nom à nettoyer, X/0 acceptés) puis 6 en erreur."""
    base = sample_rows(profile, 1)[0]

    def variant(**changes: object) -> dict[str, object]:
        row = dict(base)
        row.update(changes)
        return row

    return [
        variant(nom="O'NEIL / Jr: \"Test\"?", prenom="Zoé", code_postal=1000),         # valide : nom nettoyé, CP numérique
        variant(nom="Cases X et 0", t_energie="X", t_induits="0"),                    # valide : X / 0 acceptés
        variant(nom="ERREUR DATE", date="31/02/2026"),                                # date inexistante
        variant(nom=None),                                                            # nom absent
        variant(nom="ERREUR CASES", local_maison="Oui", local_appartement="Oui"),     # 2 cases exclusives
        variant(nom="ERREUR CP", code_postal="75A11"),                                # code postal invalide
        variant(nom="ERREUR PRECISION", local_autre="Oui", local_maison="Non"),       # « autre » sans précision
        variant(nom="ERREUR CASE", t_energie="peut-être"),                            # valeur de case invalide
    ]


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd() / "jeu_de_test"
    out.mkdir(parents=True, exist_ok=True)
    entry = next(e for e in list_entries() if e.id == "13948_06")
    profile = entry.load_profile()

    rows = sample_rows(profile, 3) + error_rows(profile)
    rows[1]["date"] = date(2026, 2, 3)
    rows[2]["nom"] = "DUPONT"  # doublon volontaire avec la ligne 2 -> DUPONT_2.pdf
    xlsx = write_excel(profile, out / "clients_test.xlsx", rows)
    pdf = out / "cerfa_13948_aplati.pdf"
    make_flat_pdf(entry.pdf_path, pdf)
    print(f"Excel : {xlsx}\nPDF aplati : {pdf}")


if __name__ == "__main__":
    main()
