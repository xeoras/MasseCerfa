"""Profil JSON : mapping colonnes Excel -> champs PDF (AcroForm et/ou coordonnées)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PROFILE_VERSION = 1
FIELD_TYPES = ("text", "zip", "phone", "date", "checkbox")


class ProfileError(Exception):
    """Profil invalide (message en français, lisible par l'opérateur)."""


@dataclass
class Group:
    id: str
    label: str
    min: int = 0
    max: int | None = None


@dataclass
class Field:
    id: str
    label: str
    type: str = "text"
    column: str | None = None
    fixed: Any = None          # valeur fixe : la colonne Excel n'est alors pas lue
    default: Any = None        # valeur utilisée si la cellule est vide ("today" pour une date)
    required: bool = True
    required_if: str | None = None  # id d'une case : champ obligatoire seulement si cette case est cochée
    group: str | None = None
    acro: str | None = None    # nom du champ AcroForm
    acro_on: str | None = None  # état « coché » du widget (cases/boutons radio partageant le même nom)
    page: int = 0
    rect: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0, 0.0])  # x0, y0, x1, y1 (points, origine haut-gauche)
    size: float | None = None
    max_len: int | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"id": self.id, "label": self.label, "type": self.type}
        for key in ("column", "fixed", "default"):
            value = getattr(self, key)
            if value is not None:
                out[key] = value
        out["required"] = self.required
        for key in ("required_if", "group", "acro", "acro_on"):
            value = getattr(self, key)
            if value is not None:
                out[key] = value
        out["page"] = self.page
        out["rect"] = [round(v, 2) for v in self.rect]
        if self.size is not None:
            out["size"] = self.size
        if self.max_len is not None:
            out["max_len"] = self.max_len
        return out


@dataclass
class Profile:
    name: str = "Profil"
    cerfa: str = ""
    header_row: int = 1
    name_pattern: str = "CERFA_13948_{Nom}.pdf"
    pages: list[int] = field(default_factory=lambda: [0, 1])
    font_size: float = 10.0
    groups: list[Group] = field(default_factory=list)
    fields: list[Field] = field(default_factory=list)

    def field_by_id(self, field_id: str) -> Field | None:
        for item in self.fields:
            if item.id == field_id:
                return item
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": PROFILE_VERSION,
            "name": self.name,
            "cerfa": self.cerfa,
            "excel": {"header_row": self.header_row},
            "output": {"name_pattern": self.name_pattern, "pages": self.pages},
            "style": {"font_size": self.font_size},
            "groups": [
                {k: v for k, v in {"id": g.id, "label": g.label, "min": g.min, "max": g.max}.items() if v is not None}
                for g in self.groups
            ],
            "fields": [f.to_dict() for f in self.fields],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2) + "\n"

    def save(self, path: str | Path) -> None:
        Path(path).write_text(self.to_json(), encoding="utf-8")


def _need(cond: bool, message: str) -> None:
    if not cond:
        raise ProfileError(message)


def profile_from_dict(data: Any) -> Profile:
    _need(isinstance(data, dict), "Le profil doit être un objet JSON.")
    version = data.get("version", PROFILE_VERSION)
    _need(version == PROFILE_VERSION, f"Version de profil non supportée : {version} (attendu : {PROFILE_VERSION}).")

    excel = data.get("excel", {}) or {}
    output = data.get("output", {}) or {}
    style = data.get("style", {}) or {}

    profile = Profile(
        name=str(data.get("name", "Profil")),
        cerfa=str(data.get("cerfa", "")),
        header_row=int(excel.get("header_row", 1)),
        name_pattern=str(output.get("name_pattern", "CERFA_{ligne}.pdf")),
        pages=[int(p) for p in output.get("pages", [0, 1])],
        font_size=float(style.get("font_size", 10)),
    )
    _need(profile.header_row >= 1, "excel.header_row doit être >= 1.")

    for raw in data.get("groups", []) or []:
        _need("id" in raw, "Un groupe n'a pas d'« id ».")
        profile.groups.append(
            Group(id=raw["id"], label=raw.get("label", raw["id"]), min=int(raw.get("min", 0)),
                  max=None if raw.get("max") is None else int(raw["max"]))
        )

    seen: set[str] = set()
    for raw in data.get("fields", []) or []:
        _need(isinstance(raw, dict) and "id" in raw, "Un champ n'a pas d'« id ».")
        fid = raw["id"]
        _need(fid not in seen, f"Identifiant de champ en double : « {fid} ».")
        seen.add(fid)
        ftype = raw.get("type", "text")
        _need(ftype in FIELD_TYPES, f"Champ « {fid} » : type « {ftype} » inconnu (types : {', '.join(FIELD_TYPES)}).")
        rect = raw.get("rect", [0, 0, 0, 0])
        _need(isinstance(rect, list) and len(rect) == 4, f"Champ « {fid} » : « rect » doit contenir 4 nombres [x0, y0, x1, y1].")
        try:
            rect = [float(v) for v in rect]
        except (TypeError, ValueError):
            raise ProfileError(f"Champ « {fid} » : « rect » doit contenir 4 nombres.") from None
        column = raw.get("column")
        _need(
            column or raw.get("fixed") is not None or raw.get("default") is not None,
            f"Champ « {fid} » : indiquez une « column » Excel ou une valeur « fixed »/« default ».",
        )
        profile.fields.append(
            Field(
                id=fid,
                label=str(raw.get("label", fid)),
                type=ftype,
                column=column,
                fixed=raw.get("fixed"),
                default=raw.get("default"),
                required=bool(raw.get("required", True)),
                required_if=raw.get("required_if"),
                group=raw.get("group"),
                acro=raw.get("acro"),
                acro_on=None if raw.get("acro_on") is None else str(raw["acro_on"]),
                page=int(raw.get("page", 0)),
                rect=rect,
                size=None if raw.get("size") is None else float(raw["size"]),
                max_len=None if raw.get("max_len") is None else int(raw["max_len"]),
            )
        )

    ids = {f.id for f in profile.fields}
    group_ids = {g.id for g in profile.groups}
    for f in profile.fields:
        if f.required_if is not None:
            _need(f.required_if in ids, f"Champ « {f.id} » : required_if référence un champ inconnu « {f.required_if} ».")
            ref = profile.field_by_id(f.required_if)
            _need(ref is not None and ref.type == "checkbox", f"Champ « {f.id} » : required_if doit référencer une case (checkbox).")
        if f.group is not None:
            _need(f.group in group_ids, f"Champ « {f.id} » : groupe inconnu « {f.group} ».")
    return profile


def profile_from_json(text: str) -> Profile:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ProfileError(f"JSON invalide (ligne {exc.lineno}, colonne {exc.colno}) : {exc.msg}") from exc
    return profile_from_dict(data)


def load_profile(path: str | Path) -> Profile:
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise ProfileError(f"Impossible de lire le profil : {exc}") from exc
    return profile_from_json(text)
