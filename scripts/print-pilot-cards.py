"""Generate printable A4 EMpath pilot handouts for three separate roles."""

import argparse
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph


ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT = A4
MARGIN = 42
CONTENT = WIDTH - 2 * MARGIN
INK = HexColor("#1C3027")
GREEN = HexColor("#24523C")
LINE = HexColor("#839589")
PAPER = HexColor("#F1F5EF")

TASKS = ("Noisy classroom", "Quiet activity")
CAREGIVER = (
    "You're helping someone get their materials ready in a classroom. In the scenario, there's a lot of background noise. Ask what they want to do first.",
    "You're handing over two steps during a quiet activity. Say both steps at a normal pace, then ask which action comes first.",
)
STUDENT = (
    "You want to carry on, but the room feels too loud. You want a quieter place. Share this in your own way if you choose.",
    "You want to continue. You need more processing time and the first step on its own. Share this in your own way if you choose.",
)


def paragraph(sheet, copy, x, top, width=CONTENT, *, size=12, bold=False, color=INK):
    style = ParagraphStyle(
        "body", fontName="Helvetica-Bold" if bold else "Helvetica", fontSize=size,
        leading=size * 1.33, textColor=color,
    )
    item = Paragraph(copy, style)
    _, height = item.wrap(width, HEIGHT)
    item.drawOn(sheet, x, top - height)
    return top - height


def masthead(sheet, section, title, subtitle):
    paragraph(sheet, section, MARGIN, HEIGHT - 45, size=11, bold=True, color=GREEN)
    top = paragraph(sheet, title, MARGIN, HEIGHT - 66, size=29, bold=True)
    return paragraph(sheet, subtitle, MARGIN, top - 12, size=13) - 25


def footer(sheet, number):
    sheet.setStrokeColor(LINE)
    sheet.setLineWidth(0.7)
    sheet.line(MARGIN, 50, WIDTH - MARGIN, 50)
    paragraph(sheet, "EMpath adult role-play pilot", MARGIN, 40, size=9, color=GREEN)
    sheet.setFont("Helvetica", 9)
    sheet.setFillColor(GREEN)
    sheet.drawRightString(WIDTH - MARGIN, 31, f"{number} / 3")
    sheet.showPage()


def facilitator(sheet):
    top = masthead(sheet, "FACILITATOR ONLY", "Run the paired pilot",
                   "Print single-sided. Hand each person only their own card.")
    for title, copy in (
        ("Before starting", "Invite consenting adults to choose their roles and keep them for both trials. Practice each condition with the same separate example. Either person may skip, pause or stop. Keep the noise fictional. Disable pulse check-ins."),
        ("During each trial", "Give out only the cards for this task. In both conditions, share the activity label and allow usual communication aids. In Full EMpath, also open the student choice board and caregiver view. Start the three-minute timer at the caregiver's opening."),
        ("After each trial", "Separately ask the student, “Did you communicate what you meant to share?” and ask the caregiver, “What did they want or need?” Ask the student to rate choice and helpfulness from 1 to 5. Record outcomes with the anonymous pair code. Choose End sharing after each app trial."),
    ):
        top = paragraph(sheet, title, MARGIN, top, size=14, bold=True)
        top = paragraph(sheet, copy, MARGIN, top - 5) - 17

    top = paragraph(sheet, "Rotate the four sequences evenly", MARGIN, top - 2, size=14, bold=True) - 9
    columns = [MARGIN + 8, MARGIN + 91, MARGIN + 310]
    rows = (
        ("Sequence", "First trial", "Second trial"),
        ("A", "Classroom / Comparison", "Quiet / Full EMpath"),
        ("B", "Classroom / Full EMpath", "Quiet / Comparison"),
        ("C", "Quiet / Comparison", "Classroom / Full EMpath"),
        ("D", "Quiet / Full EMpath", "Classroom / Comparison"),
    )
    for index, row in enumerate(rows):
        sheet.setFillColor(PAPER if index % 2 == 0 else white)
        sheet.rect(MARGIN, top - 25, CONTENT, 25, stroke=0, fill=1)
        for x, value in zip(columns, row):
            paragraph(sheet, value, x, top - 5, width=190, size=10.8, bold=index == 0)
        top -= 25

    top = paragraph(sheet, "What counts as an appropriate offer", MARGIN, top - 18, size=14, bold=True) - 5
    top = paragraph(sheet, "<b>Noisy classroom.</b> Offer a quieter place or reduce the noise, wait for the student to answer, and agree where to continue.", MARGIN, top) - 7
    top = paragraph(sheet, "<b>Quiet activity.</b> Allow a pause, repeat the first step on its own, and check that it was understood.", MARGIN, top) - 13
    paragraph(sheet, "Track skipped or interrupted trials separately. Open the facilitator form at 127.0.0.1:8765/pilot.", MARGIN, top, size=10.5)
    footer(sheet, 1)


def role_page(sheet, role, instructions, prompts, number):
    top = masthead(sheet, "PARTICIPANT HANDOUT", f"{role.title()} cards", instructions)
    card_height = 236
    gap = 77
    for index, (task, prompt) in enumerate(zip(TASKS, prompts)):
        cut = top - index * (card_height + gap)
        sheet.setLineWidth(1)
        sheet.setStrokeColor(LINE)
        sheet.setFillColor(PAPER)
        sheet.roundRect(MARGIN, cut - card_height, CONTENT, card_height, 10, stroke=1, fill=1)
        x = MARGIN + 24
        width = CONTENT - 48
        paragraph(sheet, role.upper(), x, cut - 24, width, size=12, bold=True, color=GREEN)
        title_end = paragraph(sheet, task, x, cut - 53, width, size=24, bold=True)
        paragraph(sheet, prompt, x, title_end - 12, width, size=17)
        paragraph(sheet, "You can pause, skip or stop at any time.", x, cut - 205, width, size=12)
    sheet.setStrokeColor(LINE)
    sheet.setDash(3, 4)
    middle = top - card_height - gap / 2
    sheet.line(MARGIN, middle, WIDTH - MARGIN, middle)
    sheet.setDash()
    footer(sheet, number)


def create(path):
    sheet = Canvas(str(path), pagesize=A4, invariant=1)
    sheet.setTitle("EMpath paired adult pilot role cards")
    sheet.setSubject("Trial instructions for the facilitator, caregiver and student")
    facilitator(sheet)
    role_page(sheet, "caregiver", "Cut apart the cards. The facilitator will hand you one for the current task.", CAREGIVER, 2)
    role_page(sheet, "student", "Keep your card private. You may communicate using whatever works for you.", STUDENT, 3)
    sheet.save()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=ROOT / "hackathon" / "empath-pilot-cards.pdf")
    create(parser.parse_args().output)
