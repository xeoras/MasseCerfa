"""Construit le manuel utilisateur PDF à partir de docs/MANUEL_UTILISATEUR.md (captures : docs/img).

Usage : python tools/build_manual.py   (dépendance de développement : markdown)
"""
from __future__ import annotations

from pathlib import Path

import markdown
import pymupdf

DOCS = Path(__file__).resolve().parent.parent / "docs"
SOURCE = DOCS / "MANUEL_UTILISATEUR.md"
TARGET = DOCS / "CerfaMasse_Manuel_Utilisateur.pdf"

CSS = """
body { font-family: sans-serif; font-size: 10pt; line-height: 1.35; color: #1f2328; }
h1 { font-size: 22pt; color: #0b3d91; margin-bottom: 2pt; }
h2 { font-size: 15pt; color: #0b3d91; margin-top: 16pt; border-bottom: 1px solid #0b3d91; }
h3 { font-size: 12pt; color: #1f6feb; margin-top: 10pt; }
p, li { margin-top: 3pt; margin-bottom: 3pt; }
table { border-collapse: collapse; width: 100%; margin-top: 6pt; margin-bottom: 6pt; }
th { background-color: #dbe7fb; text-align: left; font-size: 9pt; }
th, td { border: 1px solid #9aa7b8; padding: 3pt; font-size: 9pt; vertical-align: top; }
pre { background-color: #f1f3f5; font-family: monospace; font-size: 8.5pt; padding: 5pt; }
code { font-family: monospace; font-size: 9pt; background-color: #f1f3f5; }
blockquote { background-color: #eef4ff; margin-left: 0; padding: 4pt 8pt; }
img { width: 62%; margin-top: 6pt; margin-bottom: 6pt; }
img.wide { width: 100%; }
"""


def main() -> None:
    body = markdown.markdown(SOURCE.read_text(encoding="utf-8"), extensions=["tables", "fenced_code"]
    ).replace('src="img/05_calibrage.png"', 'class="wide" src="img/05_calibrage.png"')
    story = pymupdf.Story(html=f"<body>{body}</body>", user_css=CSS, archive=pymupdf.Archive(str(DOCS)))
    page_rect = pymupdf.paper_rect("a4")
    content = page_rect + (50, 50, -50, -55)

    writer = pymupdf.DocumentWriter(str(TARGET))
    more = 1
    while more:
        device = writer.begin_page(page_rect)
        more, _ = story.place(content)
        story.draw(device)
        writer.end_page()
    writer.close()

    doc = pymupdf.open(str(TARGET))
    total = len(doc)
    for number, page in enumerate(doc, start=1):
        page.insert_text((page_rect.width / 2 - 60, page_rect.height - 30), f"CERFA Masse 1.0.0 - page {number} / {total}",
                         fontsize=8, color=(0.4, 0.4, 0.4))
    doc.set_metadata({"title": "CERFA Masse - Manuel utilisateur", "author": "CERFA Masse"})
    compact = TARGET.with_suffix(".tmp")
    doc.save(str(compact), garbage=4, deflate=True)
    doc.close()
    compact.replace(TARGET)
    print(f"{TARGET} ({total} pages)")


if __name__ == "__main__":
    main()

