#!/usr/bin/env python3
"""Write the printable reading script from the phrase CSV. No synthesized speech."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

from fpdf import FPDF

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "docs" / "audio-recording-script.csv"
PDF_PATH = ROOT / "docs" / "audio-reading-script.pdf"
BATCH = 50
FONT = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
FONT_BOLD = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")


def read_rows() -> list[dict[str, str]]:
    with CSV_PATH.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise SystemExit(f"{CSV_PATH} has no phrases")
    return rows


class Script(FPDF):
    def footer(self) -> None:
        self.set_y(-12)
        self.set_font("DejaVu", size=8)
        self.set_text_color(80, 80, 80)
        self.cell(0, 8, f"ABC Island Lingo reading script  ·  {self.page_no()}", align="C")


def write_block(pdf: Script, text: str, height: float, style: str = "", size: int = 11) -> None:
    pdf.set_x(pdf.l_margin)
    pdf.set_font("DejaVu", style, size)
    pdf.multi_cell(pdf.epw, height, text, new_x="LMARGIN", new_y="NEXT")


def add_instructions(pdf: Script, total: int, batches: int) -> None:
    pdf.add_page()
    pdf.set_text_color(0, 0, 0)
    write_block(pdf, "Reading script", 9, "B", 18)
    pdf.ln(2)
    pdf.set_text_color(20, 20, 20)
    text = (
        "Read this in one take. Say only the large Papiamentu line, then pause for about a second. "
        "Do not read the English, and do not read the small id.\n\n"
        "The number is optional. If you say it, keep it in the same breath as the phrase, then pause. "
        "For the first line that is: Number 1. Bon dia. "
        "Do not pause between the number and the phrase. A pause is only between phrases. "
        "If a pause does land after every number, the splitter still keeps the phrase and drops the number.\n\n"
        "Record a person. Do not use a text-to-speech voice.\n\n"
        f"{total} phrases, in the same order as the CSV, in {batches} batches of about {BATCH}."
    )
    write_block(pdf, text, 6, "", 11)


def add_batch(pdf: Script, rows: list[dict[str, str]], batch: int, batches: int, first: int) -> None:
    pdf.add_page()
    last = first + len(rows) - 1
    pdf.set_text_color(0, 0, 0)
    write_block(pdf, f"Batch {batch} of {batches}  —  {first} to {last}", 8, "B", 14)
    pdf.set_text_color(70, 70, 70)
    write_block(pdf, "Say the large line. Pause after it. The number on the small line is optional.", 5, "", 9)
    pdf.ln(2)
    for offset, row in enumerate(rows):
        number = first + offset
        if pdf.get_y() > 265:
            pdf.add_page()
        pdf.set_text_color(0, 0, 0)
        write_block(pdf, f"{number}.  {row['papiamentu']}", 7, "B", 14)
        pdf.set_text_color(70, 70, 70)
        write_block(pdf, f"{row['id']}   ·   {row['english']}   ·   optional: Number {number}", 5, "", 9)
        pdf.ln(1.5)


def main() -> None:
    if not FONT.is_file() or not FONT_BOLD.is_file():
        raise SystemExit("DejaVu Sans is not installed, so the PDF cannot be written")
    rows = read_rows()
    batches = (len(rows) + BATCH - 1) // BATCH
    pdf = Script(format="A4", unit="mm")
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.add_font("DejaVu", "", str(FONT))
    pdf.add_font("DejaVu", "B", str(FONT_BOLD))
    pdf.set_font("DejaVu", size=11)
    add_instructions(pdf, len(rows), batches)
    for index in range(batches):
        chunk = rows[index * BATCH:(index + 1) * BATCH]
        add_batch(pdf, chunk, index + 1, batches, index * BATCH + 1)
    PDF_PATH.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(PDF_PATH))
    print(f"Wrote {PDF_PATH} ({len(rows)} phrases, {pdf.page_no()} pages)")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(1)
