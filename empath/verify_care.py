"""Check the child–caregiver demo in isolated Chrome sessions."""

import argparse
from pathlib import Path
import re

from playwright.sync_api import expect, sync_playwright

from verify import CHROME, demo_server, start_conversation


def verify_care(browser, url, args, evidence):
    manual = args.manual or args.communication_only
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
        expect(child.get_by_role("link", name="Captions and sensor")).to_be_hidden()
    else:
        with wearer.expect_page() as opened:
            sensor.get_by_role("link", name="Open child and caregiver demo").click()
        child = opened.value
    expect(child.get_by_role("heading", name="What do you need?")).to_be_visible()
    expect(child.get_by_role("button", name="Share my message")).to_be_disabled()
    child.get_by_role("button", name="Request a check-in").click()
    expect(child.locator("#checkin")).to_be_visible()
    child.get_by_role("button", name="No check-in needed").click()
    expect(child.locator("#checkin")).to_be_hidden()
    child.get_by_text("My communication preference", exact=True).click()
    child.get_by_label("What helps you answer?").select_option("wait")
    child.get_by_role("button", name="Save preference").click()
    child.reload()
    child.get_by_text("My communication preference", exact=True).click()
    expect(child.get_by_label("What helps you answer?")).to_have_value("wait")

    child.get_by_role("button", name="Set up caregiver view").click()
    if args.communication_only:
        expect(child.get_by_role("button", name="Enable pulse check-ins")).to_be_hidden()
    link = child.get_by_role("link", name="Open caregiver view")
    expect(link).to_be_visible()
    address = link.get_attribute("href")
    caregiver = helper.new_page()
    caregiver.goto(url + address)
    expect(caregiver.locator("#waiting")).to_be_visible()
    expect(caregiver).to_have_url(url + "/caregiver")
    expect(caregiver.locator("#observation")).to_be_hidden()
    token = address.split("#")[1]
    legacy_view = helper.request.get(url + "/api/express/partner?token=" + token)
    if args.communication_only:
        assert legacy_view.status == 503
        assert wearer.request.post(url + "/api/care/pulse", data={"enabled": True}).status == 503
    else:
        assert legacy_view.json()["active"] is False

    caregiver.get_by_label("What is happening now?").select_option("noisy")
    caregiver.get_by_role("button", name="Share activity").click()
    expect(child.locator("#activity")).to_contain_text("Noisy classroom")
    expect(caregiver.locator("#checkin-suggestion")).to_contain_text("quieter space")
    caregiver.reload()
    expect(caregiver.get_by_label("What is happening now?")).to_have_value("noisy")
    expect(caregiver.get_by_role("button", name="Share activity")).to_be_disabled()

    other = None
    if not args.usb and not manual:
        child.get_by_role("button", name="Enable pulse check-ins").click()
        expect(child.get_by_role("button", name="Turn off pulse check-ins")).to_be_visible()
        other = wearer.new_page()
        other.goto(url + "/communicate")
        other.get_by_role("button", name="Set up caregiver view").click()
        other.get_by_role("button", name="Enable pulse check-ins").click()
        expect(other.get_by_role("alert")).to_contain_text("already enabled on another communication screen")
        child.set_viewport_size({"width": 390, "height": 720})
        first = child.get_by_role("button", name="Too loud", exact=True)
        child.evaluate("document.fonts.ready")
        first.focus()
        tile_top = "(tile) => tile.getBoundingClientRect().top + window.scrollY"
        first_y = first.evaluate(tile_top)

    if args.usb or not manual:
        start_conversation(sensor, args.usb)
    if args.usb or manual:
        child.get_by_role("button", name="Request a check-in").click()
        expect(child.locator("#checkin-text")).to_contain_text("what would help")
    else:
        expect(child.locator("#checkin-text")).to_contain_text("rehearsal pulse changed", timeout=30000)
        expect(first).to_be_focused()
        after = first.evaluate(tile_top)
        assert abs(after - first_y) <= 1, f"Pulse invitation moved a choice tile from {first_y} to {after}"
        expect(other.locator("#checkin")).to_be_hidden()
        public = helper.request.get(url + "/api/care/view?token=" + token).json()
        assert set(public) == {"active", "message", "response", "context", "feedback"}, public
        expect(caregiver.locator("#observation")).to_be_hidden()
        child.set_viewport_size({"width": 1280, "height": 900})

    choice = child.get_by_role("button", name="Too loud", exact=True)
    choice.press("Enter")
    expect(choice).to_have_attribute("aria-pressed", "true")
    if other:
        expect(child.get_by_label("Include that my pulse changed")).not_to_be_checked()
    expect(caregiver.locator("#waiting")).to_be_visible()
    expect(caregiver.locator("#message")).to_be_empty()
    child.get_by_role("button", name="Share my message").press("Enter")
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
    status_route = re.compile(r"/api/care/view\?token=")
    caregiver.route(status_route, lambda route: route.abort("connectionrefused"))
    expect(caregiver.locator("#connection-status")).to_contain_text("connection interrupted")
    expect(caregiver.locator("#message")).to_be_empty()
    expect(custom).to_be_hidden()
    caregiver.unroute(status_route)
    expect(custom).to_be_visible()
    expect(custom).to_have_value("We can try the quieter table by the door.\n")
    caregiver.get_by_role("button", name="Send my response").press("Enter")
    expect(child.locator("#reply")).to_contain_text("We can try the quieter table by the door.")
    expect(child.locator("#feedback-result")).to_be_empty()
    child.get_by_role("button", name="I still need help", exact=True).click()
    expect(caregiver.locator("#child-feedback")).to_contain_text("I still need help")

    caregiver.get_by_label("What is happening now?").select_option("play")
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
    expect(child.locator("#shared-preference")).to_contain_text("Wait while I finish")
    expect(caregiver.locator("#child-feedback")).to_be_hidden()
    if not args.usb and not manual:
        expect(caregiver.locator("#observation")).to_contain_text("synthetic rehearsal pulse")
        expect(child.locator("#shared-observation")).to_contain_text("synthetic rehearsal pulse")
    caregiver.get_by_role("button", name="Continue and give them space").click()
    expect(child.locator("#reply")).to_contain_text("Continue and give them space")
    if other:
        sample = wearer.request.get(url + "/api/pulse").json()
        assert sample["simulated"] and sample["support_reason"] == "baseline"
        print(f"Same synthetic signal across both contexts: {sample['baseline_bpm']} BPM baseline, "
              f"{sample['pulse_bpm']} BPM estimate.", flush=True)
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
            browser = playwright.chromium.launch(executable_path=options.chrome, headless=True)
        verify_care(browser, url, options, folder)
        browser.close()


if __name__ == "__main__":
    main()
