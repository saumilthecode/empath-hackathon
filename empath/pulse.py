from collections import deque
import re
import threading
import time

import serial
from serial.tools.list_ports import comports

import ble_pulse
from pulse_signal import estimate_pulse


ESPRESSIF_NATIVE_USB_ID = (0x303A, 0x1001)
BOX_REPLY = re.compile(rb"LCD [A-Za-z0-9]+ frames=\d+")
EMBAND_REPLY = b"EMPATH EMBAND 1"
MAX_RECORD_BYTES = 64


def available_ports():
    return sorted((port for port in comports() if port.vid is not None), key=lambda port: port.device)


class PulseReader:
    def __init__(self):
        self.lock = threading.Lock()
        self.samples = deque(maxlen=360)
        self.window = deque(maxlen=2400)
        self.reader = None
        self.stop_requested = threading.Event()
        self.state = "idle"
        self.error = None
        self.last_poll = 0
        self.source = None
        self.port = None
        self.pulse_bpm = None
        self.baseline_bpm = None
        self.estimate_generation = 0
        self.quality = "gathering"
        self.support_reason = None
        self.above_baseline_since = None
        self.baseline_alerted = False

    def devices(self):
        return [{"path": port.device, "label": port.product or port.description or "USB serial device"}
                for port in available_ports()]

    def snapshot(self):
        with self.lock:
            self.last_poll = time.monotonic()
            return {
                "state": self.state, "error": self.error, "samples": list(self.samples),
                "source": self.source, "port": self.port, "pulse_bpm": self.pulse_bpm,
                "quality": self.quality, "baseline_bpm": self.baseline_bpm, "support_reason": self.support_reason,
            }

    def start(self, port_path):
        with self.lock:
            if self.reader is None:
                self.stop_requested.clear()
                self.state = "connecting"
                self.error = None
                self.last_poll = time.monotonic()
                self.reader = threading.Thread(target=self.read_board, args=(port_path,), daemon=True)
                self.reader.start()

    def stop(self):
        with self.lock:
            if self.reader is not None:
                self.state = "disconnecting"
                self.stop_requested.set()
            else:
                self.state = "idle"
                self.error = None

    def set_baseline(self):
        with self.lock:
            if self.state != "streaming" or self.pulse_bpm is None:
                return False
            self.baseline_bpm = self.pulse_bpm
            self.above_baseline_since = None
            self.baseline_alerted = False
            if self.support_reason == "baseline":
                self.support_reason = None
            return True

    def set_support(self, reason):
        with self.lock:
            self.support_reason = reason

    def clear_private_invitation(self):
        with self.lock:
            if self.support_reason in ("baseline", "button"):
                self.support_reason = None

    def reset_care_calibration(self):
        with self.lock:
            self.estimate_generation += 1
            self.samples.clear()
            self.window.clear()
            self.baseline_bpm = self.pulse_bpm = None
            self.quality = "gathering"
            self.above_baseline_since = None
            self.baseline_alerted = False
            if self.support_reason in ("baseline", "button"):
                self.support_reason = None

    def read_board(self, port_path):
        error = None
        try:
            if port_path and port_path.startswith(ble_pulse.PATH_PREFIX):
                with ble_pulse.open_device(port_path) as connection:
                    self.stream(connection)
            else:
                self.read_usb(port_path)
        except RuntimeError as exception:
            error = str(exception)
        finally:
            with self.lock:
                self.error = error if not self.stop_requested.is_set() else None
                self.state = "error" if self.error else "idle"
                self.samples.clear()
                self.window.clear()
                self.source = self.port = self.pulse_bpm = self.baseline_bpm = self.support_reason = None
                self.quality = "gathering"
                self.above_baseline_since = None
                self.baseline_alerted = False
                self.reader = None

    def read_usb(self, port_path):
        ports = available_ports()
        if port_path:
            selected = [port for port in ports if port.device == port_path]
        elif len(ports) == 1:
            selected = ports
        else:
            selected = [port for port in ports if (port.vid, port.pid) == ESPRESSIF_NATIVE_USB_ID]
        if len(selected) != 1:
            raise RuntimeError("Select the EMband or BOX-3 USB device, then retry.")
        port = selected[0]
        native_usb = (port.vid, port.pid) == ESPRESSIF_NATIVE_USB_ID
        try:
            connection = serial.Serial(baudrate=115200, timeout=0.15, write_timeout=0.5, exclusive=True)
            connection.port = port.device
            connection.dtr = native_usb
            connection.rts = False
            with connection:
                self.stream(connection, allow_legacy=native_usb)
        except OSError as exception:
            raise RuntimeError("Could not read the sensor. Check the USB cable and close any serial monitor.") from exception

    def stream(self, port, allow_legacy=False, source_label=None):
        port.reset_input_buffer()
        began = time.monotonic()
        last_sample = began
        next_probe = began
        next_estimate = began
        connected = False
        legacy_samples = 0
        record = bytearray()
        while not self.stop_requested.is_set():
            now = time.monotonic()
            with self.lock:
                if now - self.last_poll > 20:
                    return
            if not connected:
                if now - began > 4:
                    raise RuntimeError("The sensor did not answer. Start its EMband or BOX-3 pulse sketch and retry.")
                if now >= next_probe:
                    port.write(b"?")
                    next_probe = now + 0.5
            elif now - last_sample > 2:
                raise RuntimeError("The sensor stopped sending pulse samples. Reconnect the board and retry.")

            chunk = port.read_until(size=MAX_RECORD_BYTES)
            if record is not None:
                if len(record) + len(chunk) <= MAX_RECORD_BYTES:
                    record.extend(chunk)
                else:
                    record = None  # Discard the overlong record through its delimiter.
            if not chunk.endswith(b"\n"):
                continue
            line = bytes(record).strip() if record is not None else b""
            record = bytearray()
            sample = int(line) if 0 < len(line) <= 4 and line.isdigit() else -1
            valid_sample = 0 <= sample <= 4095
            legacy_samples = legacy_samples + 1 if valid_sample and not connected else 0
            reported_source = "EMband" if line == EMBAND_REPLY else "BOX-3" if BOX_REPLY.fullmatch(line) else None
            if not connected and (reported_source or (allow_legacy and legacy_samples >= 30)):
                connected = True
                last_sample = time.monotonic()
                with self.lock:
                    if not self.stop_requested.is_set():
                        self.state = "streaming"
                        self.source = source_label or reported_source or "USB pulse sensor"
                        self.port = port.port
            elif connected and line == b"BUTTON PRESS":
                self.set_support("button")
            elif connected and valid_sample:
                last_sample = time.monotonic()
                with self.lock:
                    self.samples.append(sample)
                    self.window.append((last_sample, sample))
                    while self.window[0][0] < last_sample - 12:
                        self.window.popleft()
                    if last_sample < next_estimate:
                        continue
                    next_estimate = last_sample + 1
                    window = tuple(self.window)
                    generation = self.estimate_generation
                bpm, quality = estimate_pulse(window)
                self.update_estimate(bpm, quality, last_sample, generation=generation)

    def update_estimate(self, bpm, quality, now, *, generation=None):
        with self.lock:
            # A reset can invalidate the window while the estimator runs outside this lock.
            if generation is not None and generation != self.estimate_generation:
                return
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
