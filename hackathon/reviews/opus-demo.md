**Verdict: ready to demo. Nothing below blocks it.** The code backs up what you verified. Invites are single-use and rotate on join, revoking works, the Origin check is strict, a retried share is applied once, the shared question carries the original's words, and End clears both seats. The framing is honest: a receipt means a person acknowledged the message, the LAN is trusted and on HTTP, and you claim no participant outcomes.

**1. Not yet tested on a real phone or the venue network (biggest risk, not a blocker).** All your evidence comes from one Mac. Venue Wi-Fi often stops devices from reaching each other, and a phone's camera-to-browser handoff hasn't been tried.
- *Action:* rehearse once with a real phone on the venue Wi-Fi or your own hotspot. Decide in advance when you'll switch to the two-tab fallback.
- *Check:* the phone scans the QR, opens the partner view, and completes a send and an acknowledgement within 20s. If it doesn't, the two-tab script runs start to finish without a restart.

**2. Timers could expire during a pause on stage (not a blocker).** Only `send` and `confirm` extend `expires`; `status` polling doesn't. A long talk-over could end the room. A QR left on screen could also outlast `INVITE_SECONDS`.
- *Action:* set `IDLE_SECONDS` and `INVITE_SECONDS` above your longest planned pause plus 50%. Or confirm the host can make a new link in one tap.
- *Check:* leave both views idle for that long, then a send succeeds. Scan a QR that has been showing that long, and it joins or the host regenerates it with one tap.

**3. The host isn't notified when the partner joins (minor polish).** In `do_POST`, the `join` branch never calls `self.server.on_change()`. The host may keep showing the QR until its next poll.
- *Action:* call `on_change()` after a successful join.
- *Check:* within 1s of the phone joining, with no refresh, the host shows the joined state and the QR disappears.
