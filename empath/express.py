from datetime import datetime, timezone
import secrets
import threading
import time

from turtle_checkin import PrivateCheckIn


SESSION_SECONDS = 30 * 60
SENDER_LEASE_SECONDS = 75


class ExpressSessions:
    """In-memory partner displays with separate read and control capabilities."""

    def __init__(self):
        self.lock = threading.Lock()
        self.sessions = {}
        self.owners = {}
        self.pulse_owner = None
        self.pulse_lease = 0
        self._reset_pulse = None

    def prune(self):
        now = time.monotonic()
        expired = []
        for token, entry in self.sessions.items():
            if entry["expires"] <= now:
                expired.append(token)
            elif entry["message"] and entry["lease"] <= now:
                entry.update(message=None, response=None, feedback=None)
        for token in expired:
            self.remove(token)
        if self.pulse_lease <= now:
            self._release_pulse()

    def create(self, *, care=False):
        with self.lock:
            self.prune()
            if len(self.sessions) >= 40:
                raise ValueError("Too many open partner views. Close one and try again.")
            owner = secrets.token_hex(24)
            viewer = secrets.token_hex(24)
            self.sessions[viewer] = {"owner": owner, "message": None, "response": None,
                                     "expires": time.monotonic() + SESSION_SECONDS, "lease": 0,
                                     "care": care, "context": "unknown",
                                     "caregiver_observation": "", "sense_scene": "", "feedback": None}
            self.owners[owner] = viewer
            return {"owner": owner, "viewer": viewer}

    def remove(self, viewer):
        entry = self.sessions.pop(viewer)
        del self.owners[entry["owner"]]
        if self.pulse_owner == entry["owner"]:
            self._release_pulse()

    def _release_pulse(self):
        if self._reset_pulse is not None:
            self._reset_pulse()
        self.pulse_owner, self.pulse_lease, self._reset_pulse = None, 0, None

    def state(self, entry, care, *, caregiver=False):
        if entry is None:
            return {"active": False, "message": None, "response": None}
        state = {"active": True, "message": entry["message"], "response": entry["response"]}
        if care:
            state.update(context=entry["context"], feedback=entry["feedback"])
            if caregiver:
                state["caregiver_observation"] = entry["caregiver_observation"]
        return state

    def update(self, owner, action, text=None, guidance=None, *, care=False, details=None,
               read_notice=None, include_observation=False, renew=True, renew_pulse=False):
        with self.lock:
            self.prune()
            viewer = self.owners.get(owner)
            entry = self.sessions.get(viewer)
            if entry is None or entry["care"] != care:
                return {"active": False, "message": None}
            if action == "close":
                self.remove(viewer)
                return {"active": False, "message": None}
            pulse_enabled = care and self.pulse_owner == owner
            notice = read_notice() if pulse_enabled and read_notice else None
            if action == "share":
                contents = {"text": text, "guidance": guidance, **(details or {})}
                if care:
                    contents["observation"] = notice if include_observation and notice in ("pulse", "rehearsal") else None
                current = entry["message"]
                if not care or current is None or any(current.get(key) != value for key, value in contents.items()):
                    entry["message"] = {"id": secrets.token_hex(12),
                                        "shared_at": datetime.now(timezone.utc).isoformat(), **contents}
                    entry.update(response=None, feedback=None)
            elif action == "clear":
                entry.update(message=None, response=None, feedback=None)
            if renew and entry["message"]:
                entry["lease"] = time.monotonic() + SENDER_LEASE_SECONDS
            result = self.state(entry, care)
            if care:
                result.update(pulse_enabled=pulse_enabled, pulse_notice=notice, sense_scene=entry["sense_scene"])
                if (renew or renew_pulse) and pulse_enabled:
                    self.pulse_lease = time.monotonic() + SENDER_LEASE_SECONDS
            return result

    def view(self, viewer, *, care=False):
        with self.lock:
            self.prune()
            entry = self.sessions.get(viewer)
            return self.state(entry if entry and entry["care"] == care else None, care, caregiver=care)

    def respond(self, viewer, message_id, response, *, care=False, text=None):
        with self.lock:
            self.prune()
            entry = self.sessions.get(viewer)
            if entry is None or entry["care"] != care or not entry["message"] or entry["message"]["id"] != message_id:
                return False
            current = entry["response"]
            if care:
                if not current or (current["action"], current["text"]) != (response, text):
                    entry["response"] = {"id": secrets.token_hex(12), "action": response, "text": text}
                    entry["feedback"] = None
            else:
                entry["response"] = response
            return True

    def set_context(self, viewer, context, observation=None):
        with self.lock:
            self.prune()
            entry = self.sessions.get(viewer)
            if entry is None or not entry["care"]:
                return False
            if observation is not None:
                entry["caregiver_observation"] = observation
            elif entry["context"] != context:
                entry["caregiver_observation"] = ""
            entry["context"] = context
            return True

    def leave_feedback(self, owner, message_id, response_id, feedback):
        with self.lock:
            self.prune()
            entry = self.sessions.get(self.owners.get(owner))
            if (entry is None or not entry["care"] or not entry["message"] or entry["message"]["id"] != message_id
                    or not entry["response"] or entry["response"]["id"] != response_id):
                return False
            entry["feedback"] = feedback
            return True

    def set_sense_scene(self, owner, scene):
        with self.lock:
            self.prune()
            entry = self.sessions.get(self.owners.get(owner))
            if not entry or not entry["care"]:
                return False
            entry["sense_scene"] = scene
            if not scene:
                entry.pop("replay_gate", None)
            return True

    def replay_invitation(self, owner, scene, action):
        with self.lock:
            self.prune()
            entry = self.sessions.get(self.owners.get(owner))
            if not entry or not scene or entry["sense_scene"] != scene:
                return None, False
            if "replay_gate" not in entry:
                entry["replay_gate"] = PrivateCheckIn()
            gate = entry["replay_gate"]
            now = time.monotonic()
            return gate.observe(action, now), gate.dismissed or now < gate.cooldown_until

    def attach_pulse(self, owner, enabled, reset_calibration):
        with self.lock:
            self.prune()
            entry = self.sessions.get(self.owners.get(owner))
            if entry is None or not entry["care"]:
                return False
            if enabled:
                if self.pulse_owner not in (None, owner):
                    raise ValueError("Pulse check-ins are already enabled on another communication screen.")
                if self.pulse_owner != owner:
                    reset_calibration()
                    self._reset_pulse = reset_calibration
                self.pulse_owner = owner
                self.pulse_lease = time.monotonic() + SENDER_LEASE_SECONDS
            elif self.pulse_owner == owner:
                self._release_pulse()
            return True

    def access_pulse(self, owner, operation, *, allow_unclaimed=False):
        """Keep authorization and the shared sensor operation in one lease interval."""
        with self.lock:
            self.prune()
            if owner is not None:
                entry = self.sessions.get(self.owners.get(owner))
                if entry is None or not entry["care"]:
                    return None
            if self.pulse_owner is None:
                return operation() if allow_unclaimed else None
            return operation() if self.pulse_owner == owner else None

    def dismiss_pulse(self, owner, clear_invitation):
        with self.lock:
            self.prune()
            entry = self.sessions.get(self.owners.get(owner))
            gate = entry and entry.get("replay_gate")
            if gate:
                gate.dismiss()
            if self.pulse_owner == owner:
                clear_invitation()
                return True
            return bool(gate)

