"""Exercise the pulse lease across both web surfaces and the turtle link."""

from contextlib import closing
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from threading import Thread
import unittest
from unittest.mock import Mock, patch

from care_box import CareBoxSession
from express import ExpressSessions
from rehearsal import RehearsalPulseReader
from server import RequestHandler
from talk_box import TalkBox


class QuietHandler(RequestHandler):
    def log_message(self, *args):
        pass


class CarePulseAccessTest(unittest.TestCase):
    def setUp(self):
        server = self.server = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
        self.addCleanup(server.server_close)
        server.model, server.model_name, server.demo_fusion = None, "fake", True
        server.express = ExpressSessions()
        server.pulse = self.pulse = RehearsalPulseReader()
        adapter = CareBoxSession(server.express, {"actions": {}}, {}, pulse=self.pulse)
        server.care_box = self.box = TalkBox(adapter, Mock(), {}, transcript_limit=160)
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.025}, daemon=True)
        worker.start()
        self.addCleanup(worker.join, 1)
        self.addCleanup(server.shutdown)
        self.first = self.request("/api/care/start", {})[1]["owner"]
        self.second = self.request("/api/care/start", {})[1]["owner"]
        self.box.bridge = Mock()
        self.box.bridge.send_state.return_value = True
        self.box.bridge.snapshot.return_value = {"ready": True, "hardware": {"pulse": True}, "motion_mg": 0, "room": None}
        self.box.token = self.second

    def request(self, path, body=None):
        with closing(HTTPConnection("127.0.0.1", self.server.server_port, timeout=2)) as connection:
            if body is None:
                connection.request("GET", path)
            else:
                connection.request("POST", path, body=json.dumps(body), headers={"Content-Type": "application/json"})
            response = connection.getresponse()
            return response.status, json.load(response)

    def care(self, owner, action, **body):
        return self.request(f"/api/care/{action}", {"owner": owner, **body})

    def seed_replay(self):
        with self.pulse.lock:
            self.pulse.state, self.pulse.port, self.pulse.source = "streaming", "synthetic", "Fixture replay"
            self.pulse.pulse_bpm, self.pulse.baseline_bpm = 102, 70
            self.pulse.quality, self.pulse.support_reason = "stable", "baseline"
            self.pulse.samples.extend((1500, 1510, 1530, 1505))

    def test_only_lease_owner_can_read_or_control_claimed_pulse(self):
        self.seed_replay()
        self.assertEqual(self.request("/api/pulse")[1]["pulse_bpm"], 102)
        self.assertEqual(self.care(self.second, "status")[1]["pulse_reading"]["pulse_bpm"], 102)
        self.assertEqual(self.care(self.first, "pulse", enabled=True)[0], 200)
        self.seed_replay()

        owner = self.care(self.first, "status")[1]
        self.assertEqual(owner["pulse_reading"]["samples"], [1500, 1530])
        self.assertEqual(owner["pulse_notice"], "rehearsal")
        stranger = self.care(self.second, "status")[1]
        self.assertNotIn("pulse_reading", stranger)
        self.assertIsNone(stranger["pulse_notice"])
        self.assertNotIn("pulse_bpm", self.request("/api/pulse")[1])
        with patch.object(self.pulse, "start") as start, patch.object(self.pulse, "stop") as stop:
            self.assertEqual(self.care(self.second, "pulse-source", source="replay")[0], 400)
            self.assertEqual(self.care(self.second, "pulse-source", source="live")[0], 400)
            self.assertEqual(self.care(self.second, "pulse-baseline")[0], 400)
            self.assertEqual(self.request("/api/pulse/connect", {"port": "synthetic"})[0], 409)
            self.assertEqual(self.request("/api/pulse/disconnect", {})[0], 409)
            self.assertEqual(self.request("/api/pulse/baseline", {})[0], 409)
            start.assert_not_called()
            stop.assert_not_called()
            self.assertEqual(self.care(self.first, "pulse-source", source="live")[0], 200)
            stop.assert_called_once_with()

        self.assertEqual(self.care(self.first, "pulse", enabled=False)[0], 200)
        bench = self.request("/api/pulse")[1]
        self.assertEqual(bench["samples"], [])
        self.assertIsNone(bench["pulse_bpm"])
        self.assertIsNone(bench["baseline_bpm"])
        self.assertIsNone(bench["support_reason"])
        self.seed_replay()
        self.assertEqual(self.request("/api/pulse")[1]["pulse_bpm"], 102)

    def test_turtle_clears_display_and_blocks_other_sessions_sensor_input(self):
        link = self.box.sessions.pulse_link(self.second)
        stream = object()
        link.feed_box(stream, "/dev/cu.fixture", 1000, [(0, 1500)])
        self.assertEqual(self.request("/api/pulse")[1]["samples"], [1500])
        self.seed_replay()
        with patch("talk_box.monotonic", return_value=100):
            self.box.update_turtle()
        self.assertEqual(self.box.bridge.send_state.call_args.args[0]["bpm"], 102)

        self.assertEqual(self.care(self.first, "pulse", enabled=True)[0], 200)
        link.feed_box(stream, "/dev/cu.fixture", 1100, [(0, 3000)])
        self.assertEqual(self.care(self.first, "status")[1]["pulse_reading"]["samples"], [])
        self.seed_replay()
        with patch("talk_box.monotonic", return_value=101):
            self.box.update_turtle()
        packet = self.box.bridge.send_state.call_args.args[0]
        self.assertEqual((packet["state"], packet["source"], packet["bpm"], packet["baseline_bpm"]),
                         ("pulse_status", "", 0, 0))
