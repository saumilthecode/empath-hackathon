from concurrent.futures import ThreadPoolExecutor
from threading import Event
import unittest
from unittest.mock import Mock, patch

from care_box import CareBoxSession
from express import ExpressSessions
from listen_feedback import ListenSuggestion
from talk_box import TalkBox
from turtle_checkin import DEFAULT_QUICK_WORDS


class ListenCancelTest(unittest.TestCase):
    def setUp(self):
        self.sessions = ExpressSessions()
        self.room = self.sessions.create(care=True)
        self.owner = self.room["owner"]
        adapter = CareBoxSession(self.sessions, {"actions": {}}, {})
        self.box = TalkBox(adapter, Mock(return_value=("Let's wrap up soon.", {"delivery": {}})), {},
                           transcript_limit=160)
        self.bridge = self.box.bridge = Mock()
        self.bridge.is_current_event.return_value = True
        self.box.token = self.owner

    def audio(self, capture_id, cancelled):
        self.box.event(self.bridge, self.owner, {"event": "audio", "mode": "clarify", "pcm": b"sample",
                                                 "capture_id": capture_id, "cancelled": cancelled})

    def test_cancel_returns_dispatcher_while_provider_is_still_waiting(self):
        self.audio(8, Event())
        prior = self.box.draft
        history = tuple(self.box.listen_history)
        self.bridge.send_state.reset_mock()
        self.box.configure_listen(self.owner, enabled=True, api_key="fixture-only")
        started, release, cancelled = Event(), Event(), Event()

        def blocked_feedback(*args, **kwargs):
            started.set()
            release.wait(timeout=2)
            return ListenSuggestion("The activity should end soon.", "Should we stop now?", "straightforward")

        with patch("talk_box.request_feedback", side_effect=blocked_feedback), ThreadPoolExecutor(max_workers=1) as pool:
            worker = pool.submit(self.audio, 9, cancelled)
            try:
                self.assertTrue(started.wait(timeout=1))
                cancelled.set()
                worker.result(timeout=0.75)
                self.assertIs(self.box.draft, prior)
                self.assertEqual(tuple(self.box.listen_history), history)
                self.bridge.send_state.assert_not_called()
            finally:
                release.set()
                if self.box.listen_worker:
                    self.box.listen_worker.join(timeout=1)
        self.bridge.send_state.assert_not_called()

    def test_slow_provider_releases_tagged_local_review_before_a_late_reply(self):
        self.box.configure_listen(self.owner, enabled=True, api_key="fixture-only")
        started, release = Event(), Event()

        def blocked_feedback(*args, **kwargs):
            started.set()
            release.wait(timeout=2)
            return ListenSuggestion("The activity should end soon.", "Should we stop now?", "straightforward")

        with patch("talk_box.LISTEN_REPLY_BUDGET_SECONDS", 0.15), patch("talk_box.request_feedback", side_effect=blocked_feedback):
            try:
                self.audio(6, Event())
                self.assertTrue(started.is_set())
                state = self.bridge.send_state.call_args.args[0]
                self.assertEqual((state["capture_id"], state["draft_capture_id"]), (6, 6))
                self.assertEqual(state["feedback_source"], "fallback")
                self.assertEqual(state["transcript"], "Let's wrap up soon.")
            finally:
                release.set()
                if self.box.listen_worker:
                    self.box.listen_worker.join(timeout=1)
        self.bridge.send_state.assert_called_once()

    def test_cancel_releases_dispatcher_during_transcription(self):
        started, release, cancelled = Event(), Event(), Event()

        def blocked_transcription(pcm):
            started.set()
            release.wait(timeout=2)
            return "A canceled turn.", {"delivery": {}}

        self.box.transcribe.side_effect = blocked_transcription
        with ThreadPoolExecutor(max_workers=1) as pool:
            worker = pool.submit(self.audio, 9, cancelled)
            try:
                self.assertTrue(started.wait(timeout=1))
                cancelled.set()
                worker.result(timeout=0.5)
                self.assertIsNone(self.box.draft)
                self.bridge.send_state.assert_not_called()
            finally:
                release.set()
        self.bridge.send_state.assert_not_called()

    def test_transcript_timeout_is_tagged_and_late_words_stay_private(self):
        started, release = Event(), Event()

        def blocked_transcription(pcm):
            started.set()
            release.wait(timeout=0.8)
            return "A stale turn.", {"delivery": {}}

        self.box.transcribe.side_effect = blocked_transcription
        with patch("talk_box.LISTEN_REPLY_BUDGET_SECONDS", 0.15):
            try:
                self.audio(11, Event())
                self.assertTrue(started.is_set())
                state = self.bridge.send_state.call_args.args[0]
                self.assertIn("Speech recognition", state["status"])
                self.assertEqual((state["capture_id"], state["draft_capture_id"]), (11, 11))
                self.assertEqual(state["listen_tone"], "Possibly neutral")
                self.assertEqual(state["transcript"], "")
            finally:
                release.set()
                self.box.transcript_worker.join(timeout=1)
        self.bridge.send_state.assert_called_once()

    def test_cancel_retracts_only_the_matching_review_in_a_completion_race(self):
        self.audio(4, Event())
        self.box.event(self.bridge, self.owner, {"event": "audio_cancel", "capture_id": 3})
        self.assertEqual(self.box.draft["capture_id"], 4)
        self.box.event(self.bridge, self.owner, {"event": "audio_cancel", "capture_id": 4})
        self.assertIsNone(self.box.draft)
        self.assertFalse(self.box.listen_history)
        self.assertEqual(self.bridge.send_state.call_args.args[0]["draft_capture_id"], 0)

    def test_reopened_transport_discards_the_previous_private_draft_and_checkin(self):
        self.bridge.snapshot.return_value = {"connection_generation": 1, "ready": True, "hardware": {}}
        self.box.event(self.bridge, self.owner, {"event": "ready"})
        self.audio(1, Event())
        self.box.set_private_notice(self.owner, "The room got louder.")
        self.assertTrue(self.box.notice_id)

        self.bridge.snapshot.return_value["connection_generation"] = 2
        self.box.event(self.bridge, self.owner, {"event": "ready"})
        self.assertIsNone(self.box.draft)
        self.assertIsNone(self.box.live_decision)
        idle, ready = self.bridge.send_state.call_args_list[-2:]
        self.assertEqual(idle.args[0], {"state": "idle"})
        self.assertEqual(ready.args[0]["checkin_id"], "")
        self.assertEqual(ready.args[0]["quick_words"], DEFAULT_QUICK_WORDS)

        def unplug_during_transcription(pcm):
            self.bridge.is_current_event.return_value = False
            return "Stale recording.", {}

        self.box.transcribe.side_effect = unplug_during_transcription
        self.audio(2, Event())
        self.assertIsNone(self.box.draft)


if __name__ == "__main__":
    unittest.main()
