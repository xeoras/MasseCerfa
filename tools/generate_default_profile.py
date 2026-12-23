"""Génère le profil par défaut du CERFA 13948*06 à partir des champs AcroForm du PDF officiel.

Usage : python tools/generate_default_profile.py
Les coordonnées (rect) sont lues sur les widgets du PDF : elles servent de position de départ
pour le mode « coordonnées » (PDF aplatis) et se règlent ensuite via le mode Calibrage.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cerfa_masse.profile import Field, Group, Profile  # noqa: E402

CATALOG = ROOT / "cerfa_catalog" / "13948_06"

# (id, libellé, type, colonne Excel, widget acro, état « coché », groupe, required_if)
SPEC = [
    ("nom", "Nom", "text", "Nom", "a1", None, None, None),
    ("prenom", "Prénom", "text", "Prénom", "a2", None, None, None),
    ("adresse", "Adresse", "text", "Adresse", "a3", None, None, None),
    ("code_postal", "Code postal", "zip", "Code postal", "a5", None, None, None),
    ("commune", "Commune", "text", "Commune", "a4", None, None, None),
    # Cadre 2 : nature des locaux
    ("local_maison", "Maison ou immeuble individuel", "checkbox", "Maison ou immeuble individuel", "cac1", "1", "nature_local", None),
    ("local_collectif", "Immeuble collectif", "checkbox", "Immeuble collectif", "cac1", "2", "nature_local", None),
    ("local_appartement", "Appartement individuel", "checkbox", "Appartement individuel", "cac1", "3", "nature_local", None),
    ("local_autre", "Autre local d'habitation", "checkbox", "Autre local d'habitation", "cac1", "4", "nature_local", None),
    ("local_autre_precision", "Autre local - précision", "text", "Autre local - précision", "a5a", None, None, "local_autre"),
    ("dans_habitation", "Travaux dans un local d'habitation (exclusif ou principal)", "checkbox", "Local à usage d'habitation", "cac2", "1", "travaux_dans", None),
    ("dans_pieces", "Travaux dans des pièces d'habitation (local < 50 %)", "checkbox", "Pièces d'habitation", "cac2", "2", "travaux_dans", None),
    ("dans_parties_communes", "Travaux dans des parties communes", "checkbox", "Parties communes", "cac2", "3", "travaux_dans", None),
    ("milliemes", "Parties communes - millièmes", "text", "Millièmes", "a6", None, None, "dans_parties_communes"),
    ("dans_local_transforme", "Local antérieurement autre qu'habitation, transformé", "checkbox", "Local transformé en habitation", "cac2", "4", "travaux_dans", None),
    ("adresse_travaux", "Adresse des travaux", "text", "Adresse des travaux", "a7", None, None, None),
    ("commune_travaux", "Commune des travaux", "text", "Commune des travaux", "a8", None, None, None),
    ("code_postal_travaux", "Code postal des travaux", "zip", "Code postal des travaux", "a9", None, None, None),
    ("qualite_proprietaire", "Propriétaire", "checkbox", "Propriétaire", "cac3", "1", "qualite", None),
    ("qualite_locataire", "Locataire", "checkbox", "Locataire", "cac3", "2", "qualite", None),
    ("qualite_autre", "Autre qualité", "checkbox", "Autre qualité", "cac3", "3", "qualite", None),
    ("qualite_autre_precision", "Autre qualité - précision", "text", "Autre qualité - précision", "a10", None, None, "qualite_autre"),
    # Cadre 3 : nature des travaux
    ("t_gros_oeuvre", "N'affectent ni fondations, ni éléments porteurs, ni façades", "checkbox", "Pas d'impact gros oeuvre", "cac4", "Oui", None, None),
    ("t_second_oeuvre", "N'affectent pas plus de 5 des 6 éléments de second oeuvre", "checkbox", "Max 5 éléments second oeuvre", "cac5", "Oui", None, None),
    ("so_planchers", "Second oeuvre : planchers non porteurs", "checkbox", "Planchers", "cac6", "Oui", "second_oeuvre", None),
    ("so_huisseries", "Second oeuvre : huisseries extérieures", "checkbox", "Huisseries extérieures", "cac7", "Oui", "second_oeuvre", None),
    ("so_cloisons", "Second oeuvre : cloisons intérieures", "checkbox", "Cloisons intérieures", "cac8", "Oui", "second_oeuvre", None),
    ("so_sanitaires", "Second oeuvre : installations sanitaires et plomberie", "checkbox", "Installations sanitaires et plomberie", "cac9", "Oui", "second_oeuvre", None),
    ("so_electricite", "Second oeuvre : installations électriques", "checkbox", "Installations électriques", "cac10", "Oui", "second_oeuvre", None),
    ("so_chauffage", "Second oeuvre : système de chauffage", "checkbox", "Système de chauffage", "cac11", "Oui", "second_oeuvre", None),
    ("t_surface", "Pas d'augmentation de surface de plancher > 10 %", "checkbox", "Surface plancher < 10 %", "cac12", "Oui", None, None),
    ("t_surelevation", "Pas de surélévation ni addition de construction", "checkbox", "Pas de surélévation", "cac13", "Oui", None, None),
    ("t_energie", "Travaux d'amélioration de la qualité énergétique", "checkbox", "Qualité énergétique", "cac14", "Oui", None, None),
    ("t_induits", "Travaux induits indissociablement liés", "checkbox", "Travaux induits", "cac15", "Oui", None, None),
    # Signature
    ("lieu", "Fait à", "text", "Lieu", "a11", None, None, None),
    ("date", "Date (le)", "date", "Date", "a12", None, None, None),
]

GROUPS = [
    Group("nature_local", "Nature du local (cadre 2)", 1, 1),
    Group("travaux_dans", "Les travaux sont réalisés dans (cadre 2)", 1, 1),
    Group("qualite", "Qualité du déclarant (cadre 2)", 1, 1),
    Group("second_oeuvre", "Éléments de second oeuvre affectés (cadre 3, 5 maximum)", 0, 5),
]


def main() -> None:
    doc = pymupdf.open(CATALOG / "cerfa.pdf")
    widgets: dict[tuple[str, str], tuple[int, list[float], int | None]] = {}
    for page in doc:
        for w in page.widgets() or []:
            on = None
            if w.field_type in (pymupdf.PDF_WIDGET_TYPE_CHECKBOX, pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON):
                on = str(w.on_state())
            widgets[(w.field_name, on or "")] = (page.number, list(w.rect), w.text_maxlen or None)

    profile = Profile(
        name="CERFA 13948*06 - Attestation simplifiée TVA 10 % (climatisation)",
        cerfa="13948_06",
        name_pattern="CERFA_13948_{Nom}.pdf",
        pages=[0, 1],
        groups=GROUPS,
    )
    for fid, label, ftype, column, acro, acro_on, group, required_if in SPEC:
        page, rect, max_len = widgets[(acro, acro_on or "")]
        f = Field(
            id=fid, label=label, type=ftype, column=column, required=True, required_if=required_if,
            group=group, acro=acro, acro_on=acro_on, page=page, rect=rect, max_len=max_len,
        )
        if fid == "date":
            f.default = "today"
        if fid == "code_postal" or fid == "code_postal_travaux":
            f.max_len = 5
        profile.fields.append(f)

    out = CATALOG / "profil_13948.json"
    profile.save(out)
    print(f"Profil écrit : {out} ({len(profile.fields)} champs)")


if __name__ == "__main__":
    main()
