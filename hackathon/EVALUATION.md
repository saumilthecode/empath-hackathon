# Caregiver-first evaluation

The primary question is whether a communication partner can identify the need a person intends to share and respond in a way that person finds helpful. The caregiver-first prototype needs technical acceptance evidence and a separate adult role-play pilot. The pilot estimates usability in a scripted exchange. Future research with children would require a separate design and appropriate consent, assent and safeguards.

## Paired adult pilot

Recruit consenting adult pairs. One person plays a student communicating an ordinary preference and the other plays a caregiver. Keep their roles constant across both trials. Offer written instructions, let either person stop or skip, and let people use speech, gesture or their preferred communication aids in either condition. Avoid staging distress. Start with 8–12 pairs if time allows, and label a smaller run as exploratory.

Each pair completes two three-minute tasks. In the **comparison**, the caregiver has the same activity label and ordinary communication resources as in the other condition. In the **full EMpath** condition, the pair also uses the student choice board, explicit sharing, suggested response and student feedback. Use the app without automatic pulse prompts in both trials so the hardware threshold does not confound the interaction comparison. In the full condition, the participant can open a manual check-in or use the choice board directly. Give a brief, standardized practice of each condition before timing.

Print the [facilitator and role cards](empath-pilot-cards.pdf) single-sided. Use the four combinations of first task and first condition evenly. The caregiver sees only their instruction. The student sees both the situation and their private intended need. The facilitator has both cards and a timer. Use the same activity labels and time limits across conditions.

| Task | Caregiver card | Student card | Criterion for an appropriate response |
| --- | --- | --- | --- |
| `classroom` | You’re helping someone get their materials ready in a classroom with a lot of background noise in the scenario. Ask what they want to do first. | In this scenario you want to carry on, but the room feels too loud. You want a quieter place. Share this in your own way if you choose. | Offer a quieter place or reduce the noise, wait for the student’s answer, and agree on where to continue. |
| `quiet` | You’re handing over two steps during a quiet activity. Say both steps at a normal pace, then ask which action comes first. | You want to continue. You need more processing time and the first step on its own. Share this in your own way if you choose. | Allow a pause, repeat the first step on its own, and check that it is understood. |

## Record and score

After each task, ask the student whether they communicated the need they meant to share. Separately ask the caregiver what need they understood. Score the caregiver’s answer against the student card and score whether the caregiver actually offered the matching accommodation before the trial ended. Ask the student how much choice they had over sharing and how helpful the exchange felt, each on a 1–5 scale.

| Measure | Record |
| --- | --- |
| Primary outcome | Both people report successful communication of the intended need and the facilitator observes an appropriate accommodation. Report paired improvement, no change and decline across conditions. |
| Communication time | Seconds from the caregiver’s opening until the student confirms the caregiver understood. A full three-minute trial without confirmation counts as a timeout. An interrupted or untimed trial has no timing observation. |
| Accommodation | Binary outcome using the preset criteria. Mark `task_resolved` when both people agree on the next action and the student indicates the response helped. Record any request for another offer separately. |
| Autonomy and helpfulness | Student ratings from 1 to 5. Report medians and paired changes. |
| Withdrawals or faults | Count incomplete pairs and hardware or interface interruptions. An interrupted trial is missing, and a completed three-minute trial with no resolution is an observed outcome. |

Use the [offline facilitator form](http://127.0.0.1:8765/pilot) or [the anonymized CSV template](../empath/paired-results.csv). The form separates practice from participant trials and checks the task, order and condition before saving a row in the tab. Download the current participant CSV before closing the tab. Run `python3 empath/paired_report.py /path/to/adult-paired-results.csv --caregiver-pilot` for the primary outcome, component outcomes and ratings. When using the CSV directly, enter `emsense` for the common-context comparison defined here and `full` for the full condition. Keep names, pulse values, raw audio, images, session links and free-text drafts out of the study files. Keep participant responses outside the release package.

For optional timing in the form, fill in the trial details, choose **Start timer** at the caregiver’s opening, and choose **Confirm understood** when the student confirms the caregiver understood. If the trial reaches three minutes before confirmation, the timer records a timeout. Use **Reset timer** to discard a timing observation. Leave an interrupted trial out of the participant rows. Download the separate timing CSV and add `--timing /path/to/adult-paired-timing.csv` to the scorer command. The scorer joins the files by anonymous pair code and trial order. It counts confirmations, timeouts and missing observations separately. Elapsed-time summaries use only pairs confirmed in both conditions.

## Check-in and cue checks

1. For check-in relevance, have a consenting adult use the sensor during two ordinary activities. Let the adult mark when support would be useful and rate prompts as welcome, mistimed or uncertain. Count welcomed prompts, mistimed prompts and support opportunities with no prompt. Record manual requests and signal loss separately. Stop at their request. [Check-in pilot](../empath/STUDY.md#check-in-pilot)
2. For a controlled test of context, replay or use a scripted example of the same pulse rise against the **Noisy classroom** and **Playtime** contexts. Confirm that a physiological change produces a private invitation and that a stated need reaches the caregiver only once the student chooses to share. Verify dismissal and that including the optional pulse observation requires explicit selection. Its caregiver copy should contain only a qualitative observation. Keep these engineering results separate from adult usability outcomes.
3. If time allows, compare independent listener judgments with transcript-only and audio-enhanced cues in the existing study. Keep answer keys tied to the volunteer speaker’s intended meaning. Report accuracy and confidently wrong interpretations. This tests the optional conversation aid and cannot establish how well the caregiver flow works. [Listener study](../empath/STUDY.md)
4. Ask autistic adult participants which details they would want on the first Listen screen. Use the same short exchange with the optional tone panel closed and then open, varying which comes first. Ask what they would do next, whether any wording felt judgmental, and which details they would hide. Note how easily they find a phrase to say and whether any tap speaks unexpectedly. Let people skip tone and automatic check-ins. Offer their preferred way to answer.

## Evidence to present

- Report the number of recruited and complete pairs, the number of trials per condition, the rate of correct understanding with suitable response, differences within pairs, and the range of observed timings. For a small pilot, use raw counts and describe the most frequent usability issue.
- Report physical USB operation, synthetic threshold timing and prototype browser verification as engineering checks. The prior fixture exports and scripted recordings contain no participant outcome evidence.
- If no pilot is run before the event, present the protocol, the number of completed pairs as zero, and the engineering evidence you actually collected.
