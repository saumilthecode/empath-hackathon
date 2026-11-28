import base64
import json
import unittest
from unittest.mock import Mock, patch

from box3 import MAX_CAPTURE_BYTES, MAX_LINE_BYTES, SAMPLE_RATE, Capture, _write
from care_box import CareBoxSession
from express import ExpressSessions
from listen_feedback import ListenSuggestion
from talk_box import TalkBox
from talk_sessions import MESSAGE_LIMIT


class ListenTranscriptTest(unittest.TestCase):
    def setUp(self):
        self.sessions = ExpressSessions()
        self.room = self.sessions.create(care=True)
        self.transcribe = Mock()
        self.box = TalkBox(CareBoxSession(self.sessions, {"actions": {}}, {}), self.transcribe, {}, transcript_limit=160)
        self.bridge = self.box.bridge = Mock()
        self.bridge.is_current_event.return_value = True
        self.box.token = self.room["owner"]
        self.box.configure_listen(self.box.token, enabled=True, api_key="fixture-only")

    def audio(self, capture_id, transcript, features):
        self.transcribe.return_value = (transcript, {"delivery": features})
        self.box.event(self.bridge, self.box.token, {"event": "audio", "mode": "clarify",
                                                    "pcm": b"sample", "capture_id": capture_id})

    def test_clear_refusal_stays_literal_and_skips_provider(self):
        for phrase in ("No, thanks.", "Please stop.", "I don’t want to move.", "Do not record me."):
            with self.subTest(phrase=phrase), patch("talk_box.request_feedback") as provider:
                self.audio(7, phrase, {"level_dbfs": -19, "f0_mean_hz": 370, "pitch_span": 6.5})
                packet = self.bridge.send_state.call_args.args[0]
                self.assertEqual(packet["transcript"], phrase)
                self.assertEqual(packet["draft"], "")
                self.assertEqual(packet["feedback_source"], "local")
                self.assertEqual(packet["listen_tone"], "The wording sounds direct")
                provider.assert_not_called()

    def test_listen_stays_private_and_explicit_share_contains_only_the_question(self):
        viewer = self.room["viewer"]
        waiting = {"active": True, "message": None, "response": None, "context": "unknown",
                   "caregiver_observation": "", "feedback": None}
        transcript = "I have asked twice and the form still will not open."
        features = {"f0_mean_hz": 179, "pitch_span": 5.9, "rms_full_scale": 0.018, "level_dbfs": -35}
        suggestion = ListenSuggestion("They said the form still won't open after two tries.",
                                      "Would you like help with the form?", "frustrated")
        with patch("talk_box.request_feedback", return_value=suggestion) as provider:
            self.audio(2, transcript, features)
            private = self.bridge.send_state.call_args.args[0]
            self.assertEqual(private["listen_tone"], "Possible frustration")
            self.assertEqual(private["listen_feedback"], suggestion.feedback)
            self.assertEqual(private["draft"], suggestion.question)
            self.assertEqual(provider.call_args.kwargs["features"], features)
            self.assertEqual(self.sessions.view(viewer, care=True), waiting)

            self.box.event(self.bridge, self.box.token, {"event": "discard", "draft_id": private["draft_id"]})
            self.assertIsNone(self.box.draft)
            self.assertEqual(self.sessions.view(viewer, care=True), waiting)

            self.audio(3, transcript, features)
            self.box.event(self.bridge, self.box.token, {"event": "share", "draft_id": self.box.draft["id"]})
            published = self.sessions.view(viewer, care=True)
            message = published["message"]
            self.assertEqual(published, {**waiting, "message": {
                "id": message["id"], "shared_at": message["shared_at"], "text": suggestion.question,
                "guidance": None, "need": "other", "preference": None, "observation": None,
            }})

    def test_maximum_clip_keeps_every_word_for_the_screen_and_bounds_analysis(self):
        transcript = (
            "Put the blue folder by the window, the green folder by the door, and the yellow folder on my desk. "
            "Keep the spare worksheets in the drawer with the blank forms. If the reading room is still busy, "
            "put our things on the bench outside, take the two posters upstairs, and ask the rest of the group "
            "to meet us by the big clock after lunch. Bring water, a pencil and your notebook too. Please leave "
            "the red folder right where it is. The last words matter."
        )
        self.assertGreater(len(transcript), MESSAGE_LIMIT)
        pcm = b"\x01\x00" * (MAX_CAPTURE_BYTES // 2)
        capture = Capture()
        capture.accept({"event": "audio_begin", "mode": "clarify", "rate": SAMPLE_RATE, "capture_id": 7})
        # The firmware sends 256 mono int16 samples in each record.
        for offset in range(0, len(pcm), 512):
            chunk = base64.b64encode(pcm[offset:offset + 512]).decode("ascii")
            capture.accept({"event": "audio_chunk", "pcm": chunk})
        event = capture.accept({"event": "audio_end", "bytes": len(pcm), "capture_id": 7})
        self.assertEqual(event["pcm"], pcm)

        self.transcribe.return_value = (transcript, {"delivery": {}})
        suggestion = ListenSuggestion("They gave several instructions.", "What should I do first?", "straightforward")
        with patch("talk_box.request_feedback", return_value=suggestion) as provider:
            self.box.event(self.bridge, self.box.token, event)
        self.transcribe.assert_called_once_with(pcm)
        self.assertEqual(provider.call_args.kwargs["transcript"], transcript[:MESSAGE_LIMIT])
        self.assertEqual(self.box.draft["source"], transcript)
        self.assertIsNone(self.sessions.view(self.room["viewer"], care=True)["message"])
        packet = self.bridge.send_state.call_args.args[0]
        device = Mock()
        device.write.side_effect = len
        _write(device, packet)
        encoded = device.write.call_args.args[0]
        self.assertLessEqual(len(encoded), MAX_LINE_BYTES)
        self.assertEqual(json.loads(encoded)["transcript"], transcript)
        self.assertEqual(json.loads(encoded)["draft"], suggestion.question)

    def test_oversized_serial_record_keeps_valid_utf8_and_marks_the_preview(self):
        transcript = 'Open the folder "下午". ' * 500 + "The last words matter."
        packet = {"state": "ready", "transcript": transcript, "draft": "Could you show me?", "capture_id": 9}
        device = Mock()
        device.write.side_effect = len
        _write(device, packet)
        encoded = device.write.call_args.args[0]
        wire = json.loads(encoded)
        self.assertLessEqual(len(encoded), MAX_LINE_BYTES)
        self.assertEqual(wire["draft"], packet["draft"])
        self.assertEqual(wire["capture_id"], packet["capture_id"])
        self.assertEqual(packet["transcript"], transcript)
        prefix, marker = wire["transcript"].rsplit("\n", 1)
        self.assertTrue(transcript.startswith(prefix))
        self.assertEqual(marker, "[Full transcript on the Mac]")


if __name__ == "__main__":
    unittest.main()
