"""Regenerate the two fictional project briefs used in demos and tests."""

from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1] / "samples"
BRIEFS = {
    "Atlas": [
        (
            "Water monitoring",
            "Project Atlas monitors soil moisture in 24 rooftop gardens. Each sensor sends a reading every 15 minutes. A local gateway caches readings during network outages.",
        ),
        (
            "Pilot budget",
            "The Atlas pilot budget is USD 48,000. Equipment accounts for USD 30,000 and training accounts for USD 18,000. Mira Shah leads the pilot.",
        ),
        (
            "Evaluation",
            "The team aims to reduce water use by 20 percent over six months. The baseline is last summer's metered consumption. The goal has not yet been measured.",
        ),
    ],
    "Beacon": [
        (
            "Mobile library",
            "Project Beacon brings library books to eight villages. The mobile library operates on Tuesdays and Fridays. Each visitor can borrow three books at a time.",
        ),
        (
            "Loan policy",
            "The Beacon loan period is 21 days. Readers can renew once for seven additional days. Reservations are held for 48 hours.",
        ),
        (
            "Solar charging",
            "Solar panels charge the van's reading lights. A full battery powers the lights for six hours. Arun Roy checks battery health every Monday.",
        ),
    ],
}

if __name__ == "__main__":
    ROOT.mkdir(exist_ok=True)
    for name, pages in BRIEFS.items():
        with pymupdf.open() as pdf:
            for i, (title, body) in enumerate(pages, 1):
                page = pdf.new_page(width=540, height=680)
                page.draw_rect((0, 0, 540, 12), fill=(0.10, 0.58, 0.51), color=None)
                page.insert_text(
                    (48, 75),
                    f"EDITH    /    SAMPLE BRIEF     +     {name.upper()}",
                    fontsize=12,
                    color=(0.04, 0.42, 0.35),
                )
                page.insert_text((48, 148), title, fontsize=29, fontname="hebo")
                assert (
                    page.insert_textbox((48, 184, 490, 560), body, fontsize=16, lineheight=1.55) > 0
                )
                page.insert_text(
                    (48, 630), f"Fictional project for testing     /     {i:02d}", fontsize=11
                )
            pdf.save(ROOT / f"{name}.pdf", deflate=True, no_new_id=True)
