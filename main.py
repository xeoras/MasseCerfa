"""Point d'entrée : python main.py"""
import sys
import traceback


def main() -> None:
    import customtkinter as ctk

    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")
    from cerfa_masse.ui.app import MainWindow

    MainWindow().mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Application fenêtrée sans console : on affiche l'erreur plutôt que de quitter silencieusement.
        from tkinter import Tk, messagebox

        root = Tk()
        root.withdraw()
        messagebox.showerror("CERFA Masse - erreur au démarrage", traceback.format_exc())
        sys.exit(1)
