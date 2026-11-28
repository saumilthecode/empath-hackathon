"""Protect caregiver consent state and the single-owner pulse attachment."""

import threading
import unittest
from unittest.mock import Mock, patch

from express import ExpressSessions, SENDER_LEASE_SECONDS


class CareSessionTests(unittest.TestCase):
    def setUp(self):
        self.sessions = ExpressSessions()
        self.first = self.sessions.create(care=True)
        self.second = self.sessions.create(care=True)
        self.clear_invitation = Mock()

    def share(self, text="Too loud", *, preference=None, observation=None):
        result = self.sessions.update(self.first["owner"], "share", text, care=True,
                                      details={"need": "too_loud", "preference": preference},
                                      read_notice=lambda: observation, include_observation=bool(observation))
        return result["message"]

    def test_duplicate_preserves_shared_message_reply_and_feedback(self):
        message = self.share(preference="wait")
        self.assertTrue(self.sessions.respond(self.first["viewer"], message["id"], "quieter", care=True))
        response = self.sessions.view(self.first["viewer"], care=True)["response"]
        self.assertTrue(self.sessions.leave_feedback(self.first["owner"], message["id"], response["id"], "helped"))
        self.assertEqual(message, self.share(preference="wait"))
        view = self.sessions.view(self.first["viewer"], care=True)
        self.assertEqual((view["response"]["action"], view["feedback"]), ("quieter", "helped"))

        changed = self.share(preference="one_question")
        self.assertNotEqual(changed["id"], message["id"])
        self.assertFalse(self.sessions.respond(self.first["viewer"], message["id"], "quieter", care=True))
        self.assertIsNone(self.sessions.view(self.first["viewer"], care=True)["feedback"])

    def test_feedback_is_tied_to_the_exact_caregiver_response(self):
        first = self.first
        message = self.share()
        self.sessions.respond(first["viewer"], message["id"], "custom", care=True, text="Try the window seat.")
        reply = self.sessions.view(first["viewer"], care=True)["response"]
        self.assertTrue(self.sessions.leave_feedback(first["owner"], message["id"], reply["id"], "more"))
        self.sessions.respond(first["viewer"], message["id"], "custom", care=True, text="Try the empty classroom.")
        view = self.sessions.view(first["viewer"], care=True)
        self.assertNotEqual(view["response"]["id"], reply["id"])
        self.assertIsNone(view["feedback"])
        self.assertFalse(self.sessions.leave_feedback(first["owner"], message["id"], reply["id"], "helped"))

    def test_viewer_cannot_attach_pulse_or_read_owner_status(self):
        first = self.first
        self.assertFalse(self.sessions.attach_pulse(first["viewer"], True, self.clear_invitation))
        self.assertFalse(self.sessions.view(first["owner"], care=True)["active"])
        self.assertFalse(self.sessions.update(first["viewer"], "status", care=True)["active"])
        self.assertFalse(self.sessions.view(first["viewer"])["active"])
        self.assertIsNone(self.share(observation="pulse")["observation"])
        self.assertTrue(self.sessions.attach_pulse(first["owner"], True, self.clear_invitation))
        self.assertEqual(self.share(observation="pulse")["observation"], "pulse")
        self.assertNotIn("pulse_enabled", self.sessions.view(first["viewer"], care=True))

    def test_caregiver_observation_stays_in_its_view(self):
        owner, viewer = self.first["owner"], self.first["viewer"]
        self.assertFalse(self.sessions.set_context(owner, "noisy", "covered_ears"))
        self.assertTrue(self.sessions.set_context(viewer, "noisy", "covered_ears"))
        self.assertEqual(self.sessions.view(viewer, care=True)["caregiver_observation"], "covered_ears")
        self.assertEqual(self.sessions.view(self.second["viewer"], care=True)["caregiver_observation"], "")
        child = self.sessions.update(owner, "status", care=True)
        self.assertEqual(child["context"], "noisy")
        self.assertNotIn("caregiver_observation", child)
        self.assertIsNone(child["message"])
        self.assertTrue(self.sessions.set_context(viewer, "noisy"))
        self.assertEqual(self.sessions.view(viewer, care=True)["caregiver_observation"], "covered_ears")
        self.assertTrue(self.sessions.set_context(viewer, "play"))
        view = self.sessions.view(viewer, care=True)
        self.assertEqual((view["context"], view["caregiver_observation"]), ("play", ""))

    def test_button_notice_cannot_be_shared_as_a_pulse_observation(self):
        first = self.first
        self.assertTrue(self.sessions.attach_pulse(first["owner"], True, self.clear_invitation))
        received = self.sessions.update(first["owner"], "status", care=True, read_notice=lambda: "button")
        self.assertEqual(received["pulse_notice"], "button")
        self.assertIsNone(self.share(observation="button")["observation"])
        self.assertNotIn("pulse_notice", self.sessions.view(first["viewer"], care=True))

    def test_enabling_an_already_attached_owner_does_not_reset_calibration(self):
        owner = self.first["owner"]
        self.assertTrue(self.sessions.attach_pulse(owner, True, self.clear_invitation))
        self.assertTrue(self.sessions.attach_pulse(owner, True, self.clear_invitation))
        self.clear_invitation.assert_called_once()

    def test_two_concurrent_claims_have_only_one_winner(self):
        first, second = self.first, self.second
        gate = threading.Barrier(2)
        claims = []

        def claim(token):
            gate.wait(timeout=2)
            try:
                result = self.sessions.attach_pulse(token, True, self.clear_invitation)
            except ValueError:
                result = False
            claims.append((token, result))

        threads = [threading.Thread(target=claim, args=(item["owner"],)) for item in (first, second)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=2)
        self.assertEqual(len(claims), 2)
        self.assertEqual(sum(granted for _, granted in claims), 1)
        self.clear_invitation.assert_called_once()

    def test_viewer_polling_cannot_extend_owner_lease(self):
        first, second = self.first, self.second
        with patch("express.time.monotonic") as clock:
            clock.return_value = 0
            self.sessions.attach_pulse(first["owner"], True, self.clear_invitation)
            message = self.share(observation="pulse")
            self.assertEqual(message["observation"], "pulse")

            clock.return_value = SENDER_LEASE_SECONDS - 1
            self.assertIsNotNone(self.sessions.view(first["viewer"], care=True)["message"])
            clock.return_value = SENDER_LEASE_SECONDS + 1
            self.assertIsNone(self.sessions.view(first["viewer"], care=True)["message"])
            self.assertTrue(self.sessions.attach_pulse(second["owner"], True, self.clear_invitation))
            read_notice = Mock(return_value="pulse")
            old = self.sessions.update(first["owner"], "status", care=True, read_notice=read_notice)
            self.assertFalse(old["pulse_enabled"])
            self.assertIsNone(old["pulse_notice"])
            read_notice.assert_not_called()
            self.assertIsNone(self.share(observation="pulse")["observation"])
            self.assertEqual(self.clear_invitation.call_count, 3)


if __name__ == "__main__":
    unittest.main()
