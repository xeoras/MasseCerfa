"""Catalogue des CERFA disponibles (fournis avec l'application + dossier utilisateur)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .paths import bundled_catalog_dir, user_catalog_dir
from .profile import Profile, ProfileError, load_profile


@dataclass
class CatalogEntry:
    """Un dossier = un PDF vierge + un profil par défaut (+ cerfa.json optionnel pour le libellé)."""
    id: str
    label: str
    pdf_path: Path
    profile_path: Path | None
    user: bool = False

    def read_pdf(self) -> bytes:
        return self.pdf_path.read_bytes()

    def load_profile(self) -> Profile:
        if self.profile_path is None:
            raise ProfileError("Ce modèle n'a pas de profil par défaut.")
        return load_profile(self.profile_path)


def _scan(root: Path, user: bool) -> list[CatalogEntry]:
    entries: list[CatalogEntry] = []
    if not root.is_dir():
        return entries
    for folder in sorted(p for p in root.iterdir() if p.is_dir()):
        meta: dict = {}
        meta_path = folder / "cerfa.json"
        if meta_path.exists():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8-sig"))
            except (OSError, json.JSONDecodeError):
                meta = {}
        pdf = folder / meta.get("pdf", "cerfa.pdf")
        if not pdf.exists():
            continue
        profile: Path | None = folder / meta["profile"] if meta.get("profile") else None
        if profile is None or not profile.exists():
            candidates = sorted(folder.glob("profil*.json"))
            profile = candidates[0] if candidates else None
        entries.append(
            CatalogEntry(
                id=meta.get("id", folder.name),
                label=meta.get("label", folder.name) + (" (perso)" if user else ""),
                pdf_path=pdf,
                profile_path=profile,
                user=user,
            )
        )
    return entries


def list_entries() -> list[CatalogEntry]:
    """CERFA fournis puis CERFA ajoutés par l'utilisateur (dans %APPDATA%\\CerfaMasse\\catalogue)."""
    return _scan(bundled_catalog_dir(), False) + _scan(user_catalog_dir(), True)
