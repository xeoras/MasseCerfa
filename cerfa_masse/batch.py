"""Traitement d'une ligne Excel et génération en masse (1 PDF par ligne)."""
from __future__ import annotations

import csv
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import pdf_engine
from .excel_reader import ExcelRow, SheetData, normalize
from .profile import Profile
from .transform import DataError, convert, is_empty, resolve_default

REPORT_NAME = "rapport_erreurs.csv"
_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
_PLACEHOLDER = re.compile(r"\{([^{}]+)\}")


@dataclass
class RowIssue:
    field: str     # libellé du champ concerné
    column: str    # colonne Excel concernée
    reason: str


@dataclass
class RowResult:
    row: int
    file: str | None = None
    issues: list[RowIssue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.issues


@dataclass
class BatchSummary:
    total: int = 0
    done: int = 0
    success: int = 0
    errors: list[RowResult] = field(default_factory=list)
    cancelled: bool = False
    report_path: Path | None = None


def missing_columns(profile: Profile, sheet: SheetData) -> list[str]:
    """Colonnes attendues par le profil et absentes de l'onglet."""
    keys = sheet.header_keys
    missing: list[str] = []
    for f in profile.fields:
        if f.fixed is not None or not f.column or normalize(f.column) in keys or f.column in missing:
            continue
        if f.default is None:
            missing.append(f.column)
    return missing


def evaluate_row(profile: Profile, sheet: SheetData, row: ExcelRow) -> tuple[dict[str, Any], list[RowIssue]]:
    """Valide et convertit une ligne. Retourne (valeurs par id de champ, anomalies)."""
    keys = sheet.header_keys
    values: dict[str, Any] = {}
    issues: list[RowIssue] = []
    errored: set[str] = set()

    # Les cases d'abord : certains champs texte en dépendent (required_if).
    ordered = sorted(profile.fields, key=lambda f: f.type != "checkbox")
    for f in ordered:
        column = f.column or "(valeur fixe)"
        column_missing = False
        if f.fixed is not None:
            raw = f.fixed
        elif f.column and normalize(f.column) in keys:
            raw = row.cells.get(normalize(f.column))
        else:
            raw = None
            column_missing = True

        if is_empty(raw) and f.default is not None:
            raw = resolve_default(f, f.default)
            column_missing = False

        if is_empty(raw):
            condition = True if f.required_if is None else values.get(f.required_if) is True
            if f.required and condition:
                reason = f"Colonne manquante « {f.column} »" if column_missing else "Donnée obligatoire absente"
                issues.append(RowIssue(f.label, column, reason))
                errored.add(f.id)
            values[f.id] = None
            continue
        try:
            values[f.id] = convert(f, raw)
        except DataError as exc:
            message = str(exc)
            issues.append(RowIssue(f.label, column, message[0].upper() + message[1:]))
            errored.add(f.id)
            values[f.id] = None

    for group in profile.groups:
        members = [f for f in profile.fields if f.group == group.id]
        if not members or any(m.id in errored for m in members):
            continue
        checked = sum(1 for m in members if values.get(m.id) is True)
        if checked < group.min or (group.max is not None and checked > group.max):
            if group.min == group.max:
                need = f"exactement {group.min}"
            elif group.max is None:
                need = f"au moins {group.min}"
            else:
                need = f"entre {group.min} et {group.max}"
            cols = " / ".join(m.column or m.label for m in members)
            issues.append(RowIssue(group.label, cols, f"{checked} case(s) cochée(s), {need} attendue(s)"))
    return values, issues


def sanitize_filename(name: str, max_len: int = 150) -> str:
    """Nom de fichier valide sous Windows (caractères interdits, noms réservés, points/espaces finaux)."""
    name = _FORBIDDEN.sub("", name)
    name = re.sub(r"\s+", "_", name.strip())
    stem, dot, ext = name.rpartition(".")
    if not dot:
        stem, ext = name, ""
    stem = stem.strip(" ._")
    if stem.casefold() in _RESERVED:
        stem = "_" + stem
    stem = stem[:max_len] or "document"
    return f"{stem}.{ext}" if ext else stem


def placeholder_lookup(profile: Profile, row: ExcelRow | None, values: dict[str, Any]) -> dict[str, str]:
    """Variables de nommage : en-têtes Excel, ids/libellés de champs, {ligne}."""
    lookup: dict[str, str] = {}
    if row is not None:
        for key, value in row.cells.items():
            lookup[key] = "" if value is None else str(value).strip()
        lookup["ligne"] = str(row.number)
    for f in profile.fields:
        value = values.get(f.id)
        if isinstance(value, str):
            lookup[normalize(f.id)] = value
            lookup[normalize(f.label)] = value
            if f.column:
                lookup[normalize(f.column)] = value
    return lookup


def unknown_placeholders(pattern: str, profile: Profile, sheet: SheetData | None) -> list[str]:
    known = {"ligne"} | {normalize(f.id) for f in profile.fields} | {normalize(f.label) for f in profile.fields}
    known |= {normalize(f.column) for f in profile.fields if f.column}
    if sheet is not None:
        known |= sheet.header_keys
    return [m for m in _PLACEHOLDER.findall(pattern) if normalize(m) not in known]


def build_filename(pattern: str, lookup: dict[str, str]) -> str:
    name = _PLACEHOLDER.sub(lambda m: lookup.get(normalize(m.group(1)), ""), pattern)
    name = sanitize_filename(name)
    if not name.lower().endswith(".pdf"):
        name += ".pdf"
    return name


def unique_path(folder: Path, filename: str, used: set[str], overwrite: bool) -> Path:
    stem, ext = filename.rsplit(".", 1)
    candidate = filename
    counter = 2
    while candidate.casefold() in used or (not overwrite and (folder / candidate).exists()):
        candidate = f"{stem}_{counter}.{ext}"
        counter += 1
    used.add(candidate.casefold())
    return folder / candidate


def write_report(folder: Path, results: list[RowResult]) -> Path:
    path = folder / REPORT_NAME
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(["ligne", "champ", "colonne", "motif"])
        for result in results:
            for issue in result.issues:
                writer.writerow([result.row, issue.field, issue.column, issue.reason])
    return path


@dataclass
class BatchOptions:
    sheet: SheetData
    template: bytes
    profile: Profile
    out_dir: Path
    name_pattern: str
    flatten: bool = False
    mode: str = pdf_engine.MODE_AUTO
    overwrite: bool = False


def generate_row(
    opts: BatchOptions, row: ExcelRow, used: set[str] | None = None, write: bool = True
) -> tuple[RowResult, bytes | None]:
    """Valide une ligne et produit son PDF. `write=False` : aperçu en mémoire, rien n'est écrit."""
    result = RowResult(row=row.number)
    values, issues = evaluate_row(opts.profile, opts.sheet, row)
    if issues:
        result.issues = issues
        return result, None
    try:
        data = pdf_engine.fill_pdf(opts.template, opts.profile, values, opts.mode, opts.flatten)
        if write:
            lookup = placeholder_lookup(opts.profile, row, values)
            filename = build_filename(opts.name_pattern, lookup)
            path = unique_path(opts.out_dir, filename, used if used is not None else set(), opts.overwrite)
            path.write_bytes(data)
            result.file = path.name
        return result, data
    except Exception as exc:  # une ligne en échec ne doit jamais bloquer le lot
        result.issues.append(RowIssue("(PDF)", "", f"Erreur technique : {exc}"))
        return result, None


def run_batch(
    opts: BatchOptions,
    progress: Callable[[int, int, RowResult], None] | None = None,
    cancel: threading.Event | None = None,
) -> BatchSummary:
    opts.out_dir.mkdir(parents=True, exist_ok=True)
    summary = BatchSummary(total=len(opts.sheet.rows))
    used: set[str] = set()
    for row in opts.sheet.rows:
        if cancel is not None and cancel.is_set():
            summary.cancelled = True
            break
        result, _ = generate_row(opts, row, used)
        summary.done += 1
        if result.ok:
            summary.success += 1
        else:
            summary.errors.append(result)
        if progress:
            progress(summary.done, summary.total, result)
    summary.report_path = write_report(opts.out_dir, summary.errors)
    return summary
