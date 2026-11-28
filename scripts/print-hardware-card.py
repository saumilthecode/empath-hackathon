"""Generate the EMband bench card using the checked HW-502 cradle render."""

import argparse
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph


ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT = A4
MARGIN = 42
RIGHT = WIDTH - MARGIN
INK = HexColor("#1C3027")
GREEN = HexColor("#24523C")
WASH = HexColor("#E8F1E7")
BORDER = HexColor("#839589")
RENDER = ROOT / "hardware" / "hw502-case" / "hw502-cradle-iso.png"


def copy(sheet, text, x, top, width=WIDTH - 2 * MARGIN, *, size=12, bold=False, color=INK):
    style = ParagraphStyle("copy", fontName="Helvetica-Bold" if bold else "Helvetica",
                           leading=size * 1.3, fontSize=size, textColor=color)
    text_box = Paragraph(text, style)
    _, height = text_box.wrap(width, HEIGHT)
    text_box.drawOn(sheet, x, top - height)
    return top - height


def connection(sheet, height, sensor_pin, function, esp_pin):
    left, right = MARGIN + 4, RIGHT - 67
    sheet.setStrokeColor(BORDER)
    sheet.setLineWidth(1.3)
    sheet.line(left + 72, height, right, height)
    sheet.setFillColor(GREEN)
    for point in (left + 72, right):
        sheet.circle(point, height, 2.5, stroke=0, fill=1)
    for x, width, pin in ((left, 66, sensor_pin), (right + 6, 62, esp_pin)):
        sheet.setFillColor(WASH)
        sheet.roundRect(x, height - 13, width, 26, 5, stroke=0, fill=1)
        sheet.setFont("Helvetica-Bold", 12)
        sheet.setFillColor(GREEN)
        sheet.drawCentredString(x + width / 2, height - 4, pin)
    sheet.setFillColor(white)
    sheet.rect(WIDTH / 2 - 49, height - 9, 98, 18, stroke=0, fill=1)
    sheet.setFont("Helvetica", 10.5)
    sheet.setFillColor(INK)
    sheet.drawCentredString(WIDTH / 2, height - 4, function)


def pin_map(sheet):
    copy(sheet, "Wire after unplugging USB", MARGIN, 695, size=17, bold=True)
    copy(sheet, "Hold the HW-502 with its components facing you and its pins pointing down. The three pins read <b>S</b>, <b>+</b> and <b>−</b> from left to right. Match the printed labels.", MARGIN, 667)
    copy(sheet, "HW-502", MARGIN + 5, 617, size=10, bold=True, color=GREEN)
    sheet.setFont("Helvetica-Bold", 10)
    sheet.setFillColor(GREEN)
    sheet.drawRightString(RIGHT, 607, "ESP32-S3 DevKitC-1 v1.1")
    connection(sheet, 585, "S", "Sensor output", "GPIO1")
    connection(sheet, 553, "+", "3.3 V supply", "3V3")
    connection(sheet, 521, "−", "Common ground", "GND")


def check_signal(sheet):
    y = copy(sheet, "Check contact", MARGIN, 476, size=17, bold=True) - 9
    for text in (
        "<b>1. Connect.</b> Plug the board into the Mac with a data cable. Select its USB device on the bench page and choose Connect.",
        "<b>2. Rest a fingertip.</b> Cover both optical parts lightly and stay still. Give a steady trace about 10–15 seconds to settle. Lift the fingertip and check that the stable estimate disappears.",
        "<b>3. Calibrate if using an automatic check-in.</b> First enable pulse check-ins in that child session. With a fresh, stable estimate at rest, choose Set baseline on the bench page.",
    ):
        y = copy(sheet, text, MARGIN, y, size=11.5) - 8


def cradle(sheet):
    copy(sheet, "Fit the cradle", MARGIN, 307, size=17, bold=True)
    left_width = 211
    top = copy(sheet, "<b>Optical parts up.</b> Rest the PCB on the four shelves. Point its connector toward the rear cable opening.",
               MARGIN, 277, left_width, size=11.5) - 8
    top = copy(sheet, "<b>Check before mounting.</b> Confirm the board sits level and the solder joints clear the floor. Check that a fingertip reaches both optics.",
               MARGIN, top, left_width, size=11.5) - 8
    copy(sheet, "<b>Secure the insulated lead</b> through the rear tie slots once the fit is good. Physical fit is pending.", MARGIN, top, left_width, size=11.5)

    x, y, width = 270, 94, RIGHT - 270
    height = width * 0.75
    sheet.drawImage(ImageReader(str(RENDER)), x, y, width, height)
    sheet.setFillColor(GREEN)
    sheet.setFont("Helvetica-Bold", 9.5)
    sheet.drawCentredString(x + width / 2, y + 13, "Rear cable opening")
    sheet.setStrokeColor(white)
    sheet.setLineWidth(2)
    sheet.line(x + width / 2 - 23, y + 20, x + width * .34, y + height * .37)
    sheet.setStrokeColor(GREEN)
    sheet.setLineWidth(0.8)
    sheet.line(x + width / 2 - 23, y + 20, x + width * .34, y + height * .37)
    sheet.setFillColor(white)
    sheet.circle(x + width * .34, y + height * .37, 2.6, stroke=1, fill=1)
    copy(sheet, "32 × 31.85 × 9.4 mm · CAD view", x, y - 5, width, size=9.5, color=GREEN)


def create(path):
    sheet = Canvas(str(path), pagesize=A4, invariant=1)
    sheet.setTitle("EMband bench card")
    sheet.setSubject("HW-502 wiring, optical contact and cradle fit")
    copy(sheet, "EMBAND", MARGIN, HEIGHT - 45, size=11, bold=True, color=GREEN)
    copy(sheet, "At the demo table", MARGIN, HEIGHT - 64, size=31, bold=True)
    copy(sheet, "HW-502 fingertip sensor, ESP32-S3 and a USB data cable", MARGIN, HEIGHT - 112, size=13)
    pin_map(sheet)
    check_signal(sheet)
    cradle(sheet)
    sheet.setLineWidth(.75)
    sheet.setStrokeColor(BORDER)
    sheet.line(MARGIN, 60, RIGHT, 60)
    copy(sheet, "Use Request a check-in on the child’s board if the optical signal is unavailable.", MARGIN, 49, size=10, color=GREEN)
    sheet.save()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=ROOT / "hackathon" / "empath-hardware-card.pdf")
    create(parser.parse_args().output)
