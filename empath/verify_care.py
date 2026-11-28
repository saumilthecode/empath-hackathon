"""Check the child–caregiver demo in isolated Chrome sessions."""

import argparse
from pathlib import Path
import re

from playwright.sync_api import expect, sync_playwright

from verify import CHROME, demo_server, open_disclosure, start_conversation


TILE_TOP = "(tile) => tile.getBoundingClientRect().top + window.scrollY"


def verify_audio_checkin_gate(child):
    checkin = child.locator("#checkin")
    child.get_by_role("button", name="Too loud", exact=True).click()
    child.get_by_role("button", name="Hear my draft").click()
    expect(child.get_by_role("button", name="Stop reading")).to_be_focused()
    expect(checkin).to_be_hidden()
    child.get_by_role("button", name="Stop reading").click()
    expect(checkin).to_be_visible()
    child.get_by_role("button", name="Clear draft").click()

    # Hold the local transcription response so the upload state is observable.
    pending = []
    path = "**/api/conversation/transcribe"
    child.route(path, lambda route: pending.append(route))
    try:
        child.get_by_role("button", name="Record my words").click()
        expect(child.get_by_role("button", name="Stop recording")).to_be_focused()
        expect(checkin).to_be_hidden()
        use = child.get_by_role("button", name="Use clip")
        expect(use).to_be_visible(timeout=13000)
        expect(checkin).to_be_hidden()
        with child.expect_request(lambda request: request.url.endswith("/api/conversation/transcribe")):
            use.click()
        expect(child.get_by_role("button", name="Transcribing…")).to_be_disabled()
        expect(checkin).to_be_hidden()
        assert len(pending) == 1
        pending[0].fulfill(json={"transcript": "Please give me time."})
        expect(child.get_by_label("Write your own message")).to_have_value("Please give me time.")
        expect(checkin).to_be_hidden()
        child.get_by_role("button", name="Clear draft").click()
        expect(checkin).to_be_visible()
    finally:
        child.unroute(path)


def verify_care(browser, url, args, evidence):
    manual = args.manual or args.communication_only
    wearer = browser.new_context(viewport={"width": 1280, "height": 900})
    helper = browser.new_context(viewport={"width": 1280, "height": 900})
    audio_fixture = not (args.webkit or args.usb or manual)
    if audio_fixture:
        # Keep OS speech output local to the test and let Stop reading end it explicitly.
        wearer.add_init_script("""
          const speech = new EventTarget();
          speech.getVoices = () => [{localService: true, lang: 'en-US'}];
          speech.speak = () => {};
          speech.cancel = () => {};
          Object.defineProperty(window, 'speechSynthesis', {value: speech});
          Object.defineProperty(window, 'SpeechSynthesisUtterance', {value: class extends EventTarget {}});
        """)
    errors = []
    for context in (wearer, helper):
        context.on("page", lambda page: page.on("pageerror", lambda fault: errors.append(str(fault))))
    sensor = wearer.new_page()
    sensor.goto(url)
    if args.communication_only:
        child = sensor
        assert child.url == url + "/communicate"
        assert wearer.request.get(url + "/api/health").json() == {"model": None, "communication_only": True}
        assert wearer.request.get(url + "/api/pulse").status == 503
        assert wearer.request.post(url + "/api/analyze", data={}).status == 503
        assert wearer.request.get(url + "/pilot").ok
        expect(child.get_by_role("link", name="Listen", exact=True)).to_be_hidden()
        expect(child.locator("#turtle-pulse")).to_be_hidden()
        conversation = wearer.new_page()
        conversation.goto(url + "/conversation")
        expect(conversation.get_by_role("link", name="Listen", exact=True)).to_be_hidden()
        conversation.close()
    else:
        quick_words = sensor.get_by_role("navigation", name="Main navigation").get_by_role("link", name="Quick Words")
        expect(quick_words).to_have_attribute("href", "/communicate")
        expect(sensor.get_by_role("navigation", name="Main navigation").get_by_role("link")).to_have_text(["Listen", "Quick Words"])
        expect(sensor.get_by_role("link", name="Conversation", exact=True)).to_be_hidden()
        open_disclosure(sensor, "#listen-options")
        with wearer.expect_page() as opened:
            sensor.get_by_role("link", name="Set up pulse check-ins").click()
        child = opened.value
        expect(child).to_have_url(url + "/communicate#turtle-pulse")
        expect(child.locator("#turtle-pulse-title")).to_be_focused()
        expect(child.get_by_role("button", name="Enable pulse check-ins")).to_be_visible()
    expect(child.get_by_role("heading", name="What do you need?")).to_be_visible()
    expect(child.get_by_role("button", name="Share my message")).to_be_disabled()
    child.set_viewport_size({"width": 320, "height": 775})
    if not args.webkit:
        child.emulate_media(forced_colors="active")
    zoom = child.add_style_tag(content="html { font-size: 200% !important; }")
    child.evaluate("document.fonts.ready")
    checkin = child.get_by_role("button", name="Check in", exact=True)
    first = child.get_by_role("button", name="Too loud", exact=True)
    first_y = first.evaluate(TILE_TOP)
    marker = "button => getComputedStyle(button, '::after').visibility"
    expect(checkin).to_have_attribute("aria-expanded", "false")
    assert checkin.evaluate(marker) == "hidden"
    checkin.click()
    expect(child.locator("#checkin")).to_be_visible()
    expect(checkin).to_have_attribute("aria-expanded", "true")
    assert checkin.evaluate(marker) == "visible"
    assert abs(first.evaluate(TILE_TOP) - first_y) <= 1, "Opening Check in moved a choice tile at 320 px with 200% text."
    expect(child.locator("#checkin-text")).to_be_focused()
    child.get_by_role("button", name="Choose a message").click()
    expect(child.locator("#choices button").first).to_be_focused()
    child.get_by_role("button", name="No check-in needed").click()
    expect(child.locator("#checkin")).to_be_hidden()
    expect(checkin).to_have_attribute("aria-expanded", "false")
    assert checkin.evaluate(marker) == "hidden"
    assert abs(first.evaluate(TILE_TOP) - first_y) <= 1, "Dismissing Check in moved a choice tile at 320 px with 200% text."
    zoom.evaluate("style => style.remove()")
    if not args.webkit:
        child.emulate_media(forced_colors="none")
    child.set_viewport_size({"width": 1280, "height": 900})
    child.get_by_text("My communication preference", exact=True).click()
    child.get_by_label("What helps you answer?").select_option("wait")
    child.get_by_role("button", name="Save preference").click()
    child.reload()
    child.get_by_text("My communication preference", exact=True).click()
    expect(child.get_by_label("What helps you answer?")).to_have_value("wait")

    link = child.get_by_role("link", name="Open caregiver view")
    setup = child.get_by_role("button", name="Set up caregiver view")
    caregiver = helper.new_page()

    def public_view(address):
        response = helper.request.get(url + "/api/care/view?token=" + address.split("#")[1])
        assert response.ok
        return response.json()

    setup.click()
    expect(link).to_be_visible()
    initial_address = link.get_attribute("href")
    caregiver.goto(url + initial_address)
    expect(caregiver.locator("#waiting")).to_be_visible()
    custom_choice = child.get_by_role("button", name="Something else", exact=True)
    draft_text = child.get_by_label("Write your own message")
    private_text = "I'd like to stay by the window."
    custom_choice.click()
    draft_text.fill(private_text)
    navigation = child.get_by_role("navigation", name="Main navigation")
    conversation_link = child.locator("#operator-tools").get_by_role("link", name="Conversation", exact=True)
    quick_words_link = navigation.get_by_role("link", name="Quick Words", exact=True)
    quick_words_link.click()
    expect(link).to_have_attribute("href", initial_address)
    expect(draft_text).to_have_value(private_text)
    assert public_view(initial_address) == {"active": True, "message": None, "response": None, "context": "unknown",
                                            "caregiver_observation": "", "feedback": None}

    open_disclosure(child, "#operator-tools")
    conversation_link.click()
    expect(child).to_have_url(url + "/conversation")
    expect(caregiver.locator("#connection-status")).to_contain_text("link has ended")
    assert public_view(initial_address) == {"active": False, "message": None, "response": None}
    quick_words_link.click()
    expect(child).to_have_url(url + "/communicate")
    expect(draft_text).to_have_value(private_text)
    expect(child.locator("#selection")).to_have_text(private_text)
    expect(link).to_be_hidden()
    expect(setup).to_be_visible()
    expect(child.get_by_role("button", name="Share my message")).to_be_disabled()
    child.get_by_role("button", name="Clear draft").click()
    expect(draft_text).to_have_value("")
    expect(custom_choice).to_have_attribute("aria-pressed", "false")
    open_disclosure(child, "#operator-tools")
    conversation_link.click()
    quick_words_link.click()
    expect(draft_text).to_have_value("")
    expect(custom_choice).to_have_attribute("aria-pressed", "false")
    expect(link).to_be_hidden()

    if not args.usb and not manual:
        expect(child.get_by_role("button", name="Enable pulse check-ins")).to_be_hidden()
        open_disclosure(child, "#turtle-pulse")
        expect(child.locator("#turtle-pulse-status")).to_have_text("Pulse check-ins are off.")
        child.get_by_role("button", name="Enable pulse check-ins").click()
        expect(child.get_by_role("button", name="Turn off pulse check-ins")).to_be_visible()
        expect(child.locator("#turtle-pulse-status")).to_have_text("Connect a pulse sensor to start.")
        expect(link).to_be_hidden()
        child.get_by_role("button", name="Too loud", exact=True).click()
        expect(child.get_by_role("button", name="Share my message")).to_be_disabled()
        child.get_by_role("button", name="Clear draft").click()
        expect(child.locator("#checkin")).to_be_hidden()
        sensor.bring_to_front()
        expect(sensor.locator("#pulse-status")).to_have_text("Pulse check-ins are active in another Quick Words tab.")
        expect(sensor.locator("#pulse-button")).to_be_hidden()
        expect(sensor.locator("#pulse-device-tools")).to_be_hidden()
        sensor.get_by_role("button", name="Request a pause").click()
        expect(sensor.locator("#pulse-notice")).to_contain_text("Pause whenever you're ready.")
        with sensor.expect_popup() as opened_draft:
            sensor.get_by_role("link", name="Open private draft").click()
        draft = opened_draft.value
        expect(draft.locator("#private-checkin")).to_contain_text("What would help right now?")
        draft.close()
        sensor.get_by_role("button", name="Dismiss", exact=True).click()
        expect(sensor.locator("#pulse-notice")).to_be_hidden()
        expect(sensor.locator("#pulse-status")).to_contain_text("another Quick Words tab")
        child.bring_to_front()

    setup.click()
    if args.communication_only:
        expect(child.get_by_role("button", name="Enable pulse check-ins")).to_be_hidden()
    expect(link).to_be_visible()
    address = link.get_attribute("href")
    assert address != initial_address
    caregiver.goto(url + address)
    expect(caregiver.locator("#waiting")).to_be_visible()
    expect(caregiver).to_have_url(url + "/caregiver")
    expect(caregiver.locator("#observation")).to_be_hidden()
    token = address.split("#")[1]

    def viewer_state(*, context="noisy", observation="covered_ears", need=None, preference=None, pulse=None):
        public = public_view(address)
        shared = None
        if need:
            key, message = need
            assert isinstance(public["message"]["id"], str) and public["message"]["id"]
            assert isinstance(public["message"]["shared_at"], str) and public["message"]["shared_at"]
            shared = {"id": public["message"]["id"], "shared_at": public["message"]["shared_at"],
                      "text": message, "guidance": None, "need": key, "preference": preference,
                      "observation": pulse}
        assert public == {"active": True, "message": shared, "response": None, "context": context,
                          "caregiver_observation": observation, "feedback": None}, public

    legacy_view = helper.request.get(url + "/api/express/partner?token=" + token)
    if args.communication_only:
        assert legacy_view.status == 503
        assert wearer.request.post(url + "/api/care/pulse", data={"enabled": True}).status == 503
    else:
        assert legacy_view.json()["active"] is False
    viewer_state(context="unknown", observation="")

    caregiver.get_by_label("What is happening now?").select_option("noisy")
    caregiver.get_by_role("button", name="Share activity").click()
    expect(child.locator("#activity")).to_contain_text("Noisy classroom")
    expect(caregiver.locator("#checkin-suggestion")).to_contain_text("quieter space")
    observation = caregiver.get_by_label("What did you notice?")
    observation.select_option("covered_ears")
    caregiver.get_by_role("button", name="Save observation").click()
    expect(caregiver.locator("#saved-observation")).to_contain_text("Covered their ears")
    expect(caregiver.locator("#checkin-suggestion")).to_contain_text("let them choose")
    expect(caregiver.locator("#waiting")).to_be_visible()
    expect(child.get_by_text("Covered their ears")).to_have_count(0)
    caregiver.reload()
    expect(caregiver.get_by_label("What is happening now?")).to_have_value("noisy")
    expect(caregiver.get_by_role("button", name="Share activity")).to_be_disabled()

    other = None
    if not args.usb and not manual:
        expect(child.get_by_role("button", name="Turn off pulse check-ins")).to_be_visible()
        other = wearer.new_page()
        other.goto(url + "/communicate")
        other.get_by_role("button", name="Set up caregiver view").click()
        open_disclosure(other, "#turtle-pulse")
        other.get_by_role("button", name="Enable pulse check-ins").click()
        expect(other.get_by_role("alert")).to_contain_text("already enabled on another communication screen")
        child.set_viewport_size({"width": 390, "height": 720})
        expect(child.locator("#turtle-pulse")).to_be_visible()
        expect(child.locator("#turtle-pulse-status")).to_have_text("Connect a pulse sensor to start.")
        expect(child.locator("#turtle-pulse-value")).to_be_hidden()
        expect(caregiver.locator("#turtle-pulse")).to_have_count(0)
        child.evaluate("document.fonts.ready")

    if args.usb:
        start_conversation(sensor, args.usb)
    elif not manual:
        open_disclosure(child, "#operator-tools")
        open_disclosure(child, "#sensor-control-settings")
        child.get_by_role("button", name="Use pulse replay").click()
        expect(child.locator("#turtle-pulse-value")).to_have_text(re.compile(r"(?:6[8-9]|7[0-2]) BPM"), timeout=16000)
        expect(child.locator("#replay-pulse-source")).to_have_text("Synthetic replay")
        expect(child.locator("#turtle-pulse-reference")).to_be_hidden()
        child.get_by_role("button", name="Play rise from 70 BPM").click()
        first.focus()
        first_y = first.evaluate(TILE_TOP)
    if args.usb or manual:
        expect(checkin).to_be_visible()
        checkin.click()
        expect(checkin).to_have_attribute("aria-expanded", "true")
        expect(child.locator("#checkin")).to_be_visible()
        expect(child.locator("#checkin-text")).to_have_text("What would help?")
        viewer_state()
    else:
        expect(child.locator("#checkin")).to_be_visible(timeout=30000)
        expect(checkin).to_be_visible()
        expect(checkin).to_have_attribute("aria-expanded", "true")
        expect(child.locator("#checkin-text")).to_have_text("What would help?")
        expect(child.locator("#checkin-reason")).to_have_text("The synthetic replay stayed above its baseline.")
        expect(child.locator("#turtle-pulse-graph")).to_be_visible()
        expect(child.locator("#turtle-pulse-value")).to_have_text("100 BPM")
        expect(child.locator("#replay-pulse-source")).to_have_text("Synthetic replay")
        expect(first).to_be_focused()
        after = first.evaluate(TILE_TOP)
        assert abs(after - first_y) <= 1, f"Pulse invitation moved a choice tile from {first_y} to {after}"
        expect(other.locator("#checkin")).to_be_hidden()
        viewer_state()
        expect(caregiver.locator("#observation")).to_be_hidden()
        child.set_viewport_size({"width": 1280, "height": 900})
        expect(child.locator("#diagnostic-pulse")).to_contain_text("Synthetic replay")
        expect(child.locator("#diagnostic-sound")).to_have_text("Unavailable")
        expect(child.locator("#diagnostic-motion")).to_have_text("Unavailable")
        expect(child.locator("#diagnostic-activity")).to_contain_text("Manual · shared · Noisy classroom")
        child.get_by_text("Sensor replay rehearsal", exact=True).click()
        expect(child.locator("#turtle-pulse-reference")).to_have_text("Baseline 70 BPM")
        expect(child.get_by_role("button", name="Use live sound and motion")).to_be_disabled()
        scene = child.get_by_label("Simulated sound and movement")
        scene.select_option("classroom")
        expect(child.locator("#checkin")).to_be_visible()
        expect(checkin).to_have_attribute("aria-expanded", "true")
        expect(child.locator("#checkin-text")).to_contain_text("Would a quieter place help?")
        expect(child.locator("#rehearsal-result")).to_contain_text("Private check-in offered")
        expect(child.locator("#checkin-reason")).to_have_text("The synthetic replay shows a louder room.")
        expect(child.locator("#diagnostic-model")).to_contain_text("Decision tree")
        expect(child.locator("#diagnostic-pulse")).to_contain_text("100 BPM")
        for source in ["pulse", "sound", "motion", "activity"]:
            expect(child.locator(f"#diagnostic-{source}")).to_contain_text("Synthetic replay")
        expect(child.locator("#diagnostic-options")).to_contain_text("quieter", ignore_case=True)
        expect(caregiver.locator("#checkin-diagnostics")).to_have_count(0)
        custom_choice.click()
        with child.expect_response(lambda response: response.url.endswith("/api/care/status")):
            draft_text.fill("A private draft for this check.")
            draft_text.evaluate("(input) => input.setSelectionRange(2, 9)")
        expect(draft_text).to_be_focused()
        assert draft_text.evaluate("(input) => [input.selectionStart, input.selectionEnd]") == [2, 9]
        expect(checkin).to_have_attribute("aria-expanded", "false")
        expect(child.locator("#checkin")).to_be_hidden()
        expect(child.locator("#diagnostic-local")).to_contain_text("paused in this tab")
        checkin.click()
        expect(child.locator("#checkin")).to_be_visible()
        expect(child.locator("#checkin-text")).to_have_text("What would help?")
        expect(draft_text).to_have_value("A private draft for this check.")
        viewer_state()
        child.get_by_role("button", name="No check-in needed").click()
        expect(child.locator("#checkin")).to_be_hidden()
        child.get_by_role("button", name="Clear draft").click()
        expect(caregiver.locator("#waiting")).to_be_visible()
        if audio_fixture:
            verify_audio_checkin_gate(child)
        viewer_state()
        scene.select_option("play")
        expect(child.locator("#rehearsal-result")).to_contain_text("No automatic invitation")
        expect(child.locator("#diagnostic-reason")).to_contain_text("active play")
        expect(child.locator("#diagnostic-pulse")).to_contain_text("100 BPM")
        expect(child.locator("#checkin")).to_be_hidden()
        expect(caregiver.locator("#waiting")).to_be_visible()
        scene.select_option("")
        expect(child.locator("#checkin-text")).to_have_text("What would help?")

    choice = child.get_by_role("button", name="Too loud", exact=True)
    choice.press("Enter")
    expect(choice).to_have_attribute("aria-pressed", "true")
    if other:
        expect(child.get_by_label("Include that my pulse changed")).not_to_be_checked()
    expect(caregiver.locator("#waiting")).to_be_visible()
    expect(caregiver.locator("#message")).to_be_empty()
    viewer_state()
    child.get_by_role("button", name="Share my message").press("Enter")
    expect(caregiver.locator("#message")).to_have_text("Too loud")
    viewer_state(need=("too_loud", "Too loud"))
    quick_words_link.click()
    expect(choice).to_have_attribute("aria-pressed", "true")
    expect(link).to_have_attribute("href", address)
    expect(caregiver.locator("#message")).to_have_text("Too loud")
    expect(caregiver.locator("#observation")).to_be_hidden()
    expect(caregiver.locator("#shared-preference")).to_be_hidden()
    caregiver.get_by_role("button", name="Offer a quieter space").click()
    expect(child.locator("#reply")).to_contain_text("Offer a quieter space")
    child.get_by_role("button", name="That helped", exact=True).click()
    expect(caregiver.locator("#child-feedback")).to_contain_text("That helped")
    expect(child.get_by_role("button", name="Message shared", exact=True)).to_be_disabled()
    child.screenshot(path=evidence / "child.png", full_page=True)
    caregiver.screenshot(path=evidence / "caregiver.png", full_page=True)

    caregiver.get_by_text("Reply in my own words", exact=True).click()
    custom = caregiver.get_by_label("Your response")
    custom.fill("We can try the quieter table by the door.")
    custom.press("Enter")
    expect(child.locator("#reply")).to_contain_text("Offer a quieter space")
    helper.set_offline(True)
    try:
        expect(caregiver.locator("#connection-status")).to_contain_text("connection interrupted")
        expect(caregiver.locator("#message")).to_be_empty()
        expect(custom).to_be_hidden()
    finally:
        helper.set_offline(False)
    expect(custom).to_be_visible()
    expect(custom).to_have_value("We can try the quieter table by the door.\n")
    caregiver.get_by_role("button", name="Send my response").press("Enter")
    expect(child.locator("#reply")).to_contain_text("We can try the quieter table by the door.")
    expect(child.locator("#feedback-result")).to_be_empty()
    child.get_by_role("button", name="I still need help", exact=True).click()
    expect(caregiver.locator("#child-feedback")).to_contain_text("I still need help")

    caregiver.get_by_label("What is happening now?").select_option("play")
    expect(observation).to_have_value("")
    caregiver.get_by_role("button", name="Share activity").click()
    expect(child.locator("#activity")).to_contain_text("Playtime")
    expect(caregiver.locator("#checkin-suggestion")).to_contain_text("keep playing")
    child.get_by_role("button", name="I'm okay", exact=True).click()
    child.get_by_label("Include my communication preference").check()
    if not args.usb and not manual:
        child.get_by_label("Include that my pulse changed").check()
    child.get_by_role("button", name="Share revised message").click()
    expect(caregiver.locator("#message")).to_have_text("I'm okay")
    expect(caregiver.locator("#shared-preference")).to_contain_text("Wait while I finish")
    expect(caregiver.locator("#checkin-suggestion")).to_contain_text("keep playing")
    expect(caregiver.locator("#preference-suggestion")).to_have_text("Give them time to finish answering.")
    expect(child.locator("#shared-preference")).to_contain_text("Wait while I finish")
    expect(caregiver.locator("#child-feedback")).to_be_hidden()
    if not args.usb and not manual:
        expect(caregiver.locator("#observation")).to_contain_text("synthetic rehearsal pulse")
        expect(child.locator("#shared-observation")).to_contain_text("synthetic rehearsal pulse")
    viewer_state(context="play", observation="", need=("okay", "I'm okay"), preference="wait",
                 pulse="rehearsal" if not args.usb and not manual else None)
    caregiver.get_by_role("button", name="Continue and give them space").click()
    expect(child.locator("#reply")).to_contain_text("Continue and give them space")
    if other:
        expect(child.locator("#turtle-pulse-value")).to_have_text("100 BPM")
        expect(child.locator("#turtle-pulse-reference")).to_have_text("Baseline 70 BPM")
        expect(sensor.locator("#pulse-graph")).to_be_hidden()
        bench = wearer.request.get(url + "/api/pulse").json()
        assert bench["samples"] == [] and "pulse_bpm" not in bench
        print("Same synthetic signal across both contexts: 70 BPM baseline, 100 BPM estimate.", flush=True)
        caregiver.screenshot(path=evidence / "caregiver-playtime.png", full_page=True)
    child.get_by_role("button", name="I still need help", exact=True).click()
    expect(caregiver.locator("#child-feedback")).to_contain_text("I still need help")

    for page in (child, caregiver):
        page.set_viewport_size({"width": 320, "height": 775})
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth"), page.url.split("#")[0]
        larger_text = page.add_style_tag(content="""
            html { font-size: 200% !important; }
            body * { line-height: 1.5 !important; letter-spacing: .12em !important; word-spacing: .16em !important; }
            p { margin-block-end: 2em !important; }
        """)
        for width in (320, 601):
            page.set_viewport_size({"width": width, "height": 775})
            overflow = page.evaluate("""() => {
              const extra = document.documentElement.scrollWidth - innerWidth;
              if (!extra) return [];
              const elements = [...document.querySelectorAll('header *, main *')].filter((element) => {
                if (!element.clientWidth || element.matches('.sr-only, textarea, input')) return false;
                return element.scrollWidth > element.clientWidth || element.getBoundingClientRect().right > innerWidth;
              }).map((element) => element.id || element.className || element.tagName);
              return [extra, ...elements];
            }""")
            assert not overflow, (page.url, width, overflow)
        larger_text.evaluate("style => style.remove()")

    child.get_by_role("button", name="Hide my message").press("Enter")
    expect(caregiver.locator("#waiting")).to_be_visible()
    expect(caregiver.locator("#shared-preference")).to_be_hidden()
    expect(caregiver.locator("#observation")).to_be_hidden()
    child.get_by_role("button", name="End sharing").press("Enter")
    expect(caregiver.locator("#connection-status")).to_contain_text("link has ended")
    expect(caregiver.locator("#caregiver-session")).to_be_hidden()
    caregiver.reload()
    expect(caregiver.locator("#connection-status")).to_contain_text("Open the link from the child")
    child.get_by_role("button", name="Set up caregiver view").click()
    expect(link).to_be_visible()
    replacement = link.get_attribute("href")
    assert replacement != address
    caregiver.goto(url + replacement)
    expect(caregiver.locator("#waiting")).to_be_visible()
    expect(caregiver).to_have_url(url + "/caregiver")
    expect(caregiver.locator("#message")).to_be_empty()
    if other:
        other.get_by_role("button", name="Enable pulse check-ins").click()
        expect(other.get_by_role("button", name="Turn off pulse check-ins")).to_be_visible()
        expect(other.locator("#checkin")).to_be_hidden()
        other.get_by_role("button", name="Turn off pulse check-ins").click()
        expect(other.locator("#turtle-pulse-status")).to_have_text("Pulse check-ins are off.")
        expect(other.locator("#turtle-pulse-graph")).to_be_hidden()
        open_disclosure(other, "#operator-tools")
        open_disclosure(other, "#turtle-rehearsal")
        preset = other.get_by_label("Simulated sound and movement")
        preset.select_option("classroom")
        expect(other.locator("#diagnostic-pulse")).to_contain_text("Unavailable · off")
        expect(other.locator("#diagnostic-sound")).to_contain_text("Synthetic replay")
        preset.select_option("")
        expect(other.locator("#diagnostic-sound")).to_have_text("Unavailable")
    assert not errors, errors
    subject = "communication only" if args.communication_only else "live USB" if args.usb else "no sensor" if manual else "labeled synthetic pulse"
    print(f"PASS ({subject}) — setup, context, choice, explicit sharing, scoped disclosure, caregiver action, child feedback, revocation, and text reflow.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server-python", required=True)
    parser.add_argument("--chrome", default=CHROME)
    parser.add_argument("--webkit", action="store_true", help="Use Playwright WebKit instead of Google Chrome.")
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument("--usb")
    sources.add_argument("--manual", action="store_true")
    sources.add_argument("--communication-only", action="store_true")
    options = parser.parse_args()
    source = "communication-only" if options.communication_only else "usb" if options.usb else "manual" if options.manual else "rehearsal"
    folder = Path(".build/empath-verify/caregiver").resolve() / (f"webkit-{source}" if options.webkit else source)
    folder.mkdir(parents=True, exist_ok=True)
    with demo_server(options.server_python, options.usb or options.manual, folder,
                     communication_only=options.communication_only) as url, sync_playwright() as playwright:
        if options.webkit:
            browser = playwright.webkit.launch(headless=True)
        else:
            browser = playwright.chromium.launch(executable_path=options.chrome, headless=True, args=[
                "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
            ])
        verify_care(browser, url, options, folder)
        browser.close()


if __name__ == "__main__":
    main()
