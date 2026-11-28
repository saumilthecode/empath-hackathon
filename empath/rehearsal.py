"""Run EMpath with a labeled pulse replay and optional live USB pulse input."""

from math import sin, tau
import time

from pulse import EMBAND_REPLY, PulseReader
from server import main
from turtle_checkin import DEMO_BASELINE_BPM


SOURCE = "Synthetic rehearsal pulse"
PORT = "synthetic"


class RehearsalPort:
    port = PORT

    def __init__(self, reader):
        self.reader = reader
        self.phase = 0.0
        self.reset_input_buffer()

    def reset_input_buffer(self):
        self.probed = False
        self.next_sample = time.monotonic()

    def write(self, command):
        self.probed = command == b"?"

    def read_until(self, size):
        if self.probed:
            self.probed = False
            return EMBAND_REPLY + b"\n"
        now = time.monotonic()
        if now < self.next_sample:
            time.sleep(self.next_sample - now)
        self.next_sample = max(self.next_sample + 0.010, now + 0.005)
        with self.reader.lock:
            rate = DEMO_BASELINE_BPM if self.reader.baseline_bpm is None else 100
        self.phase = (self.phase + tau * rate / 6000) % tau
        return f"{round(1500 + 40 * sin(self.phase))}\n".encode()


class RehearsalPulseReader(PulseReader):
    @property
    def resting_reference_bpm(self):
        return DEMO_BASELINE_BPM if self.port == PORT else None

    def devices(self):
        return [{"path": PORT, "label": SOURCE}, *super().devices()]

    def snapshot(self):
        state = super().snapshot()
        return {**state, "simulated": state["port"] in (None, PORT)}

    def start(self, port_path):
        super().start(port_path or PORT)

    def read_usb(self, port_path):
        if port_path == PORT:
            self.stream(RehearsalPort(self), source_label=SOURCE)
        else:
            super().read_usb(port_path)


if __name__ == "__main__":
    main(pulse_factory=RehearsalPulseReader, default_port=8766, demo_fusion=True)
