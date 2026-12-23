"""Préférences utilisateur (derniers dossiers/choix), stockées localement dans %APPDATA%."""
from __future__ import annotations

import json
from typing import Any

from .paths import user_data_dir


def _file():
    return user_data_dir() / "settings.json"


def load_settings() -> dict[str, Any]:
    try:
        return json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def save_settings(data: dict[str, Any]) -> None:
    try:
        _file().write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass
