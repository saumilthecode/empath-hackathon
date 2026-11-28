import base64
from concurrent.futures import ThreadPoolExecutor
import json
import os
from queue import Queue
import select
import unittest
from unittest.mock import patch

import box3


class BoxBridgeTest(unittest.TestCase):
    def setUp(self):
        self.master, slave = os.openpty()
        self.addCleanup(os.close, self.master)
        self.addCleanup(os.close, slave)
        self.port = os.ttyname(slave)
        self.queue = Queue()
        self.bridge = box3.BoxBridge(self.queue.put)
        self.addCleanup(self.bridge.stop)
        self.output = b""
        with patch.object(box3, "ports", return_value=[{"path": self.port, "label": "PTY"}]):
            self.bridge.start(self.port)
        self.assertEqual(self.read_host(), {"state": "probe"})
        self.write_box({"event": "ready"})
        self.assertEqual(self.queue.get(timeout=2), {"event": "ready"})
        self.assertTrue(self.bridge.snapshot()["ready"])

    def write_box(self, payload):
        line = json.dumps(payload).encode() + b"\n"
        midpoint = len(line) // 2
        os.write(self.master, line[:midpoint])
        os.write(self.master, line[midpoint:])

    def read_host(self):
        while b"\n" not in self.output:
            readable, _, _ = select.select([self.master], [], [], 2)
            self.assertTrue(readable, "Timed out waiting for the Mac serial message")
            self.output += os.read(self.master, 4096)
        line, self.output = self.output.split(b"\n", 1)
        return json.loads(line)

    def test_review_controls_and_utf8_state(self):
        state = {"state": "ready", "draft_id": "draft-42", "draft": "Can I finish first? Maß", "incoming": "Soon"}
        self.assertTrue(self.bridge.send_state(state))
        self.assertEqual(self.read_host(), state)
        self.write_box({"event": "share"})
        self.write_box({"event": "share", "draft_id": "draft-42"})
        self.assertEqual(self.queue.get(timeout=2), {"event": "share", "draft_id": "draft-42"})
        self.bridge.stop()
        self.assertFalse(self.bridge.snapshot()["connected"])
        self.assertFalse(self.bridge.send_state(state))

    def test_hardware_and_diagnostics_only_keep_known_metrics(self):
        self.write_box({"event": "ready", "touch": 36, "i2s": True, "muted": False, "mic": 1, "text": "private"})
        self.assertEqual(self.queue.get(timeout=2), {"event": "ready"})
        self.write_box({"event": "diagnostic", "stage": "playback_finished", "pcm_bytes": 900, "tx_bytes": 1800})
        self.write_box({"event": "diagnostic", "stage": "clip_sent", "left_peak": 450, "right_peak": -9, "pcm": "private"})
        self.write_box({"event": "diagnostic", "stage": "unrecognized", "pcm_bytes": 512})
        self.write_box({"event": "hear", "target": "draft"})
        self.assertEqual(self.queue.get(timeout=2), {"event": "hear", "target": "draft"})
        snapshot = self.bridge.snapshot()
        self.assertEqual(snapshot["hardware"], {"touch": 36, "i2s": True, "muted": False})
        self.assertEqual(snapshot["diagnostic"], {
            "playback_finished": {"pcm_bytes": 900, "tx_bytes": 1800}, "clip_sent": {"left_peak": 450},
        })

    def test_capture_and_speaker_round_trip(self):
        pcm = b"\x01\xfe" * 512 + b"\xff\x7f" * 4
        start = {"event": "audio_begin", "mode": "compose", "rate": 16000}
        self.write_box(start)
        self.write_box({"event": "audio_chunk", "pcm": "not valid base64"})
        self.write_box({"event": "audio_end"})
        self.write_box(start)
        self.write_box({"event": "audio_chunk", "pcm": base64.b64encode(pcm[1024:]).decode("ascii")})
        self.write_box({"event": "audio_end", "bytes": len(pcm)})
        self.write_box(start)
        for part in (pcm[:1024], pcm[1024:]):
            self.write_box({"event": "audio_chunk", "pcm": base64.b64encode(part).decode("ascii")})
        self.write_box({"event": "audio_end", "bytes": len(pcm)})
        self.assertEqual(self.queue.get(timeout=2), {"event": "audio", "mode": "compose", "pcm": pcm})

        with ThreadPoolExecutor(max_workers=1) as writer:
            played = writer.submit(self.bridge.send_audio, pcm)
            self.assertEqual(self.read_host(), {"audio": "begin", "seq": 0, "rate": 16000, "bytes": len(pcm)})
            self.write_box({"event": "audio_ack", "seq": 0})
            received = bytearray()
            for sequence in (1, 2, 3):
                frame = self.read_host()
                self.assertEqual(frame["audio"], "chunk")
                self.assertEqual(frame["seq"], sequence)
                received.extend(base64.b64decode(frame["pcm"]))
                if sequence == 1:
                    # One ACK is lost. The device must get the same record and ACK
                    # without adding its samples a second time.
                    self.assertEqual(self.read_host(), frame)
                self.write_box({"event": "audio_ack", "seq": sequence})
            self.assertEqual(received, pcm)
            self.assertEqual(self.read_host(), {"audio": "end", "seq": 4})
            self.write_box({"event": "audio_ack", "seq": 4})
            self.assertTrue(played.result(timeout=2))

    def test_disconnect_interrupts_playback_ack_wait(self):
        with patch.object(box3, "PLAYBACK_ACK_SECONDS", 3), ThreadPoolExecutor(max_workers=1) as writer:
            played = writer.submit(self.bridge.send_audio, b"\0\0")
            frame = self.read_host()
            self.assertEqual(frame["audio"], "begin")
            self.bridge.stop()
            self.assertFalse(played.result(timeout=0.25))


if __name__ == "__main__":
    unittest.main()
