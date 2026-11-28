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
BOX_PULSE_SOURCE = "BOX-3 GPIO9"
BOX_SIGNAL_TIMEOUT = 0.75


def available_ports():
    return sorted((port for port in comports() if port.vid is not None), key=lambda port: port.device)


class PulseReader:
    resting_reference_bpm = None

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
        self.next_estimate = 0
        self.box_stream = None
        self.box_port = None
        self.box_clock = None
        self.box_last_input = 0
        self.box_enabled = True

    def devices(self):
        with self.lock:
            box_port = self.box_port
        return [{"path": port.device, "label": BOX_PULSE_SOURCE if port.device == box_port else
                 port.product or port.description or "USB serial device"}
                for port in available_ports()]

    def snapshot(self):
        with self.lock:
            self.last_poll = time.monotonic()
            self._expire_box_signal_locked(self.last_poll)
            return {
                "state": self.state, "error": self.error, "samples": list(self.samples),
                "source": self.source, "port": self.port, "pulse_bpm": self.pulse_bpm,
                "quality": self.quality, "baseline_bpm": self.baseline_bpm, "support_reason": self.support_reason,
                "box_available": self.box_port is not None,
                "box_integrated": self.source == BOX_PULSE_SOURCE,
                "stale": self.source == BOX_PULSE_SOURCE and self.last_poll - self.box_last_input > BOX_SIGNAL_TIMEOUT,
            }

    def start(self, port_path):
        with self.lock:
            if self.box_port is not None and port_path in (None, self.box_port):
                self._select_box_locked()
                return
            if self.reader is None:
                self._clear_source_locked()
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
                if self.source == BOX_PULSE_SOURCE:
                    self.box_enabled = False
                    self._clear_source_locked()
                self.state = "idle"
                self.error = None

    def use_box(self):
        with self.lock:
            if self.box_port is None:
                return False
            self._select_box_locked()
            return True

    def _select_box_locked(self):
        self.box_enabled = True
        if self.reader is not None:
            self.state = "disconnecting"
            self.stop_requested.set()
        elif self.source != BOX_PULSE_SOURCE:
            self.state, self.error = "connecting", None

    def feed_box(self, stream, port, tick, batch):
        """Receive one timestamped batch on the turtle's shared USB link."""
        now = time.monotonic()
        with self.lock:
            self._expire_box_signal_locked(now)
            if self.box_stream is not stream:
                if self.source == BOX_PULSE_SOURCE:
                    self._clear_source_locked()
                self.box_stream, self.box_port = stream, port
                self.box_enabled = True
                self.box_clock = None
            if self.reader is not None or not self.box_enabled:
                return
            if self.source != BOX_PULSE_SOURCE or self.port != port:
                self._clear_source_locked()
                self.source, self.port, self.state, self.error = BOX_PULSE_SOURCE, port, "streaming", None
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
            if self.source == BOX_PULSE_SOURCE or (self.reader is None and self.state == "connecting"):
                self._clear_source_locked()
                self.state = "idle"

    def set_baseline(self):
        with self.lock:
            self._expire_box_signal_locked(time.monotonic())
            if self.state != "streaming" or self.quality != "stable" or self.pulse_bpm is None:
                return False
            self.baseline_bpm = self.resting_reference_bpm or self.pulse_bpm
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
        if self.support_reason in ("baseline", "button"):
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
                self._clear_source_locked()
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
                    estimate = self._record_locked(((last_sample, sample),), last_sample)
                self._finish_estimate(estimate, last_sample)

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
