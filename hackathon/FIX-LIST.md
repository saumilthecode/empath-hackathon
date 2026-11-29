# EMpath stage checklist

## Verified in software

- [x] Listen and Quick Words share one BOX-3. Quick Words and the caregiver exchange also work in the sensor-free browser.
- [x] Listen uses specific local wording questions in the browser and on the turtle. Recognized clear requests, offers and timing questions lead to a read-only review. The wearer keeps the original transcript.
- [x] The turtle's Somewhere quiet and Headphones phrases keep their exact wording through Share and offer quieter-space support to the caregiver.
- [x] Recordings, playback, private drafts and dismissal gate automatic invitations. Sharing requires a confirmation. The wearer can hide a message or end the session.
- [x] The two-role browser rehearsal covered a mismatched accommodation, a private correction, a revised share and feedback on the second offer. [Wrong-offer rehearsal](DEMO.md#when-the-first-offer-misses)
- [x] A verified serial identity recovers beside a spare ESP32 in an emulated port change. Operator tools show actual pulse ADC counts, relative sound and movement. Pulse BPM clears when contact is unusable.
- [x] Praat pitch and context-first Listen are independently configurable. The existing stage configuration is documented for rollback. [Listen evidence](LISTEN-ABLATION.md)
- [x] The ten-slide PDF, offline video and paper board passed the stage file check. [Demo preparation](SUTD-HANDOFF.md)
- [x] A recording refusal stays local and out of later provider context. A private browser choice holds automatic invitations until the wearer finishes with the draft.
- [x] The pulse window drives the estimated wait. Fixture tests verify that a usable reading above 95 BPM can open a private board without a resting baseline. Pulse samples reach the estimator only after opt-in, and a cached sound measurement cannot satisfy the sound dwell.
- [x] A steady pulse can offer a private check-in while the mic is muted. Dismissal survives USB recovery and holds until cooldown and a new episode. Speaking a Quick Words choice during an emerging cue handles that episode.
- [x] Context-first turtle Listen keeps pitch-based delivery out of its meaning text. Clear limits remain local. The communication-only wordmark preserves the active caregiver link.

## Open software checks

- [ ] Compare the browser caption view's earlier pitch tracker with Praat before switching it. The turtle's intentional Listen path already defaults to Praat.
- [ ] Evaluate short replies outside recognizable offers. Current offline Listen can leave the question blank.
- [ ] Measure whether the optional environment sensor polling affects pulse sample timing on the assembled turtle.

## Confirmed on the demo Mac

- [x] The updated physical BOX-3 played the Listen question and the one-tap Quick Words phrase. **Cancel** returned Listen to Home. The caregiver view waited for Share, showed the confirmed request, received **That helped** after the turtle spoke the reply, and cleared on **End sharing**.
- [x] Live G9 produced a usable estimate with steady fingertip contact and cleared BPM after contact was lifted, while the turtle continued streaming samples.
- [x] Moving the BOX-3 cable to another Mac port recovered the same session, mirror, and live G9 stream in about four seconds from the observed disconnect. [Bench evidence](EVIDENCE.md#physical-box-3-regression-check)
- [x] The communication-only service on port 8767 completed the browser exchange. The local ten-slide PDF, paper choice board, and silent backup video rendered or decoded on the demo Mac.

## At the venue

- [ ] Pair the identified BOX-3 and confirm Listen recording, full transcript, cancel, Quick Words playback, and the confirmed caregiver share.
- [ ] Recheck thumb reach, mic, speaker, cable strain and G9 contact with the device mounted. Confirm a fresh pulse estimate, then lift the finger and verify that the current reading clears.
- [ ] Time a physical USB replug to a different Mac port while the spare ESP32 remains connected.
- [ ] Collect readings while an adult holds, walks with, rocks and deliberately moves the turtle. Record the raw movement distribution by activity before adjusting the check-in threshold.
- [ ] Rehearse a live pulse-triggered check-in when an opted-in wearer naturally has a usable reading above 95 BPM. Check dismissal and the private choices.
- [ ] Recheck the turtle’s sharing controls with its speaker unavailable. The current firmware blocks the Quick Words draft in that case. The browser board can still share confirmed text.
- [ ] Run the five-minute exchange with the actual display and the second person. Keep the skippable check-in and the caregiver response visible. Play the offline backup once. [Pitch script](PITCH.md) · [Physical checks](SUTD-HANDOFF.md#physical-acceptance-at-sutd)

## Participant evaluation

- [ ] Compare the exchange with a participant's preferred tools. Check whether the caregiver understood the intended need, whether the response helped, and whether the wearer felt in control.
- [ ] Ask when the check-in is welcome and whether one-tap room playback suits the situation. Run the two questions separately if that is easier for the participant. [Evaluation plan](EVALUATION.md)
