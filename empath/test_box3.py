import base64
from concurrent.futures import ThreadPoolExecutor
import json
import os
from queue import Queue
import select
import unittest
from unittest.mock import Mock, patch

import box3
from care_box import CareBoxSession
from express import ExpressSessions
from listen_feedback import ListenSuggestion
from pulse import PulseReader
from talk_box import TalkBox
from turtle_checkin import DEFAULT_QUICK_WORDS, QUICK_SPEECH, PrivateCheckIn, live_checkin


class ScreenFramesTest(unittest.TestCase):
    def complete_frame(self, frames, revision):
        fields = {"view": frames.view, "revision": revision}
        frames.accept({**fields, "content": revision, "words": ["Listen", "Earlier private words"],
                       "controls": [["Ask aloud", True]]})
        position = 0
        while position < box3.SCREEN_PIXELS:
            counts = [255] * min(80, (box3.SCREEN_PIXELS - position) // 255)
            if not counts:
                counts = [box3.SCREEN_PIXELS - position]
            runs = bytes(byte for count in counts for byte in (count, 0x00, 0xF8))
            frames.accept({**fields, "offset": position, "runs": base64.b64encode(runs).decode()})
            position += sum(counts)
            if position < box3.SCREEN_PIXELS:
                self.assertIsNone(frames.latest)

    def test_only_complete_ordered_frames_replace_the_preview(self):
        frames = box3.ScreenFrames(view=1)
        self.complete_frame(frames, 3)
        self.assertEqual(frames.latest[0], 3)
        self.assertEqual(frames.latest[2:], (["Listen", "Earlier private words"], [["Ask aloud", True]]))
        rendered = base64.b64decode(frames.latest[1])
        self.assertEqual(sum(rendered[::3]), box3.SCREEN_PIXELS)
        frames.accept({"view": 2, "revision": 4, "content": 4, "words": ["Ignored"], "controls": []})
        self.assertEqual(frames.latest[0], 3)
        fields = {"view": 1, "revision": 4}
        frames.accept({**fields, "content": 3, "words": ["Listen"], "controls": []})
        self.assertEqual(frames.latest[0], 3)
        frames.accept({**fields, "content": 4, "words": ["Home"], "controls": []})
        frames.accept({**fields, "offset": 3, "runs": "/wD4"})
        frames.accept({**fields, "offset": 0, "runs": "AAD4"})
        self.assertIsNone(frames.latest)

    def test_reopened_mirror_requires_a_fresh_frame_and_matching_confirmation(self):
        bridge = box3.BoxBridge(Mock())
        link = bridge._connection = box3._Connection("fixture", generation=1)
        link.ready.set()
        link.hardware["screen_text"] = True
        with patch.object(bridge, "_send", return_value=True) as send, patch("box3.time.monotonic") as now:
            now.return_value = 10
            self.assertIsNone(bridge.screen(1, ""))
            self.complete_frame(link.screen_frames, 7)
            self.assertEqual(bridge.screen(1, "")["words"], ["Listen", "Earlier private words"])
            now.return_value = 12
            self.assertIsNone(bridge.screen(1, "1:7"))
            link.screen_frames.accept({"view": 1, "revision": 7, "current": True})
            ack = bridge.screen(1, "1:7")
            self.assertEqual((ack["id"], ack["view"]), ("1:7", 1))
            self.assertNotIn("runs", ack)
            self.assertIsNone(bridge.screen(2, ""))
            send.assert_called_with(link, ({"state": "screen_request", "view": 2, "after": 0},))
            link.screen_frames.accept({"view": 1, "revision": 7, "current": True})
            self.assertIsNone(bridge.screen(2, ""))
            self.complete_frame(link.screen_frames, 7)
            self.assertEqual(bridge.screen(2, "")["view"], 2)


class CareBoxTest(unittest.TestCase):
    def setUp(self):
        self.sessions = ExpressSessions()
        self.room = self.sessions.create(care=True)
        self.owner, self.viewer = self.room["owner"], self.room["viewer"]
        phrases = {"too_loud": "Too loud"}
        adapter = CareBoxSession(self.sessions, {"actions": {"quieter": "Offer a quieter space"}}, phrases)
        self.box = TalkBox(adapter, Mock(return_value=("I need two more minutes.", {})), phrases, transcript_limit=160)
        self.bridge = self.box.bridge = Mock()
        self.box.token = self.owner

    def event(self, name, **data):
        self.box.event(self.bridge, self.owner, {"event": name, **data})

    def test_quieter_word_choices_share_exact_words_and_match_support(self):
        for key in ("quiet_place", "headphones"):
            with self.subTest(key=key), patch("box3.synthesize_quick_pcm", return_value=b"sample"):
                self.sessions.update(self.owner, "clear", care=True)
                self.event("quick_speak", key=key)
                self.assertIsNone(self.sessions.view(self.viewer, care=True)["message"])
                self.event("share", draft_id=self.box.draft["id"])
                message = self.sessions.view(self.viewer, care=True)["message"]
                self.assertEqual((message["text"], message["need"]), (QUICK_SPEECH[key], "too_loud"))

    def test_quick_words_need_review_and_receive_a_caregiver_reply(self):
        self.event("phrase", key="too_loud")
        draft = self.box.draft
        self.assertEqual(draft["text"], "Too loud")
        self.event("share", draft_id="stale")
        self.assertIsNone(self.sessions.view(self.viewer, care=True)["message"])
        self.event("share", draft_id=draft["id"])
        message = self.sessions.view(self.viewer, care=True)["message"]
        self.assertEqual((message["need"], message["text"]), ("too_loud", "Too loud"))
        self.assertTrue(self.sessions.respond(self.viewer, message["id"], "quieter", care=True))
        self.box.sync()
        self.assertEqual(self.bridge.send_state.call_args.args[0]["incoming"], "Offer a quieter space")
        self.sessions.update(self.owner, "close", care=True)
        self.box.sync()
        self.bridge.send_state.assert_called_with({"state": "idle"})

    def test_composed_speech_shares_the_reviewed_transcript(self):
        self.event("audio", mode="compose", pcm=b"test")
        draft = self.box.draft
        self.assertTrue(draft["recorded"])
        self.assertEqual(self.bridge.send_state.call_args.args[0]["listen_tone"], "Matter-of-fact")
        self.assertFalse(draft["listen"])
        self.assertIsNone(self.sessions.view(self.viewer, care=True)["message"])
        self.event("share", draft_id=draft["id"])
        message = self.sessions.view(self.viewer, care=True)["message"]
        self.assertEqual((message["need"], message["text"]), ("other", "I need two more minutes."))

    def test_box_dismisses_only_the_current_private_checkin(self):
        clear = Mock()
        self.box.sessions.clear_invitation = clear
        self.sessions.attach_pulse(self.owner, True, Mock())
        self.box.set_private_notice(self.owner, "Would a quieter place help?")
        checkin_id = self.bridge.send_state.call_args.args[0]["checkin_id"]

        self.event("care_dismiss", checkin_id="stale")
        clear.assert_not_called()
        self.assertEqual(self.bridge.send_state.call_args.args[0]["checkin_id"], checkin_id)
        self.event("care_dismiss", checkin_id=checkin_id)
        clear.assert_called_once_with()
        self.assertEqual(self.bridge.send_state.call_args.args[0]["checkin_text"], "")
        self.assertIsNone(self.sessions.view(self.viewer, care=True)["message"])

    def test_box_feedback_applies_only_to_the_current_reply(self):
        self.event("phrase", key="too_loud")
        self.event("share", draft_id=self.box.draft["id"])
        message_id = self.sessions.view(self.viewer, care=True)["message"]["id"]
        self.sessions.respond(self.viewer, message_id, "quieter", care=True)
        self.box.sync()
        previous = self.bridge.send_state.call_args.args[0]["feedback_id"]
        self.sessions.respond(self.viewer, message_id, "quieter", care=True, text="Let's go to the quiet table.")
        self.box.sync()
        current = self.bridge.send_state.call_args.args[0]["feedback_id"]

        self.event("care_feedback", response_id=previous, feedback="more")
        self.assertIsNone(self.sessions.view(self.viewer, care=True)["feedback"])
        self.event("care_feedback", response_id=current, feedback="helped")
        state = self.sessions.view(self.viewer, care=True)
        self.assertEqual(state["message"]["id"], message_id)
        self.assertEqual(state["feedback"], "helped")
        self.assertEqual(self.bridge.send_state.call_args.args[0]["feedback_id"], "")
        self.event("care_feedback", response_id=current, feedback="more")
        self.assertEqual(self.sessions.view(self.viewer, care=True)["feedback"], "helped")

    def test_same_words_have_different_private_delivery_evidence(self):
        original = "Yeah, that's great."
        for pitch, pace, expected in ((1.2, 1.6, "The words express approval. The delivery leaves the intent open."),
                                      (6.8, 3.2, "The words express approval.")):
            self.box.transcribe.return_value = (original, {"delivery": {
                "pitch_span": pitch, "words_per_second": pace,
            }})
            self.event("audio", mode="clarify", pcm=b"test")
            self.assertEqual(self.box.draft["source"], original)
            self.assertEqual(self.box.draft["text"], "")
            self.assertEqual(self.box.draft["feedback"], expected)
            self.assertIn(f"{pitch:g} semitones", self.box.draft["explanation"])
            self.assertTrue(self.bridge.send_state.call_args.args[0]["listen_review"])
            self.assertIsNone(self.sessions.view(self.viewer, care=True)["message"])

    def test_ai_listen_uses_history_and_chosen_preference_and_stays_private(self):
        self.box.transcribe.return_value = ("The clip is already exported.", {})
        self.event("audio", mode="clarify", pcm=b"test")
        self.box.configure_listen(self.owner, enabled=True, api_key="test-only", preference="one_question")
        self.box.transcribe.return_value = ("Let's wrap up soon.", {"delivery": {"f0_mean_hz": 151, "pauses_ms": [400]}})
        suggestion = ListenSuggestion("They are saying the current task should end soon.",
                                      "Should we stop now?", "straightforward")
        with patch("talk_box.request_feedback", return_value=suggestion) as request:
            self.event("audio", mode="clarify", pcm=b"test")
        params = request.call_args.kwargs
        self.assertEqual(params["history"], ("The clip is already exported.",))
        self.assertEqual((params["preference"], params["features"]["f0_mean_hz"]), ("one_question", 151))
        self.assertEqual(self.box.draft["feedback_source"], "ai")
        self.assertEqual(self.box.draft["text"], "Should we stop now?")
        self.assertIn("end soon", self.bridge.send_state.call_args.args[0]["listen_feedback"])
        self.assertEqual(self.bridge.send_state.call_args.args[0]["listen_tone"], "Direct")
        self.assertIsNone(self.sessions.view(self.viewer, care=True)["message"])
        with patch("talk_box.request_feedback", return_value=None):
            self.event("audio", mode="clarify", pcm=b"test")
        self.assertEqual(self.box.draft["feedback_source"], "fallback")
        self.assertIn("finish", self.box.draft["feedback"])
        self.bridge.snapshot.return_value = {}
        self.assertNotIn("test-only", str(self.box.snapshot(self.owner)))

    def test_clear_refusal_follows_the_words_without_a_clarification(self):
        self.box.configure_listen(self.owner, enabled=True, api_key="test-only")
        self.box.transcribe.return_value = ("No, please stop.", {})
        with patch("talk_box.request_feedback") as request:
            self.event("audio", mode="clarify", pcm=b"test")
        request.assert_not_called()
        self.assertEqual(self.box.draft["text"], "")
        self.assertIn("stop", self.box.draft["feedback"])

    def test_clear_yes_leaves_the_original_without_a_followup(self):
        self.box.configure_listen(self.owner, enabled=True, api_key="test-only")
        self.box.transcribe.return_value = ("Yes.", {})
        with patch("talk_box.request_feedback") as request:
            self.event("audio", mode="clarify", pcm=b"test")
        request.assert_not_called()
        self.assertEqual(self.box.draft["source"], "Yes.")
        self.assertEqual(self.box.draft["text"], "")

    def test_quick_word_speaks_on_selection_and_shares_only_on_request(self):
        with patch("box3.synthesize_quick_pcm", return_value=b"\0\0") as synthesize:
            self.event("quick_speak", key="too_loud")
            synthesize.assert_called_once_with(QUICK_SPEECH["too_loud"], voice=None)
        self.bridge.send_audio.assert_called_once_with(b"\0\0")
        self.assertIsNone(self.sessions.view(self.viewer, care=True)["message"])
        self.event("share", draft_id=self.box.draft["id"])
        message = self.sessions.view(self.viewer, care=True)["message"]
        self.assertEqual((message["need"], message["text"]), ("too_loud", QUICK_SPEECH["too_loud"]))

    def test_box_prompts_on_live_sound_without_a_pulse_or_browser_poll(self):
        self.bridge.snapshot.return_value = {
            "ready": True, "connection_generation": 1,
            "hardware": {"motion": True, "room_monitor": True, "quick_words": True},
            "motion_mg": 2, "room": {"sound_dbfs": -42.5, "sound_delta_db": 7.5, "status": "live",
                                     "calibrated": True, "observed_at": 100.0},
        }
        with patch("talk_box.monotonic", return_value=100):
            self.event("ready")
            self.bridge.set_room_monitor.assert_called_once_with(True)
            self.box.update_turtle()
        self.assertFalse(self.box.notice_id)
        with patch("talk_box.monotonic", return_value=101.4):
            self.box.update_turtle()
        self.assertFalse(self.box.notice_id, "one reading cannot sustain an invitation")
        for now in (101.75, 102.25, 102.75, 103.25):
            self.bridge.snapshot.return_value["room"]["observed_at"] = now
            with patch("talk_box.monotonic", return_value=now):
                self.box.update_turtle()
        decision, notice = self.box.live_status(self.owner)
        self.assertEqual(notice, "sound")
        self.assertFalse(decision["pulse_raised"])
        self.assertEqual(self.bridge.send_state.call_args.args[0]["quick_words"],
                         ("too_loud", "break", "quiet_place", "headphones"))
        self.assertIsNone(self.sessions.view(self.viewer, care=True)["message"])
        with patch("turtle_checkin.monotonic", return_value=104):
            self.event("care_dismiss", checkin_id=self.box.notice_id)
        self.bridge.snapshot.return_value["ready"] = False
        with patch("talk_box.monotonic", return_value=105):
            self.box.update_turtle()
        self.bridge.snapshot.return_value.update(ready=True, connection_generation=2)
        with patch("talk_box.monotonic", return_value=110):
            self.event("ready")
        for now in (110, 110.5, 111, 111.5):
            self.bridge.snapshot.return_value["room"]["observed_at"] = now
            with patch("talk_box.monotonic", return_value=now):
                self.box.update_turtle()
        self.assertFalse(self.box.notice_id, "USB recovery should preserve the current dismissal")
        with patch("talk_box.monotonic", return_value=136):
            self.bridge.snapshot.return_value["room"]["observed_at"] = 136
            self.box.update_turtle()
        self.assertFalse(self.box.notice_id, "a sustained sound episode should stay dismissed")

    def test_proactive_quick_word_handles_a_loud_episode_before_an_invitation(self):
        room = {"sound_delta_db": 9, "status": "live", "calibrated": True, "observed_at": 100}
        self.bridge.snapshot.return_value = {"ready": True, "hardware": {}, "motion_mg": 3, "room": room}
        self.box.monitor_room = True
        with patch("talk_box.monotonic", return_value=100), patch("turtle_checkin.monotonic", return_value=100):
            self.box.update_turtle()
            with patch("box3.synthesize_quick_pcm", return_value=b"\0\0"):
                self.event("quick_speak", key="too_loud")
            self.event("share", draft_id=self.box.draft["id"])
        for now in (100.5, 101.0, 101.5):
            room["observed_at"] = now
            with patch("talk_box.monotonic", return_value=now):
                self.box.update_turtle()
        self.assertFalse(self.box.notice_id)


class TurtlePolicyTest(unittest.TestCase):
    def test_waiting_for_fresh_inputs_clears_prompt_and_restarts_dwell(self):
        gate = PrivateCheckIn()
        self.assertIsNone(gate.observe("sound", 1, measured_at=1))
        self.assertIsNone(gate.observe("sound", 2.3, measured_at=1))
        self.assertIsNone(gate.observe("sound", 3, measured_at=3))
        self.assertIsNone(gate.observe("sound", 3.5, measured_at=3.5))
        self.assertIsNone(gate.observe("sound", 4, measured_at=4))
        self.assertEqual(gate.observe("sound", 4.5, measured_at=4.5), "sound")
        self.assertIsNone(gate.observe("waiting", 4.6))
        self.assertIsNone(gate.observe("sound", 10, measured_at=10))

    def test_missing_stale_and_uncalibrated_inputs_do_not_rank_from_old_values(self):
        for status, calibrated, motion in (("paused", True, 2), ("muted", True, 2),
                                            ("stale", True, 2), ("live", False, 2), ("live", True, None)):
            with self.subTest(status=status, calibrated=calibrated, motion=motion):
                room = {"status": status, "calibrated": calibrated}
                decision = live_checkin(raised=True, motion_mg=motion, room=room, playing=False)
                self.assertEqual((decision["action"], decision["profile"], decision["quick_words"]),
                                 ("waiting", None, DEFAULT_QUICK_WORDS))

    def test_context_changes_priority_and_play_does_not_raise_an_invitation(self):
        quiet = {"status": "live", "calibrated": True, "sound_dbfs": -49.5, "sound_delta_db": 0.5}
        ordinary = live_checkin(raised=False, motion_mg=2, room=quiet, playing=False)
        urged = live_checkin(raised=True, motion_mg=2, room=quiet, playing=False)
        play = live_checkin(raised=True, motion_mg=45, room=quiet, playing=True)
        classroom = live_checkin(raised=False, motion_mg=2, room=quiet, playing=False, noisy=True)
        self.assertEqual((ordinary["action"], ordinary["quick_words"]), ("none", DEFAULT_QUICK_WORDS))
        self.assertEqual((urged["action"], urged["quick_words"][:2]), ("general", ("break", "space")))
        self.assertEqual((play["action"], play["quick_words"][0]), ("none", "water"))
        self.assertEqual((classroom["action"], classroom["quick_words"][-1]), ("none", "headphones"))

    def test_new_episode_rearms_after_quiet_and_cooldown(self):
        checkin = PrivateCheckIn()
        self.assertIsNone(checkin.observe("sound", 1, measured_at=1))
        self.assertIsNone(checkin.observe("sound", 1.8, measured_at=1.8))
        self.assertEqual(checkin.observe("sound", 2.6, measured_at=2.6), "sound")
        checkin.dismiss(4)
        self.assertIsNone(checkin.observe("sound", 40, measured_at=40))
        self.assertIsNone(checkin.observe("none", 41))
        self.assertIsNone(checkin.observe("none", 45))
        self.assertIsNone(checkin.observe("waiting", 46))
        self.assertIsNone(checkin.observe("sound", 47, measured_at=47))
        self.assertIsNone(checkin.observe("sound", 47.8, measured_at=47.8))
        self.assertEqual(checkin.observe("sound", 48.6, measured_at=48.6), "sound")


class BoxBridgeTest(unittest.TestCase):
    def setUp(self):
        self.master, slave = os.openpty()
        self.addCleanup(os.close, self.master)
        self.addCleanup(os.close, slave)
        self.port = os.ttyname(slave)
        self.queue = Queue()
        self.pulse = PulseReader()
        self.bridge = box3.BoxBridge(self.queue.put, pulse_reader=self.pulse)
        self.addCleanup(self.bridge.stop)
        self.output = b""
        with patch.object(box3, "ports", return_value=[{"path": self.port, "label": "PTY"}]):
            self.bridge.start(self.port)
        self.assertEqual(self.read_host(), {"state": "probe"})
        self.write_box({"event": "ready"})
        self.assertEqual(self.queue.get(timeout=2), {"event": "ready"})
        self.assertTrue(self.bridge.snapshot()["ready"])

    def write_box(self, payload):
        line = json.dumps(payload).encode() + b"\n"
        midpoint = len(line) // 2
        os.write(self.master, line[:midpoint])
        os.write(self.master, line[midpoint:])

    def read_host(self):
        while b"\n" not in self.output:
            readable, _, _ = select.select([self.master], [], [], 2)
            self.assertTrue(readable, "Timed out waiting for the Mac serial message")
            self.output += os.read(self.master, 4096)
        line, self.output = self.output.split(b"\n", 1)
        return json.loads(line)

    def test_review_controls_and_utf8_state(self):
        state = {"state": "ready", "draft_id": "draft-42", "draft": "Can I finish first? Maß", "incoming": "Soon"}
        self.assertTrue(self.bridge.send_state(state))
        self.assertEqual(self.read_host(), state)
        self.write_box({"event": "share"})
        self.write_box({"event": "share", "draft_id": "draft-42"})
        self.assertEqual(self.queue.get(timeout=2), {"event": "share", "draft_id": "draft-42"})
        self.bridge.stop()
        self.assertFalse(self.bridge.snapshot()["connected"])
        self.assertFalse(self.bridge.send_state(state))

    def test_transcript_overflow_preserves_the_question_and_a_character_aligned_excerpt(self):
        phrase = 'A long "quoted" transcript with café and 林. '
        state = {"state": "ready", "draft": "Which folder?", "draft_id": "draft-42",
                 "transcript": phrase * 180, "listen_review": True, "listen_tone": "Possible confusion"}
        self.assertGreater(len(box3._encode_record(state)), box3.MAX_LINE_BYTES)
        with ThreadPoolExecutor(max_workers=1) as writer:
            sent = writer.submit(self.bridge.send_state, state)
            received = self.read_host()
            self.assertTrue(sent.result(timeout=2))
        excerpt, marker = received.pop("transcript").rsplit("\n", 1)
        self.assertEqual(received, {key: value for key, value in state.items() if key != "transcript"})
        self.assertEqual(marker, "[Full transcript on the Mac]")
        self.assertGreater(len(excerpt), len(phrase) * 50)
        self.assertTrue(state["transcript"].startswith(excerpt))

    def test_care_controls_require_valid_identifiers_and_feedback(self):
        self.write_box({"event": "care_dismiss"})
        dismiss = {"event": "care_dismiss", "checkin_id": "invitation"}
        self.write_box(dismiss)
        self.assertEqual(self.queue.get(timeout=2), dismiss)

        self.write_box({"event": "care_feedback", "response_id": "reply", "feedback": "unrecognized"})
        feedback = {"event": "care_feedback", "response_id": "reply", "feedback": "more"}
        self.write_box(feedback)
        self.assertEqual(self.queue.get(timeout=2), feedback)

        self.write_box({"event": "quick_speak", "key": 42})
        word = {"event": "quick_speak", "key": "quiet_place"}
        self.write_box(word)
        self.assertEqual(self.queue.get(timeout=2), word)

    def test_hardware_and_diagnostics_only_keep_known_metrics(self):
        self.write_box({"event": "ready", "touch": 36, "i2s": True, "muted": False, "mic": 1, "text": "private"})
        self.assertEqual(self.queue.get(timeout=2), {"event": "ready"})
        self.write_box({"event": "diagnostic", "stage": "playback_finished", "pcm_bytes": 900, "tx_bytes": 1800})
        self.write_box({"event": "diagnostic", "stage": "clip_sent", "left_peak": 450, "right_peak": -9, "pcm": "private"})
        self.write_box({"event": "diagnostic", "stage": "unrecognized", "pcm_bytes": 512})
        self.write_box({"event": "hear", "target": "draft"})
        self.assertEqual(self.queue.get(timeout=2), {"event": "hear", "target": "draft"})
        snapshot = self.bridge.snapshot()
        self.assertEqual(snapshot["hardware"], {"touch": 36, "i2s": True, "muted": False})
        self.assertEqual(snapshot["diagnostic"], {
            "playback_finished": {"pcm_bytes": 900, "tx_bytes": 1800}, "clip_sent": {"left_peak": 450},
        })

    def test_motion_telemetry_is_validated_and_expires(self):
        self.write_box({"event": "motion", "activity_mg": -7})
        self.write_box({"event": "motion", "activity_mg": 42})
        self.write_box({"event": "hear", "target": "draft"})
        self.queue.get(timeout=2)
        self.assertEqual(self.bridge.snapshot()["motion_mg"], 42)
        self.write_box({"event": "motion", "activity_mg": True})
        self.write_box({"event": "hear", "target": "draft"})
        self.queue.get(timeout=2)
        self.assertEqual(self.bridge.snapshot()["motion_mg"], 42)
        with patch("box3.time.monotonic", return_value=box3.time.monotonic() + 4):
            self.assertIsNone(self.bridge.snapshot()["motion_mg"])

    def test_pulse_and_touch_events_share_the_same_connection(self):
        self.write_box({"event": "ready", "pulse": True})
        self.queue.get(timeout=2)
        self.write_box({"event": "pulse", "last_ms": 200, "samples": [[8, 4096], [0, 2000]]})
        self.write_box({"event": "pulse", "last_ms": 220, "samples": [[10, 1990], [0, 2001]]})
        word = {"event": "quick_speak", "key": "break"}
        self.write_box(word)
        self.assertEqual(self.queue.get(timeout=2), word)
        reading = self.pulse.snapshot()
        self.assertTrue(reading["box_integrated"])
        self.assertEqual(reading["port"], self.port)
        self.assertEqual(reading["samples"], [1990, 2001])
        self.bridge.stop()
        self.assertFalse(self.pulse.snapshot()["box_available"])

    def test_live_sensor_records_drive_checkin_at_the_same_pulse(self):
        def sample(level, movement, *, playing=False):
            self.write_box({"event": "motion", "activity_mg": movement})
            self.write_box({"event": "room", "dbfs_x10": level})
            self.write_box({"event": "hear", "target": "draft"})
            self.queue.get(timeout=2)
            sensors = self.bridge.snapshot()
            return live_checkin(raised=True, motion_mg=sensors["motion_mg"],
                                room=sensors["room"], playing=playing)

        self.assertTrue(self.bridge.set_room_monitor(True))
        self.assertEqual(self.read_host(), {"state": "monitor_room", "enabled": True})
        self.assertEqual(sample(-500, 1)["action"], "waiting")
        for _ in range(4):
            quiet = sample(-500, 1)
        self.assertTrue(quiet["calibrated"])
        for _ in range(3):
            classroom = sample(-350, 1)
        self.assertEqual(classroom["action"], "sound")
        self.assertEqual(classroom["sound_dbfs"], -35)
        for _ in range(3):
            playtime = sample(-500, 35, playing=True)
        self.assertEqual(playtime["action"], "none")
        self.assertTrue(classroom["pulse_raised"] and playtime["pulse_raised"])

        self.write_box({"event": "room", "status": "muted"})
        self.write_box({"event": "hear", "target": "draft"})
        self.queue.get(timeout=2)
        room = self.bridge.snapshot()["room"]
        self.assertEqual(room["status"], "muted")
        self.assertIsNone(room["sound_dbfs"])
        self.assertTrue(self.bridge.set_room_monitor(False))
        self.assertIsNone(self.bridge.snapshot()["room"])

    def test_environment_keeps_valid_readings_and_gates_sound(self):
        def receive(**fields):
            self.write_box({"event": "environment", **fields})
            self.write_box({"event": "hear", "target": "draft"})
            self.queue.get(timeout=2)
            return self.bridge.snapshot()["environment"]

        self.assertEqual(receive(temp_c_x10=251, humidity_pct_x10=684, sound_adc=15, sound_threshold_edges=3),
                         {"temperature_c": 25.1, "humidity_pct": 68.4})
        self.assertTrue(self.bridge.set_room_monitor(True))
        self.assertEqual(receive(temp_c_x10=251, humidity_pct_x10=684, sound_adc=15, sound_threshold_edges=3),
                         {"temperature_c": 25.1, "humidity_pct": 68.4, "sound_adc": 15, "sound_threshold_edges": 3})
        self.assertTrue(self.bridge.set_room_monitor(False))
        self.assertEqual(self.bridge.snapshot()["environment"], {"temperature_c": 25.1, "humidity_pct": 68.4})
        self.assertEqual(receive(temp_c_x10=251, humidity_pct_x10=1001), {})

    def test_capture_and_speaker_round_trip(self):
        pcm = b"\x01\xfe" * 512 + b"\xff\x7f" * 4
        start = {"event": "audio_begin", "mode": "compose", "rate": 16000}
        self.write_box(start)
        self.write_box({"event": "audio_chunk", "pcm": "not valid base64"})
        self.write_box({"event": "audio_end"})
        self.write_box(start)
        self.write_box({"event": "audio_chunk", "pcm": base64.b64encode(pcm[1024:]).decode("ascii")})
        self.write_box({"event": "audio_end", "bytes": len(pcm)})
        self.write_box(start)
        for part in (pcm[:1024], pcm[1024:]):
            self.write_box({"event": "audio_chunk", "pcm": base64.b64encode(part).decode("ascii")})
        self.write_box({"event": "audio_end", "bytes": len(pcm)})
        self.assertEqual(self.queue.get(timeout=2), {"event": "audio", "mode": "compose", "pcm": pcm})

        with ThreadPoolExecutor(max_workers=1) as writer:
            played = writer.submit(self.bridge.send_audio, pcm)
            self.assertEqual(self.read_host(), {"audio": "begin", "seq": 0, "rate": 16000, "bytes": len(pcm)})
            self.write_box({"event": "audio_ack", "seq": 0})
            received = bytearray()
            for sequence in (1, 2, 3):
                frame = self.read_host()
                self.assertEqual(frame["audio"], "chunk")
                self.assertEqual(frame["seq"], sequence)
                received.extend(base64.b64decode(frame["pcm"]))
                if sequence == 1:
                    # One ACK is lost. The device must get the same record and ACK
                    # without adding its samples a second time.
                    self.assertEqual(self.read_host(), frame)
                self.write_box({"event": "audio_ack", "seq": sequence})
            self.assertEqual(received, pcm)
            self.assertEqual(self.read_host(), {"audio": "end", "seq": 4})
            self.write_box({"event": "audio_ack", "seq": 4})
            self.assertTrue(played.result(timeout=2))

    def test_disconnect_interrupts_playback_ack_wait(self):
        with patch.object(box3, "PLAYBACK_ACK_SECONDS", 3), ThreadPoolExecutor(max_workers=1) as writer:
            played = writer.submit(self.bridge.send_audio, b"\0\0")
            frame = self.read_host()
            self.assertEqual(frame["audio"], "begin")
            self.bridge.stop()
            self.assertFalse(played.result(timeout=0.25))


if __name__ == "__main__":
    unittest.main()
