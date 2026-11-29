"""Connect the BOX-3's existing review and share controls to EMexpress."""

from turtle_checkin import DEFAULT_QUICK_WORDS, QUICK_SPEECH


def pulse_notice(pulse):
    if pulse.get("support_reason") == "button":
        return "button"
    if pulse.get("support_reason") == "baseline" and pulse.get("state") == "streaming" and pulse.get("quality") == "stable":
        return "rehearsal" if pulse.get("simulated") else "pulse"
    return None


NOTICE_TEXT = {
    "sound": "The room got louder.",
    "pulse": "Your pulse changed.",
    "rehearsal": "The replayed pulse changed.",
    "button": "What would help?",
}


def pulse_input(pulse, enabled):
    if not enabled or not pulse or pulse.get("state") != "streaming":
        status = (pulse or {}).get("state", "unavailable") if enabled else "off"
        return {"source": "unavailable", "status": status, "bpm": None, "baseline_bpm": None}
    return {"source": "replay" if pulse.get("simulated") else "live",
            "status": "stale" if pulse.get("stale") else pulse["quality"],
            "bpm": pulse.get("pulse_bpm"), "baseline_bpm": pulse.get("baseline_bpm")}


def sense_diagnostics(decision, notice, pulse, *, enabled, context):
    """Describe the inputs and result used by the owner's check-in policy."""
    if decision:
        context = decision.get("activity", context)
    inputs = {
        "pulse": pulse_input(pulse, enabled),
        "sound": {"source": "unavailable", "status": "unavailable", "score": None, "delta_db": None, "baseline_dbfs": None},
        "motion": {"source": "unavailable", "status": "unavailable", "score": None, "mg": None},
        "activity": {"source": "manual" if context != "unknown" else "unavailable",
                     "status": "shared" if context != "unknown" else "unknown", "value": context},
    }
    words = DEFAULT_QUICK_WORDS
    action = "general" if notice else "waiting"
    model = "Pulse baseline gate" if enabled else "Manual check-in"
    reason = "Manual check-in is available."
    if notice == "button":
        reason = "The wearer requested a check-in."
    elif notice:
        reason = "A usable pulse estimate stayed above the resting baseline."
    elif enabled:
        reason = "Waiting for a sustained pulse rise above a usable resting baseline."

    if decision:
        if enabled and pulse and "pulse_input" in decision:
            inputs["pulse"] = decision["pulse_input"]
        model = "Decision tree trained on synthetic examples"
        action, words = decision["action"], decision["quick_words"]
        preset = decision.get("source") == "Synthetic replay"
        source = "replay" if preset else "live"
        sound_status = "preset" if preset else decision.get("status", "waiting")
        if sound_status == "live" and not decision.get("calibrated"):
            sound_status = "calibrating"
        inputs["sound"].update(source=source, status=sound_status, score=decision["sound"],
                               delta_db=decision.get("sound_delta_db"), baseline_dbfs=decision.get("baseline_dbfs"))
        motion_status = decision.get("motion_status") or ("fresh" if decision["movement"] is not None else "waiting")
        inputs["motion"].update(source=source, status="preset" if preset else motion_status, score=decision["movement"],
                                mg=decision.get("motion_mg"))
        if preset:
            inputs["activity"] = {"source": "replay", "status": "preset", "value": decision["scene"]}
        if notice == "sound" or (notice in ("rehearsal", "pulse") and action == "sound"):
            reason = "Higher room sound prompted a private offer of quieter words."
        elif notice in ("rehearsal", "pulse"):
            reason = "A sustained pulse rise prompted a general private check-in."
        elif notice == "button":
            reason = "The wearer requested a check-in."
        elif decision.get("draft_busy"):
            reason = "A private draft is open. Automatic check-ins are paused."
        elif sound_status == "paused":
            reason = "Automatic check-ins pause while the turtle handles audio."
        elif action == "waiting":
            reason = "The tree needs fresh movement and calibrated room sound."
        elif action == "none" and decision["profile"] == "play" and decision["playing"] and decision["pulse_raised"]:
            reason = "No automatic invitation during active play."
        elif action == "none":
            reason = "The decision tree did not recommend an automatic invitation."
        elif decision.get("dismissed"):
            reason = "The wearer dismissed this episode or its cooldown is still active."
        else:
            reason = "Waiting for the recommendation to persist."
    return {"model": model, "profile": decision.get("profile") if decision else None,
            "action": action, "offered": bool(notice), "reason": reason,
            "quick_words": [QUICK_SPEECH[key] for key in words], "inputs": inputs}


class TurtlePulseLink:
    def __init__(self, sessions, owner, pulse):
        self.sessions, self.owner, self.pulse = sessions, owner, pulse

    def feed_box(self, stream, port, tick, batch):
        def ingest():
            self.pulse.feed_box(stream, port, tick, batch)
            return True

        if not self.sessions.access_pulse(self.owner, ingest, allow_unclaimed=True):
            self.detach_box(stream)

    def detach_box(self, stream):
        self.pulse.detach_box(stream)


class CareBoxSession:
    def __init__(self, sessions, options, quick_phrases, *, pulse=None, clear_invitation=None):
        self.sessions = sessions
        self.actions = options["actions"]
        self.contexts = options.get("contexts", {})
        self.needs_by_phrase = {text: key for key, text in quick_phrases.items()}
        self.needs_by_phrase.update({text: key for key, text in QUICK_SPEECH.items() if key in quick_phrases})
        if "too_loud" in quick_phrases:
            self.needs_by_phrase.update({QUICK_SPEECH[key]: "too_loud" for key in ("quiet_place", "headphones")})
        self.pulse = pulse
        self.clear_invitation = clear_invitation

    def action(self, owner, action, *, text=None):
        if action == "send":
            if not isinstance(text, str) or not 0 < len(text.strip()) <= 160:
                raise ValueError("Use at most 160 characters for your message.")
            text = text.strip()
            need = self.needs_by_phrase.get(text, "other")
            state = self.sessions.update(owner, "share", text, care=True,
                                         details={"need": need, "preference": None})
        elif action in ("status", "sensing"):
            state = self.sessions.update(owner, "status", care=True, renew=False, renew_pulse=action == "sensing")
        else:
            raise ValueError("Unknown BOX-3 action.")
        response = state.get("response")
        context = state.get("context")
        incoming = (response["text"] or self.actions[response["action"]]) if response else ""
        return {"active": state["active"], "messages": [{"mine": False, "text": incoming}] if incoming else [],
                "context": context, "activity": self.contexts.get(context, {}).get("label") if context != "unknown" else None,
                "pulse_enabled": state.get("pulse_enabled", False),
                "feedback_id": response["id"] if response and not state.get("feedback") else ""}

    def pulse_link(self, owner):
        return TurtlePulseLink(self.sessions, owner, self.pulse) if self.pulse is not None else None

    def pulse_reading(self, owner):
        if self.pulse is None:
            return {}
        return self.sessions.access_pulse(owner, self.pulse.snapshot) or {}

    def publish_pulse_display(self, owner, publish):
        def publish_reading():
            publish(self.pulse.snapshot())
            return True

        if self.pulse is None or not self.sessions.access_pulse(owner, publish_reading, allow_unclaimed=True):
            publish({})

    def leave_feedback(self, owner, response_id, feedback):
        state = self.sessions.update(owner, "status", care=True, renew=False)
        message = state.get("message")
        return bool(message and self.sessions.leave_feedback(owner, message["id"], response_id, feedback))

    def dismiss_checkin(self, owner):
        return bool(self.clear_invitation and self.sessions.dismiss_pulse(owner, self.clear_invitation))
