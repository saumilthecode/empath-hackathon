# EMpath listener study

Test whether audio-enhanced captions help listeners understand ambiguous exchanges. Use three views of the same material: plain captions, captions with text-only cues, and captions with audio-enhanced cues. Each listener sees each clip once. Across three equally sized groups, each clip rotates through all three views.

## Prepare

1. Ask for permission to record speakers and collect listener responses. Use participant codes and keep personal details out of the files. Start with 12–18 short English exchanges across several speakers. Include neutral dialogue, genuine enthusiasm, sarcasm, frustration, and intentionally ambiguous replies.
2. After each exchange, record privately what the speaker intended. Write one question and a few plausible choices based on that account. Include an answer for unresolved ambiguity when appropriate. Have a second reviewer check that the question and options make sense without cues. Use material whose speakers and scripts were held back while tuning EMpath.
3. Save the final utterance of each exchange as a local audio clip up to nine seconds. You can use **Study recording → Keep latest audio clip → Save WAV** in the live app, with the speaker’s permission, or record each clip separately. Save a clip before the next caption replaces it. Put up to three preceding turns in the manifest. Use a multiple of three trials. The browser displays the same preceding turns, final caption and answer choices in all views. It does not play the audio to listeners.

Create a JSON manifest using this shape, with one entry for each clip:

```json
{
  "pack_id": "what-the-hack-pilot-01",
  "trials": [
    {
      "clip_id": "turn-01",
      "audio": "recordings/turn-01.wav",
      "history": ["The demo crashed again."],
      "question": "How did the speaker mean the reply?",
      "answers": {"approval": "Genuine approval", "irony": "Ironic frustration", "unclear": "Intentionally left unclear"},
      "expected_answer_id": "irony"
    }
  ]
}
```

Run `python3 empath/prepare_study.py manifest.json study-pack.json` with the local EMpath server running and FFmpeg installed on the Mac. The pack freezes each actual Whisper transcript, both cue outputs and the answer key. Review it before inviting listeners. Keep the pack with the facilitator. It contains the answers and the text of the clips. Test the model separately with `empath/evaluate.py` if you also have labeled cue categories and reference transcripts.

## Run and score

1. Open [Listener study](http://127.0.0.1:8765/study). Use the built-in practice pack to rehearse the mechanics. Practice responses are labeled and excluded from the study report by default.
2. Load the study pack. Assign an anonymous code and rotate Group 1, Group 2 and Group 3 across listeners. Invite people from the intended audience when feasible. The browser shuffles trials and choices by participant code and hides condition names and answers during the session. Participants can see whether a cue is present.
3. After each exchange, listeners choose the intended meaning, rate confidence, and optionally rate clarification helpfulness when a suggestion appears. At the end, save each response JSON to a local folder.
4. Run `python3 empath/study_report.py --pack study-pack.json responses/*.json`. Compare interpretation accuracy, confident errors, median response time, and clarification ratings. Check group and clip coverage before interpreting mode differences.

Keep the input recordings, study pack and responses in a private local folder with access limited to the facilitator. The browser export contains answer IDs, assigned views, ratings and response times. Treat a small pilot as descriptive evidence. Report the participant and clip counts and keep the separate browser caption-delay measurement for live performance.

## Check-in pilot

Run a short, ordinary conversation with the wearable connected. Once each wearer has a steady signal at rest, set their baseline while they’re seated. Ask the wearer to privately mark moments when support would have been useful. After the conversation, review the timing and have the wearer rate any baseline-triggered invitations as useful, mistimed, or uncertain. Ask them to flag moments when they wanted help and had no invitation, and note any sustained drop in signal quality separately. Capture only prompted/unprompted counts and wearer ratings with the participant’s permission. Record manual requests separately. Keep the same hardware and routine for each person during the pilot. Interpret the results as usability of an invitation to communicate.

## Paired conversation pilot

**Question.** With a communication partner, does the full EMpath loop help people communicate an intended need, have it understood, and receive a useful response?

1. Invite pairs and ask for consent to record coded outcomes. Keep the same roles within each pair and allow either person to stop or skip a task. Make the hypothesis and accessibility goal clear. The facilitator shows each interface once before the test.
2. Run two three-minute scenarios per pair. One uses **Listen** with captions and cues. The other uses the same captions and cues plus **Quick Words**, available from Listen through **Request a pause → Open Quick Words**. Ask everyone to use any speech or gesture they would normally use in both scenarios. Use the manual option consistently for this experiment and record pulse-trigger usability in the separate check-in pilot.
3. Give the partner a short, slightly ambiguous task handover. Give the wearer a separate situation card. For example, in a demo handover the wearer needs a short pause and the first instruction repeated. In an event setup handover the wearer needs time and the first job restated. Define the expected meaning and acceptable accommodations on the facilitator’s score sheet before giving out the cards. The partner learns about the wearer’s need only during the exchange. Rotate the order of both the conditions and the two tasks across pairs.
4. Immediately afterward, ask both people separately what they understood. The wearer says whether they communicated their intended need and rates how much control they felt over what they shared and how helpful the exchange felt, each from 1 to 5. The partner says what they understood the wearer to need. The facilitator scores that answer against the situation card and records whether the partner actually made an appropriate accommodation before time ran out. Record whether both people reached the task’s prewritten next-step criterion.
5. Enter one row per task in a local copy of [paired-results.csv](paired-results.csv). Use anonymous pair IDs and short task codes, enter the trial order as `1` or `2`, and set the mode to `emsense` or `full`. Enter each of the four outcomes as 0 or 1, and autonomy and helpfulness as 1–5. Omit any trial without complete observations. The scorer reports pairs with only one complete trial. Keep recordings, transcripts, draft text and raw pulse out of the CSV.
6. Run `python3 empath/paired_report.py paired-results.csv` using the populated copy. Report the counts and paired direction of change for the primary sequence: the wearer said they communicated the need, the partner identified it, and the partner adapted. Also report the component outcomes, task completion, autonomy, helpfulness, and the order counts. Keep observations descriptive for a small pilot.

### Two task cards

Give each person only their part of the assigned card. Assign the four combinations of first condition and first task evenly as pairs enroll.

| Task code | Partner’s opening and goal | Wearer’s private situation | Facilitator’s completion criterion |
| --- | --- | --- | --- |
| `demo` | “The demo crashed again. That’s great. Let’s try the backup. First open the slides, then load the video.” Agree on what to do first. | You want to continue. You need a brief pause and the first instruction repeated on its own. Express that need in your own way if and when you choose. | The wearer identifies opening the slides as the agreed first action. An appropriate accommodation gives the wearer time and repeats the first instruction on its own. |
| `event` | “We got moved to another room. Perfect. Let’s set up here. First put the signs by the door, then arrange the chairs.” Agree on what to do first. | You want to continue. You need a brief pause and the first instruction repeated on its own. Express that need in your own way if and when you choose. | The wearer identifies placing the signs by the door as the agreed first action. An appropriate accommodation gives the wearer time and repeats the first instruction on its own. |
