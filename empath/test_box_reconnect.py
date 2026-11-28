import base64
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
from queue import Queue
import select
from tempfile import TemporaryDirectory
from threading import Event
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from box3 import BoxBridge
from pulse import PulseReader


class Terminal:
    def __init__(self):
        self.master, self.slave = os.openpty()
        self.pending = b""

    def close_master(self):
        if self.master is not None:
            os.close(self.master)
            self.master = None

    def close(self):
        self.close_master()
        os.close(self.slave)

    def attach(self, path):
        if path.is_symlink():
            path.unlink()
        path.symlink_to(os.ttyname(self.slave))

    def send(self, event, **fields):
        payload = {"event": event, **fields}
        os.write(self.master, json.dumps(payload).encode() + b"\n")

    def received(self, timeout=2):
        deadline = time.monotonic() + timeout
        while b"\n" not in self.pending:
            readable, _, _ = select.select([self.master], [], [], max(0, deadline - time.monotonic()))
            if not readable:
                return None
            self.pending += os.read(self.master, 4096)
        line, self.pending = self.pending.split(b"\n", 1)
        return json.loads(line)


class ReconnectTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.devices = []
        for patcher in (patch("serial.tools.list_ports.comports", side_effect=lambda: self.devices[:]),
                        patch("box3.RECONNECT_SECONDS", 0.05)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.pulse = PulseReader()
        self.events = Queue()
        self.handle_event = self.events.put
        self.bridge = BoxBridge(lambda event: self.handle_event(event), pulse_reader=self.pulse)

    def tearDown(self):
        self.bridge.stop()

    def terminal(self):
        endpoint = Terminal()
        self.addCleanup(endpoint.close)
        return endpoint

    def show(self, terminal, name, serial_number):
        path = self.directory / name
        terminal.attach(path)
        return SimpleNamespace(device=str(path), product="USB JTAG/serial debug unit",
                               description=None, vid=0x303A, pid=0x1001, serial_number=serial_number)

    def wait_until(self, condition):
        deadline = time.monotonic() + 2
        while not condition():
            if time.monotonic() >= deadline:
                self.fail("Timed out waiting for the link state to change")
            time.sleep(0.01)

    def pair(self, terminal, serial_number):
        device = self.show(terminal, "first", serial_number)
        self.devices = [device]
        self.bridge.start(device.device)
        self.ready(terminal)
        return device

    def ready(self, terminal):
        self.assertEqual(terminal.received(), {"state": "probe"})
        terminal.send("ready", touch=93, pulse=True)
        self.assertEqual(self.events.get(timeout=2), {"event": "ready"})

    def test_verified_box_rejoins_on_a_new_path_and_ignores_spare_on_old_path(self):
        first, spare, moved = self.terminal(), self.terminal(), self.terminal()
        first_device = self.pair(first, "24:EC:4A:52:BC:A8")
        initial_generation = self.bridge.snapshot()["connection_generation"]
        first.send("pulse", last_ms=1000, samples=[[10, 1900], [0, 1905]])
        self.wait_until(lambda: self.pulse.snapshot()["port"] == first_device.device)

        with ThreadPoolExecutor(max_workers=1) as worker:
            playback = worker.submit(self.bridge.send_audio, b"\0\0")
            self.assertEqual(first.received()["audio"], "begin")
            first.close_master()
            spare_device = self.show(spare, "first", "AA:BB:CC:DD:EE:FF")
            self.devices = [spare_device]
            self.wait_until(lambda: self.bridge.snapshot()["reconnecting"])
            self.wait_until(lambda: not self.pulse.snapshot()["box_available"])
            self.assertFalse(playback.result(timeout=1))
            self.assertIsNone(spare.received(timeout=0.2))

        moved_device = self.show(moved, "second", "24:ec:4a:52:bc:a8")
        self.devices = [spare_device, moved_device]
        self.ready(moved)
        self.assertEqual(self.bridge.snapshot()["port"], moved_device.device)
        self.assertFalse(self.bridge.snapshot()["reconnecting"])
        self.assertGreater(self.bridge.snapshot()["connection_generation"], initial_generation)
        moved.send("pulse", last_ms=50, samples=[[10, 2000], [0, 2002]])
        moved.send("quick_speak", key="water")
        self.assertEqual(self.events.get(timeout=2), {"event": "quick_speak", "key": "water"})
        self.assertEqual(self.pulse.snapshot()["port"], moved_device.device)
        self.assertEqual(self.pulse.snapshot()["samples"], [2000, 2002])

        moved.send("audio_begin", mode="clarify", rate=16000, capture_id=42)
        moved.send("audio_chunk", pcm=base64.b64encode(b"\x01\x00\x02\x00").decode())
        moved.send("audio_end", bytes=4, capture_id=42)
        listen = self.events.get(timeout=2)
        self.assertEqual((listen["event"], listen["mode"], listen["capture_id"], listen["pcm"]),
                         ("audio", "clarify", 42, b"\x01\x00\x02\x00"))
        self.assertFalse(listen["cancelled"].is_set())
        response = {"state": "ready", "capture_id": 42, "listen_review": True, "draft": "Which folder?"}
        self.assertTrue(self.bridge.send_state(response))
        self.assertEqual(moved.received(), response)
        self.assertIsNone(spare.received(timeout=0.2))

    def test_recovery_waits_until_the_verified_identity_is_unique(self):
        first, duplicate, moved = self.terminal(), self.terminal(), self.terminal()
        self.pair(first, "box")
        first.close_master()
        self.devices = [self.show(duplicate, "duplicate", "BOX"), self.show(moved, "second", "box")]
        self.wait_until(lambda: self.bridge.snapshot()["reconnecting"])
        self.assertIsNone(duplicate.received(timeout=0.2))
        self.assertIsNone(moved.received(timeout=0.2))
        self.devices = [self.devices[1]]
        self.ready(moved)
        self.assertFalse(self.bridge.snapshot()["reconnecting"])

    def test_explicit_stop_ends_a_reconnect_attempt(self):
        first, moved = self.terminal(), self.terminal()
        self.pair(first, "box")
        self.devices = []
        first.close_master()
        self.wait_until(lambda: self.bridge.snapshot()["reconnecting"])
        self.bridge.stop()
        self.devices = [self.show(moved, "second", "box")]
        self.assertFalse(self.bridge.snapshot()["reconnecting"])
        self.assertIsNone(moved.received(timeout=0.2))

    def test_connection_without_usb_serial_remains_manual(self):
        first, replacement = self.terminal(), self.terminal()
        self.pair(first, None)
        self.devices = [self.show(replacement, "first", None)]
        first.close_master()
        self.wait_until(lambda: self.bridge.snapshot()["error"] is not None)
        self.assertFalse(self.bridge.snapshot()["reconnecting"])
        self.assertIsNone(replacement.received(timeout=0.2))

    def test_audio_cancel_reaches_active_handler_without_waiting_for_it(self):
        first = self.terminal()
        self.pair(first, "box")
        release = Event()
        self.addCleanup(release.set)

        def capture_event(event):
            self.events.put(event)
            if event["event"] == "audio":
                release.wait(timeout=2)

        self.handle_event = capture_event
        first.send("audio_begin", mode="clarify", rate=16000, capture_id=19)
        first.send("audio_chunk", pcm=base64.b64encode(b"\0\0").decode())
        first.send("audio_end", bytes=2, capture_id=19)
        event = self.events.get(timeout=2)
        self.assertEqual(event["capture_id"], 19)
        self.assertFalse(event["cancelled"].is_set())
        first.send("audio_cancel", capture_id=19)
        self.assertTrue(event["cancelled"].wait(timeout=0.5))
        release.set()
        self.assertEqual(self.events.get(timeout=2), {"event": "audio_cancel", "capture_id": 19})

    def test_old_callback_cannot_write_to_recovered_link(self):
        first, moved = self.terminal(), self.terminal()
        self.pair(first, "box")
        finish = Event()
        self.addCleanup(finish.set)
        attempted_write = Queue()

        def capture_event(event):
            self.events.put(event)
            if event["event"] == "audio" and finish.wait(timeout=3):
                attempted_write.put((self.bridge.is_current_event(),
                                     self.bridge.send_state({"state": "ready", "draft": "Old clip"})))

        self.handle_event = capture_event
        first.send("audio_begin", mode="clarify", rate=16000, capture_id=24)
        first.send("audio_chunk", pcm=base64.b64encode(b"\0\0").decode())
        first.send("audio_end", bytes=2, capture_id=24)
        interrupted = self.events.get(timeout=2)
        first.close_master()
        self.devices = [self.show(moved, "second", "box")]
        self.ready(moved)
        self.assertTrue(interrupted["cancelled"].is_set())
        finish.set()
        self.assertEqual(attempted_write.get(timeout=2), (False, False))


if __name__ == "__main__":
    unittest.main()
