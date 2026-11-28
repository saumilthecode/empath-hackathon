"""EMpath's local USB connection to the ESP32-S3-BOX-3 conversation sketch."""

from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass, field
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
HANDSHAKE_SECONDS = 6
KEEPALIVE_SECONDS = 2
CAPTURE_SECONDS = 12
DRAFT_ID = re.compile(r"[a-zA-Z0-9_-]{1,80}\Z")
DIAGNOSTIC_STAGES = (
    "clip_sent", "playback_receiving", "playback_started", "playback_finished",
    "playback_header_rejected", "playback_chunk_rejected", "playback_length_mismatch", "playback_write_failed",
)


def ports():
    """List USB serial ports available for the user to select."""
    try:
        from serial.tools.list_ports import comports
    except ImportError:
        return []
    return [
        {"path": port.device, "label": port.product or port.description or "USB serial device"}
        for port in sorted(comports(), key=lambda candidate: candidate.device)
        if port.vid is not None
    ]


class Capture:
    """Assemble a complete clip. Any malformed chunk discards the entire clip."""

    def __init__(self):
        self.mode = None
        self.pcm = bytearray()
        self.deadline = 0

    def clear(self):
        self.mode = None
        self.pcm.clear()

    def accept(self, payload):
        event = payload.get("event")
        now = time.monotonic()
        if event == "audio_begin":
            self.clear()
            if payload.get("mode") in ("clarify", "compose") and payload.get("rate") == SAMPLE_RATE:
                self.mode = payload["mode"]
                self.deadline = now + CAPTURE_SECONDS
            return None
        if not self.mode or now > self.deadline:
            self.clear()
            return None
        if event == "audio_end":
            length = payload.get("bytes", len(self.pcm))
            complete = type(length) is int and length == len(self.pcm) and length > 0
            clip = {"event": "audio", "mode": self.mode, "pcm": bytes(self.pcm)} if complete else None
            self.clear()
            return clip
        if event == "audio_cancel":
            self.clear()
        elif event == "audio_chunk":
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


@dataclass
class _Connection:
    port: str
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
    device: serial.Serial | None = None
    reader: threading.Thread | None = None

    def cancel(self):
        self.stopped.set()
        with self.ack:
            self.ack.notify_all()


class BoxBridge:
    def __init__(self, on_event):
        self._on_event = on_event
        self._lock = threading.Lock()
        self._connection = None
        self._error = None

    def snapshot(self):
        with self._lock:
            connection = self._connection
            attached = connection is not None and not connection.stopped.is_set()
            return {
                "connected": attached and connection.device is not None,
                "ready": attached and connection.ready.is_set(),
                "port": connection.port if connection is not None else None,
                "error": self._error,
                "hardware": dict(connection.hardware) if attached else {},
                "diagnostic": {stage: dict(counts) for stage, counts in connection.diagnostic.items()} if attached else {},
            }

    def start(self, port):
        if not isinstance(port, str) or port not in {device["path"] for device in ports()}:
            raise ValueError("Choose a connected BOX-3 USB port.")
        with self._lock:
            if self._connection is not None:
                if self._connection.port == port and not self._connection.stopped.is_set():
                    return
                raise ValueError("Disconnect the current BOX-3 before choosing a different port.")
            self._error = None
            connection = _Connection(port)
            self._connection = connection
            connection.reader = threading.Thread(target=self._read, args=(connection,), daemon=True)
            threading.Thread(target=self._dispatch, args=(connection,), daemon=True).start()
            connection.reader.start()

    def stop(self):
        with self._lock:
            connection = self._connection
            self._error = None
            if connection is not None:
                connection.cancel()
        if connection is not None:
            connection.reader.join(timeout=1)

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
            return connection if connection and connection.ready.is_set() and not connection.stopped.is_set() else None

    def _send(self, connection, records):
        try:
            with connection.outbound:
                for record in records:
                    if connection.stopped.is_set():
                        return False
                    _write(connection.device, record)
            return True
        except OSError:
            self._fail(connection, "The BOX-3 USB connection was interrupted.")
            return False

    def _fail(self, connection, message):
        with self._lock:
            if self._connection is connection and not connection.stopped.is_set():
                self._error = message
                connection.cancel()

    def _read(self, connection):
        try:
            import serial

            with serial.Serial(baudrate=BAUD_RATE, timeout=0.12, write_timeout=0.5, exclusive=True) as device:
                device.port = connection.port
                device.dtr = True
                device.rts = False
                device.open()
                with self._lock:
                    connection.device = device
                self._listen(connection)
        except (ImportError, OSError):
            self._fail(connection, "Could not read the BOX-3. Check its USB cable and close any serial monitor.")
        finally:
            connection.cancel()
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
                    self._fail(connection, "The port did not answer. Flash the BOX-3 conversation firmware and retry.")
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
            for name in ("i2s", "speaker", "mic", "muted"):
                if type(payload.get(name)) is bool:
                    hardware[name] = payload[name]
            with self._lock:
                connection.hardware.update(hardware)
            connection.ready.set()
            result = {"event": event}
        elif not connection.ready.is_set():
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
            result = capture.accept(payload)
        elif event == "hear":
            target = payload.get("target")
            result = {"event": event, "target": target} if target in ("incoming", "draft") else {"event": event}
        elif event in ("clarify", "record"):
            result = {"event": event}
        elif event == "phrase":
            key = payload.get("key")
            result = {"event": event, "key": key} if isinstance(key, str) and len(key) <= 24 else None
        elif event in ("share", "discard"):
            draft_id = payload.get("draft_id")
            result = {"event": event, "draft_id": draft_id} if isinstance(draft_id, str) and DRAFT_ID.fullmatch(draft_id) else None
        else:
            return
        if result is not None:
            try:
                connection.events.put_nowait(result)
            except Full:
                self._fail(connection, "The BOX-3 sent more requests than EMpath could process. Reconnect to retry.")

    def _dispatch(self, connection):
        while not connection.stopped.is_set():
            try:
                event = connection.events.get(timeout=0.15)
            except Empty:
                continue
            if not connection.stopped.is_set():
                try:
                    self._on_event(event)
                except Exception:
                    self._fail(connection, "EMpath could not process the BOX-3 request. Reconnect to retry.")


def _write(device, payload):
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"
    if len(encoded) > MAX_LINE_BYTES:
        raise ValueError("The BOX-3 message is too large.")
    if device.write(encoded) != len(encoded):
        raise OSError("Incomplete USB write")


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
