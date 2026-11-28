"""Connect the BOX-3's existing review and share controls to EMexpress."""

from turtle_checkin import QUICK_SPEECH


def pulse_notice(pulse):
    if pulse.get("support_reason") == "button":
        return "button"
    if pulse.get("support_reason") == "baseline":
        return "rehearsal" if pulse.get("simulated") else "pulse"
    return None


NOTICE_TEXT = {
    "sound": "The room got louder.",
    "pulse": "Your pulse changed.",
    "rehearsal": "The replayed pulse changed.",
    "button": "What would help?",
}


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
