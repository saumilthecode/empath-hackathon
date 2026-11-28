from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from time import monotonic
import unittest
from unittest.mock import Mock, patch

from talk_box import TalkBox
from talk_sessions import IDLE_SECONDS, TalkSessions


class BoxReviewTests(unittest.TestCase):
    def setUp(self):
        self.rooms = TalkSessions()
        pair = self.rooms.start()
        self.owner, self.partner = pair["token"], pair["partner"]
        self.bridge = Mock()
        self.box = TalkBox(self.rooms, lambda pcm: ("No.", {}), {"help": "Help"})
        self.box.token, self.box.bridge = self.owner, self.bridge

    def test_spoken_refusal_keeps_private_original_without_a_shareable_draft(self):
        self.box.event(self.bridge, self.owner, {"event": "audio", "pcm": b"sample", "mode": "clarify"})
        state = self.bridge.send_state.call_args.args[0]
        self.assertEqual(state["transcript"], "No.")
        self.assertEqual(state["explanation"], "The speaker said no.")
        self.assertTrue(state["recorded"])
        self.assertEqual(state["draft"], "")
        with self.assertRaises(ValueError):
            self.box.share_draft(self.owner, state["draft_id"], "Can you repeat that?")
        self.box.event(self.bridge, self.owner, {"event": "share", "draft_id": state["draft_id"]})
        self.assertEqual(self.rooms.action(self.partner, "status")["messages"], [])
        self.assertNotIn("draft", self.box.snapshot(self.partner))

    def test_box_and_browser_can_only_publish_the_current_draft_once(self):
        self.box.event(self.bridge, self.owner, {"event": "phrase", "key": "help"})
        draft_id = self.box.draft["id"]
        barrier = Barrier(2)

        def touchscreen():
            barrier.wait()
            self.box.event(self.bridge, self.owner, {"event": "share", "draft_id": draft_id})

        def browser():
            barrier.wait()
            try:
                self.box.share_draft(self.owner, draft_id, "Can you help me?")
            except ValueError:
                pass  # The touchscreen already published it.

        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(touchscreen), pool.submit(browser)]
            for job in jobs:
                job.result(timeout=3)
        messages = self.rooms.action(self.partner, "status")["messages"]
        self.assertEqual(len(messages), 1)
        self.assertIn(messages[0]["text"], ("Help", "Can you help me?"))
        self.assertIsNone(self.box.draft)

    def test_new_message_during_clarification_keeps_original_visible(self):
        self.rooms.action(self.partner, "send", text="Let's wrap up soon.")

        def clarify(*args):
            self.rooms.action(self.partner, "send", text="You have five minutes.")
            return {"draft": "How soon?", "source": args[1], "explanation": "The deadline is unclear."}

        with patch("talk_box.assist", side_effect=clarify):
            self.box.event(self.bridge, self.owner, {"event": "clarify"})
        state = self.bridge.send_state.call_args.args[0]
        self.assertEqual(state["incoming"], "You have five minutes.")
        self.assertEqual(state["draft"], "")
        self.assertIn("New message", state["status"])

    def test_timeout_clears_the_box_without_another_client_request(self):
        self.box.event(self.bridge, self.owner, {"event": "phrase", "key": "help"})
        with patch("talk_sessions.monotonic", return_value=monotonic() + IDLE_SECONDS + 1):
            self.box.expire()
        self.bridge.send_state.assert_called_with({"state": "idle"})
        self.assertFalse(self.box.snapshot(self.owner)["attached"])
