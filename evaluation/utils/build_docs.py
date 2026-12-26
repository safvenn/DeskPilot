"""Regenerate the fictional policy PDFs from policies.json."""
import json
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]


def build():
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    for filename, pages in json.loads((ROOT / "policies.json").read_text()).items():
        with pymupdf.open() as pdf:
            for number, item in enumerate(pages, 1):
                page = pdf.new_page(width=520, height=380)
                page.draw_rect((0, 0, 520, 10), fill=(0, .5, .48), color=None)
                page.insert_text((36, 55), "NORTHSTAR    /    STAFF POLICIES    /    2027",
                                 fontsize=11, fontname="hebo", color=(0, .38, .4))
                page.insert_text((36, 110), item["title"], fontsize=23, fontname="hebo",
                                 color=(.08, .16, .28))
                if page.insert_textbox((36, 140, 480, 305), item["body"], fontsize=15,
                                       lineheight=1.45) < 0:
                    raise ValueError(item["title"])
                page.insert_text((36, 347), f"Synthetic DeskPilot evaluation policy     /     Page {number}",
                                 fontsize=10, color=(.28, .35, .44))
            pdf.save(docs / filename, no_new_id=True)


if __name__ == "__main__":
    build()
