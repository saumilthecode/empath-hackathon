"""Generate the offline A4 EMexpress communication board from the app's choices."""

import argparse
import json
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas


ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "empath" / "web"
INK = HexColor("#1C3027")
GREEN = HexColor("#24523C")
SOFT = HexColor("#E8F1E7")
BORDER = HexColor("#839589")


def box(sheet, x, y, width, height, fill=white):
    sheet.setFillColor(fill)
    sheet.setStrokeColor(BORDER)
    sheet.setLineWidth(1)
    sheet.roundRect(x, y, width, height, 7, stroke=1, fill=1)


def label(sheet, text, x, y, size, *, bold=False):
    sheet.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    sheet.setFillColor(INK)
    sheet.drawString(x, y, text)


def tile(sheet, icon, text, x, y, width, height):
    box(sheet, x, y, width, height)
    size = 52
    sheet.drawImage(ImageReader(str(icon)), x + (width - size) / 2, y + 40, size, size, mask="auto")
    fontsize = 19
    available = width - 14
    while stringWidth(text, "Helvetica-Bold", fontsize) > available:
        fontsize -= 1
    sheet.setFont("Helvetica-Bold", fontsize)
    sheet.setFillColor(INK)
    sheet.drawCentredString(x + width / 2, y + 16, text)


def create(path):
    choices = json.loads((WEB / "care-options.json").read_text())
    width, height = landscape(A4)
    sheet = canvas.Canvas(str(path), pagesize=(width, height), invariant=1)
    sheet.setTitle("EMexpress paper choice board")
    sheet.setSubject("An offline communication board with the same options as the EMexpress prototype")
    margin = 33
    right = width - margin
    sheet.setFillColor(GREEN)
    sheet.rect(margin, height - 58, 101, 24, stroke=0, fill=1)
    sheet.setFillColor(white)
    sheet.setFont("Helvetica-Bold", 13)
    sheet.drawString(margin + 9, height - 50, "EMexpress")
    label(sheet, "What do you need?", margin, height - 103, 35, bold=True)
    label(sheet, "Point to a choice or use your own way to tell us.", margin, height - 130, 15)

    gap = 9
    tile_width = (right - margin - gap * 3) / 4
    tile_height = 113
    first_top = height - 153
    for position, (key, item) in enumerate(choices["needs"].items()):
        row, col = divmod(position, 4)
        x = margin + col * (tile_width + gap)
        y = first_top - (row + 1) * tile_height - row * gap
        tile(sheet, WEB / "care-icons" / f"{key}.png", item["label"], x, y, tile_width, tile_height)

    label(sheet, "Did that help?", margin, 171, 20, bold=True)
    feedback_width = (right - margin - gap) / 2
    for index, text in enumerate(choices["feedback"].values()):
        x = margin + index * (feedback_width + gap)
        box(sheet, x, 101, feedback_width, 51, fill=SOFT)
        sheet.setFont("Helvetica-Bold", 19)
        sheet.setFillColor(INK)
        sheet.drawCentredString(x + feedback_width / 2, 120, text)
    label(sheet, "Give the person time to answer. Confirm their choice before acting.", margin, 70, 12)
    credit = "Icons by OpenMoji (CC BY-SA 4.0)"
    label(sheet, credit, margin, 41, 9)
    sheet.linkURL("https://openmoji.org/", (margin, 37, margin + stringWidth(credit, "Helvetica", 9), 51))
    sheet.save()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=ROOT / "hackathon" / "emexpress-paper-board.pdf")
    create(parser.parse_args().output)
