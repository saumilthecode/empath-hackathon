import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import unittest
from unittest.mock import MagicMock, patch

import numpy as np

from listen_acoustics import listen_acoustics
from listen_feedback import ListenSettings, ListenSuggestion, feedback_payload, request_feedback


class ListenFeedbackTest(unittest.TestCase):
    def test_hosted_request_uses_structured_context_and_keeps_the_key_out_of_feedback(self):
        requests = []

        class Provider(BaseHTTPRequestHandler):
            def do_POST(self):
                requests.append((self.path, self.headers.get("Authorization"),
                                 json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                content = json.dumps({"feedback": "They might be asking for a quieter spot.",
                                      "question": "Would you like to move somewhere quieter?"})
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({"choices": [{"message": {"content": content}}]}).encode())

            def log_message(self, *args):
                pass

        with ThreadingHTTPServer(("127.0.0.1", 0), Provider) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                settings = ListenSettings().update(enabled=True, endpoint=f"http://127.0.0.1:{server.server_port}/v1",
                                                   model="empath-test", api_key="test-only")
                suggestion = request_feedback(settings, transcript="It's loud in here.", features={"rms_full_scale": 0.03},
                                              history=("The library is open.",), reply="We can move tables.",
                                              activity="Noisy classroom", preference="one_question")
            finally:
                server.shutdown()
                thread.join()
        self.assertEqual(suggestion[1], "Would you like to move somewhere quieter?")
        [(path, authorization, payload)] = requests
        self.assertEqual((path, authorization), ("/v1/chat/completions", "Bearer test-only"))
        inputs = json.loads(payload["messages"][1]["content"])
        self.assertEqual(inputs["prior_listen_turns_oldest_first"], ["The library is open."])
        self.assertEqual(inputs["shared_activity"], "Noisy classroom")
        self.assertEqual(inputs["acoustics"], {"rms_full_scale": 0.03})
        self.assertNotIn("test-only", json.dumps(settings.public()))

    def test_changing_provider_never_reuses_the_previous_api_key(self):
        settings = ListenSettings().update(enabled=True, api_key="test-only")
        with self.assertRaises(ValueError):
            settings.update(enabled=True, endpoint="https://other.example/v1")
        with self.assertRaises(ValueError):
            settings.update(enabled=True, endpoint="http://other.example/v1", api_key="test-only")
        self.assertIsNone(feedback_payload({"feedback": "You’re bad at talking.", "question": None}))

    def test_responses_uses_sol_medium_and_rejects_incomplete_or_refused_output(self):
        settings = ListenSettings().update(enabled=True, api_key="fixture-only")
        content = {"tone": "straightforward", "tone_quote": None, "context_quote": None,
                   "feedback": "It’s time to finish soon.", "question": None}
        output = {"type": "message", "role": "assistant", "content": [
            {"type": "output_text", "text": json.dumps(content)},
        ]}
        result = {"status": "completed", "output": [{"type": "reasoning"}, output]}
        opener = MagicMock()
        response = opener.open.return_value.__enter__.return_value
        with patch("listen_feedback.build_opener", return_value=opener):
            response.read.return_value = json.dumps(result).encode()
            self.assertEqual(request_feedback(settings, transcript="Let's wrap up soon.", features={}, history=(),
                                              reply="", activity=None, preference=""),
                             ListenSuggestion("It’s time to finish soon.", "", "straightforward"))
            request = opener.open.call_args.args[0]
            self.assertEqual(request.full_url, "https://api.openai.com/v1/responses")
            payload = json.loads(request.data)
            self.assertEqual(payload["model"], "gpt-6.2-sol")
            self.assertEqual(payload["reasoning"], {"effort": "medium"})
            self.assertFalse(payload["store"])
            self.assertEqual(payload["input"][0]["role"], "developer")
            self.assertTrue(payload["text"]["format"]["strict"])
            self.assertFalse(payload["text"]["format"]["schema"]["additionalProperties"])
            self.assertIn("sarcastic", payload["text"]["format"]["schema"]["properties"]["tone"]["enum"])
            for failed in ({**result, "status": "incomplete"},
                           {**result, "output": [{**output, "content": [{"type": "refusal"}]}]}):
                response.read.return_value = json.dumps(failed).encode()
                self.assertIsNone(request_feedback(settings, transcript="An example.", features={}, history=(),
                                                   reply="", activity=None, preference=""))

    def test_sarcasm_requires_distinct_verifiable_words(self):
        reply = {"tone": "sarcastic", "tone_quote": "that's great", "context_quote": "the project was deleted",
                 "feedback": "The positive words follow a setback.", "question": "Is there a problem?"}
        line = "Yeah, that’s great."
        self.assertIsNone(feedback_payload(reply, transcript=line))
        self.assertIsNone(feedback_payload({**reply, "context_quote": "Yeah, that’s great"}, transcript=line))
        self.assertIsNone(feedback_payload({**reply, "context_quote": "Yeah"}, transcript=line))
        self.assertIsNone(feedback_payload({**reply, "context_quote": "The project came out great"},
                                           transcript=line, context=("The project came out great.",)))
        for prior in ("The show was not canceled.", "The show might be canceled.", "Was the show canceled?"):
            with self.subTest(prior=prior):
                self.assertIsNone(feedback_payload({**reply, "context_quote": "canceled"},
                                                   transcript=line, context=(prior,)))
        accepted = feedback_payload(reply, transcript=line, context=("The project was deleted.",))
        self.assertEqual(accepted.tone, "sarcastic")
        neutral = feedback_payload({**reply, "question": "Why are you being sarcastic?"},
                                   transcript=line, context=("The project was deleted.",))
        self.assertEqual(neutral.question, "")
        no_question = feedback_payload({**reply, "question": None}, transcript=line,
                                       context=("The project was deleted.",))
        self.assertEqual(no_question.question, "")
        self.assertIsNone(feedback_payload({**reply, "tone": "warm", "tone_quote": "welcome"}, transcript=line))

    def test_mocked_provider_checks_tone_evidence_across_contexts(self):
        settings = ListenSettings().update(enabled=True, api_key="fixture-only")
        reply_cases = [
            ("Yeah, that’s great.", ("The reading group went well.",), "straightforward", None, None,
             "The speaker said it went well.", None, "straightforward"),
            ("Yeah, that’s great.", ("The printer jammed again.",), "sarcastic", "that’s great", "printer jammed",
             "The approving words follow a problem.", "Is there something we need to fix?", "sarcastic"),
            ("Yeah, that’s great.", (), "sarcastic", "that’s great", "printer jammed",
             "The approving words follow a problem.", "Is there something we need to fix?", None),
            ("Yeah, that’s great.", ("The printer jammed again.", "We cleared it. The prints look good now."),
             "sarcastic", "that’s great", "printer jammed", "The approving words follow a problem.",
             "Is there something we need to fix?", None),
            ("Yeah, that’s great.", (), "unclear", None, None,
             "The words express approval, but the situation is unclear.", "Does that work for you?", "unclear"),
            ("Thanks for helping. I’m glad you’re here.", (), "warm", "I’m glad you’re here", None,
             "They thanked you and said they are glad you are here.", None, "warm"),
            ("The crayons want a dance break!", (), "playful", "crayons want a dance break", None,
             "They gave the crayons a human action.", "Are we taking a short break?", "playful"),
            ("We need to leave right now.", (), "urgent", "leave right now", None,
             "They asked to leave immediately.", None, "urgent"),
            ("This is important. We need to talk about the schedule.", (), "serious", "This is important", None,
             "They said the schedule is important.", "Which part of the schedule needs attention?", "serious"),
            ("I’ve asked twice and the form still won’t open.", (), "frustrated", "the form still won’t open", None,
             "They said they tried more than once and the form is still stuck.", "Would you like help with the form?",
             "frustrated"),
            ("We are not leaving yet.", (), "straightforward", None, None,
             "They said departure has not started.", None, "straightforward"),
        ]
        opener = MagicMock()
        response = opener.open.return_value.__enter__.return_value
        with patch("listen_feedback.build_opener", return_value=opener):
            for transcript, history, tone, quote, contrast, feedback, question, expected in reply_cases:
                with self.subTest(transcript=transcript, history=history, tone=tone):
                    content = {"tone": tone, "tone_quote": quote, "context_quote": contrast,
                               "feedback": feedback, "question": question}
                    response.read.return_value = json.dumps({"status": "completed", "output": [
                        {"type": "message", "role": "assistant", "content": [
                            {"type": "output_text", "text": json.dumps(content)}
                        ]}
                    ]}).encode()
                    suggestion = request_feedback(settings, transcript=transcript,
                                                  features={"f0_sd_hz": None, "level_dbfs": -48},
                                                  history=history, reply="", activity=None, preference="")
                    self.assertEqual(suggestion, ListenSuggestion(feedback, question or "", expected) if expected else None)
            request = json.loads(opener.open.call_args.args[0].data)
            self.assertIn("cannot establish sound pressure", request["input"][0]["content"])

    def test_provider_feedback_obeys_each_display_budget(self):
        reply = {"tone": "straightforward", "tone_quote": None, "context_quote": None,
                 "feedback": "word " * 16, "question": "Would you like me to try reading the whole message?"}
        self.assertIsNotNone(feedback_payload(reply))
        self.assertIsNone(feedback_payload({**reply, "feedback": "word " * 17}))
        self.assertIsNotNone(feedback_payload({**reply, "feedback": "word " * 18, "question": None}))
        self.assertIsNotNone(feedback_payload({**reply, "feedback": "word " * 20, "question": None}))
        self.assertIsNone(feedback_payload({**reply, "feedback": "word " * 21, "question": None}))
        self.assertIsNone(feedback_payload({**reply, "feedback": "No proper tone identified.", "question": None}))
        self.assertIsNone(feedback_payload({**reply, "feedback": "!"}))
        self.assertIsNone(feedback_payload({**reply, "question": "?"}))
        self.assertIsNone(feedback_payload({**reply, "feedback": "Try asking them.",
                                            "question": "Would you like me to try reading the whole message again?"}))

    def test_dotenv_openai_key_stays_on_the_official_endpoint(self):
        with patch.dict("os.environ", {"EMPATH_LLM_ENABLED": "1"}, clear=True), \
                patch.object(Path, "read_text", return_value='api="fixture-only" # test\nant="different-fixture"\n'):
            official = ListenSettings.from_environment()
            self.assertTrue(official.enabled)
            self.assertEqual(official.api_key, "fixture-only")
            self.assertNotIn("fixture-only", json.dumps(official.public()))
            with patch.dict("os.environ", {"EMPATH_LLM_ENDPOINT": "https://other.example/v1"}):
                self.assertFalse(ListenSettings.from_environment().enabled)
                self.assertEqual(ListenSettings.from_environment().api_key, "")

    def test_acoustic_features_keep_pitch_and_pause_with_an_independent_rms_reference(self):
        time = np.arange(16_000) / 16_000
        tone = 0.24 * np.sin(2 * np.pi * 180 * time)
        clip = np.r_[tone, np.zeros(5_000), tone]
        features = listen_acoustics(clip, "A test with a pause", recorded_rms=0.025)
        self.assertAlmostEqual(features["f0_mean_hz"], 180, delta=3)
        self.assertEqual(features["rms_full_scale"], 0.025)
        self.assertGreater(features["longest_pause_ms"], 200)
        self.assertEqual(len(features["mfcc_mean"]), 13)
        self.assertTrue(np.isfinite(features["mfcc_sd"]).all())
        muted = listen_acoustics(np.zeros(16_000), "")
        self.assertIsNone(muted["jitter_local_pct"])
        self.assertIsNone(muted["shimmer_local_pct"])

    def test_quiet_voiced_and_noisy_clips_keep_relative_level_separate_from_pitch(self):
        time = np.arange(16_000) / 16_000
        recorded = 0.006 * np.sin(2 * np.pi * 170 * time)
        recorded_rms = float(np.sqrt(np.mean(recorded ** 2)))
        quiet = listen_acoustics(recorded * 5, "I can stay here.", recorded_rms=recorded_rms)
        self.assertAlmostEqual(quiet["f0_mean_hz"], 170, delta=5)
        self.assertEqual(quiet["level_dbfs"], -47)
        noise = np.random.default_rng(21).normal(0, 0.12, size=time.size)
        noisy = listen_acoustics(recorded + noise, "I can stay here.")
        self.assertGreater(noisy["level_dbfs"], quiet["level_dbfs"])
        self.assertIsNone(noisy["f0_mean_hz"])
        self.assertIsNone(noisy["jitter_local_pct"])
        self.assertIsNone(noisy["shimmer_local_pct"])
