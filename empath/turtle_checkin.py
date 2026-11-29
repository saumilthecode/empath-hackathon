"""Private check-ins from current turtle readings."""

from collections import deque
from statistics import median
from time import monotonic


QUICK_SPEECH = {
    "too_loud": "It's too loud for me.",
    "break": "I need a break.",
    "space": "I need some space.",
    "help": "I need help.",
    "home": "I want to go home.",
    "water": "I'd like some water.",
    "cant_talk": "I can't talk right now.",
    "okay": "I'm okay.",
    "quiet_place": "Can we go somewhere quiet?",
    "headphones": "Can I have my headphones?",
    "more_time": "I need more time.",
}
DEFAULT_QUICK_WORDS = ("too_loud", "break", "space", "help")
QUICK_WORDS = {
    "sound": ("too_loud", "break", "quiet_place", "headphones"),
    "noisy_activity": ("too_loud", "break", "quiet_place", "headphones"),
    "general": ("break", "space", "water", "okay"),
    "play": ("water", "break", "help", "okay"),
}
# These are the existing prototype thresholds expressed in device units.
SOUND_RISE_DB = 6.5
PULSE_SOUND_RISE_DB = 5.3
ACTIVE_MOTION_MG = 14
PULSE_CHECKIN_BPM = 95
MAX_ROOM_GAP_SECONDS = 1.0


class RoomSound:
    """Measure relative sound against the first five valid quiet-room windows."""

    def __init__(self):
        self.baseline_samples = []
        self.baseline = None
        self.recent = deque(maxlen=3)

    def record(self, dbfs):
        if dbfs is None:
            self.recent.clear()
            if self.baseline is None:
                self.baseline_samples.clear()
            return
        if self.baseline is None:
            self.baseline_samples.append(dbfs)
            if len(self.baseline_samples) == 5:
                self.baseline = median(self.baseline_samples)
        self.recent.append(dbfs)

    def snapshot(self):
        current = self.recent[-1] if self.recent else None
        increase = None
        if self.recent and self.baseline is not None:
            increase = round(median(self.recent) - self.baseline, 1)
        return {"sound_dbfs": current, "sound_delta_db": increase,
                "calibrated": self.baseline is not None, "baseline_dbfs": self.baseline}


def live_checkin(*, raised, motion_mg, room, playing, noisy=False, allow_pulse_only=False):
    increase = room.get("sound_delta_db") if room.get("calibrated") and room.get("status") == "live" else None
    profile = None
    if motion_mg is not None and increase is not None:
        active = motion_mg >= ACTIVE_MOTION_MG
        if increase >= SOUND_RISE_DB:
            profile = "sound"
        elif raised:
            if active and playing:
                profile = "play"
            elif not active and increase >= PULSE_SOUND_RISE_DB:
                profile = "sound"
            else:
                profile = "general"
        elif playing and (not noisy or active):
            profile = "play"
        else:
            profile = "noisy_activity" if noisy else "none"
    if profile is None and allow_pulse_only:
        profile = "none"
        if raised:
            profile = "play" if playing and motion_mg is not None and motion_mg >= ACTIVE_MOTION_MG else "general"
    action = "waiting" if profile is None else profile if profile in ("sound", "general") else "none"
    return {**room, "action": action, "profile": profile, "pulse_raised": raised, "playing": bool(playing),
            "quick_words": QUICK_WORDS.get(profile, DEFAULT_QUICK_WORDS), "motion_mg": motion_mg}


class PrivateCheckIn:
    """Require a sustained cue, then offer at most one invitation per episode."""

    def __init__(self):
        self.current = None
        self.candidate = None
        self.since = 0
        self.previous_reading = None
        self.dismissed = False
        self.cooldown_until = 0

    def observe(self, action, now=None, *, measured_at=None):
        now = monotonic() if now is None else now
        needs_reading = action in ("sound", "general")
        reading = measured_at if needs_reading else None
        if needs_reading and (reading is None or now - reading > MAX_ROOM_GAP_SECONDS):
            action, reading = "waiting", None
        if reading is not None and self.previous_reading is not None and reading - self.previous_reading > MAX_ROOM_GAP_SECONDS:
            self.candidate = None
        self.previous_reading = reading
        observed = now if reading is None else reading
        if action != self.candidate:
            self.candidate, self.since = action, observed
            self.current = None
        if action == "waiting":
            self.current = None
            return self.current
        if action == "none":
            if now - self.since >= 3:
                self.dismissed = False
        elif not self.dismissed and now >= self.cooldown_until and observed - self.since >= 1.2:
            self.current = action
        return self.current

    def dismiss(self, now=None):
        self.current = None
        self.dismissed = True
        self.cooldown_until = (monotonic() if now is None else now) + 30
