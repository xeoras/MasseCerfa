"""Conversions des valeurs de cellules Excel (dates, cases à cocher, codes postaux, textes)."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Any

from .profile import Field

TRUE_VALUES = {"oui", "o", "yes", "y", "true", "vrai", "x", "1", "coche", "coché", "cochee", "cochée"}
FALSE_VALUES = {"non", "n", "no", "false", "faux", "0", "non coché", "non coche"}
_DATE_FR = re.compile(r"^(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4}|\d{2})$")
_DATE_ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[ T].*)?$")


class DataError(Exception):
    """Valeur de cellule inexploitable."""


def is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def to_text(value: Any) -> str:
    """Texte nettoyé. Les nombres entiers perdent leur « .0 » (cellules numériques Excel)."""
    if isinstance(value, bool):
        return "Oui" if value else "Non"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, (datetime, date)):
        return to_date(value)
    return re.sub(r"\s+", " ", str(value).replace("\u00a0", " ")).strip()


def to_zip(value: Any) -> str:
    """Code postal sur 5 chiffres ; le zéro initial perdu par Excel est restitué (1000 -> 01000)."""
    text = to_text(value).replace(" ", "")
    if not text.isdigit():
        raise DataError(f"code postal invalide « {text} » (5 chiffres attendus)")
    text = text.zfill(5)
    if len(text) != 5:
        raise DataError(f"code postal invalide « {text} » (5 chiffres attendus)")
    return text


def to_phone(value: Any) -> str:
    """Téléphone français : 10 chiffres, zéro initial restitué (612345678 -> 0612345678)."""
    text = re.sub(r"[ .\-/()]", "", to_text(value))
    if text.startswith("+33"):
        text = "0" + text[3:]
    elif text.startswith("0033"):
        text = "0" + text[4:]
    if text.isdigit() and len(text) == 9:
        text = "0" + text
    if not (text.isdigit() and len(text) == 10):
        raise DataError(f"numéro de téléphone invalide « {to_text(value)} »")
    return " ".join(text[i:i + 2] for i in range(0, 10, 2))


def to_date(value: Any) -> str:
    """Date au format JJ/MM/AAAA."""
    if isinstance(value, datetime):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if 20000 <= value <= 80000:  # numéro de série Excel (1954 -> 2118)
            return (datetime(1899, 12, 30) + timedelta(days=float(value))).strftime("%d/%m/%Y")
        raise DataError(f"date invalide « {value} »")
    text = str(value).strip()
    match = _DATE_FR.match(text)
    if match:
        day, month, year = (int(g) for g in match.groups())
        if year < 100:
            year += 2000
    else:
        match = _DATE_ISO.match(text)
        if not match:
            raise DataError(f"date invalide « {text} » (JJ/MM/AAAA attendu)")
        year, month, day = (int(g) for g in match.groups())
    try:
        return date(year, month, day).strftime("%d/%m/%Y")
    except ValueError:
        raise DataError(f"date inexistante « {text} »") from None


def to_bool(value: Any) -> bool:
    """Case à cocher : Oui/Non, O/N, 1/0, X, Vrai/Faux."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        if value == 1:
            return True
        if value == 0:
            return False
    text = to_text(value).casefold()
    if text in TRUE_VALUES:
        return True
    if text in FALSE_VALUES:
        return False
    raise DataError(f"valeur de case invalide « {to_text(value)} » (Oui/Non, 1/0 ou X attendu)")


def convert(field: Field, raw: Any) -> Any:
    if field.type == "checkbox":
        return to_bool(raw)
    if field.type == "zip":
        return to_zip(raw)
    if field.type == "phone":
        return to_phone(raw)
    if field.type == "date":
        return to_date(raw)
    text = to_text(raw)
    if field.max_len and len(text) > field.max_len:
        raise DataError(f"texte trop long ({len(text)} caractères, {field.max_len} maximum)")
    return text


def resolve_default(field: Field, raw: Any) -> Any:
    if raw == "today" and field.type == "date":
        return date.today()
    return raw
