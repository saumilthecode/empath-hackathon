"""Record the scripted, sensor-free classroom exchange without using live data."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import expect, sync_playwright

from verify import CHROME, demo_server


FONT_DIR = Path("/System/Library/Fonts/Supplemental")
VIEWPORT = {"width": 910, "height": 800}


def classroom_exchange(child, caregiver, url):
    child.goto(url + "/communicate")
    child.get_by_role("button", name="Set up caregiver view").click()
    link = child.get_by_role("link", name="Open caregiver view")
    expect(link).to_be_visible()
    caregiver.goto(url + link.get_attribute("href"))

    caregiver.get_by_label("What is happening now?").select_option("noisy")
    caregiver.get_by_role("button", name="Share activity").click()
    expect(child.locator("#activity")).to_contain_text("Noisy classroom")
    caregiver.wait_for_timeout(2500)

    child.get_by_role("button", name="Check in", exact=True).click()
    child.get_by_role("button", name="Choose a message").click()
    child.get_by_role("button", name="Too loud", exact=True).click()
    expect(caregiver.locator("#waiting")).to_be_visible()
    child.wait_for_timeout(3600)

    child.get_by_role("button", name="Share my message").click()
    expect(caregiver.locator("#message")).to_have_text("Too loud")
    caregiver.wait_for_timeout(4600)

    caregiver.get_by_role("button", name="Offer a quieter space").click()
    expect(child.locator("#reply")).to_contain_text("Offer a quieter space")
    child.wait_for_timeout(4300)

    child.get_by_role("button", name="That helped", exact=True).click()
    expect(caregiver.locator("#child-feedback")).to_contain_text("That helped")
    caregiver.wait_for_timeout(4400)

    child.get_by_role("button", name="End sharing").click()
    expect(caregiver.locator("#connection-status")).to_contain_text("link has ended")
    caregiver.wait_for_timeout(2400)


def capture(url, folder):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=CHROME, headless=True)
        context = browser.new_context(viewport=VIEWPORT, record_video_dir=folder, record_video_size=VIEWPORT)
        context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(url + "/") else route.abort())
        child = context.new_page()
        caregiver = context.new_page()
        classroom_exchange(child, caregiver, url)
        child_video, caregiver_video = child.video, caregiver.video
        context.close()
        child_video.save_as(folder / "child.webm")
        caregiver_video.save_as(folder / "caregiver.webm")
        browser.close()


def labels(path):
    base = Image.new("RGB", (1920, 1080), "#142a22")
    canvas = ImageDraw.Draw(base)
    bold = FONT_DIR / "Arial Bold.ttf"
    regular = FONT_DIR / "Arial.ttf"
    canvas.text((40, 28), "EMpath  |  Scripted classroom rehearsal", fill="#f4faf5",
                font=ImageFont.truetype(str(bold), 49))
    heading = ImageFont.truetype(str(bold), 25)
    canvas.text((40, 105), "CHILD VIEW", fill="#c6ebce", font=heading)
    canvas.text((970, 105), "CAREGIVER VIEW", fill="#c6ebce", font=heading)
    canvas.text((40, 1000), "Manual check-in. Follow the shared message, the caregiver’s response, and the child’s feedback.",
                fill="#f4faf5", font=ImageFont.truetype(str(regular), 27))
    base.save(path)


def duration(path):
    probe = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", path,
    ])
    return float(json.loads(probe)["format"]["duration"])


def assemble(folder, output):
    frame, child, caregiver = (folder / name for name in ("frame.png", "child.webm", "caregiver.webm"))
    labels(frame)
    start = 1.5
    length = min(duration(child), duration(caregiver)) - start
    if length < 20:
        raise RuntimeError("The rehearsal capture was too short.")
    pending = folder / "rehearsal.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", "25", "-i", frame,
        "-ss", str(start), "-i", child, "-ss", str(start), "-i", caregiver,
        "-filter_complex", "[0:v][1:v]overlay=x=40:y=146[first];[first][2:v]overlay=x=970:y=146",
        "-t", str(length), "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", pending,
    ], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-i", pending, "-f", "null", "-"], check=True)
    pending.replace(output)
    print(f"Saved {duration(output):.1f} seconds of scripted rehearsal to {output}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server-python", required=True)
    parser.add_argument("--output", type=Path, default=Path("hackathon/empath-demo-backup.mp4"))
    args = parser.parse_args()
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
        folder = Path(temporary)
        with demo_server(args.server_python, True, folder, communication_only=True) as url:
            capture(url, folder)
        assemble(folder, output)


if __name__ == "__main__":
    main()
