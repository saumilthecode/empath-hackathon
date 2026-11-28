# EMpath demo runbook

## Before presenting

- Start `make empath` and open the app in Chrome. Confirm the Mac microphone is permitted. Choose **Start listening** and wait for **Listening**. Rehearse at the room’s expected noise level.
- Plug the DevKit-C into the Mac and **Connect** in the EMband panel. Put a fingertip lightly across both optical parts, wait for a steady pulse, and **Set baseline**. Keep USB as the rehearsed connection. [Wiring](../firmware/emband/README.md)
- Rehearse with two Chrome windows on the same Mac. Keep the wearer’s window facing them. Move only the companion window to the partner-facing external display or projector when one is available. Without a second display, turn the screen or switch to the companion tab only after the wearer agrees. Screen sharing should capture the companion window alone. End the sharing session after rehearsal.

## Present one exchange

1. **Start with an ambiguity.** The partner says, “The demo crashed again.” Wait for that caption. Then they say, “That’s great.” Let the second caption and its cue appear. The wearer uses the app’s clarification, or asks “Did something go wrong?” Show the live cue as it appeared, including any uncertainty.
2. **Offer a private check-in.** Return to the EMband panel and show the pulse and personal baseline. For a deterministic live presentation, say “I’m using Request a pause to show the same private next step that a sustained rise can offer.” Trigger **Request a pause** and choose **Open private draft**.
3. **Let the wearer choose.** In the private draft, choose “I need more time to process what you said.” Edit it if desired. In **What would help?**, write “Give me 30 seconds, then repeat the first step.” Choose **Set up partner view** and open it. Move that tab into the partner-facing window if you have one. Show the waiting screen before choosing **Share with partner**.
4. **Show the partner adapting.** The partner reads the message on the companion screen, chooses **I understand**, and says “Of course. Take your time. I’ll start with the first step.” Show the confirmation on the wearer’s screen. End sharing at the end of the conversation.
5. **Explain what you are measuring.** The listener study checks how well people understand ambiguous speech. The paired conversation pilot checks whether the wearer’s intended request gets through, the other person adapts, and the wearer feels in control. Show participant counts and outcomes once you have them. Label practice packs and rehearsals as such. [Study runbook](STUDY.md)

## Pitch

“People can hear or read the same words and still miss what the other person meant. EMpath gives one person the context to ask a better question, then helps them privately decide how to express their own needs. In this conversation, one person asked for more time and the other knew exactly what to do. That’s the interaction we’re testing.”

## Recover

- If Chrome loses the microphone, stop listening, select the Mac mic and restart. Wait for the noise check to finish.
- If the pulse disconnects, check the USB cable and reconnect in the panel. Close Serial Plotter if it has the port. Use **Express** directly or **Request a pause** to keep the conversation going.
- If the companion link expires, choose **Set up partner view** in the current draft and open a fresh link. An unshared draft is still editable.

## Rehearse the automatic invitation

Start `make empath-rehearsal` and open [EMpath pulse rehearsal](http://127.0.0.1:8766) to show a repeatable baseline-triggered invitation. This separate instance supplies a labeled synthetic signal through the same pulse calculation and timing rules. Connect to the synthetic source, wait for a stable estimate, choose **Set baseline**, and continue the conversation. The signal rises after calibration. Allow about 20 seconds for the **Open private draft** prompt and continue from step 3. Reconnect the rehearsal source before repeating. If presenting this backup, describe it as a synthetic pulse rehearsal and show the real USB waveform separately.
