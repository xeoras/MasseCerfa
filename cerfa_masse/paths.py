"""Emplacements des ressources (compatible PyInstaller --onefile)."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


def bundled_catalog_dir() -> Path:
    return app_root() / "cerfa_catalog"


def user_data_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home())
    path = Path(base) / "CerfaMasse"
    path.mkdir(parents=True, exist_ok=True)
    return path


def user_catalog_dir() -> Path:
    path = user_data_dir() / "catalogue"
    path.mkdir(parents=True, exist_ok=True)
    return path
