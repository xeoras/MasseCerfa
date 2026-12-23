"""Génère les captures d'écran de la documentation (docs/img). Usage : python tools/make_screenshots.py

Les captures sont réalisées sur l'écran réel (la fenêtre est amenée au premier plan) ; ne pas toucher à la souris pendant l'exécution.
"""
from __future__ import annotations

import ctypes
import shutil
import sys
import time
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import customtkinter as ctk  # noqa: E402
from PIL import ImageGrab  # noqa: E402

from cerfa_masse import batch  # noqa: E402
from cerfa_masse.ui.app import MainWindow  # noqa: E402
from cerfa_masse.ui.calibration import CalibrationWindow  # noqa: E402
from cerfa_masse.ui.json_editor import JsonEditor  # noqa: E402
from cerfa_masse.ui.preview import PreviewWindow  # noqa: E402

IMG = ROOT / "docs" / "img"
DEMO = Path("C:/CERFA_demo")


def pump(app, seconds: float = 0.6) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


def grab(app, win, name: str) -> None:
    win.lift()
    win.attributes("-topmost", True)
    pump(app, 1.0)
    rect = wintypes.RECT()
    hwnd = int(win.wm_frame(), 16)
    ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rect), ctypes.sizeof(rect))
    img = ImageGrab.grab(bbox=(rect.left, rect.top, rect.right, rect.bottom), all_screens=True)
    img.save(IMG / name)
    win.attributes("-topmost", False)
    print(name, img.size)


def main() -> None:
    IMG.mkdir(parents=True, exist_ok=True)
    DEMO.mkdir(exist_ok=True)
    out = DEMO / "sortie"
    shutil.rmtree(out, ignore_errors=True)
    excel = DEMO / "clients_test.xlsx"
    shutil.copy(ROOT / "jeu_de_test" / "clients_test.xlsx", excel)

    ctk.set_appearance_mode("light")
    app = MainWindow()
    app.geometry("1000x880+30+10")
    app.out_var.set(str(out))
    app.excel_var.set("")
    app.excel_path = ""
    pump(app)
    grab(app, app, "01_accueil.png")

    app._set_excel(str(excel))
    app.sheet_var.set("Clients")
    app._on_sheet_change()
    app.row_var.set("2")
    pump(app)
    grab(app, app, "02_excel_charge.png")

    opts = app._batch_options(need_out=True)
    result, data = batch.generate_row(opts, opts.sheet.row(2), write=False)
    w = PreviewWindow(app, data, "Aperçu - ligne 2")
    w.geometry("960x860+60+10")
    pump(app, 1.2)
    grab(app, w, "03_apercu.png")
    w.destroy()

    w = JsonEditor(app, app.profile.to_json(), lambda p: None)
    w.geometry("900x700+60+30")
    pump(app, 1.0)
    grab(app, w, "04_editeur_json.png")
    w.destroy()

    w = CalibrationWindow(app, app.template, app.profile, app._calibration_values, app._mark_modified)
    w.geometry("1280x900+10+10")
    pump(app, 1.0)
    w._select(app.profile.field_by_id("adresse"))
    w.show_text.set(True)
    w._render()
    pump(app, 1.0)
    grab(app, w, "05_calibrage.png")
    w.destroy()
    app.profile_modified = False
    app._refresh_profile_label()

    app._start()
    while app.worker.is_alive() or not app.events.empty():
        app.update()
        time.sleep(0.02)
    pump(app, 0.8)
    app.log_box.see("1.0")
    grab(app, app, "06_resultat.png")

    app.destroy()
    shutil.rmtree(DEMO, ignore_errors=True)


if __name__ == "__main__":
    main()
