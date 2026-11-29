"""EMpath's local USB connection to the ESP32-S3-BOX-3 conversation sketch."""

from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass, field
from functools import lru_cache
import json
from pathlib import Path
from queue import Empty, Full, Queue
import re
import subprocess
import tempfile
import threading
import time
from typing import TYPE_CHECKING
import wave
from turtle_checkin import RoomSound

if TYPE_CHECKING:
    import serial


BAUD_RATE = 115200  # CDC line coding; USB carries the audio at its native rate.
SAMPLE_RATE = 16000
SAMPLE_BYTES = 2
CHUNK_BYTES = 1024
PLAYBACK_CHUNK_BYTES = 512
PLAYBACK_ACK_SECONDS = 0.5
PLAYBACK_TRIES = 3
MAX_CAPTURE_BYTES = 8 * SAMPLE_RATE * SAMPLE_BYTES
MAX_PLAYBACK_BYTES = 10 * SAMPLE_RATE * SAMPLE_BYTES
MAX_LINE_BYTES = 6000
SCREEN_PIXELS = 320 * 240
SCREEN_CHUNK_BYTES = 480
SCREEN_FRESH_SECONDS = 1.5
HANDSHAKE_SECONDS = 6
KEEPALIVE_SECONDS = 2
RECONNECT_SECONDS = 0.5
CAPTURE_SECONDS = 12
DRAFT_ID = re.compile(r"[a-zA-Z0-9_-]{1,80}\Z")
DIAGNOSTIC_STAGES = (
    "clip_sent", "playback_receiving", "playback_started", "playback_finished",
    "playback_header_rejected", "playback_chunk_rejected", "playback_length_mismatch", "playback_write_failed",
)


def ports(*, include_identity=False):
    """List USB serial ports available for the user to select."""
    try:
        from serial.tools.list_ports import comports
    except ImportError:
        return []
    devices = []
    for port in sorted(comports(), key=lambda candidate: candidate.device):
        if port.vid is None:
            continue
        device = {"path": port.device, "label": port.product or port.description or "USB serial device"}
        if include_identity and port.pid is not None and port.serial_number:
            serial_number = port.serial_number.strip().casefold()
            if serial_number:
                device["identity"] = (port.vid, port.pid, serial_number)
        devices.append(device)
    return devices


def _matching_port(identity, devices):
    matches = [device["path"] for device in devices if device.get("identity") == identity]
    return matches[0] if len(matches) == 1 else None


class Capture:
    """Assemble a complete clip. Any malformed chunk discards the entire clip."""

    def __init__(self):
        self.mode = None
        self.capture_id = None
        self.pcm = bytearray()
        self.deadline = 0

    def clear(self):
        self.mode = None
        self.capture_id = None
        self.pcm.clear()

    def accept(self, payload):
        event = payload.get("event")
        now = time.monotonic()
        capture_id = payload.get("capture_id")
        if event == "audio_begin":
            self.clear()
            if (payload.get("mode") in ("clarify", "compose") and payload.get("rate") == SAMPLE_RATE
                    and (capture_id is None or _valid_capture_id(capture_id))):
                self.mode = payload["mode"]
                self.capture_id = capture_id
                self.deadline = now + CAPTURE_SECONDS
            return None
        if not self.mode or now > self.deadline:
            self.clear()
            return None
        if event == "audio_end":
            if not self._matches(capture_id):
                return None
            length = payload.get("bytes", len(self.pcm))
            complete = type(length) is int and length == len(self.pcm) and length > 0
            clip = {"event": "audio", "mode": self.mode, "pcm": bytes(self.pcm)} if complete else None
            if clip is not None and self.capture_id is not None:
                clip["capture_id"] = self.capture_id
            self.clear()
            return clip
        if event == "audio_cancel":
            if self._matches(capture_id):
                self.clear()
        elif event == "audio_chunk":
            if capture_id is not None and not self._matches(capture_id):
                return None
            encoded = payload.get("pcm")
            try:
                chunk = base64.b64decode(encoded, validate=True) if isinstance(encoded, str) else b""
            except (ValueError, binascii.Error):
                chunk = b""
            if (not 0 < len(chunk) <= CHUNK_BYTES or len(chunk) % SAMPLE_BYTES
                    or len(self.pcm) + len(chunk) > MAX_CAPTURE_BYTES):
                self.clear()
            else:
                self.pcm.extend(chunk)
        return None

    def _matches(self, capture_id):
        if self.capture_id is None:
            return capture_id is None
        return _valid_capture_id(capture_id) and capture_id == self.capture_id


def _valid_capture_id(value):
    return type(value) is int and 1 <= value < 2**32


@dataclass
class ScreenFrames:
    view: int = 0
    revision: int = 0
    content: int = 0
    position: int = 0
    pending: bytearray = field(default_factory=bytearray)
    words: list | None = None
    controls: list = field(default_factory=list)
    latest: tuple[int, str, list, list] | None = None
    latest_content: int = 0
    confirmed_at: float = 0

    def accept(self, packet):
        view, revision = packet.get("view"), packet.get("revision")
        if not _valid_capture_id(view) or view != self.view or not _valid_capture_id(revision):
            return
        if packet.get("current") is True:
            if self.latest and self.latest[0] == revision:
                self.confirmed_at = time.monotonic()
            else:
                self.latest = None
            return
        if "words" in packet:
            content, words, controls = packet.get("content"), packet["words"], packet.get("controls")
            if (not _valid_capture_id(content) or not isinstance(words, list) or not 1 <= len(words) <= 32
                    or any(not isinstance(word, str) for word in words)
                    or not isinstance(controls, list) or len(controls) > 12
                    or any(not isinstance(item, list) or len(item) != 2 or not isinstance(item[0], str)
                           or not 1 <= len(item[0]) <= 64 or type(item[1]) is not bool for item in controls)):
                return
            self.revision, self.content, self.position = revision, content, 0
            self.pending.clear()
            self.words, self.controls = words, controls
            if self.latest and content != self.latest_content:
                self.latest = None
            return
        offset, encoded = packet.get("offset"), packet.get("runs")
        if (self.words is None or revision != self.revision or type(offset) is not int
                or offset != self.position or not 0 <= offset < SCREEN_PIXELS):
            return
        if not isinstance(encoded, str) or len(encoded) > 4 * SCREEN_CHUNK_BYTES // 3:
            return
        try:
            runs = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error):
            return
        counts = runs[::3]
        end = offset + sum(counts)
        if not counts or 0 in counts or len(runs) % 3 or end > SCREEN_PIXELS:
            return
        self.pending.extend(runs)
        self.position = end
        if end == SCREEN_PIXELS:
            self.latest = (revision, base64.b64encode(self.pending).decode("ascii"), self.words, self.controls)
            self.latest_content = self.content
            self.confirmed_at = time.monotonic()
            self.pending.clear()
            self.words = None


@dataclass
class _Connection:
    port: str
    generation: int
    stopped: threading.Event = field(default_factory=threading.Event)
    ready: threading.Event = field(default_factory=threading.Event)
    outbound: threading.Lock = field(default_factory=threading.Lock)
    playback: threading.Lock = field(default_factory=threading.Lock)
    ack: threading.Condition = field(default_factory=threading.Condition)
    awaiting_seq: int | None = None
    ack_received: bool = False
    events: Queue = field(default_factory=lambda: Queue(maxsize=16))
    hardware: dict = field(default_factory=dict)
    diagnostic: dict = field(default_factory=dict)
    motion: tuple[float, int] | None = None
    environment: tuple[float, dict] | None = None
    monitor_room: bool = False
    room_sound: RoomSound = field(default_factory=RoomSound)
    room_status: tuple[float, str] | None = None
    screen_frames: ScreenFrames = field(default_factory=ScreenFrames)
    device: serial.Serial | None = None
    capture_lock: threading.Lock = field(default_factory=threading.Lock)
    captures: dict[int, threading.Event] = field(default_factory=dict)

    def cancel(self):
        self.stopped.set()
        with self.ack:
            self.ack.notify_all()
        with self.capture_lock:
            for cancelled in self.captures.values():
                cancelled.set()
            self.captures.clear()

    def track_capture(self, event):
        capture_id = event["capture_id"]
        cancelled = event["cancelled"] = threading.Event()
        with self.capture_lock:
            if self.stopped.is_set():
                cancelled.set()
            else:
                previous = self.captures.get(capture_id)
                if previous is not None:
                    previous.set()
                self.captures[capture_id] = cancelled

    def cancel_capture(self, capture_id):
        with self.capture_lock:
            cancelled = self.captures.get(capture_id)
            if cancelled is not None:
                cancelled.set()

    def forget_capture(self, event):
        capture_id = event["capture_id"]
        with self.capture_lock:
            if self.captures.get(capture_id) is event["cancelled"]:
                self.captures.pop(capture_id)


class BoxBridge:
    def __init__(self, on_event, *, pulse_reader=None):
        self._on_event = on_event
        self._pulse_reader = pulse_reader
        self._lock = threading.Lock()
        self._connection = None
        self._error = None
        self._reader = None
        self._stop_requested = threading.Event()
        self._identity = None
        self._verified = False
        self._reconnecting = False
        self._generation = 0
        self._dispatch_context = threading.local()

    def snapshot(self):
        with self._lock:
            connection = self._connection
            attached = connection is not None and not connection.stopped.is_set()
            now = time.monotonic()
            environment = None
            if attached and connection.environment and now - connection.environment[0] < 4:
                environment = dict(connection.environment[1])
                if not connection.monitor_room:
                    environment.pop("sound_adc", None)
                    environment.pop("sound_bias_adc", None)
                    environment.pop("sound_threshold_edges", None)
            room = None
            motion = connection.motion if attached else None
            motion_fresh = motion is not None and now - motion[0] < 2
            if attached and connection.monitor_room:
                room = connection.room_sound.snapshot()
                if connection.room_status and now - connection.room_status[0] < 2:
                    room["status"] = connection.room_status[1]
                    room["observed_at"] = connection.room_status[0]
                else:
                    room.update(sound_dbfs=None, sound_delta_db=None, status="stale" if connection.room_status else "waiting")
            return {
                "connected": attached and connection.device is not None,
                "ready": attached and connection.ready.is_set(),
                "port": connection.port if connection is not None else None,
                "error": self._error,
                "reconnecting": self._reconnecting,
                "connection_generation": connection.generation if attached else None,
                "hardware": dict(connection.hardware) if attached else {},
                "diagnostic": {stage: dict(counts) for stage, counts in connection.diagnostic.items()} if attached else {},
                "motion_mg": motion[1] if motion_fresh else None,
                "motion_status": "fresh" if motion_fresh else "stale" if motion is not None else "waiting",
                "environment": environment,
                "room": room,
            }

    def set_room_monitor(self, enabled, *, reset=False):
        connection = self._active()
        if connection is None:
            return False
        with self._lock:
            if reset or connection.monitor_room != enabled:
                connection.room_sound = RoomSound()
                connection.room_status = None
            connection.monitor_room = enabled
        return self._send(connection, ({"state": "monitor_room", "enabled": enabled},))

    def screen(self, view, after):
        connection = self._active()
        if connection is None:
            return None
        with self._lock:
            if not connection.hardware.get("screen_text"):
                return None
            if connection.screen_frames.view != view:
                connection.screen_frames = ScreenFrames(view=view)
            frames = connection.screen_frames
            revision = frames.latest[0] if frames.latest else 0
        if not self._send(connection, ({"state": "screen_request", "view": view, "after": revision},)):
            return None
        with self._lock:
            if connection is not self._connection or frames is not connection.screen_frames or frames.latest is None:
                return None
            remaining_ms = int(1000 * (SCREEN_FRESH_SECONDS + frames.confirmed_at - time.monotonic()))
            if remaining_ms <= 0:
                return None
            revision, runs, words, controls = frames.latest
        frame_id = f"{connection.generation}:{revision}"
        screen = {"id": frame_id, "view": view, "fresh_ms": remaining_ms}
        if frame_id != after:
            screen.update(runs=runs, words=words, controls=controls)
        return screen

    def start(self, port):
        devices = ports(include_identity=True)
        selected = next((device for device in devices if device["path"] == port), None)
        if not isinstance(port, str) or selected is None:
            raise ValueError("Choose a connected BOX-3 USB port.")
        identity = selected.get("identity")
        if identity is not None and _matching_port(identity, devices) != port:
            identity = None
        with self._lock:
            if self._reader is not None:
                same_identity = identity is not None and self._identity == identity
                same_unidentified_port = (self._identity is None and self._connection is not None and
                                          self._connection.port == port and not self._connection.stopped.is_set())
                if (same_identity or same_unidentified_port) and not self._stop_requested.is_set():
                    return
                raise ValueError("Disconnect the current BOX-3 before choosing a different port.")
            self._error = None
            self._identity = identity
            self._verified = self._reconnecting = False
            self._stop_requested.clear()
            connection = self._new_connection_locked(port)
            self._reader = threading.Thread(target=self._run, args=(connection,), daemon=True)
            self._reader.start()

    def _new_connection_locked(self, port):
        self._generation += 1
        self._connection = _Connection(port, self._generation)
        return self._connection

    def stop(self):
        with self._lock:
            self._stop_requested.set()
            connection = self._connection
            reader = self._reader
            self._error = None
            self._reconnecting = False
            if connection is not None:
                connection.cancel()
        if reader is not None:
            reader.join(timeout=1)

    def is_current_event(self):
        """Whether the calling event handler still belongs to the open USB link."""
        connection = getattr(self._dispatch_context, "connection", None)
        return connection is None or not connection.stopped.is_set()

    def send_state(self, state):
        connection = self._active()
        if connection is None:
            return False
        return self._send(connection, (state,))

    def send_audio(self, pcm):
        if (not isinstance(pcm, bytes) or not 0 < len(pcm) <= MAX_PLAYBACK_BYTES or len(pcm) % SAMPLE_BYTES):
            raise ValueError("The BOX-3 speaker needs a short 16 kHz audio clip.")
        connection = self._active()
        if connection is None:
            return False
        with connection.playback:
            return all(self._confirm_audio_record(connection, record) for record in _audio_records(pcm))

    def _confirm_audio_record(self, connection, record):
        with connection.ack:
            connection.awaiting_seq = record["seq"]
            connection.ack_received = False
        try:
            for _ in range(PLAYBACK_TRIES):
                if not self._send(connection, (record,)):
                    return False
                # Keep the reader and heartbeat free to use the serial port while waiting.
                with connection.ack:
                    connection.ack.wait_for(lambda: connection.ack_received or connection.stopped.is_set(),
                                            timeout=PLAYBACK_ACK_SECONDS)
                    if connection.stopped.is_set():
                        return False
                    if connection.ack_received:
                        return True
            return False
        finally:
            with connection.ack:
                connection.awaiting_seq = None

    def _active(self):
        with self._lock:
            connection = self._connection
            event_link = getattr(self._dispatch_context, "connection", connection)
            if event_link is connection and connection and connection.ready.is_set() and not connection.stopped.is_set():
                return connection
            return None

    def _send(self, connection, records):
        try:
            with connection.outbound:
                for record in records:
                    if connection.stopped.is_set():
                        return False
                    _write(connection.device, record)
            return True
        except OSError:
            self._fail(connection, "The BOX-3 USB connection was interrupted.", recover=True)
            return False

    def _fail(self, connection, message, *, recover=False):
        with self._lock:
            if self._connection is connection and not connection.stopped.is_set():
                self._reconnecting = recover and self._verified
                self._error = None if self._reconnecting else message
                connection.cancel()

    def _run(self, connection):
        try:
            while not self._stop_requested.is_set():
                threading.Thread(target=self._dispatch, args=(connection,), daemon=True).start()
                self._read(connection)
                with self._lock:
                    if not self._reconnecting:
                        return
                # The old link is closed before probing a newly enumerated port.
                while not self._stop_requested.wait(RECONNECT_SECONDS):
                    try:
                        port = _matching_port(self._identity, ports(include_identity=True))
                    except OSError:
                        continue
                    if port is not None:
                        with self._lock:
                            if self._stop_requested.is_set():
                                return
                            connection = self._new_connection_locked(port)
                        break
        finally:
            with self._lock:
                self._connection = self._reader = None
                self._identity = None
                self._verified = self._reconnecting = False

    def _read(self, connection):
        try:
            import serial

            with serial.Serial(baudrate=BAUD_RATE, timeout=0.12, write_timeout=0.5, exclusive=True) as device:
                device.port = connection.port
                device.dtr = True
                device.rts = False
                device.open()
                if (self._identity is not None and
                        _matching_port(self._identity, ports(include_identity=True)) != connection.port):
                    self._fail(connection, "The USB device changed. Select the BOX-3 again.", recover=True)
                    return
                with self._lock:
                    connection.device = device
                self._listen(connection)
        except (ImportError, OSError):
            self._fail(connection, "Could not read the BOX-3. Check its USB cable and close any serial monitor.",
                       recover=True)
        finally:
            connection.cancel()
            if self._pulse_reader is not None:
                self._pulse_reader.detach_box(connection)
            with self._lock:
                if self._connection is connection:
                    self._connection = None

    def _listen(self, connection):
        device = connection.device
        capture = Capture()
        buffer = b""
        dropping = False
        started = next_probe = time.monotonic()
        next_keepalive = None
        while not connection.stopped.is_set():
            now = time.monotonic()
            if not connection.ready.is_set():
                if now - started >= HANDSHAKE_SECONDS:
                    self._fail(connection, "The port did not answer. Flash the BOX-3 conversation firmware and retry.",
                               recover=True)
                    return
                if now >= next_probe:
                    _write(device, {"state": "probe"})
                    next_probe = now + 0.5
            elif next_keepalive is None:
                next_keepalive = now + KEEPALIVE_SECONDS
            elif now >= next_keepalive:
                # A keepalive leaves a capture in progress intact.
                if not self._send(connection, ({"state": "keepalive"},)):
                    return
                next_keepalive = now + KEEPALIVE_SECONDS
            data = device.read(max(1, min(MAX_LINE_BYTES, device.in_waiting)))
            lines = data.split(b"\n")
            for line in lines[:-1]:
                if not dropping and len(buffer) + len(line) <= MAX_LINE_BYTES:
                    self._receive(connection, capture, buffer + line)
                else:
                    capture.clear()
                buffer, dropping = b"", False
            tail = lines[-1]
            if len(buffer) + len(tail) > MAX_LINE_BYTES:
                buffer, dropping = b"", True
            elif not dropping:
                buffer += tail

    def _receive(self, connection, capture, line):
        if connection.stopped.is_set():
            return
        try:
            payload = json.loads(line)
        except (UnicodeError, ValueError, RecursionError):
            capture.clear()
            return
        if not isinstance(payload, dict):
            capture.clear()
            return
        event = payload.get("event")
        if event == "ready":
            capture.clear()
            hardware = _bounded_integers(payload, touch=127)
            for name in ("i2s", "speaker", "mic", "muted", "motion", "room_monitor", "environment", "pulse", "quick_words",
                         "screen_mirror", "screen_text"):
                if type(payload.get(name)) is bool:
                    hardware[name] = payload[name]
            with self._lock:
                if connection.stopped.is_set():
                    return
                connection.hardware.update(hardware)
                connection.ready.set()
                self._verified = self._identity is not None
                self._reconnecting = False
                self._error = None
            result = {"event": event}
        elif not connection.ready.is_set():
            return
        elif event == "screen":
            with self._lock:
                if connection.hardware.get("screen_text"):
                    connection.screen_frames.accept(payload)
            return
        elif event == "pulse":
            if self._pulse_reader is not None and connection.hardware.get("pulse") and not connection.stopped.is_set():
                batch = _pulse_batch(payload)
                if batch is not None:
                    self._pulse_reader.feed_box(connection, connection.port, *batch)
            return
        elif event == "motion":
            value = payload.get("activity_mg")
            if type(value) is int and 0 <= value <= 12000:
                with self._lock:
                    connection.motion = (time.monotonic(), value)
            return
        elif event == "environment":
            temperature = payload.get("temp_c_x10")
            humidity = payload.get("humidity_pct_x10")
            climate = {}
            if type(temperature) is int and -400 <= temperature <= 850 and type(humidity) is int and 0 <= humidity <= 1000:
                climate = {"temperature_c": temperature / 10, "humidity_pct": humidity / 10}
            with self._lock:
                if connection.monitor_room:
                    climate.update(_bounded_integers(payload, sound_adc=4095, sound_bias_adc=4095,
                                                     sound_threshold_edges=65535))
                connection.environment = (time.monotonic(), climate)
            return
        elif event == "room":
            level = payload.get("dbfs_x10")
            status = payload.get("status")
            if type(level) is int and -900 <= level <= 0:
                with self._lock:
                    if connection.monitor_room:
                        now = time.monotonic()
                        if connection.room_status and now - connection.room_status[0] >= 2:
                            connection.room_sound.record(None)
                        connection.room_sound.record(level / 10)
                        connection.room_status = (now, "live")
            elif status in ("muted", "paused", "unavailable"):
                with self._lock:
                    if connection.monitor_room:
                        connection.room_sound.record(None)
                        connection.room_status = (time.monotonic(), status)
            return
        elif event == "audio_ack":
            sequence = payload.get("seq")
            with connection.ack:
                if type(sequence) is int and sequence == connection.awaiting_seq:
                    connection.ack_received = True
                    connection.ack.notify_all()
            return
        elif event == "diagnostic":
            stage = payload.get("stage")
            if stage in DIAGNOSTIC_STAGES:
                counts = _bounded_integers(payload, pcm_bytes=MAX_PLAYBACK_BYTES, tx_bytes=2 * MAX_PLAYBACK_BYTES,
                                           left_peak=32768, right_peak=32768, wall_ms=12000, read_faults=10000)
                if counts:
                    with self._lock:
                        connection.diagnostic[stage] = counts
            return
        elif event in ("audio_begin", "audio_chunk", "audio_end", "audio_cancel"):
            if event == "audio_cancel" and _valid_capture_id(payload.get("capture_id")):
                connection.cancel_capture(payload["capture_id"])
                capture.accept(payload)
                result = {"event": "audio_cancel", "capture_id": payload["capture_id"]}
            else:
                result = capture.accept(payload)
                if result is not None and "capture_id" in result:
                    connection.track_capture(result)
        elif event == "hear":
            target = payload.get("target")
            result = {"event": event, "target": target} if target in ("incoming", "draft") else {"event": event}
        elif event in ("clarify", "record"):
            result = {"event": event}
        elif event in ("phrase", "quick_speak"):
            key = payload.get("key")
            result = {"event": event, "key": key} if isinstance(key, str) and len(key) <= 24 else None
        elif event in ("share", "discard"):
            draft_id = payload.get("draft_id")
            result = {"event": event, "draft_id": draft_id} if isinstance(draft_id, str) and DRAFT_ID.fullmatch(draft_id) else None
        elif event == "care_dismiss":
            checkin_id = payload.get("checkin_id")
            result = {"event": event, "checkin_id": checkin_id} if isinstance(checkin_id, str) and DRAFT_ID.fullmatch(checkin_id) else None
        elif event == "care_feedback":
            response_id = payload.get("response_id")
            feedback = payload.get("feedback")
            result = ({"event": event, "response_id": response_id, "feedback": feedback}
                      if feedback in ("helped", "more") and isinstance(response_id, str) and DRAFT_ID.fullmatch(response_id)
                      else None)
        else:
            return
        if result is not None:
            try:
                connection.events.put_nowait(result)
            except Full:
                self._fail(connection, "The BOX-3 sent more requests than EMpath could process. Reconnect to retry.")

    def _dispatch(self, connection):
        self._dispatch_context.connection = connection
        while not connection.stopped.is_set():
            try:
                event = connection.events.get(timeout=0.15)
            except Empty:
                continue
            cancelled = event.get("cancelled")
            try:
                if not connection.stopped.is_set() and not (cancelled and cancelled.is_set()):
                    self._on_event(event)
            except Exception:
                self._fail(connection, "EMpath could not process the BOX-3 request. Reconnect to retry.")
            finally:
                if cancelled is not None:
                    connection.forget_capture(event)


def _encode_record(payload):
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"


def _fit_transcript(payload):
    transcript = payload["transcript"]
    suffix = "\n[Full transcript on the Mac]"
    packet = {**payload, "transcript": suffix}
    start, end = 0, min(len(transcript), MAX_LINE_BYTES)
    # Size varies with UTF-8 and JSON escaping. Only trim at a character boundary.
    while start < end:
        middle = (start + end + 1) // 2
        packet["transcript"] = transcript[:middle] + suffix
        if len(_encode_record(packet)) <= MAX_LINE_BYTES:
            start = middle
        else:
            end = middle - 1
    packet["transcript"] = transcript[:start].rstrip() + suffix
    return _encode_record(packet)


def _write(device, payload):
    encoded = _encode_record(payload)
    if len(encoded) > MAX_LINE_BYTES and payload.get("state") == "ready" and payload.get("transcript"):
        encoded = _fit_transcript(payload)
    if len(encoded) > MAX_LINE_BYTES:
        raise ValueError("The BOX-3 message is too large.")
    if device.write(encoded) != len(encoded):
        raise OSError("Incomplete USB write")


def _pulse_batch(payload):
    tick, samples = payload.get("last_ms"), payload.get("samples")
    if type(tick) is not int or not 0 <= tick < 2**32 or not isinstance(samples, list) or not 2 <= len(samples) <= 24:
        return None
    previous = 1201
    for point in samples:
        if not isinstance(point, list) or len(point) != 2:
            return None
        age, value = point
        if type(age) is not int or not 0 <= age < previous or type(value) is not int or not 0 <= value <= 4095:
            return None
        previous = age
    return (tick, samples) if previous == 0 else None


def _bounded_integers(payload, **limits):
    return {name: payload[name] for name, maximum in limits.items()
            if type(payload.get(name)) is int and 0 <= payload[name] <= maximum}


def _audio_records(pcm):
    yield {"audio": "begin", "seq": 0, "rate": SAMPLE_RATE, "bytes": len(pcm)}
    offsets = range(0, len(pcm), PLAYBACK_CHUNK_BYTES)
    for sequence, offset in enumerate(offsets, start=1):
        chunk = pcm[offset:offset + PLAYBACK_CHUNK_BYTES]
        yield {"audio": "chunk", "seq": sequence, "pcm": base64.b64encode(chunk).decode("ascii")}
    yield {"audio": "end", "seq": len(offsets) + 1}


@lru_cache(maxsize=33)
def synthesize_quick_pcm(text, *, voice=None):
    return synthesize_pcm(text, voice=voice)


def synthesize_pcm(text, *, voice=None):
    """Read the selected text locally and return signed 16-bit PCM."""
    if not isinstance(text, str) or not 0 < len(text.strip()) <= 500:
        raise ValueError("Choose a message to hear on the BOX-3.")
    from natural_voice import synthesize_natural_pcm

    natural_pcm = synthesize_natural_pcm(text, voice=voice)
    if natural_pcm:
        return natural_pcm
    # Prevent embedded speech-engine markup from changing the speed, voice or volume.
    words = " ".join(text.replace("[", "(").replace("]", ")").split())
    try:
        with tempfile.TemporaryDirectory(prefix="empath-speech-") as folder:
            source, speech, result = (Path(folder) / name for name in ("message.txt", "speech.aiff", "speech.wav"))
            source.write_text(words, encoding="utf-8")
            subprocess.run(["/usr/bin/say", "-r", "175", "-f", str(source), "-o", str(speech)],
                           check=True, capture_output=True, timeout=12)
            subprocess.run(["/usr/bin/afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", str(speech), str(result)],
                           check=True, capture_output=True, timeout=6)
            with wave.open(str(result)) as audio:
                expected = (1, SAMPLE_BYTES, SAMPLE_RATE)
                audio_format = (audio.getnchannels(), audio.getsampwidth(), audio.getframerate())
                if audio_format != expected:
                    raise RuntimeError("The Mac returned a different audio format.")
                if audio.getnframes() * SAMPLE_BYTES > MAX_PLAYBACK_BYTES:
                    raise ValueError("This message is too long to read on the BOX-3. Try a shorter message.")
                pcm = audio.readframes(audio.getnframes())
                if not pcm or len(pcm) != audio.getnframes() * SAMPLE_BYTES:
                    raise RuntimeError("The Mac did not return a complete reading of this message.")
                return pcm
    except (OSError, subprocess.SubprocessError, wave.Error, EOFError) as error:
        raise RuntimeError("The Mac could not read this aloud. Check that a system voice is installed.") from error
