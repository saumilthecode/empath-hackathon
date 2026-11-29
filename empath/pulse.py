from collections import deque
from math import ceil
import threading
import time

from serial.tools.list_ports import comports

from pulse_signal import MIN_WINDOW_SECONDS, estimate_pulse


BOX_PULSE_SOURCE = "BOX-3 GPIO9"
BOX_SIGNAL_TIMEOUT = 0.75


def available_ports():
    return sorted((port for port in comports() if port.vid is not None), key=lambda port: port.device)


class PulseReader:
    def __init__(self):
        self.lock = threading.Lock()
        self.samples = deque(maxlen=360)
        self.window = deque(maxlen=2400)
        self.state = "idle"
        self.source = None
        self.port = None
        self.pulse_bpm = None
        self.baseline_bpm = None
        self.estimate_generation = 0
        self.quality = "gathering"
        self.support_reason = None
        self.above_baseline_since = None
        self.baseline_alerted = False
        self.next_estimate = 0
        self.box_stream = None
        self.box_port = None
        self.box_clock = None
        self.box_last_input = 0

    def devices(self):
        with self.lock:
            box_port = self.box_port
        return [{"path": port.device, "label": BOX_PULSE_SOURCE if port.device == box_port else
                 port.product or port.description or "USB serial device"}
                for port in available_ports()]

    def snapshot(self):
        with self.lock:
            now = time.monotonic()
            self._expire_box_signal_locked(now)
            bpm_wait_seconds = None
            if self.window and self.quality == "gathering":
                window_seconds = self.window[-1][0] - self.window[0][0]
                bpm_wait_seconds = max(1, ceil(max(MIN_WINDOW_SECONDS - window_seconds, self.next_estimate - now)))
            return {
                "state": self.state, "samples": list(self.samples),
                "source": self.source, "port": self.port, "pulse_bpm": self.pulse_bpm,
                "quality": self.quality, "baseline_bpm": self.baseline_bpm, "support_reason": self.support_reason,
                "box_available": self.box_port is not None,
                "box_integrated": self.source == BOX_PULSE_SOURCE,
                "stale": self.source == BOX_PULSE_SOURCE and now - self.box_last_input > BOX_SIGNAL_TIMEOUT,
                "bpm_wait_seconds": bpm_wait_seconds,
            }

    def feed_box(self, stream, port, tick, batch):
        """Receive one timestamped batch on the turtle's shared USB link."""
        now = time.monotonic()
        with self.lock:
            self._expire_box_signal_locked(now)
            if self.box_stream is not stream or self.box_port != port:
                self._clear_source_locked()
                self.box_stream, self.box_port = stream, port
                self.source, self.port, self.state = BOX_PULSE_SOURCE, port, "streaming"
            end = now
            if self.box_clock is not None:
                previous_tick, previous_end = self.box_clock
                delta = (tick - previous_tick) & 0xFFFFFFFF
                if delta == 0:
                    return
                if delta <= 3000:
                    end = previous_end + delta / 1000
            self.box_last_input = now
            self.box_clock = (tick, end)
            samples = [(end - age / 1000, value) for age, value in batch]
            if self.window and not 0 < samples[0][0] - self.window[-1][0] <= 0.25:
                self._clear_signal_locked(keep_baseline=True)
            estimate = self._record_locked(samples, now)
        self._finish_estimate(estimate, now)

    def detach_box(self, stream):
        with self.lock:
            if stream is not self.box_stream:
                return
            self.box_stream = self.box_port = self.box_clock = None
            self._clear_source_locked()
            self.state = "idle"

    def set_baseline(self):
        with self.lock:
            self._expire_box_signal_locked(time.monotonic())
            if self.state != "streaming" or self.quality != "stable" or self.pulse_bpm is None:
                return False
            self.baseline_bpm = self.pulse_bpm
            self.above_baseline_since = None
            self.baseline_alerted = False
            if self.support_reason == "baseline":
                self.support_reason = None
            return True

    def clear_private_invitation(self):
        with self.lock:
            if self.support_reason == "baseline":
                self.support_reason = None

    def reset_care_calibration(self):
        with self.lock:
            self._clear_signal_locked()

    def _expire_box_signal_locked(self, now):
        if self.source == BOX_PULSE_SOURCE and self.samples and now - self.box_last_input > BOX_SIGNAL_TIMEOUT:
            self._clear_signal_locked(keep_baseline=True)

    def _clear_signal_locked(self, *, keep_baseline=False):
        self.estimate_generation += 1
        self.samples.clear()
        self.window.clear()
        self.pulse_bpm = None
        if not keep_baseline:
            self.baseline_bpm = None
        self.quality = "gathering"
        self.next_estimate = 0
        self.above_baseline_since = None
        self.baseline_alerted = False
        if self.support_reason == "baseline":
            self.support_reason = None

    def _clear_source_locked(self):
        self._clear_signal_locked()
        self.source = self.port = self.support_reason = self.box_clock = None

    def _record_locked(self, samples, now):
        self.samples.extend(value for _, value in samples)
        self.window.extend(samples)
        cutoff = self.window[-1][0] - 12
        while self.window[0][0] < cutoff:
            self.window.popleft()
        if now >= self.next_estimate:
            self.next_estimate = now + 1
            return tuple(self.window), self.estimate_generation
        return None

    def _finish_estimate(self, estimate, now):
        if estimate is not None:
            window, generation = estimate
            bpm, quality = estimate_pulse(window)
            self.update_estimate(bpm, quality, now, generation=generation)

    def update_estimate(self, bpm, quality, now, *, generation=None):
        with self.lock:
            # A reset can invalidate the window while the estimator runs outside this lock.
            if generation is not None and generation != self.estimate_generation:
                return
            bpm = bpm if quality == "stable" else None
            self.pulse_bpm = bpm
            self.quality = quality
            rise = max(12, self.baseline_bpm * 0.15) if self.baseline_bpm else None
            if bpm is None or rise is None or bpm < self.baseline_bpm + rise:
                self.above_baseline_since = None
                if bpm is not None:
                    self.baseline_alerted = False
                if self.support_reason == "baseline":
                    self.support_reason = None
            elif self.above_baseline_since is None:
                self.above_baseline_since = now
            elif not self.baseline_alerted and now - self.above_baseline_since >= 7:
                self.baseline_alerted = True
                if self.support_reason is None:
                    self.support_reason = "baseline"
