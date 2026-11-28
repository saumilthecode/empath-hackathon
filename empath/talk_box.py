import secrets
from threading import RLock

from conversation import assist
from talk_sessions import MESSAGE_LIMIT


def last_received(state):
    messages = state["messages"]
    for index in range(len(messages) - 1, -1, -1):
        if not messages[index]["mine"]:
            context = messages[index - 1]["text"] if index and messages[index - 1]["mine"] else ""
            return messages[index]["text"], context
    return "", ""


class TalkBox:
    """Attach a USB BOX-3 to one participant at a time."""

    def __init__(self, sessions, transcribe, phrases):
        self.sessions = sessions
        self.transcribe = transcribe
        self.phrases = phrases
        self.lock = RLock()
        self.token = None
        self.bridge = None
        self.draft = None
        self.capture = None
        self.capture_revision = 0
        self.voice = None
        self.status = ""

    def connect(self, token, port, *, voice=None):
        try:
            from box3 import BoxBridge
        except ImportError as error:
            raise ValueError("Install the EMpath requirements to use USB audio.") from error
        with self.lock:
            if not self.sessions.action(token, "status")["active"]:
                raise ValueError("Open an active conversation first.")
            if self.bridge and self.token != token:
                raise ValueError("The BOX-3 is paired to the other conversation view.")
            if self.bridge:
                self.bridge.start(port)
                self.voice = voice
                return
            bridge = BoxBridge(lambda event: self.event(bridge, token, event))
            self.bridge, self.token = bridge, token
            self.status = "Use the touchscreen to choose an action."
            self.capture = None
            self.capture_revision = 0
            self.voice = voice
            try:
                bridge.start(port)
            except ValueError:
                self.bridge, self.token = None, None
                raise

    def set_voice(self, token, voice):
        with self.lock:
            if not self.bridge or self.token != token:
                raise ValueError("Pair the BOX-3 with this view first.")
            self.voice = voice

    def disconnect(self, token=None):
        with self.lock:
            if self.bridge is None or (token is not None and token != self.token):
                return
            bridge = self.bridge
            self.bridge, self.token, self.draft = None, None, None
            bridge.send_state({"state": "idle"})
            bridge.stop()

    def snapshot(self, token):
        with self.lock:
            if not self.bridge or self.token != token:
                return {"attached": False, "ready": False}
            return {"attached": True, **self.bridge.snapshot(), "status": self.status,
                    "draft": dict(self.draft) if self.draft else None, "capture": self.capture}

    def sync(self):
        with self.lock:
            if not self.bridge:
                return
            state = self.sessions.action(self.token, "status")
            if state["active"]:
                self.publish(state)
                return
        self.disconnect()

    def expire(self):
        with self.lock:
            if self.bridge and not self.sessions.action(self.token, "status")["active"]:
                self.disconnect(self.token)

    def publish(self, state):
        incoming, _ = last_received(state)
        draft = self.draft or {}
        self.bridge.send_state({"state": "ready", "incoming": incoming, "draft": draft.get("text", ""),
                                "draft_id": draft.get("id", ""), "transcript": draft.get("source", ""),
                                "explanation": draft.get("explanation", ""), "recorded": draft.get("recorded", False),
                                "status": self.status, "capture_revision": self.capture_revision})

    def share_draft(self, token, draft_id, text):
        with self.lock:
            if self.token != token or not self.draft or self.draft["id"] != draft_id or not self.draft["text"]:
                raise ValueError("That BOX-3 draft changed. Review the current draft again.")
            state = self.sessions.action(token, "send", text=text)
            if state["active"]:
                self.draft, self.status = None, "Shared with the other person."
            return state

    def discard_draft(self, token, draft_id):
        with self.lock:
            if self.token != token or not self.draft or self.draft["id"] != draft_id:
                return
            self.draft, self.status = None, "Review cleared."
            self.sync()

    def event(self, bridge, token, event):
        action = event["event"]
        with self.lock:
            if self.bridge is not bridge:
                return
            state = self.sessions.action(token, "status")
            if not state["active"]:
                self.disconnect(token)
                return
            incoming, context = last_received(state)
            if action in ("share", "discard"):
                if not self.draft or self.draft["id"] != event.get("draft_id"):
                    self.status = "Review the current draft first."
                elif action == "discard":
                    self.discard_draft(token, event["draft_id"])
                    return
                elif self.draft["text"]:
                    try:
                        state = self.share_draft(token, event["draft_id"], self.draft["text"])
                    except ValueError as error:
                        self.status = str(error)
                    if not state["active"]:
                        self.disconnect(token)
                        return
                else:
                    self.status = "Read the words on your screen."
                self.publish(state)
                return
            if action in ("ready", "record"):
                self.publish(state)
                return
            if action == "phrase" and event.get("key") in self.phrases:
                text = self.phrases[event["key"]]
                self.finish_draft(bridge, token, text, text, "Review the draft before sharing.")
                return
            speech = incoming if event.get("target") == "incoming" else (self.draft or {}).get("text")
            voice = self.voice
            if event.get("target") is None and not speech:
                speech = incoming
        try:
            if action == "hear" and speech:
                from box3 import synthesize_pcm

                pcm = synthesize_pcm(speech, voice=voice)
                with self.lock:
                    still_attached = self.bridge is bridge and self.sessions.action(token, "status")["active"]
                if still_attached and not bridge.send_audio(pcm):
                    raise ValueError("Audio did not reach the BOX-3. Try Hear aloud again.")
                return
            if action == "audio":
                source, signal = self.transcribe(event["pcm"])
                with self.lock:
                    if self.bridge is not bridge:
                        return
                    self.capture = signal
                if not source:
                    if signal.get("reason") == "low activity":
                        raise ValueError("Clip too quiet. Speak near the BOX-3 or type on the Mac.")
                    raise ValueError("No words recognized. Try again or type on the Mac.")
                mode = "clarify" if event["mode"] == "clarify" else "express"
                context = ""
            elif action == "clarify" and incoming:
                source, mode = incoming, "clarify"
            else:
                return
            result = assist(mode, source[:MESSAGE_LIMIT], context)
            draft = result["draft"]
            if len(draft) > MESSAGE_LIMIT:
                draft = result["source"] if mode == "express" else ""
            status = "Review the draft before sharing." if draft else "Read the words on your screen."
            self.finish_draft(bridge, token, draft, result["source"], status, explanation=result["explanation"],
                              captured=action == "audio", expected=(incoming, context) if action == "clarify" else None)
        except (OSError, RuntimeError, ValueError) as error:
            message = str(error) if isinstance(error, ValueError) else "Audio unavailable. Try again or type on the Mac."
            with self.lock:
                if self.bridge is bridge:
                    self.status = message
                    if action == "audio":
                        self.capture_revision += 1
                    self.sync()

    def finish_draft(self, bridge, token, text, source, status, *, explanation="", captured=False, expected=None):
        with self.lock:
            if self.bridge is not bridge:
                return
            state = self.sessions.action(token, "status")
            if not state["active"]:
                return
            if expected is not None and last_received(state) != expected:
                self.status = "New message. Choose Clarify again."
                self.publish(state)
                return
            self.status = status
            if captured:
                self.capture_revision += 1
            self.draft = {"text": text, "source": source, "id": secrets.token_hex(12),
                          "explanation": explanation, "recorded": captured}
            self.publish(state)
