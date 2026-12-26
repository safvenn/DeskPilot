"""Rebuild the fictional API test handbooks without changing Northstar's corpus."""
import json
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]


def build(destination=ROOT / "reports" / "astervale"):
    destination.mkdir(exist_ok=True, parents=True)
    books = json.loads((ROOT / "datasets" / "astervale.json").read_text(encoding="utf-8"))
    for filename, pages in books.items():
        with pymupdf.open() as pdf:
            for number, text in enumerate(pages, 1):
                page = pdf.new_page(width=595, height=842)
                page.insert_text((40, 50), filename[:-4].replace("_", " "), fontname="hebo",
                                 fontsize=16, color=(0, .32, .32))
                if page.insert_textbox((40, 85, 555, 780), text, fontsize=10, lineheight=1.45) < 0:
                    raise ValueError(f"Overflow in {filename} page {number}")
                page.insert_text((40, 805), f"Fictional training material    /    Page {number}", fontsize=9)
            pdf.save(destination / filename, no_new_id=True)
        print(destination / filename)


if __name__ == "__main__":
    build()
