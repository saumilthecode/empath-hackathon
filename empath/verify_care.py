"""Check the child–caregiver demo in isolated Chrome sessions."""

import argparse
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from verify import CHROME, demo_server, open_disclosure


TILE_TOP = "(tile) => tile.getBoundingClientRect().top + window.scrollY"


def verify_care(browser, url, args, evidence):
    wearer = browser.new_context(viewport={"width": 1280, "height": 900})
    helper = browser.new_context(viewport={"width": 1280, "height": 900})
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
        for retired in ("/conversation", "/companion", "/study"):
            assert wearer.request.get(url + retired).status == 404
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
    pilot_link = child.locator("#operator-tools").get_by_role("link", name="Paired adult pilot")
    quick_words_link = navigation.get_by_role("link", name="Quick Words", exact=True)
    quick_words_link.click()
    expect(link).to_have_attribute("href", initial_address)
    expect(draft_text).to_have_value(private_text)
    if args.communication_only:
        wordmark = child.locator(".wordmark")
        expect(wordmark).to_have_attribute("href", "#quick-words-title")
        wordmark.click()
        expect(link).to_have_attribute("href", initial_address)
        expect(draft_text).to_have_value(private_text)
    assert public_view(initial_address) == {"active": True, "message": None, "response": None, "context": "unknown",
                                            "caregiver_observation": "", "feedback": None}

    board_url = child.url
    open_disclosure(child, "#operator-tools")
    pilot_link.click()
    expect(child).to_have_url(url + "/pilot")
    expect(caregiver.locator("#connection-status")).to_contain_text("link has ended")
    assert public_view(initial_address) == {"active": False, "message": None, "response": None}
    child.go_back()
    expect(child).to_have_url(board_url)
    expect(draft_text).to_have_value(private_text)
    expect(child.locator("#selection")).to_have_text(private_text)
    expect(link).to_be_hidden()
    expect(setup).to_be_visible()
    expect(child.get_by_role("button", name="Share my message")).to_be_disabled()
    child.get_by_role("button", name="Clear draft").click()
    expect(draft_text).to_have_value("")
    expect(custom_choice).to_have_attribute("aria-pressed", "false")
    open_disclosure(child, "#operator-tools")
    pilot_link.click()
    child.go_back()
    expect(draft_text).to_have_value("")
    expect(custom_choice).to_have_attribute("aria-pressed", "false")
    expect(link).to_be_hidden()

    if not args.communication_only:
        expect(child.get_by_role("button", name="Enable pulse check-ins")).to_be_hidden()
        open_disclosure(child, "#turtle-pulse")
        expect(child.locator("#turtle-pulse-status")).to_have_text("Pulse check-ins are off.")
        child.get_by_role("button", name="Enable pulse check-ins").click()
        expect(child.get_by_role("button", name="Turn off pulse check-ins")).to_be_visible()
        expect(child.locator("#turtle-pulse-status")).to_have_text("Connect a pulse sensor to start.")
        expect(link).to_be_hidden()
        child.get_by_role("button", name="Too loud", exact=True).click()
        expect(child.get_by_role("button", name="Share my message")).to_be_disabled()
        pulse_state = {"state": "streaming", "quality": "gathering", "pulse_bpm": None,
                       "baseline_bpm": None, "samples": [1500, 1510], "bpm_wait_seconds": 7}
        status_url = url + "/api/care/status"

        def pulse_status(route):
            response = route.fetch()
            result = response.json()
            result.update(pulse_reading=pulse_state, pulse_notice="sound",
                          pulse_observation_available=pulse_state["quality"] == "stable")
            route.fulfill(response=response, json=result)

        child.route(status_url, pulse_status)
        try:
            timing = child.locator("#turtle-pulse-timing")
            expect(timing).to_have_text("About 7 s left with steady contact.")
            expect(child.locator("#checkin")).to_be_hidden()
            pulse_state["bpm_wait_seconds"] = 3
            expect(timing).to_have_text("About 3 s left with steady contact.")
            pulse_state.update(quality="adjust", bpm_wait_seconds=None)
            expect(child.locator("#turtle-pulse-status")).to_have_text("Waiting for steady fingertip contact.")
            expect(timing).to_have_text("Allow about 10 seconds with steady fingertip contact.")
            pulse_state.update(quality="stable", pulse_bpm=75)
            expect(child.locator("#turtle-pulse-value")).to_have_text("75 BPM")
            expect(timing).to_be_hidden()
        finally:
            child.unroute(status_url, pulse_status)
        expect(child.locator("#turtle-pulse-status")).to_have_text("Connect a pulse sensor to start.")
        child.get_by_role("button", name="Clear draft").click()
        expect(child.locator("#checkin")).to_be_hidden()
        sensor.bring_to_front()
        sensor.get_by_role("button", name="Request a pause").click()
        expect(sensor.locator("#pulse-notice")).to_contain_text("Pause whenever you're ready.")
        with sensor.expect_popup() as opened_draft:
            sensor.get_by_role("link", name="Open Quick Words").click()
        draft = opened_draft.value
        expect(draft).to_have_url(url + "/communicate")
        expect(draft.get_by_role("heading", name="What do you need?")).to_be_visible()
        draft.close()
        sensor.get_by_role("button", name="Dismiss", exact=True).click()
        expect(sensor.locator("#pulse-notice")).to_be_hidden()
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

    legacy_view = helper.request.get(url + "/api/express/partner?token=retired-route-probe")
    assert legacy_view.status == 404
    if args.communication_only:
        assert wearer.request.post(url + "/api/care/pulse", data={"enabled": True}).status == 503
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
    if not args.communication_only:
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

    expect(checkin).to_be_visible()
    checkin.click()
    expect(checkin).to_have_attribute("aria-expanded", "true")
    expect(child.locator("#checkin")).to_be_visible()
    expect(child.locator("#checkin-text")).to_have_text("What would help?")
    viewer_state()

    choice = child.get_by_role("button", name="Too loud", exact=True)
    choice.press("Enter")
    expect(choice).to_have_attribute("aria-pressed", "true")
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
    child.get_by_role("button", name="Share revised message").click()
    expect(caregiver.locator("#message")).to_have_text("I'm okay")
    expect(caregiver.locator("#shared-preference")).to_contain_text("Wait while I finish")
    expect(caregiver.locator("#checkin-suggestion")).to_contain_text("keep playing")
    expect(caregiver.locator("#preference-suggestion")).to_have_text("Give them time to finish answering.")
    expect(child.locator("#shared-preference")).to_contain_text("Wait while I finish")
    expect(caregiver.locator("#child-feedback")).to_be_hidden()
    viewer_state(context="play", observation="", need=("okay", "I'm okay"), preference="wait")
    caregiver.get_by_role("button", name="Continue and give them space").click()
    expect(child.locator("#reply")).to_contain_text("Continue and give them space")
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
    assert not errors, errors
    subject = "communication only" if args.communication_only else "no sensor"
    print(f"PASS ({subject}) — setup, context, choice, explicit sharing, scoped disclosure, caregiver action, child feedback, revocation, and text reflow.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server-python", required=True)
    parser.add_argument("--chrome", default=CHROME)
    parser.add_argument("--webkit", action="store_true", help="Use Playwright WebKit instead of Google Chrome.")
    parser.add_argument("--communication-only", action="store_true")
    options = parser.parse_args()
    source = "communication-only" if options.communication_only else "no-sensor"
    folder = Path(".build/empath-verify/caregiver").resolve() / (f"webkit-{source}" if options.webkit else source)
    folder.mkdir(parents=True, exist_ok=True)
    with demo_server(options.server_python, folder,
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
