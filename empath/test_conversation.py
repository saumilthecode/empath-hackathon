import unittest

import numpy as np

from cues import SAMPLE_RATE, analyze_cues
from conversation import TEXT_LIMIT, assist, clear_reply, recording_refusal


class ConversationTests(unittest.TestCase):
    def test_clarify_explains_an_idiom_and_offers_one_question(self):
        result = assist("clarify", "Let’s wrap up soon.")
        self.assertEqual(result["source"], "Let’s wrap up soon.")
        self.assertIn("means finish", result["explanation"])
        self.assertEqual(result["draft"], "Should I stop now or finish this part?")

    def test_browser_listen_reuses_specific_wording_clarification(self):
        for phrase in ("Let’s wrap up soon.", "Could you send the form later?"):
            with self.subTest(phrase=phrase):
                wording = assist("clarify", phrase)
                cue = analyze_cues(phrase, np.zeros(SAMPLE_RATE), [])
                self.assertEqual(cue["clarification"], wording["draft"])
                self.assertEqual(cue["text_only"]["clarification"], wording["draft"])
                self.assertEqual(cue["explanation"], wording["explanation"])

    def test_clarify_covers_different_sources_of_uncertainty(self):
        cases = [
            ("Could you give me a hand?", "help someone", "give me a hand"),
            ("Drop it off whenever.", "leave the time open", "whenever"),
            ("Put that over there.", "refers to something", "show me"),
            ("Make it better.", "first step", "specific change"),
            ("It’s cold in here.", "could be", "temperature"),
        ]
        for source, explanation, draft in cases:
            with self.subTest(source=source):
                result = assist("clarify", source)
                self.assertEqual(result["source"], source)
                self.assertIn(explanation, result["explanation"])
                self.assertIn(draft, result["draft"])
                self.assertEqual(result["draft"].count("?"), 1)

    def test_ambiguous_reply_can_refer_back_to_an_offer(self):
        source = "Fine."
        result = assist("clarify", source, "Would you like to switch seats?")
        self.assertIn("offer", result["explanation"])
        self.assertIn("go ahead", result["draft"])
        self.assertIn("skip it", result["draft"])
        result = assist("clarify", source, "The fan is loud.")
        self.assertNotIn("offer", result["explanation"])
        self.assertEqual(result["draft"], "")

    def test_clear_refusals_do_not_invite_negotiation(self):
        for source in ("No.", "No, thanks.", "No thanks, I’d rather stay here.",
                       "No thank you, I’m comfortable here.", "Stop!", "Please stop touching my arm.",
                       "I don’t agree.", "I don't want to sit over there.",
                       "No — I need a break.", "No — can we stop?", "Not now.",
                       "Please don’t touch my things.", "I’d rather not."):
            with self.subTest(source=source):
                result = assist("clarify", source)
                self.assertEqual(result["source"], source)
                self.assertEqual(result["draft"], "")
                self.assertTrue(result["explanation"])

    def test_mixed_replies_keep_the_full_words_without_a_refusal_label(self):
        for source in ("No, that works for me.", "No, I meant the blue folder."):
            with self.subTest(source=source):
                result = assist("clarify", source)
                self.assertEqual(result["source"], source)
                self.assertFalse(clear_reply(source))
                self.assertEqual(result["draft"], "")

    def test_recording_refusal_is_specific_and_can_occur_inside_a_clip(self):
        self.assertTrue(recording_refusal("Wait a second. Please stop recording me. Here is something private."))
        self.assertTrue(recording_refusal("No, I do not consent to being recorded."))
        self.assertTrue(recording_refusal("Could you please not film me?"))
        self.assertFalse(recording_refusal("No, thanks."))
        self.assertFalse(recording_refusal("The sign says ‘Do not record.’"))

    def test_offline_listen_can_use_a_single_previous_object(self):
        source = "Could you bring it later?"
        for previous, reference in (("I left the blue folder by the door.", "blue folder"),
                                    ("We put the USB cable near the laptop.", "USB cable"),
                                    ("I left the blue folder and the red folder by the door.", None),
                                    ("I left the blue folder by the door. I put the notebook there too.", None),
                                    ("", None)):
            with self.subTest(previous=previous):
                result = assist("clarify", source, previous)
                expected = f"When would you like me to bring the {reference}?" if reference else "What time do you mean by “later”?"
                self.assertEqual(result["draft"], expected)
                cue = analyze_cues(source, np.zeros(SAMPLE_RATE), [previous])
                self.assertEqual(cue["clarification"], expected)

    def test_timing_questions_stay_read_only_but_flexible_requests_can_be_checked(self):
        for source in ("How soon should I be ready?", "How many minutes do I have?", "How much time is left?"):
            with self.subTest(source=source):
                direct = assist("clarify", source)
                self.assertEqual(direct["draft"], "")
                self.assertIn("asking about timing", direct["explanation"])
        flexible = assist("clarify", "When you get a chance, can you get the ball rolling?")
        self.assertIn("get started", flexible["explanation"])
        self.assertIn("timing open", flexible["explanation"])
        self.assertEqual(flexible["draft"], "Is there a time I should aim for when you say “when you get a chance”?")
        self.assertEqual(assist("clarify", "Send it when you get a chance.")["draft"],
                         "Is there a time I should aim for?")
        for phrase, timing in (("We’ll need to pack up shortly.", "shortly"),
                               ("Please close the door in a moment.", "in a moment")):
            with self.subTest(phrase=phrase):
                self.assertEqual(assist("clarify", phrase)["draft"], f"What time do you mean by “{timing}”?")
        self.assertEqual(assist("clarify", "Please send it shortly, by noon.")["draft"], "")

    def test_a_plain_offer_can_be_answered_without_another_question(self):
        offer = assist("clarify", "Would you like a break?")
        self.assertEqual(offer["draft"], "")
        self.assertEqual(offer["source"], "Would you like a break?")
        self.assertTrue(assist("clarify", "Would you like that one?")["draft"])

    def test_direct_request_does_not_rephrase_a_literal_instruction(self):
        source = "Please send the agenda by 2 p.m."
        result = assist("clarify", source)
        self.assertEqual(result["source"], source)
        self.assertEqual(result["draft"], "")
        self.assertIn("action", result["explanation"])

    def test_exact_clock_time_can_resolve_an_earlier_vague_word(self):
        source = "I’ll check the log soon, at 6:30."
        result = assist("clarify", source)
        self.assertEqual(result["source"], source)
        self.assertEqual(result["draft"], "")
        self.assertTrue(assist("clarify", "I’ll check the log soon.")["draft"])

    def test_quoted_words_do_not_trigger_an_inferred_request(self):
        source = "Did she say ‘I’ll send it later’?"
        result = assist("clarify", source)
        self.assertEqual(result["source"], source)
        self.assertEqual(result["draft"], "")
        self.assertIn("original words", result["explanation"])
        outside_quote = assist("clarify", "Send the note called “Ready” later.")
        self.assertIn("later", outside_quote["draft"])

    def test_named_idiom_stays_tentative_and_literal_wording_is_preserved(self):
        source = "Let’s pencil it in for Friday."
        plan = assist("clarify", source)
        self.assertEqual(plan["source"], source)
        self.assertIn("could still change", plan["explanation"])
        self.assertEqual(plan["draft"], "How firm is that plan?")
        self.assertNotIn("very easy", assist("clarify", "Can I have a piece of cake?")["explanation"])

    def test_unrecognized_text_has_an_exact_source_fallback(self):
        source = "  Arigatō. 🙏  "
        result = assist("clarify", source)
        self.assertEqual(result["source"], source)
        self.assertEqual(result["draft"], "")
        self.assertIn("original words", result["explanation"])

    def test_sparse_expression_expands_only_present_ideas(self):
        result = assist("express", "Loud. Want finish.")
        self.assertEqual(result["source"], "Loud. Want finish.")
        self.assertEqual(result["draft"], "It's loud. I want to finish.")
        self.assertEqual(assist("express", "Loud\nFinish.")["draft"],
                         "It's loud. Can we talk about finishing?")

    def test_quick_ideas_and_typed_fragments_keep_quantity_and_agency(self):
        source = "Too loud\nNeed 1.5 more minutes\nHelp\nI’m okay"
        result = assist("express", source)
        self.assertEqual(result["source"], source)
        self.assertEqual(result["draft"], "It's too loud. I need 1.5 more minutes. I need help. I'm okay.")
        uncertain = "Need help. Don't speak for me."
        self.assertEqual(assist("express", uncertain)["draft"], uncertain)

    def test_express_preserves_questions_negation_and_quantities(self):
        for source in ("Water?", "Do not touch my bag.", "I don't want more than 2 minutes.",
                       "Loud. Don't turn the fan off.", "水が欲しい"):
            with self.subTest(source=source):
                self.assertEqual(assist("express", source)["draft"], source)
        self.assertEqual(assist("express", "Need 5 more minutes.")["draft"], "I need 5 more minutes.")
        self.assertEqual(assist("express", "Want no sugar in this.")["draft"], "I want no sugar in this.")

    def test_express_uses_speaker_supplied_wording(self):
        result = assist("express", "Loud. Finish.", "Can I finish this somewhere quieter?")
        self.assertEqual(result["source"], "Loud. Finish.")
        self.assertEqual(result["draft"], "Can I finish this somewhere quieter?")
        self.assertIn("words you added", result["explanation"])

    def test_expansion_fits_a_shareable_message(self):
        source = "Finish. " * (TEXT_LIMIT // len("Finish. "))
        self.assertLessEqual(len(assist("express", source)["draft"]), TEXT_LIMIT)
        self.assertEqual(assist("express", source)["draft"], source.strip())

    def test_malformed_or_oversize_input_fails_explicitly(self):
        cases = [("emotion", "Hi", ""), ([], "Hi", ""), ("clarify", None, ""), ("express", "\t\n", ""),
                 ("clarify", "a" * (TEXT_LIMIT + 1), ""), ("express", "hi", {}),
                 ("clarify", "hi", "a" * (TEXT_LIMIT + 1)), ("clarify", "a\x00b", ""), ("express", "\ud800", "")]
        for args in cases:
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    assist(*args)


if __name__ == "__main__":
    unittest.main()
