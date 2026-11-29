"""Check the child–caregiver demo in isolated Chrome sessions."""

import argparse
import base64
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
    clipped_choices = child.locator("#choices button").evaluate_all("""tiles => tiles.filter(tile => {
      const label = tile.querySelector('span');
      return getComputedStyle(tile).overflowWrap !== 'normal' ||
        (label && label.getBoundingClientRect().right > tile.getBoundingClientRect().right);
    }).map(tile => tile.textContent)""")
    assert not clipped_choices, clipped_choices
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
        expect(link).to_be_hidden()
        child.get_by_role("button", name="Too loud", exact=True).click()
        expect(child.get_by_role("button", name="Share my message")).to_be_disabled()
        pulse_state = {"state": "streaming", "quality": "gathering", "pulse_bpm": None,
                       "baseline_bpm": None, "samples": [1500, 1510], "bpm_wait_seconds": 7, "box_integrated": True}
        status_url = url + "/api/care/status"
        turtle = {"attached": True, "connected": True, "ready": False, "hardware": {"pulse": True}}
        mirror_frame = None
        notice = "sound"

        def pulse_status(route):
            response = route.fetch()
            result = response.json()
            result.update(pulse_reading=pulse_state, pulse_notice=notice,
                          pulse_observation_available=pulse_state["quality"] == "stable")
            if turtle is not None:
                result["box"] = {**turtle, "screen": mirror_frame}
                result["emsense"]["quick_words"] = ["It's too loud for me.", "I need a break."]
            route.fulfill(response=response, json=result)

        child.route(status_url, pulse_status)
        try:
            operator = child.locator("#operator-tools")
            if operator.get_attribute("open") is not None:
                operator.locator(":scope > summary").click()
            open_disclosure(child, "#operator-tools")
            expect(child.locator("#care-box-status")).to_have_text("Waiting for the BOX-3…")
            expect(child.locator("#pulse-toggle")).to_have_text("Enable pulse check-ins")
            turtle["ready"] = True
            expect(child.locator("#pulse-toggle")).to_have_text("Turn off pulse check-ins")
            timing = child.locator("#turtle-pulse-timing")
            expect(timing).to_have_text("About 7 s left with steady contact.")
            expect(child.locator("#checkin")).to_be_hidden()
            pulse_state["bpm_wait_seconds"] = 3
            expect(timing).to_have_text("About 3 s left with steady contact.")
            pulse_state.update(quality="adjust", bpm_wait_seconds=None)
            expect(child.locator("#turtle-pulse-status")).to_have_text("Waiting for steady fingertip contact.")
            expect(timing).to_have_text("Allow about 10 seconds with steady fingertip contact.")
            pulse_state.update(quality="stable", pulse_bpm=75, samples=[1500 + index % 24 for index in range(360)])
            expect(child.locator("#turtle-pulse-value")).to_have_text("75 BPM")
            expect(timing).to_be_hidden()
            enlarge = child.get_by_role("button", name="Enlarge turtle view")
            expect(enlarge).to_be_hidden()
            notice = None
            turtle = {"attached": True, "connected": True, "ready": True, "listen_settings": {
                "enabled": True, "endpoint": "https://example.test/v1/responses", "model": "test-model",
            }, "draft": {
                "listen": True, "tone_label": "Matter-of-fact", "source": "Let's wrap up soon.",
                "text": "Should I stop now or finish this part?", "feedback_source": "ai",
            }}
            expect(child.locator("#listen-latest")).to_be_visible()
            expect(enlarge).to_be_hidden()
            expect(child.locator("#listen-latest")).not_to_contain_text("AI suggestion")
            origin = child.locator("#listen-settings #listen-feedback-source")
            expect(origin).to_have_text("Latest review used the AI provider.")
            expect(origin).to_be_hidden()

            turtle["hardware"] = {"screen_mirror": True, "screen_text": True, "pulse": True, "motion": True,
                                  "room_monitor": True, "environment": True}
            turtle.update(room_enabled=True, room={"status": "live", "sound_dbfs": -48.6},
                          motion_status="fresh", motion_mg=17,
                          environment={"temperature_c": 26.1, "humidity_pct": 58.3,
                                       "sound_adc": 7, "sound_bias_adc": 1200})
            turtle["connection_generation"] = 1
            expect(enlarge).to_be_visible()
            child.set_viewport_size({"width": 320, "height": 775})
            enlarged = child.add_style_tag(content="html { font-size: 200% !important; }")
            tile_y = first.evaluate(TILE_TOP)
            turtle["ready"] = False
            expect(enlarge).to_be_hidden()
            assert abs(first.evaluate(TILE_TOP) - tile_y) <= 1
            turtle["ready"] = True
            expect(enlarge).to_be_visible()
            assert abs(first.evaluate(TILE_TOP) - tile_y) <= 1
            enlarged.evaluate("style => style.remove()")
            child.set_viewport_size({"width": 1280, "height": 900})

            def mirror_poll(response):
                return response.url == status_url and bool(response.request.post_data_json.get("screen_view"))

            with child.expect_response(mirror_poll) as opened:
                enlarge.click()
            first_view = opened.value.request.post_data_json["screen_view"]
            preview = child.get_by_role("dialog", name="Turtle display")
            waiting = preview.locator("#turtle-display-waiting")
            pixels = preview.locator("#turtle-display-live")
            bpm = preview.locator("#turtle-display-bpm")
            graph = preview.locator("#turtle-display-pulse-graph")
            expect(waiting).to_have_text("Waiting for the current screen.")
            expect(waiting).to_be_visible()
            expect(pixels).to_be_hidden()
            expect(preview.get_by_text("Let's wrap up soon.", exact=True)).to_have_count(0)
            expect(preview.get_by_role("heading", name="All words")).to_have_count(0)

            solid_red = bytes((255, 0, 0xF8)) * 301 + bytes((45, 0, 0xF8))
            transcript = ("Let's wrap up soon. I left the blue folder on the table beside our notes. "
                          "The last page belongs in the other folder. Put both folders back before lunch. "
                          "Ask me about the last page if you have time. That is all we need today.")
            mirror_frame = {
                "id": "1:7", "view": first_view, "fresh_ms": 1500, "runs": base64.b64encode(solid_red).decode(),
                "words": ["Listen", "Direct", "You could ask", "Should I stop now or finish this part?",
                          "What I heard", transcript],
                "controls": [["Back", True], ["Quick words", True], ["Ask aloud", True]],
            }
            expect(pixels).to_be_visible()
            expect(bpm).to_have_text("75 BPM")
            expect(graph).to_be_visible()
            assert pixels.evaluate("canvas => [...canvas.getContext('2d').getImageData(319, 239, 1, 1).data]") == [255, 0, 0, 255]
            expect(preview.get_by_role("heading", name="Listen", exact=True)).to_have_count(1)
            expect(preview.get_by_text("Ask aloud", exact=True)).to_have_count(1)
            expect(preview).not_to_contain_text("AI suggestion")
            screen = pixels.bounding_box()
            assert screen["width"] > 896 and screen["y"] + screen["height"] < 900
            assert abs(screen["width"] - screen["height"] * 4 / 3) < 1
            rail = preview.get_by_role("complementary", name="Live sensors").bounding_box()
            assert rail["x"] >= screen["x"] + screen["width"] - 1 and abs(rail["y"] - screen["y"]) < 1
            readings = {"temperature": "26.1 °C", "humidity": "58.3% RH", "motion": "17 mg",
                        "room-sound": "-48.6 dBFS"}
            for reading_id, reading in readings.items():
                expect(preview.locator(f"#turtle-display-{reading_id}")).to_have_text(reading)
            expect(preview.get_by_text("External mic", exact=True)).to_have_count(0)
            turtle["room"]["status"] = "paused"
            turtle["motion_status"] = "stale"
            expect(preview.locator("#turtle-display-motion")).to_have_text("No recent reading")
            expect(preview.locator("#turtle-display-room-sound")).to_have_text("Paused")
            turtle["room_enabled"] = False
            expect(preview.locator("#turtle-display-room-sound")).to_have_text("Off")
            pulse_state.update(quality="gathering", pulse_bpm=None, bpm_wait_seconds=4)
            expect(bpm).to_be_hidden()
            expect(preview.locator("#turtle-display-pulse-timing")).to_have_text("About 4 s left with steady contact.")
            pulse_state.update(quality="stable", pulse_bpm=75, bpm_wait_seconds=None)

            child.set_viewport_size({"width": 320, "height": 775})
            text_switch = preview.get_by_role("button", name="Full text")
            text_switch.click()
            actual_words = preview.get_by_text(transcript, exact=True)
            expect(actual_words).to_be_visible()
            normal_font = actual_words.evaluate("p => parseFloat(getComputedStyle(p).fontSize)")
            enlarged = child.add_style_tag(content="html { font-size: 200% !important; }")
            assert actual_words.evaluate("p => parseFloat(getComputedStyle(p).fontSize)") >= 1.9 * normal_font
            readable = preview.get_by_role("region", name="Listen", exact=True)
            expect(readable).to_have_attribute("tabindex", "0")
            assert readable.evaluate("panel => panel.scrollHeight > panel.clientHeight")
            clipped_labels = "panel => [...panel.querySelectorAll('li')].filter(li => li.scrollWidth > li.clientWidth).map(li => li.textContent)"
            assert not (clipped := readable.evaluate(clipped_labels)), clipped
            assert preview.evaluate("dialog => dialog.scrollWidth === dialog.clientWidth")
            enlarged.evaluate("style => style.remove()")
            child.set_viewport_size({"width": 1280, "height": 900})
            text_switch.click()

            pulse_samples = pulse_state["samples"]
            pulse_state.update(quality="gathering", pulse_bpm=None, samples=[])
            mirror_frame = {**mirror_frame, "id": "1:8", "words": ["Quick words", "What do you need?"],
                            "controls": [["Too loud", True], ["Headphones", True], ["All words", True]]}
            expect(preview.get_by_role("heading", name="Quick words", exact=True)).to_have_count(1)
            expect(preview.get_by_text("Headphones", exact=True)).to_have_count(1)
            expect(actual_words).to_have_count(0)
            expect(bpm).to_be_hidden()
            expect(graph).to_be_visible(timeout=1500)
            expect(preview.locator("#turtle-display-pulse-status")).to_have_text("Showing the last pulse trace.")
            has_left_trace = """canvas => canvas.getContext('2d')
                .getImageData(0, 0, Math.floor(canvas.width / 2), canvas.height)
                .data.some((value, index) => index % 4 === 3 && value > 0)"""
            assert graph.evaluate(has_left_trace)
            pulse_state.update(samples=pulse_samples[:12], bpm_wait_seconds=9)
            expect(preview.locator("#turtle-display-pulse-timing")).to_have_text("About 9 s left with steady contact.")
            assert graph.evaluate(has_left_trace)
            pulse_state.update(quality="stable", pulse_bpm=75, samples=pulse_samples, bpm_wait_seconds=None)

            preview.get_by_role("button", name="Close").click()
            expect(preview).to_be_hidden()
            with child.expect_response(mirror_poll) as reopened:
                enlarge.click()
            second_view = reopened.value.request.post_data_json["screen_view"]
            assert second_view != first_view
            expect(waiting).to_be_visible()
            expect(pixels).to_be_hidden()
            expect(actual_words).to_have_count(0)
            mirror_frame = {**mirror_frame, "view": second_view, "id": "1:9", "words": ["EMpath"],
                            "controls": [["Listen", True], ["Quick words", True]]}
            expect(pixels).to_be_visible()
            expect(preview.get_by_role("heading", name="EMpath", exact=True)).to_have_count(1)
            expect(actual_words).to_have_count(0)
            mirror_frame = None
            expect(waiting).to_be_visible()
            expect(pixels).to_be_hidden()
            expect(preview.get_by_role("heading", name="EMpath", exact=True)).to_have_count(0)
            turtle["ready"] = False
            expect(waiting).to_have_text("Waiting for the turtle to reconnect.")
            expect(bpm).to_be_hidden()
            expect(graph).to_be_hidden()
            for reading_id in readings:
                expect(preview.locator(f"#turtle-display-{reading_id}")).to_have_text("Unavailable")
            preview.get_by_role("button", name="Close").press("Escape")
            expect(preview).to_be_hidden()
            child.locator("#pulse-toggle").click()
            expect(child.locator("#pulse-toggle")).to_have_text("Enable pulse check-ins")
            turtle["ready"] = True
            expect(enlarge).to_be_visible()
            expect(child.locator("#pulse-toggle")).to_have_text("Enable pulse check-ins")
            child.locator("#pulse-toggle").click()
            expect(child.locator("#pulse-toggle")).to_have_text("Turn off pulse check-ins")
        finally:
            child.unroute_all(behavior="wait")
        expect(child.locator("#turtle-pulse-status")).to_have_text("Connect a pulse sensor to start.")
        child.get_by_role("button", name="Clear draft").click()
        expect(child.locator("#checkin")).to_be_hidden()
        sensor.bring_to_front()
        sensor.get_by_role("button", name="Pause options").click()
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
