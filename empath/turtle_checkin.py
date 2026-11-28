"""Private check-in rehearsal using a fitted decision tree."""

from collections import deque
import json
from pathlib import Path
from statistics import median
from time import monotonic


DEMO_BASELINE_BPM = 70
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
SCENES = {
    "classroom": {"movement": 18, "sound": 85, "playing": 0, "noisy": 1},
    "play": {"movement": 88, "sound": 43, "playing": 1, "noisy": 0},
    "quiet": {"movement": 12, "sound": 26, "playing": 0, "noisy": 0},
}
TREE = json.loads(Path(__file__).with_name("turtle-checkin-tree.json").read_text(encoding="utf-8"))
SOUND_POINTS_PER_DB = 12
MOTION_POINTS_PER_MG = 4


def predict_profile(*, raised, movement, sound, playing, noisy=False):
    features = [int(raised), movement if movement is not None else -1,
                sound if sound is not None else -1, int(playing), int(noisy)]
    result = TREE
    while isinstance(result, list):
        feature, threshold, left, right = result
        result = left if features[feature] <= threshold else right
    return result


def rehearsal_checkin(scene, *, raised):
    observation = SCENES[scene]
    return {**model_decision(raised=raised, **observation), "source": "Synthetic replay", "scene": scene}


def model_decision(*, raised, movement, sound, playing, noisy):
    profile = None
    action = "waiting"
    if movement is not None and sound is not None:
        profile = predict_profile(raised=raised, movement=movement, sound=sound, playing=playing, noisy=noisy)
        action = profile if profile in ("sound", "general") else "none"
    return {"movement": movement, "sound": sound, "playing": bool(playing), "noisy": bool(noisy),
            "action": action, "profile": profile, "pulse_raised": raised,
            "quick_words": QUICK_WORDS.get(profile, DEFAULT_QUICK_WORDS)}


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
        current = median(self.recent) if self.recent else None
        if current is None or self.baseline is None:
            return {"sound": None, "sound_delta_db": None, "calibrated": self.baseline is not None,
                    "baseline_dbfs": self.baseline}
        increase = round(current - self.baseline, 1)
        return {"sound": max(0, min(100, round(increase * SOUND_POINTS_PER_DB))),
                "sound_delta_db": increase, "calibrated": True, "baseline_dbfs": self.baseline}


def live_checkin(*, raised, motion_mg, room, playing, noisy=False):
    movement = min(100, motion_mg * MOTION_POINTS_PER_MG) if motion_mg is not None else None
    sound = room["sound"] if room.get("calibrated") and room.get("status") == "live" else None
    return {**room, **model_decision(raised=raised, movement=movement, sound=sound, playing=playing, noisy=noisy),
            "motion_mg": motion_mg}


class PrivateCheckIn:
    """Require a sustained cue, then offer at most one invitation per episode."""

    def __init__(self):
        self.current = None
        self.candidate = None
        self.since = 0
        self.dismissed = False
        self.cooldown_until = 0

    def observe(self, action, now=None):
        now = monotonic() if now is None else now
        if action != self.candidate:
            self.candidate, self.since = action, now
            self.current = None
        if action == "waiting":
            self.current = None
            return self.current
        if action == "none":
            if now - self.since >= 3:
                self.dismissed = False
        elif not self.dismissed and now >= self.cooldown_until and now - self.since >= 1.2:
            self.current = action
        return self.current

    def dismiss(self, now=None):
        self.current = None
        self.dismissed = True
        self.cooldown_until = (monotonic() if now is None else now) + 30
