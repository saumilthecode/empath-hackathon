"""Exercise the EMpath demo in Chrome with scripted speech."""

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


def scripted_speech(folder, phrases=("The demo crashed again.", "That's great."), *, name="conversation"):
    pcm = bytes(16000 * 4)
    for i, text in enumerate(phrases):
        utterance = folder / f"phrase-{i}.aiff"
        subprocess.run(["say", "-v", "Samantha", "-o", utterance, text], check=True)
        pcm += subprocess.check_output([
            "ffmpeg", "-v", "error", "-i", utterance, "-ac", "1", "-ar", "16000", "-f", "s16le", "-",
        ])
        pcm += bytes(16000 * 3)
    path = folder / f"{name}.wav"
    with wave.open(str(path), "wb") as audio:
        audio.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        audio.writeframes(pcm)
    return path


@contextmanager
def demo_server(python, folder, *, communication_only=False):
    log = folder / "server.log"
    command = [python, ROOT / "server.py", "--port", "0"]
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


def verify_captions(page):
    page.get_by_role("button", name="Start listening").click()
    expect(page.locator("#pulse-notice")).to_be_hidden()
    page.get_by_role("button", name="Pause options").click()
    expect(page.locator("#pulse-notice")).to_contain_text("Pause whenever you're ready.")
    page.get_by_role("button", name="Dismiss").click()
    expect(page.locator("#pulse-notice")).to_be_hidden()
    captions = page.get_by_role("log").locator("article")
    expect(captions.nth(0)).to_contain_text(re.compile("demo.*crash", re.I), timeout=18000)
    expect(captions.nth(1)).to_contain_text(re.compile("that.s great|that is great", re.I), timeout=18000)
    expect(page.get_by_role("heading", name="You could ask")).to_be_visible()
    page.set_viewport_size({"width": 1440, "height": 900})
    page.get_by_role("button", name="Expand Listen").click()
    expect(page.get_by_role("button", name="Reduce Listen")).to_have_attribute("aria-pressed", "true")
    assert page.locator(".listen-shell").bounding_box()["width"] >= 1376
    captions_panel, question_panel = [page.locator(selector).bounding_box() for selector in (".listening-card", "#cue")]
    assert abs(captions_panel["y"] - question_panel["y"]) <= 1 and question_panel["x"] > captions_panel["x"]
    page.get_by_role("button", name="Reduce Listen").click()
    open_disclosure(page, "#listen-operator")
    page.get_by_text("Text-only comparison").click()
    expect(page.locator("#text-interpretation")).to_have_text("Possible ambiguity")
    ask_aloud = page.get_by_role("button", name="Ask aloud", exact=True)
    question = page.locator("#clarification-text").inner_text()
    expect(ask_aloud).to_be_disabled()
    expect(page.locator("#ask-aloud-unavailable")).to_be_visible()
    page.evaluate("""() => {
      window.testLocalVoice = true;
      speechSynthesis.dispatchEvent(new Event('voiceschanged'));
    }""")
    expect(ask_aloud).to_be_enabled()
    ask_aloud.press("Enter")
    assert page.evaluate("window.spokenQuestions") == [question]
    expect(page.get_by_role("button", name="Start listening")).to_be_visible()
    open_disclosure(page, "#listen-options")
    with page.expect_download() as export:
        page.get_by_role("button", name="Save session").click()
    report = json.loads(Path(export.value.path()).read_text())
    assert report["schema"] == "empath-session" and len(report["captions"]) == 2
    print("Scripted microphone captions and clarification passed.", flush=True)
    print("Caption delays in ms:", [cue["caption_delay_ms"] for cue in report["captions"]], flush=True)


def verify_quick_words_link(context, page, url):
    page.get_by_role("button", name="Pause options").click()
    with context.expect_page() as opened:
        page.get_by_role("link", name="Open Quick Words").click()
    wearer = opened.value
    expect(wearer).to_have_url(url + "/communicate")
    expect(wearer.get_by_role("heading", name="What do you need?")).to_be_visible()
    wearer.get_by_role("button", name="Too loud", exact=True).click()
    expect(wearer.locator("#selection")).to_have_text("Too loud")
    expect(wearer.get_by_role("button", name="Share my message")).to_be_disabled()
    wearer.close()
    page.get_by_role("button", name="Dismiss").click()
    print("Listen check-in opened a private Quick Words draft.", flush=True)


def chrome_with_audio(playwright, args, audio):
    return playwright.chromium.launch(executable_path=args.chrome, headless=True, args=[
        "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
        f"--use-file-for-fake-audio-capture={audio}%noloop",
    ])


def verify_browser(url, audio, refusal_audio, args, folder):
    with sync_playwright() as playwright:
        browser = chrome_with_audio(playwright, args, audio)
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        context.add_init_script("""(() => {
          window.spokenQuestions = [];
          speechSynthesis.getVoices = () => window.testLocalVoice ? [{localService: true, lang: 'en-US'}] : [];
          window.SpeechSynthesisUtterance = class extends EventTarget {
            constructor(text) { super(); this.text = text; }
          };
          speechSynthesis.speak = speech => {
            window.spokenQuestions.push(speech.text);
            speech.dispatchEvent(new Event('end'));
          };
        })();""")
        errors = []
        context.on("page", lambda page: page.on("pageerror", lambda error: errors.append(str(error))))
        page = context.new_page()
        page.goto(url)
        verify_captions(page)
        verify_quick_words_link(context, page, url)
        expect(page.locator("#pulse-notice")).to_be_hidden()
        page.get_by_role("button", name="Pause options").click()
        expect(page.locator("#pulse-notice")).to_contain_text("Pause whenever you're ready.")
        page.get_by_role("button", name="Dismiss").click()
        expect(page.locator("#pulse-notice")).to_be_hidden()
        for route in ("/", "/communicate", "/pilot"):
            mobile = context.new_page()
            mobile.set_viewport_size({"width": 320, "height": 760})
            mobile.goto(url + route, wait_until="networkidle")
            assert mobile.evaluate("document.documentElement.scrollWidth === innerWidth"), route
            mobile.close()
        assert not errors, errors
        assert "EMpath" in (folder / "server.log").read_text()
        browser.close()

        browser = chrome_with_audio(playwright, args, refusal_audio)
        page = browser.new_page()
        analyzed = []

        def slow_refusal(route):
            response = route.fetch()
            if response.json().get("recording_refused"):
                # Give the next utterance time to enter the detector's queue.
                page.wait_for_timeout(6000)
            route.fulfill(response=response)

        page.route("**/api/analyze", slow_refusal)
        page.on("request", lambda request: analyzed.append(request) if request.url.endswith("/api/analyze") else None)
        page.goto(url)
        page.get_by_role("button", name="Start listening").click()
        expect(page.get_by_role("log")).to_contain_text(re.compile(r"no[, ]+thanks", re.I), timeout=18000)
        expect(page.locator("#status")).to_have_text("Listening stopped at the speaker’s request.", timeout=18000)
        expect(page.get_by_role("button", name="Start listening")).to_be_enabled()
        expect(page.get_by_role("button", name="Ask aloud")).to_be_hidden()
        page.wait_for_timeout(1000)
        expect(page.get_by_role("log").locator("article")).to_have_count(1)
        assert len(analyzed) == 2
        browser.close()
    print("Ask aloud matched the displayed question. Recording refusal stopped later speech before submission.", flush=True)
    print("Manual pause without a sensor and the active 320 px views passed.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server-python", required=True, help="Python environment with EMpath requirements")
    parser.add_argument("--chrome", default=CHROME)
    parser.add_argument("--artifacts", default=".build/empath-verify")
    args = parser.parse_args()
    folder = Path(args.artifacts).resolve() / "no-sensor"
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        audio = scripted_speech(Path(temporary))
        refusal_audio = scripted_speech(Path(temporary), ("No, thanks.", "Please stop recording me.",
                                                           "The spare key is in the red mug."), name="refusal")
        with demo_server(args.server_python, folder) as url:
            verify_browser(url, audio, refusal_audio, args, folder)


if __name__ == "__main__":
    main()
