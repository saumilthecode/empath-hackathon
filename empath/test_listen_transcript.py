import base64
import json
import unittest
from unittest.mock import Mock, patch

from box3 import MAX_CAPTURE_BYTES, MAX_LINE_BYTES, SAMPLE_RATE, Capture, _write
from care_box import CareBoxSession
from express import ExpressSessions
from listen_feedback import DISPLAY_WORD_LIMIT, ListenSuggestion, display_word_count
from talk_box import TalkBox
from conversation import TEXT_LIMIT


class ListenTranscriptTest(unittest.TestCase):
    def setUp(self):
        self.sessions = ExpressSessions()
        self.room = self.sessions.create(care=True)
        self.transcribe = Mock()
        self.pair_box()

    def pair_box(self, **options):
        self.box = TalkBox(CareBoxSession(self.sessions, {"actions": {}}, {}), self.transcribe, {},
                           transcript_limit=160, **options)
        self.bridge = self.box.bridge = Mock()
        self.bridge.is_current_event.return_value = True
        self.box.token = self.room["owner"]
        self.box.configure_listen(self.box.token, enabled=True, api_key="fixture-only")

    def audio(self, capture_id, transcript, features):
        self.transcribe.return_value = (transcript, {"delivery": features})
        self.box.event(self.bridge, self.box.token, {"event": "audio", "mode": "clarify",
                                                    "pcm": b"sample", "capture_id": capture_id})

    def test_clear_refusal_stays_literal_and_skips_provider(self):
        for phrase in ("No, thanks.", "Please stop.", "I don’t want to move.", "Do not record me.",
                       "Nope, I'd rather stay here.", "I'd prefer not to discuss it.",
                       "Not today.", "Please don't follow me.", "I'd prefer not to discuss it, is that okay?",
                       "I won't do that.", "Please don't interrupt me.", "I can't stay late today.",
                       "Please don't film me.", "Can you stop recording me?"):
            with self.subTest(phrase=phrase), patch("talk_box.request_feedback") as provider:
                self.audio(7, phrase, {"level_dbfs": -19, "f0_mean_hz": 370, "pitch_span": 6.5})
                packet = self.bridge.send_state.call_args.args[0]
                self.assertEqual(packet["transcript"], phrase)
                self.assertEqual(packet["draft"], "")
                self.assertEqual(packet["feedback_source"], "local")
                self.assertEqual(packet["listen_tone"], "Direct")
                provider.assert_not_called()

    def test_direct_recording_refusal_stays_out_of_later_provider_context(self):
        self.audio(1, "The projector is on.", {})
        with patch("talk_box.request_feedback", return_value=None) as provider:
            for capture_id, phrase in enumerate((
                "Please, stop recording me.", "Could you please not film me.", "I do not consent to being recorded.",
            ), 2):
                self.audio(capture_id, phrase, {"pitch_span": 6.5})
                self.assertEqual(self.box.draft["source"], phrase)
                self.assertEqual(self.box.draft["text"], "")
                self.assertEqual(self.box.draft["tone"], "straightforward")
            provider.assert_not_called()
            self.audio(5, "Let's wrap up soon.", {})
            self.assertEqual(provider.call_args.kwargs["history"], ("The projector is on.", "", "", ""))

    def test_uncertain_short_replies_cannot_become_hosted_agreement(self):
        for phrase in ("Okay.", "Okay. Okay.", "OK, okay.", "Fine.", "I guess."):
            with self.subTest(phrase=phrase):
                claimed_agreement = ListenSuggestion("They agreed to wait outside.", "", "straightforward")
                with patch("talk_box.request_feedback", return_value=claimed_agreement) as provider:
                    self.audio(1, "Would you like to wait outside?", {})
                    provider.reset_mock()
                    self.audio(2, phrase, {"pitch_span": 2.2, "words_per_second": 2.0})
                    provider.assert_not_called()
                packet = self.bridge.send_state.call_args.args[0]
                self.assertEqual(packet["transcript"], phrase)
                self.assertEqual(packet["feedback_source"], "local")
                self.assertIn("leaves the answer", packet["listen_feedback"])
                self.assertEqual(packet["draft"], "Would you like to go ahead, wait, or skip it?")

    def test_actionable_question_survives_length_limit_and_conflicting_context(self):
        self.box.configure_listen(self.box.token, enabled=False)
        self.audio(1, "The old copy failed.", {})
        self.audio(2, "Could you send the good copy later?", {"pitch_span": 1.2, "words_per_second": 1.8})
        self.assertEqual(self.box.draft["text"], "What time do you mean by “later”?")
        self.audio(3, "Let's wrap up soon.", {})
        self.assertEqual(self.box.draft["text"], "Should I stop now or finish this part?")
        self.audio(4, "I left the blue folder by the door.", {})
        self.audio(5, "Could you bring it later?", {})
        self.assertEqual(self.box.draft["text"], "When would you like me to bring the blue folder?")

    def test_hosted_review_keeps_grounded_timing_question_while_time_is_open(self):
        reply = ListenSuggestion("They’re suggesting that you finish soon.", "", "straightforward")
        with patch("talk_box.request_feedback", return_value=reply):
            self.audio(1, "Let's wrap up soon.", {})
            self.assertEqual(self.box.draft["text"], "Should I stop now or finish this part?")
            self.assertEqual(self.box.draft["feedback_source"], "ai")
            self.audio(2, "I left the blue folder by the door at noon.", {})
            self.audio(3, "Let's wrap up soon.", {})
            self.assertEqual(self.box.draft["text"], "Should I stop now or finish this part?")
        open_time = ListenSuggestion("They left it at noon, but haven’t said when to bring it.", "", "straightforward")
        with patch("talk_box.request_feedback", return_value=open_time):
            self.audio(4, "Could you bring it later?", {})
            self.assertEqual(self.box.draft["text"], "What time do you mean by “later”?")
        for capture_id, feedback in enumerate(("They want to finish at 3:30.",
                                                 "They want you to stop when this part is done."), 5):
            with patch("talk_box.request_feedback", return_value=ListenSuggestion(feedback, "", "straightforward")):
                self.audio(capture_id, "Let's wrap up soon.", {})
                self.assertEqual(self.box.draft["text"], "")

    def test_standard_mode_sends_the_rehearsal_phrase_for_normal_review(self):
        with patch("talk_box.request_feedback", return_value=None) as provider:
            self.audio(1, "That's wonderful.", {})
            packet = self.bridge.send_state.call_args.args[0]
            self.assertNotEqual(packet["listen_tone"], "Sarcastic")
            self.assertEqual(packet["draft"], "")

            self.audio(2, "The printer crashed again, and our assignment's gone.", {})
            provider.reset_mock()
            self.audio(3, "That is wonderful.", {})
            provider.assert_called_once()
            self.assertEqual(provider.call_args.kwargs["history"][-1], "The printer crashed again, and our assignment's gone.")

        packet = self.bridge.send_state.call_args.args[0]
        self.assertEqual(packet["transcript"], "That is wonderful.")
        self.assertNotEqual(packet["listen_tone"], "Sarcastic")
        self.assertEqual(packet["feedback_source"], "fallback")

    def test_printer_rehearsal_keeps_the_scripted_tone_on_repeat_takes(self):
        self.pair_box(printer_demo=True)
        self.box.configure_listen(self.box.token, enabled=False)
        self.audio(1, "That's wonderful.", {})
        self.assertNotEqual(self.box.draft["tone_label"], "Sarcastic")
        for capture_id in (2, 4, 6):
            self.audio(capture_id, "The printer crashed again and our assignment is gone.", {})
            self.audio(capture_id + 1, "That's wonderful.", {})
            self.assertEqual(self.box.draft["tone_label"], "Sarcastic")
            self.assertEqual(self.box.draft["text"], "Did the assignment go through?")
            self.assertIn("After a setback", self.box.draft["feedback"])
            self.assertEqual(self.box.draft["feedback_source"], "scripted")

    def test_rehearsal_leaves_other_statements_read_only_and_speaks_a_grounded_question(self):
        self.pair_box(printer_demo=True, listen_mode="context-first")
        self.box.configure_listen(self.box.token, enabled=False)
        question = "Should I stop now or finish this part?"
        for capture_id, source in enumerate(("We lost the slides after the screen went blank.",
                                              "The folder needs the other mark from the sheet."), 1):
            with self.subTest(source=source):
                self.audio(capture_id, source, {})
                packet = self.bridge.send_state.call_args.args[0]
                self.assertEqual(packet["transcript"], source)
                self.assertEqual(packet["draft"], "")
        self.bridge.send_audio.assert_not_called()
        self.audio(3, "Let's wrap up soon.", {})
        self.assertEqual(self.box.draft["text"], question)
        with patch("box3.synthesize_pcm", return_value=b"\x01\x00") as speak:
            self.box.event(self.bridge, self.box.token, {"event": "hear", "target": "draft"})
            speak.assert_called_once_with(question, voice=None)
            self.bridge.send_audio.assert_called_once_with(b"\x01\x00")
        for capture_id, source in enumerate(("Please stop recording me.", "Could you close the door?",
                                              "What is your name?"), 4):
            self.audio(capture_id, source, {})
            self.assertEqual(self.box.draft["text"], "")

    def test_repeated_greetings_lack_a_follow_up_with_or_without_ai(self):
        self.pair_box(printer_demo=True, listen_mode="context-first")
        with patch("talk_box.request_feedback", return_value=None) as provider:
            self.audio(1, "Hello, hello.", {})
            provider.assert_not_called()
            self.assertEqual(self.box.draft["tone_label"], "Warm")
            self.assertEqual(self.box.draft["text"], "")
            self.box.configure_listen(self.box.token, enabled=False)
            self.audio(2, "Hello hello", {})
            self.assertEqual(self.box.draft["text"], "")
            self.audio(3, "Hello, could you put that over there?", {})
            self.assertEqual(self.box.draft["text"], "Can you show me exactly what you mean?")

    def test_offline_listen_responds_to_direct_loss_disclosures(self):
        self.pair_box(printer_demo=True)
        self.box.configure_listen(self.box.token, enabled=False)
        for capture_id, phrase in enumerate(("My dog just died.", "Our cat passed away yesterday.",
                                             "My grandmother died last night."), 1):
            with self.subTest(phrase=phrase):
                self.audio(capture_id, phrase, {"pitch_span": 6.2})
                packet = self.bridge.send_state.call_args.args[0]
                self.assertEqual(packet["transcript"], phrase)
                self.assertEqual(packet["listen_tone"], "Serious")
                self.assertIn("I’m sorry for your loss", packet["listen_feedback"])
                self.assertNotIn("next step is unclear", packet["listen_feedback"])
                self.assertEqual(packet["draft"], "")
        for capture_id, phrase in enumerate(("My phone just died.", "Did my dog just die?",
                                             "My dog almost died.", "My dog died in the game.",
                                             "I lost my cat."), 4):
            with self.subTest(phrase=phrase):
                self.audio(capture_id, phrase, {})
                self.assertNotIn("sorry for your loss", self.box.draft["feedback"])

    def test_local_listen_shows_tentative_tone_and_a_reason(self):
        self.box.configure_listen(self.box.token, enabled=False)
        for capture_id, (source, tone, clue) in enumerate((
            ("The door is open.", "Animated", "pitch varied"),
            ("We need to leave right now.", "Urgent", "straight away"),
            ("I was just kidding.", "Playful", "a joke"),
            ("Thanks for helping.", "Warm", "words of thanks"),
            ("This is important.", "Serious", "deserves attention"),
            ("The printer crashed again.", "Frustrated", "happened again"),
        ), 1):
            with self.subTest(source=source):
                self.audio(capture_id, source, {"pitch_span": 6.2})
                packet = self.bridge.send_state.call_args.args[0]
                self.assertEqual(packet["listen_tone"], tone)
                self.assertIn(clue, packet["listen_feedback"])
                self.assertIn("6.2 semitones", packet["explanation"])
                self.assertEqual(packet["draft"], "")
        self.audio(10, "The door is open.", {"pitch_span": 1.2, "words_per_second": 1.8})
        self.assertEqual(self.box.draft["tone_label"], "Calm")

    def test_hosted_uncertain_tone_uses_the_local_label(self):
        reply = ListenSuggestion("They say they need to leave immediately.", "", "unclear")
        with patch("talk_box.request_feedback", return_value=reply):
            self.audio(1, "We need to leave right now.", {})
        packet = self.bridge.send_state.call_args.args[0]
        self.assertEqual(packet["listen_tone"], "Urgent")
        self.assertEqual(packet["listen_feedback"], reply.feedback)

    def test_exclaimed_and_paused_praise_get_distinct_delivery_labels(self):
        self.pair_box(listen_mode="context-first")
        self.box.configure_listen(self.box.token, enabled=False)
        for capture_id, (source, label) in enumerate((
            ("Oh! Wonderful.", "Surprised"),
            ("Oh wonderful!", "Enthusiastic"),
            ("Oh. Wonderful.", "Measured"),
        ), 1):
            self.audio(capture_id, source, {})
            self.assertEqual(self.box.draft["tone_label"], label)
        self.audio(4, "The demo crashed again.", {})
        self.audio(5, "Oh. Wonderful.", {})
        self.assertEqual(self.box.draft["tone_label"], "Sarcastic")

    def test_context_first_keeps_delivery_visible_but_excludes_it_from_both_semantic_paths(self):
        features = {"pitch_span": 1.2, "words_per_second": 1.8}
        with patch("talk_box.request_feedback", return_value=None) as provider:
            self.audio(1, "That's great.", features)
            self.assertEqual(provider.call_args.kwargs["features"], features)
            self.assertEqual(self.box.draft["text"], "")
            self.assertIn("delivery leaves the intent open", self.box.draft["feedback"])

            self.pair_box(listen_mode="context-first")
            self.audio(1, "That's great.", features)
            self.assertEqual(provider.call_args.kwargs["features"], {})
            self.assertEqual(self.box.draft["feedback"], "The words express approval.")
            self.assertEqual(self.box.draft["feedback_source"], "fallback")
            self.assertIn("1.2 semitones", self.box.draft["explanation"])
            self.audio(2, "The printer failed.", {})
            self.audio(3, "That's great.", {"pitch_span": 7.5, "words_per_second": 4.2})
            self.assertEqual(provider.call_args.kwargs["features"], {})
            self.assertEqual(provider.call_args.kwargs["history"], ("That's great.", "The printer failed."))
            self.assertEqual(self.box.draft["text"], "Does that work for you?")
            self.assertIn("previous turn mentioned a problem", self.box.draft["feedback"])
            self.assertIn("7.5 semitones", self.box.draft["explanation"])
            self.audio(4, "The door is open.", {"pitch_span": 6.8})
            self.assertEqual(self.box.draft["tone_label"], "Animated")
            self.assertEqual(self.box.draft["feedback"], "")
            self.assertIn("6.8 semitones", self.box.draft["explanation"])
            self.audio(5, "It is loud in here.", {"pitch_span": 6.8})
            self.assertEqual(self.box.draft["text"], "Would you like me to change something about the noise?")
            self.assertIn("describing the noise or asking for a change", self.box.draft["feedback"])

    def test_local_fallback_keeps_the_full_transcript_without_an_echo(self):
        self.pair_box(listen_mode="context-first")
        self.box.configure_listen(self.box.token, enabled=False)
        source = "All the spare folders for the group are still on the table by the far window."
        self.audio(1, source, {})
        draft = self.box.draft
        self.assertEqual(draft["source"], source)
        self.assertEqual(draft["feedback"], "")
        self.assertEqual(draft["text"], "")
        self.assertLessEqual(display_word_count(draft["tone_label"], draft["feedback"]), DISPLAY_WORD_LIMIT)

    def test_local_listen_keeps_clear_questions_and_requests_read_only(self):
        self.box.configure_listen(self.box.token, enabled=False)
        for capture_id, phrase in enumerate(("How many minutes do I have?", "Could you close the door?",
                                             "Would you like a break?"), start=1):
            with self.subTest(phrase=phrase):
                self.audio(capture_id, phrase, {"pitch_span": 1.2, "words_per_second": 1.8})
                self.assertEqual(self.box.draft["source"], phrase)
                self.assertEqual(self.box.draft["text"], "")
                self.assertTrue(self.box.draft["feedback"])

    def test_unfamiliar_indirect_request_is_tentatively_explained_offline(self):
        self.box.configure_listen(self.box.token, enabled=False)
        self.audio(1, "This paragraph could use another pass.", {})
        self.assertEqual(self.box.draft["source"], "This paragraph could use another pass.")
        self.assertIn("may be asking", self.box.draft["feedback"])
        self.assertEqual(self.box.draft["text"], "What change would help?")

    def test_empty_transcripts_show_capture_status_without_a_tone(self):
        with patch("talk_box.request_feedback") as provider:
            for capture_id, (mode, signal, message) in enumerate((
                ("clarify", {"reason": "low activity"}, "Clip too quiet"),
                ("clarify", {"delivery": {"pitch_span": 7}}, "No words recognized"),
                ("compose", {"reason": "clip length"}, "Clip too short or incomplete"),
            ), 1):
                self.transcribe.return_value = ("", signal)
                self.box.event(self.bridge, self.box.token, {"event": "audio", "mode": mode,
                                                            "pcm": b"sample", "capture_id": capture_id})
                packet = self.bridge.send_state.call_args.args[0]
                self.assertIn(message, packet["status"])
                self.assertEqual((packet["capture_id"], packet["draft_capture_id"]), (capture_id, capture_id))
                self.assertEqual(packet["listen_tone"], "")
                self.assertEqual(packet["explanation"], "")
                self.assertEqual(packet["draft"], "")
                self.assertEqual(packet["listen_review"], mode == "clarify")
                self.assertFalse(self.box.listen_history)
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
            self.assertEqual(private["listen_tone"], "Frustrated")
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
        self.assertGreater(len(transcript), TEXT_LIMIT)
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
        self.assertEqual(provider.call_args.kwargs["transcript"], transcript[:TEXT_LIMIT])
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
