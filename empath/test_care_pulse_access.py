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
from pulse import PulseReader
from server import RequestHandler
from talk_box import TalkBox


class QuietHandler(RequestHandler):
    def log_message(self, *args):
        pass


class CarePulseAccessTest(unittest.TestCase):
    def setUp(self):
        server = self.server = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
        self.addCleanup(server.server_close)
        server.model, server.model_name = None, "fixture"
        server.express = ExpressSessions()
        server.pulse = self.pulse = PulseReader()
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

    def seed_pulse(self):
        with self.pulse.lock:
            self.pulse.state, self.pulse.port, self.pulse.source = "streaming", "/dev/cu.fixture", "USB pulse sensor"
            self.pulse.pulse_bpm, self.pulse.baseline_bpm = 102, 70
            self.pulse.quality, self.pulse.support_reason = "stable", "baseline"
            self.pulse.samples.clear()
            self.pulse.samples.extend((1500, 1510, 1530, 1505))

    def test_only_lease_owner_can_read_or_control_claimed_pulse(self):
        self.seed_pulse()
        self.assertEqual(self.request("/api/pulse")[1]["pulse_bpm"], 102)
        self.assertNotIn("pulse_reading", self.care(self.second, "status")[1])
        self.assertEqual(self.care(self.first, "pulse", enabled=True)[0], 200)
        self.seed_pulse()

        owner = self.care(self.first, "status")[1]
        self.assertEqual(owner["pulse_reading"]["samples"], [1500, 1510, 1530, 1505])
        self.assertEqual(owner["pulse_notice"], "pulse")
        stranger = self.care(self.second, "status")[1]
        self.assertNotIn("pulse_reading", stranger)
        self.assertIsNone(stranger["pulse_notice"])
        self.assertNotIn("pulse_bpm", self.request("/api/pulse")[1])
        self.assertEqual(self.care(self.second, "pulse-baseline")[0], 400)
        self.assertEqual(self.care(self.first, "pulse-source", source="replay")[0], 404)
        self.assertEqual(self.care(self.first, "rehearsal-scene", scene="classroom")[0], 404)

        baseline = self.care(self.first, "pulse-baseline")[1]
        self.assertEqual(baseline["pulse_reading"]["baseline_bpm"], 102)
        with self.pulse.lock:
            self.pulse.quality, self.pulse.pulse_bpm = "adjust", None
        unstable = self.care(self.first, "status")[1]["pulse_reading"]
        self.assertEqual(unstable["samples"], [1500, 1510, 1530, 1505])
        self.assertIsNone(unstable["pulse_bpm"])

        self.assertEqual(self.care(self.first, "pulse", enabled=False)[0], 200)
        bench = self.request("/api/pulse")[1]
        self.assertEqual(bench["samples"], [])
        self.assertIsNone(bench["pulse_bpm"])
        self.assertIsNone(bench["baseline_bpm"])
        self.assertIsNone(bench["support_reason"])
        self.seed_pulse()
        self.assertEqual(self.request("/api/pulse")[1]["pulse_bpm"], 102)

    def test_turtle_clears_display_and_blocks_other_sessions_sensor_input(self):
        def pulse_packet():
            return next(record[0] for record, _ in reversed(self.box.bridge.send_state.call_args_list)
                        if record[0]["state"] == "pulse_status")

        link = self.box.sessions.pulse_link(self.second)
        stream = object()
        link.feed_box(stream, "/dev/cu.fixture", 1000, [(0, 1500)])
        self.assertEqual(self.request("/api/pulse")[1]["samples"], [])
        with patch("talk_box.monotonic", return_value=99):
            self.box.update_turtle()
        self.assertEqual(pulse_packet()["bpm"], 0)
        self.assertEqual(self.care(self.second, "pulse", enabled=True)[0], 200)
        link.feed_box(stream, "/dev/cu.fixture", 1050, [(0, 1500)])
        self.assertEqual(self.care(self.second, "status")[1]["pulse_reading"]["samples"], [1500])
        self.assertGreater(self.care(self.second, "status")[1]["pulse_reading"]["bpm_wait_seconds"], 0)
        self.seed_pulse()
        with patch("talk_box.monotonic", return_value=100):
            self.box.update_turtle()
        self.assertEqual(pulse_packet()["bpm"], 102)

        self.assertEqual(self.care(self.second, "pulse", enabled=False)[0], 200)
        self.assertEqual(self.care(self.first, "pulse", enabled=True)[0], 200)
        link.feed_box(stream, "/dev/cu.fixture", 1100, [(0, 3000)])
        self.assertEqual(self.care(self.first, "status")[1]["pulse_reading"]["samples"], [])
        self.seed_pulse()
        with patch("talk_box.monotonic", return_value=101):
            self.box.update_turtle()
        packet = pulse_packet()
        self.assertEqual((packet["state"], packet["source"], packet["bpm"], packet["baseline_bpm"]),
                         ("pulse_status", "", 0, 0))

    def test_live_inputs_keep_raw_units_and_pause_for_private_work(self):
        self.care(self.second, "pulse", enabled=True)
        self.seed_pulse()
        box = self.box
        box.monitor_room = True
        sensors = box.bridge.snapshot.return_value
        sensors.update(motion_mg=4, room={"status": "live", "sound_dbfs": -49.2, "sound_delta_db": 0.8,
                                          "baseline_dbfs": -50, "calibrated": True, "observed_at": 101})
        clock = 101
        with patch("talk_box.monotonic", side_effect=lambda: clock):
            def tick():
                box.update_turtle()
                return self.care(self.second, "status")[1]["emsense"]

            self.assertFalse(tick()["offered"])
            for _ in range(3):
                clock += 0.5
                sensors["room"]["observed_at"] = clock
                state = tick()
            self.assertEqual((state["offered"], state["action"], state["inputs"]["activity"]["value"]),
                             (True, "general", "unknown"))
            self.assertNotIn("active play", state["reason"])
            self.assertEqual(state["inputs"]["pulse"]["source"], "live")
            self.assertEqual(state["inputs"]["motion"], {"source": "live", "status": "fresh", "mg": 4})
            self.assertEqual(state["inputs"]["sound"], {"source": "live", "status": "live", "dbfs": -49.2,
                                                       "delta_db": 0.8, "baseline_dbfs": -50})
            box.draft = {"id": "scripted-private", "text": "My own words", "listen": False}
            clock += 0.5
            state = tick()
            self.assertFalse(state["offered"])
            self.assertIn("draft", state["reason"])
            box.draft = None
            sensors["room"]["status"] = "paused"
            sensors["room"]["sound_dbfs"] = None
            clock += 5
            state = tick()
            self.assertEqual((state["offered"], state["action"], state["inputs"]["sound"]["dbfs"]),
                             (False, "waiting", None))
            self.assertIn("audio", state["reason"])
            sensors["room"]["status"] = "muted"
            sensors["motion_mg"] = None
            self.pulse.pulse_bpm = 91
            for _ in range(4):
                clock += 0.5
                state = tick()
            self.assertEqual((state["offered"], state["action"]), (True, "general"))
            sensors.update(motion_mg=4, room={"status": "live", "sound_delta_db": 9, "calibrated": True})
            for _ in range(4):
                clock += 0.5
                sensors["room"]["observed_at"] = clock
                tick()
            result = self.care(self.second, "status")[1]
            self.assertEqual(result["pulse_notice"], "sound")
            self.assertTrue(result["pulse_observation_available"])
            viewer = self.server.express.owners[self.second]
            self.assertIsNone(self.server.express.view(viewer, care=True)["message"])
            self.assertEqual(self.care(self.second, "share", need="too_loud", include_checkin=True)[0], 200)
            self.assertEqual(self.server.express.view(viewer, care=True)["message"]["observation"], "pulse")

    def test_pulse_above_95_opens_a_private_checkin_without_a_baseline(self):
        self.assertEqual(self.care(self.second, "pulse", enabled=True)[0], 200)
        self.seed_pulse()
        self.pulse.baseline_bpm = None
        self.pulse.support_reason = None
        clock = 101
        with patch("talk_box.monotonic", side_effect=lambda: clock), patch("turtle_checkin.monotonic", side_effect=lambda: clock):
            for bpm, quality, expected in ((95, "stable", False), (96, "adjust", False), (96, "stable", True)):
                self.pulse.pulse_bpm, self.pulse.quality = bpm, quality
                for _ in range(4):
                    clock += 0.5
                    self.box.update_turtle()
                self.assertEqual(bool(self.box.notice_id), expected)
            state = self.care(self.second, "status")[1]
            self.assertEqual(state["pulse_notice"], "pulse")
            self.assertIn("95 BPM", state["emsense"]["reason"])
            self.assertTrue(self.box.notice_id)
            self.assertIsNone(self.server.express.view(self.server.express.owners[self.second], care=True)["message"])
            self.assertEqual(self.care(self.second, "dismiss-pulse")[0], 200)
            for _ in range(4):
                clock += 0.5
                self.box.update_turtle()
            self.assertIsNone(self.care(self.second, "status")[1]["pulse_notice"])
            self.assertFalse(self.box.notice_id)
            self.pulse.pulse_bpm = 95
            for elapsed in (1, 30):
                clock += elapsed
                self.box.update_turtle()
            self.pulse.pulse_bpm = 96
            for _ in range(4):
                clock += 0.5
                self.box.update_turtle()
            self.assertTrue(self.box.notice_id)
