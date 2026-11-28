"""Run a separate EMpath instance with an explicitly synthetic pulse stream."""

from math import sin, tau
import time

from pulse import EMBAND_REPLY, PulseReader
from server import main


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
            rate = 75 if self.reader.baseline_bpm is None else 100
        self.phase = (self.phase + tau * rate / 6000) % tau
        return f"{round(1500 + 40 * sin(self.phase))}\n".encode()


class RehearsalPulseReader(PulseReader):
    def devices(self):
        return [{"path": PORT, "label": SOURCE}]

    def snapshot(self):
        return {**super().snapshot(), "simulated": True}

    def start(self, _port_path):
        super().start(PORT)

    def read_usb(self, _port_path):
        self.stream(RehearsalPort(self), source_label=SOURCE)


if __name__ == "__main__":
    main(pulse_factory=RehearsalPulseReader, default_port=8766)
