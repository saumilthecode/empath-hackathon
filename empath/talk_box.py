from collections import deque
from functools import partial
import re
import secrets
from threading import Event, RLock, Thread
from time import monotonic

from care_box import NOTICE_TEXT, pulse_input, pulse_notice
from conversation import (TEXT_LIMIT, UNMATCHED_CLARIFICATION, assist, clear_reply, is_ambiguous_short_reply,
                          is_greeting, timing_is_open)
from listen_feedback import (DISPLAY_WORD_LIMIT, HISTORY_LIMIT, IRONIC_WORDING, STYLE_GUIDANCE, TONE_LABELS,
                             ListenSettings, display_word_count, request_feedback)
from turtle_checkin import DEFAULT_QUICK_WORDS, QUICK_SPEECH, PrivateCheckIn, live_checkin


LISTEN_REPLY_BUDGET_SECONDS = 9.5
ACOUSTIC_ENHANCED = "acoustic-enhanced"
CONTEXT_FIRST = "context-first"
LOSS_DISCLOSURE = re.compile(
    r"(?:my|our) (?:pet|dog|cat|bird|rabbit|hamster|fish|mum|mom|dad|mother|father|"
    r"grandma|grandpa|grandmother|grandfather|brother|sister|son|daughter|friend|partner|wife|husband)"
    r" (?:(?:just|recently) )?(?:died|passed away)"
    r"(?: (?:today|yesterday|last (?:night|week|month)|this (?:morning|afternoon|evening)))?[.!…]*",
    re.IGNORECASE,
)


def last_received(state):
    messages = state["messages"]
    for index in range(len(messages) - 1, -1, -1):
        if not messages[index]["mine"]:
            context = messages[index - 1]["text"] if index and messages[index - 1]["mine"] else ""
            return messages[index]["text"], context
    return "", ""


def describe_delivery(features):
    span = features.get("pitch_span")
    pace = features.get("words_per_second")
    cues = []
    if span is not None:
        cues.append(f"The estimated pitch range was about {span:g} semitones.")
    if pace:
        cues.append(f"Speech rate was about {pace:g} words per second.")
    silence = features.get("longest_pause_ms", 0)
    if silence >= 320:
        cues.append(f"There was a quiet gap of about {silence / 1000:.1f} seconds.")
    return " ".join(cues)


def listen_semantic_features(features, mode):
    return features if mode == ACOUSTIC_ENHANCED else {}


def is_printer_demo_reply(source, context):
    from cues import words

    prior = words(context)
    if "printer" not in prior or not set(prior).intersection(("crashed", "died", "failed", "jammed")):
        return False
    reply = " ".join(words(source)).removeprefix("oh ")
    return reply in ("that's wonderful", "thats wonderful", "that is wonderful")


def local_tone(source, context, features):
    from cues import NEGATIONS, literal_sentiment, words

    if clear_reply(source):
        return "straightforward", ""
    if is_greeting(source):
        return "warm", ""
    if is_ambiguous_short_reply(source):
        return "unclear", ""
    spoken_words = words(source)
    tokens = set(spoken_words)
    wording = " ".join(spoken_words)
    if IRONIC_WORDING.search(wording) and literal_sentiment(context) == "Negative":
        return "sarcastic", "The wording could be ironic after the problem they mentioned."
    if NEGATIONS.isdisjoint(tokens):
        if re.search(r"\b(?:right now|right away|immediately|urgent|hurry)\b", wording):
            return "urgent", "They bring up urgency or doing something straight away."
        if re.search(r"\b(?:just kidding|just joking|i'm kidding|i'm joking)\b", wording):
            return "playful", "They describe what they said as a joke."
        if re.search(r"\b(?:this is important|take this seriously)\b", wording):
            return "serious", "They say this deserves attention."
    sentiment = literal_sentiment(source)
    if sentiment == "Negative" and tokens.intersection(("again", "still", "twice")):
        return "frustrated", "They describe a problem that continued or happened again."
    if tokens.intersection(("thanks", "thank")) and NEGATIONS.isdisjoint(tokens):
        return "warm", "They use words of thanks."
    span = features.get("pitch_span")
    pace = features.get("words_per_second") or 0
    if sentiment == "Positive":
        negative_context = literal_sentiment(context) == "Negative"
        opening = re.match(r"^\s*(?:oh|ah|wow)\s*([!.]?)\s+", source, re.IGNORECASE)
        if opening and (opening[1] == "." or features.get("longest_pause_ms", 0) >= 350):
            return ("sarcastic" if negative_context else "measured"), ""
        if not negative_context:
            if opening and opening[1] == "!":
                return "surprised", ""
            if source.rstrip().endswith("!") or (span is not None and span >= 5):
                return "enthusiastic", ""
            if span is not None and span < 2.5 and 0 < pace <= 2.5:
                return "calm", ""
            return "warm", ""
    if span is not None:
        if span >= 5:
            return "animated", "The pitch varied across the clip."
        if span < 2.5 and 0 < pace <= 2.5:
            return "calm", "The delivery had even pitch and a steady pace."
    return "unclear", ""


def listen_review(result, features, context):
    from cues import literal_sentiment

    explanation = result["explanation"]
    question = result["draft"]
    if explanation != UNMATCHED_CLARIFICATION:
        return explanation, question
    if display_word_count(result["source"]) <= 5 and literal_sentiment(result["source"]) == "Positive":
        span, pace = features.get("pitch_span"), features.get("words_per_second")
        flat_and_slow = span is not None and span < 2.5 and pace is not None and pace <= 2.5
        different_context = bool(context) and literal_sentiment(context) == "Negative"
        if different_context:
            return "The words express approval. The previous turn mentioned a problem.", "Does that work for you?"
        if flat_and_slow:
            return "The words express approval. The delivery leaves the intent open.", ""
        return "The words express approval.", ""
    return "", ""


class TalkBox:
    """Attach a USB BOX-3 to one participant at a time."""

    def __init__(self, sessions, transcribe, phrases, *, transcript_limit=None, listen_settings=None,
                 listen_mode=ACOUSTIC_ENHANCED, printer_demo=False):
        self.sessions = sessions
        self.transcribe = transcribe
        self.phrases = phrases
        self.transcript_limit = transcript_limit
        self.lock = RLock()
        self.token = None
        self.bridge = None
        self.draft = None
        self.capture = None
        self.capture_revision = 0
        self.capture_id = 0
        self.connection_generation = None
        self.voice = None
        self.listen_defaults = listen_settings or ListenSettings()
        self.listen_settings = self.listen_defaults
        self.listen_mode = listen_mode
        self.printer_demo = printer_demo
        self.listen_preference = ""
        self.listen_history = deque(maxlen=HISTORY_LIMIT)
        self.listen_worker = None
        self.transcript_worker = None
        self.status = ""
        self.private_notice = ""
        self.notice_id = ""
        self.monitor_room = False
        self.room_requested = True
        self.room_renewal = 0
        self.room_checked = 0
        self.checkin = PrivateCheckIn()
        self.pulse_display = None
        self.live_decision = None
        self.live_notice = None
        self.quick_words = DEFAULT_QUICK_WORDS

    def connect(self, token, port, *, voice=None, preference=""):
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
                if not self.bridge.snapshot()["ready"]:
                    self.monitor_room = False
                self.bridge.start(port)
                self.voice = voice
                return
            pulse_link = self.sessions.pulse_link(token) if self.transcript_limit is not None else None
            bridge = BoxBridge(lambda event: self.event(bridge, token, event), pulse_reader=pulse_link)
            self.bridge, self.token = bridge, token
            self.status = "" if self.transcript_limit is not None else "Use the touchscreen to choose an action."
            self.private_notice = ""
            self.notice_id = ""
            self.monitor_room = False
            self.room_requested = True
            self.room_renewal = 0
            self.room_checked = 0
            self.checkin = PrivateCheckIn()
            self.pulse_display = None
            self.live_decision = self.live_notice = None
            self.quick_words = DEFAULT_QUICK_WORDS
            self.capture = None
            self.capture_revision = 0
            self.capture_id = 0
            self.connection_generation = None
            self.voice = voice
            self.listen_settings = self.listen_defaults
            self.listen_history.clear()
            self.listen_preference = preference
            try:
                bridge.start(port)
            except ValueError:
                self.bridge, self.token = None, None
                raise

    def configure_listen(self, token, *, preference=None, enabled=None, endpoint=None, model=None, api_key=""):
        with self.lock:
            if not self.bridge or self.token != token:
                raise ValueError("Connect the turtle before changing Listen feedback.")
            if preference is not None and (not isinstance(preference, str) or preference not in STYLE_GUIDANCE):
                raise ValueError("Choose a saved communication preference.")
            if enabled is not None:
                self.listen_settings = self.listen_settings.update(enabled=enabled, endpoint=endpoint,
                                                                  model=model, api_key=api_key)
            if preference is not None:
                self.listen_preference = preference

    def disconnect(self, token=None):
        with self.lock:
            if self.bridge is None or (token is not None and token != self.token):
                return
            bridge = self.bridge
            self.bridge, self.token, self.draft = None, None, None
            self.listen_settings = self.listen_defaults
            self.listen_history.clear()
            self.listen_preference = ""
            self.monitor_room = False
            bridge.send_state({"state": "idle"})
            bridge.stop()

    def snapshot(self, token, *, screen_view=None, screen_after=""):
        with self.lock:
            if not self.bridge or self.token != token:
                return {"attached": False, "ready": False}
            state = {"attached": True, **self.bridge.snapshot(), "status": self.status,
                     "draft": dict(self.draft) if self.draft else None, "capture": self.capture,
                     "room_enabled": self.monitor_room}
            if self.transcript_limit is not None:
                state["listen_settings"] = self.listen_settings.public()
                if screen_view is not None:
                    state["screen"] = self.bridge.screen(screen_view, screen_after)
            return state

    def set_room_monitor(self, token, enabled, *, recalibrate=False):
        with self.lock:
            if not self.bridge or self.token != token:
                raise ValueError("Pair the BOX-3 with this view first.")
            if enabled:
                hardware = self.bridge.snapshot()["hardware"]
                if not hardware.get("room_monitor") or not hardware.get("motion"):
                    raise ValueError("Connect a BOX-3 with the current turtle firmware.")
            if not self.bridge.set_room_monitor(enabled, reset=recalibrate) and enabled:
                raise ValueError("The BOX-3 disconnected. Reconnect and try again.")
            self.room_requested = enabled
            self.monitor_room = enabled
            self.room_renewal = monotonic()
            if not enabled or recalibrate:
                self.checkin.observe("waiting")
                self.live_decision = self.live_notice = None
                state = self.sessions.action(token, "status")
                self._set_private_notice(state, "", DEFAULT_QUICK_WORDS)

    def live_status(self, token):
        with self.lock:
            if not self.bridge or self.token != token:
                return None
            return self.live_decision, self.live_notice

    def update_turtle(self):
        with self.lock:
            now = monotonic()
            if self.transcript_limit is None or not self.bridge or now - self.room_checked < 0.25:
                return
            self.room_checked = now
            sensors = self.bridge.snapshot()
            if not sensors["ready"]:
                if self.connection_generation is not None or self.monitor_room:
                    self._clear_turtle_transport()
                    self.monitor_room = False
                return
            if sensors.get("hardware", {}).get("pulse"):
                self.sessions.publish_pulse_display(self.token, self._publish_pulse_display)
            if self.monitor_room and now - self.room_renewal >= 1:
                self.bridge.set_room_monitor(True)
                self.room_renewal = now
            state = self.sessions.action(self.token, "sensing")
            if not state["active"]:
                return
            pulse = self.sessions.pulse_reading(self.token)
            pulse_event = pulse_notice(pulse, absolute=True)
            pulse_signal = pulse_input(pulse, state["pulse_enabled"])
            context = state["context"]
            room = sensors["room"] or {"sound_dbfs": None, "sound_delta_db": None, "calibrated": False, "status": "waiting"}
            pulse_only = room["status"] != "paused" and pulse_signal["status"] == "stable"
            decision = live_checkin(raised=pulse_event == "pulse", motion_mg=sensors["motion_mg"],
                                    room=room, playing=context == "play", noisy=context == "noisy",
                                    allow_pulse_only=pulse_only)
            # A saved Listen review can be revisited. An unshared expressive draft still belongs to its author.
            draft_busy = bool(self.draft and not self.draft.get("listen"))
            measured_at = now if decision["action"] == "general" else room.get("observed_at")
            invitation = self.checkin.observe("waiting" if draft_busy else decision["action"], now, measured_at=measured_at)
            self.live_decision = {**decision, "pulse_bpm": pulse.get("pulse_bpm"),
                                  "pulse_baseline": pulse.get("baseline_bpm"),
                                  "pulse_input": pulse_signal,
                                  "activity": context,
                                  "motion_status": sensors.get("motion_status"),
                                  "draft_busy": draft_busy,
                                  "dismissed": self.checkin.dismissed or now < self.checkin.cooldown_until}
            if invitation == "sound":
                self.live_notice = "sound"
            elif invitation == "general" and pulse_event == "pulse":
                self.live_notice = pulse_event
            else:
                self.live_notice = None
            self._set_private_notice(state, NOTICE_TEXT.get(self.live_notice, ""), decision["quick_words"])

    def _clear_turtle_transport(self):
        self.draft = self.capture = None
        self.capture_id = 0
        self.private_notice = self.notice_id = ""
        self.status = ""
        self.quick_words = DEFAULT_QUICK_WORDS
        self.checkin.observe("waiting", monotonic())
        self.pulse_display = None
        self.live_decision = self.live_notice = None

    def _publish_pulse_display(self, reading):
        source, status, bpm, baseline = "", "Waiting for pulse samples", 0, 0
        if reading.get("state") == "streaming":
            source = "Live heartrate"
            if reading.get("quality") == "stable":
                bpm = reading.get("pulse_bpm") or 0
            baseline = reading.get("baseline_bpm") or 0
            if bpm:
                status = "Steady reading"
            elif reading.get("quality") == "adjust":
                status = "Adjust fingertip contact"
            elif reading.get("samples"):
                status = "Hold a fingertip still"
        packet = {"state": "pulse_status", "source": source, "status": status, "bpm": bpm, "baseline_bpm": baseline}
        if packet != self.pulse_display and self.bridge.send_state(packet):
            self.pulse_display = packet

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

    def set_private_notice(self, token, notice, words=DEFAULT_QUICK_WORDS):
        with self.lock:
            if self.bridge and self.token == token and not self.monitor_room:
                self._set_private_notice(self.sessions.action(token, "status"), notice, words)

    def _set_private_notice(self, state, notice, words):
        if not state["active"] or (notice == self.private_notice and words == self.quick_words):
            return
        if not notice:
            self.notice_id = ""
        elif not self.private_notice:
            self.notice_id = secrets.token_hex(12)
        self.private_notice, self.quick_words = notice, words
        self.publish(state)

    def dismiss_checkin(self, token):
        with self.lock:
            if not self.bridge or self.token != token or not self.notice_id:
                return False
            self.checkin.dismiss()
            self.live_notice = None
            self.sessions.dismiss_checkin(token)
            self.status = "Check-in dismissed."
            self._set_private_notice(self.sessions.action(token, "status"), "", self.quick_words)
            return True

    def publish(self, state):
        incoming, _ = last_received(state)
        draft = self.draft or {}
        self.bridge.send_state({"state": "ready", "incoming": incoming, "draft": draft.get("text", ""),
                                "draft_id": draft.get("id", ""), "transcript": draft.get("source", ""),
                                "explanation": draft.get("explanation", ""), "recorded": draft.get("recorded", False),
                                "listen_feedback": draft.get("feedback", ""),
                                "listen_tone": draft.get("tone_label", ""),
                                "draft_capture_id": draft.get("capture_id", 0),
                                "feedback_source": draft.get("feedback_source", ""),
                                "listen_review": draft.get("listen", False),
                                "care_mode": self.transcript_limit is not None,
                                "checkin_id": self.notice_id,
                                "checkin_text": self.private_notice,
                                "quick_words": self.quick_words if self.transcript_limit is not None else (),
                                "feedback_id": state.get("feedback_id", ""),
                                "status": self.private_notice if not draft and self.private_notice else self.status,
                                "capture_revision": self.capture_revision,
                                "capture_id": self.capture_id})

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
        cancelled = event.get("cancelled")
        capture_id = event.get("capture_id", 0)
        listen = action == "audio" and event.get("mode") == "clarify" and self.transcript_limit is not None
        deadline = monotonic() + LISTEN_REPLY_BUDGET_SECONDS
        with self.lock:
            if not self.capture_current(bridge, cancelled):
                return
            state = self.sessions.action(token, "status")
            if not state["active"]:
                self.disconnect(token)
                return
            incoming, context = last_received(state)
            if action == "audio_cancel":
                if capture_id and self.capture_id == capture_id:
                    self.capture = None
                    self.capture_id = 0
                    if self.draft and self.draft.get("capture_id") == capture_id:
                        if self.draft["listen"] and self.listen_history and self.listen_history[-1] == self.draft["source"]:
                            self.listen_history.pop()
                        self.draft = None
                    self.status = "Clip canceled."
                    self.publish(state)
                return
            if self.transcript_limit is not None and action == "care_dismiss":
                if not (event["checkin_id"] == self.notice_id and self.dismiss_checkin(token)):
                    self.publish(state)
                return
            if self.transcript_limit is not None and action == "care_feedback":
                if state.get("feedback_id") == event["response_id"] and self.sessions.leave_feedback(
                    token, event["response_id"], event["feedback"],
                ):
                    self.status = "Feedback shared with caregiver."
                    state = self.sessions.action(token, "status")
                self.publish(state)
                return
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
                if action == "ready" and self.transcript_limit is not None:
                    hardware_state = bridge.snapshot()
                    if not self.capture_current(bridge):
                        return
                    generation = hardware_state.get("connection_generation")
                    if generation is not None and generation != self.connection_generation:
                        if self.connection_generation is not None:
                            self._clear_turtle_transport()
                            bridge.send_state({"state": "idle"})
                        self.connection_generation = generation
                self.publish(state)
                if action == "ready" and self.transcript_limit is not None and self.room_requested:
                    hardware = hardware_state["hardware"]
                    if hardware.get("quick_words") and hardware.get("room_monitor") and hardware.get("motion"):
                        self.monitor_room = bridge.set_room_monitor(True)
                        self.room_renewal = monotonic()
                return
            if action == "phrase" and event.get("key") in self.phrases:
                text = self.phrases[event["key"]]
                self.finish_draft(bridge, token, text, text, "Review the draft before sharing.")
                return
            speech = incoming if event.get("target") == "incoming" else (self.draft or {}).get("text")
            if action == "quick_speak" and self.transcript_limit is not None:
                speech = QUICK_SPEECH.get(event["key"])
                if not speech:
                    return
                if not self.dismiss_checkin(token) and self.checkin.candidate in ("sound", "general"):
                    self.checkin.dismiss()
                self.finish_draft(bridge, token, speech, speech, "Say it again or share it.")
            elif event.get("target") is None and not speech:
                speech = incoming
            prior = self.listen_history[-1] if self.listen_history else incoming
            voice = self.voice
        signal = None
        try:
            if action in ("hear", "quick_speak") and speech:
                from box3 import synthesize_pcm, synthesize_quick_pcm

                pcm = (synthesize_quick_pcm if action == "quick_speak" else synthesize_pcm)(speech, voice=voice)
                with self.lock:
                    still_attached = self.capture_current(bridge) and self.sessions.action(token, "status")["active"]
                if still_attached and not bridge.send_audio(pcm):
                    raise ValueError("Audio did not reach the BOX-3. Try Hear aloud again.")
                return
            if action == "audio":
                transcribe = partial(self.transcribe, event["pcm"])
                processed = self._listen_job(bridge, cancelled, deadline, "transcript_worker", transcribe)
                if processed is None:
                    raise ValueError("Speech recognition is busy or took too long. Try again or type on the Mac.")
                source, signal = processed
                with self.lock:
                    if not self.capture_current(bridge, cancelled):
                        return
                if not source:
                    if signal.get("reason") == "low activity":
                        raise ValueError("Clip too quiet. Speak near the BOX-3 or type on the Mac.")
                    if signal.get("reason") == "clip length":
                        raise ValueError("Clip too short or incomplete. Record again or type on the Mac.")
                    raise ValueError("No words recognized. Try again or type on the Mac.")
                mode = "clarify" if event["mode"] == "clarify" else "express"
                context = prior[:TEXT_LIMIT] if mode == "clarify" else ""
                if mode == "express" and self.transcript_limit is not None:
                    text = source.strip()
                    if len(text) > self.transcript_limit:
                        self.finish_draft(bridge, token, "", text, "Record a shorter clip to share.", captured=True,
                                          capture_id=capture_id, signal=signal, cancelled=cancelled)
                    else:
                        self.finish_draft(bridge, token, text, text, "Review the draft before sharing.", captured=True,
                                          capture_id=capture_id, signal=signal, cancelled=cancelled)
                    return
            elif action == "clarify" and incoming:
                source, mode = incoming, "clarify"
            else:
                return
            result = assist(mode, source[:TEXT_LIMIT], context)
            draft = result["draft"]
            explanation = result["explanation"]
            if listen:
                self.finish_listen(bridge, token, source, result, signal, context, capture_id, cancelled, deadline)
                return
            if len(draft) > TEXT_LIMIT:
                draft = result["source"] if mode == "express" else ""
            status = "Review the draft before sharing." if draft else "Read the words on your screen."
            self.finish_draft(bridge, token, draft, result["source"], status, explanation=explanation,
                              captured=action == "audio", expected=(incoming, context) if action == "clarify" else None,
                              capture_id=capture_id, signal=signal if action == "audio" else None, cancelled=cancelled)
        except (OSError, RuntimeError, ValueError) as error:
            message = str(error) if isinstance(error, ValueError) else "Audio unavailable. Try again or type on the Mac."
            if action == "audio":
                self.finish_draft(bridge, token, "", "", message, captured=True, capture_id=capture_id,
                                  feedback=message if listen else "", feedback_source="local" if listen else "",
                                  signal=signal, cancelled=cancelled)
                return
            with self.lock:
                if self.capture_current(bridge, cancelled):
                    self.status = message
                    self.sync()

    def capture_current(self, bridge, cancelled=None):
        return (self.bridge is bridge and (cancelled is None or not cancelled.is_set())
                and bridge.is_current_event())

    def _listen_job(self, bridge, cancelled, deadline, worker_slot, work):
        completed = Event()
        result = failure = None

        def run():
            nonlocal result, failure
            try:
                result = work()
            except Exception as error:
                failure = error
            finally:
                completed.set()

        with self.lock:
            worker = getattr(self, worker_slot)
            if (not self.capture_current(bridge, cancelled) or monotonic() >= deadline
                    or (worker and worker.is_alive())):
                return None
            worker = Thread(target=run, daemon=True, name=f"empath-{worker_slot}")
            setattr(self, worker_slot, worker)
            worker.start()
        # The serial dispatcher can process the next tap promptly after cancellation or deadline.
        while self.capture_current(bridge, cancelled):
            remaining = deadline - monotonic()
            if remaining <= 0:
                break
            if completed.wait(timeout=min(0.05, remaining)) and monotonic() <= deadline:
                if failure is not None:
                    raise failure
                return result
        return None

    def finish_listen(self, bridge, token, transcript, result, signal, context, capture_id, cancelled, deadline):
        with self.lock:
            if not self.capture_current(bridge, cancelled):
                return
            state = self.sessions.action(token, "status")
            if not state["active"]:
                return
            settings = self.listen_settings
            preference = self.listen_preference
            # Keep direct answers private without making older context look newer.
            history = tuple("" if clear_reply(turn) else turn for turn in self.listen_history)
        source = result["source"]
        features = signal.get("delivery", {})
        semantic_features = listen_semantic_features(features, self.listen_mode)
        delivery = describe_delivery(features)
        feedback_source = "local"
        direct_reply = clear_reply(source)
        printer_demo = self.printer_demo and is_printer_demo_reply(source, context)
        loss_disclosure = LOSS_DISCLOSURE.fullmatch(" ".join(source.split()))
        if printer_demo:
            feedback_source = "scripted"
            feedback = "“Wonderful” sounds like praise. After a setback, it can express frustration or disbelief."
            question, tone = "Did the assignment go through?", "sarcastic"
        elif loss_disclosure:
            feedback = "They’re sharing sad news. You could say, “I’m sorry for your loss.”"
            question, tone = "", "serious"
        else:
            feedback, question = listen_review(result, semantic_features, context)
            tone, clue = local_tone(source, context, semantic_features)
            if features and self.listen_mode == CONTEXT_FIRST:
                tone, _ = local_tone(source, context, features)
            if clue:
                detailed = f"{feedback} {clue}".strip()
                if display_word_count(TONE_LABELS[tone], detailed, question) <= DISPLAY_WORD_LIMIT:
                    feedback = detailed
        if display_word_count(question) > 12:
            question = ""
        if display_word_count(TONE_LABELS[tone], feedback, question) > DISPLAY_WORD_LIMIT:
            feedback = ""
        use_ai = settings.enabled and not (printer_demo or loss_disclosure or direct_reply or is_greeting(source)
                                           or is_ambiguous_short_reply(source))
        suggestion = None
        if use_ai:
            reply, _ = last_received(state)
            feedback_request = partial(request_feedback, settings, transcript=source, features=semantic_features,
                                       history=history, reply=reply, activity=state.get("activity"), preference=preference)
            suggestion = self._listen_job(bridge, cancelled, deadline, "listen_worker", feedback_request)
        with self.lock:
            if not self.capture_current(bridge, cancelled):
                return
            if use_ai and settings is self.listen_settings and preference == self.listen_preference:
                if suggestion:
                    feedback, suggested_question, suggested_tone = suggestion
                    if suggested_tone != "unclear":
                        tone = suggested_tone
                    keep_timing_question = (not suggested_question and question == result["draft"] and question
                                            and timing_is_open(source, feedback)
                                            and display_word_count(TONE_LABELS[tone], feedback, question) <= DISPLAY_WORD_LIMIT)
                    question = question if keep_timing_question else suggested_question
                    feedback_source = "ai"
                else:
                    feedback_source = "fallback"
            self.finish_draft(bridge, token, question, transcript, "Read the words on your screen.", captured=True,
                              explanation=delivery, feedback=feedback, feedback_source=feedback_source, tone=tone,
                              capture_id=capture_id, signal=signal, cancelled=cancelled)

    def finish_draft(self, bridge, token, text, source, status, *, explanation="", captured=False, expected=None,
                     feedback="", feedback_source="", tone="", capture_id=0, signal=None, cancelled=None):
        with self.lock:
            if not self.capture_current(bridge, cancelled):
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
                self.capture_id, self.capture = capture_id, signal
            if feedback_source and source:
                self.listen_history.append(source)
            self.draft = {"text": text, "source": source, "id": secrets.token_hex(12),
                          "explanation": explanation, "recorded": captured, "capture_id": capture_id,
                          "listen": bool(feedback_source),
                          "feedback": feedback, "feedback_source": feedback_source}
            if captured and source:
                if not tone:
                    tone, _ = local_tone(source, "", (signal or {}).get("delivery", {}))
                self.draft.update(tone=tone, tone_label=TONE_LABELS[tone])
            self.publish(state)
