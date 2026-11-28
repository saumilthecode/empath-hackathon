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

    def test_same_replay_pulse_uses_actual_model_and_owner_scoped_gate(self):
        room = self.request("/api/care/start", {})[1]
        owner = room["owner"]
        self.care(owner, "pulse", enabled=True)
        self.seed_replay()
        with self.pulse.lock:
            self.pulse.pulse_bpm = 100
        clock = 50
        with patch("express.time.monotonic", side_effect=lambda: clock):
            state = self.care(owner, "rehearsal-scene", scene="classroom")[1]
            self.assertFalse(state["emsense"]["offered"])
            clock += 1.3
            state = self.care(owner, "status")[1]["emsense"]
            self.assertTrue(state["offered"])
            self.assertEqual((state["action"], state["profile"]), ("sound", "sound"))
            self.assertEqual(state["inputs"]["pulse"], {"source": "replay", "status": "stable",
                                                       "bpm": 100, "baseline_bpm": 70})
            self.assertEqual(state["inputs"]["motion"]["score"], 18)
            self.assertEqual(state["inputs"]["sound"]["source"], "replay")
            self.assertIn("It's too loud for me.", state["quick_words"])
            play = self.care(owner, "rehearsal-scene", scene="play")[1]["emsense"]
            self.assertEqual(play["inputs"]["pulse"], state["inputs"]["pulse"])
            self.assertEqual((play["action"], play["profile"], play["offered"]), ("none", "play", False))
            self.assertIn("active play", play["reason"])
            self.assertEqual(play["inputs"]["motion"]["score"], 88)
            self.care(owner, "rehearsal-scene", scene="classroom")
            clock += 1.3
            self.assertTrue(self.care(owner, "status")[1]["emsense"]["offered"])
            with patch("turtle_checkin.monotonic", return_value=clock):
                self.care(owner, "dismiss-pulse")
            clock += 32
            dismissed = self.care(owner, "status")[1]["emsense"]
            self.assertFalse(dismissed["offered"])
            self.assertIn("dismissed", dismissed["reason"])
            self.assertNotIn("emsense", self.request("/api/care/view?token=" + room["viewer"])[1])
            self.assertNotIn("emsense", self.care(room["viewer"], "status")[1])

    def test_replay_room_with_live_pulse_keeps_per_input_provenance(self):
        self.care(self.first, "pulse", enabled=True)
        reader = self.pulse
        with reader.lock:
            reader.state, reader.port, reader.source = "streaming", "test-port", "USB fixture"
            reader.quality, reader.pulse_bpm, reader.baseline_bpm = "stable", 100, 70
            reader.support_reason = "baseline"
        state = self.care(self.first, "rehearsal-scene", scene="quiet")[1]["emsense"]
        self.assertEqual(state["inputs"]["pulse"]["source"], "live")
        self.assertEqual(state["inputs"]["sound"]["source"], "replay")
        self.assertEqual(state["inputs"]["motion"]["source"], "replay")
        self.assertEqual((state["inputs"]["activity"]["source"], state["inputs"]["activity"]["value"]),
                         ("replay", "quiet"))
        self.assertEqual(state["action"], "general")
        self.assertNotIn("active play", state["reason"])

    def test_live_room_with_replay_pulse_preserves_unknown_context_and_private_work(self):
        self.care(self.second, "pulse", enabled=True)
        self.seed_replay()
        box = self.box
        box.monitor_room = True
        sensors = box.bridge.snapshot.return_value
        sensors.update(motion_mg=4, room={"status": "live", "sound": 10, "sound_delta_db": 0.8,
                                          "baseline_dbfs": -50, "calibrated": True})
        clock = 101
        with patch("talk_box.monotonic", side_effect=lambda: clock):
            def tick():
                box.update_turtle()
                return self.care(self.second, "status")[1]["emsense"]

            self.assertFalse(tick()["offered"])
            clock += 1.3
            state = tick()
            self.assertEqual((state["offered"], state["action"], state["inputs"]["activity"]["value"]),
                             (True, "general", "unknown"))
            self.assertNotIn("active play", state["reason"])
            self.assertEqual(state["inputs"]["pulse"]["source"], "replay")
            self.assertEqual(state["inputs"]["motion"], {"source": "live", "status": "fresh", "score": 16, "mg": 4})
            self.assertEqual(state["inputs"]["sound"]["baseline_dbfs"], -50)
            box.draft = {"id": "scripted-private", "text": "My own words", "listen": False}
            clock += 0.5
            state = tick()
            self.assertFalse(state["offered"])
            self.assertIn("draft", state["reason"])
            box.draft = None
            sensors["room"]["status"] = "paused"
            clock += 5
            state = tick()
            self.assertEqual((state["offered"], state["action"], state["inputs"]["sound"]["score"]),
                             (False, "waiting", None))
            self.assertIn("audio", state["reason"])
