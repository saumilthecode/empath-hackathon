"""Exercise the EMpath demo in Chrome with scripted speech and either pulse source."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import re
import subprocess
import tempfile
import time
import wave

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def scripted_speech(folder):
    pcm = bytes(16000 * 4)
    for i, text in enumerate(("The demo crashed again.", "That's great.")):
        utterance = folder / f"phrase-{i}.aiff"
        subprocess.run(["say", "-v", "Samantha", "-o", utterance, text], check=True)
        pcm += subprocess.check_output([
            "ffmpeg", "-v", "error", "-i", utterance, "-ac", "1", "-ar", "16000", "-f", "s16le", "-",
        ])
        pcm += bytes(16000 * 3)
    path = folder / "conversation.wav"
    with wave.open(str(path), "wb") as audio:
        audio.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        audio.writeframes(pcm)
    return path


@contextmanager
def demo_server(python, source, folder, *, communication_only=False):
    entry = "server.py" if source else "rehearsal.py"
    log = folder / "server.log"
    command = [python, ROOT / entry, "--port", "0"]
    if communication_only:
        command = [python, "-E", "-S", ROOT / "server.py", "--port", "0", "--communication-only"]
    with log.open("w") as output:
        process = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT)
    try:
        for _ in range(240):
            contents = log.read_text()
            match = re.search(r"EMpath is listening at (http://127\.0\.0\.1:\d+)", contents)
            if match:
                yield match[1]
                return
            if process.poll() is not None:
                break
            time.sleep(0.25)
        raise RuntimeError(f"EMpath did not start. See {log} for details.")
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def open_disclosure(page, selector):
    details = page.locator(selector)
    if not details.evaluate("element => element.open"):
        details.locator(":scope > summary").click()


def start_conversation(page, usb):
    open_disclosure(page, "#listen-operator")
    if usb:
        page.get_by_label("Sensor device").select_option(usb)
    page.get_by_role("button", name="Connect", exact=True).click()
    expect(page.get_by_role("button", name="Disconnect", exact=True)).to_be_visible(timeout=9000)
    expect(page.locator("#pulse-graph")).to_be_visible()
    page.wait_for_function("fetch('/api/pulse').then(r => r.json()).then(v => v.samples.length > 30)")
    if not usb:
        expect(page.locator("#pulse-status")).to_have_text("Synthetic pulse replay")
        expect(page.locator("#pulse-value")).to_have_text(re.compile(r"(?:6[8-9]|7[0-2]) bpm"), timeout=16000)
        page.get_by_role("button", name="Set baseline").click()
        expect(page.locator("#pulse-baseline")).to_have_text("70 bpm")
        return time.perf_counter()


def verify_captions(page, automatic_checkin):
    page.get_by_role("button", name="Start listening").click()
    if automatic_checkin:
        expect(page.locator("#pulse-notice")).to_be_hidden()
        page.get_by_role("button", name="Request a pause").click()
        expect(page.locator("#pulse-notice")).to_contain_text("Pause whenever you're ready.")
        page.get_by_role("button", name="Dismiss").click()
        expect(page.locator("#pulse-notice")).to_be_hidden()
    captions = page.get_by_role("log").locator("article")
    expect(captions.nth(0)).to_contain_text(re.compile("demo.*crash", re.I), timeout=18000)
    expect(captions.nth(1)).to_contain_text(re.compile("that.s great|that is great", re.I), timeout=18000)
    expect(page.get_by_role("heading", name="You could ask")).to_be_visible()
    open_disclosure(page, "#listen-operator")
    page.get_by_text("Text-only comparison").click()
    expect(page.locator("#text-interpretation")).to_have_text("Possible ambiguity")
    page.get_by_role("button", name="Stop listening").click()
    open_disclosure(page, "#listen-options")
    with page.expect_download() as export:
        page.get_by_role("button", name="Save session").click()
    report = json.loads(Path(export.value.path()).read_text())
    assert report["schema"] == "empath-session" and len(report["captions"]) == 2
    print("Scripted microphone captions and clarification passed.", flush=True)
    print("Caption delays in ms:", [cue["caption_delay_ms"] for cue in report["captions"]], flush=True)


def verify_expression(context, page, url, usb, folder):
    if usb:
        page.get_by_role("button", name="Request a pause").click()
    else:
        expect(page.locator("#pulse-notice")).to_contain_text("The rehearsal signal stayed above baseline", timeout=30000)
    with context.expect_page() as opened:
        page.get_by_role("link", name="Open private draft").click()
    wearer = opened.value
    expect(wearer.locator("#private-checkin")).to_contain_text("What would help right now?" if usb else "synthetic pulse")
    draft = wearer.get_by_label("Your message", exact=True)
    guidance = wearer.get_by_label("What would help?")
    draft.fill("I need more time to process what you said.")
    guidance.fill("Give me a moment, then repeat the first step.")
    wearer.get_by_role("button", name="Set up partner view").click()
    link = wearer.get_by_role("link", name="Open partner view")
    with context.expect_page() as opened:
        link.click()
    partner = opened.value
    status = partner.locator("#partner-status")
    expect(status).to_have_text("Waiting for a message")

    viewer = link.get_attribute("href").split("#", 1)[1]
    endpoint = f"{url}/api/express/partner?token={viewer}"
    shares = []
    wearer.on("request", lambda request: shares.append(request) if request.url.endswith("/api/express/share") else None)
    guidance.press("Enter")
    assert context.request.get(endpoint).json() == {"active": True, "message": None, "response": None}
    expect(status).to_have_text("Waiting for a message")
    assert not shares, "Enter in the guidance field initiated sharing"

    wearer.get_by_role("button", name="Share with partner").press("Enter")
    expect(partner.locator("#partner-message")).to_have_text(draft.input_value())
    expect(partner.locator("#partner-guidance")).to_contain_text(guidance.input_value())
    assert set(context.request.get(endpoint).json()["message"]) == {"id", "text", "guidance", "shared_at"}
    assert not context.request.post(f"{url}/api/express/clear", data={"owner": viewer}).json()["active"]
    partner.get_by_role("button", name="I understand").click()
    expect(wearer.locator("#partner-response")).to_have_text("Your partner confirmed they understood.")
    partner.get_by_role("button", name="Can you clarify?").click()
    expect(wearer.locator("#partner-response")).to_have_text("Your partner asked for clarification.")
    partner.screenshot(path=folder / "companion.png")

    long_guidance = "Open https://example.org/board/2c46aecb45354c6b897215b84727f20e4ad341bc26764fffa887ee0f8de08878"
    partner.set_viewport_size({"width": 320, "height": 760})
    guidance.fill(long_guidance)
    wearer.get_by_role("button", name="Share with partner").press("Enter")
    expect(partner.locator("#partner-guidance")).to_contain_text(long_guidance)
    assert partner.evaluate("document.documentElement.scrollWidth === innerWidth"), "Guidance overflowed partner view"

    wearer.get_by_role("button", name="Hide message").press("Enter")
    expect(draft).to_be_focused()
    expect(status).to_have_text("Waiting for a message")
    expect(partner.locator("#partner-message")).to_be_empty()
    wearer.get_by_role("button", name="End sharing").press("Enter")
    expect(wearer.get_by_role("button", name="Set up partner view")).to_be_focused()
    expect(status).to_contain_text("expired")
    print("Private draft, keyboard consent, both replies, hide and end passed.", flush=True)


def verify_browser(url, audio, args, folder):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chrome, headless=True, args=[
            "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
            f"--use-file-for-fake-audio-capture={audio}%noloop",
        ])
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        errors = []
        context.on("page", lambda page: page.on("pageerror", lambda error: errors.append(str(error))))
        page = context.new_page()
        page.goto(url)
        calibrated = start_conversation(page, args.usb)
        if calibrated:
            expect(page.locator("#pulse-notice")).to_be_visible(timeout=30000)
            print(f"Automatic invitation appeared {time.perf_counter() - calibrated:.1f}s after calibration.", flush=True)
        else:
            print("Live USB pulse records received from the connected device.", flush=True)
        verify_captions(page, bool(calibrated))
        verify_expression(context, page, url, args.usb, folder)
        page.get_by_role("button", name="Disconnect", exact=True).click()
        expect(page.locator("#pulse-graph")).to_be_hidden()
        expect(page.locator("#pulse-notice")).to_be_hidden()
        page.get_by_role("button", name="Request a pause").click()
        expect(page.locator("#pulse-notice")).to_contain_text("Pause whenever you're ready.")
        page.get_by_role("button", name="Dismiss").click()
        expect(page.locator("#pulse-notice")).to_be_hidden()
        for route in ("/", "/express", "/study", "/partner"):
            mobile = context.new_page()
            mobile.set_viewport_size({"width": 320, "height": 760})
            mobile.goto(url + route, wait_until="networkidle")
            assert mobile.evaluate("document.documentElement.scrollWidth === innerWidth"), route
            mobile.close()
        assert not errors, errors
        assert "EMpath" in (folder / "server.log").read_text()
        browser.close()
    print("Manual pause without a sensor and all four 320 px views passed.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server-python", required=True, help="Python environment with EMpath requirements")
    parser.add_argument("--chrome", default=CHROME)
    parser.add_argument("--usb", help="Physical serial device. Omit for the labeled synthetic pulse rehearsal.")
    parser.add_argument("--artifacts", default=".build/empath-verify")
    args = parser.parse_args()
    folder = Path(args.artifacts).resolve() / ("usb" if args.usb else "rehearsal")
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        audio = scripted_speech(Path(temporary))
        with demo_server(args.server_python, args.usb, folder) as url:
            verify_browser(url, audio, args, folder)


if __name__ == "__main__":
    main()
