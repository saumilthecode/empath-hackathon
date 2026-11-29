import argparse
import base64
import binascii
from contextlib import contextmanager
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import IPv4Address
import json
from io import BytesIO
import os
from pathlib import Path
import threading
import time
from urllib.parse import parse_qs, urlsplit
import wave

from box3 import MAX_CAPTURE_BYTES, SAMPLE_RATE, ports as box_ports
from care_box import CareBoxSession, NOTICE_TEXT, pulse_notice, sense_diagnostics
from conversation import assist
from express import ExpressSessions
from listen_feedback import ListenSettings
from natural_voice import VOICE_PRESETS
from talk_box import ACOUSTIC_ENHANCED, TalkBox
from talk_sessions import INVITE_SECONDS, MESSAGE_LIMIT, TalkSessions
from turtle_checkin import DEFAULT_QUICK_WORDS, DEMO_BASELINE_BPM, SCENES, rehearsal_checkin


STATIC = Path(__file__).with_name("web")
CARE_OPTIONS = json.loads((STATIC / "care-options.json").read_text(encoding="utf-8"))
BOX_PHRASES = {key: CARE_OPTIONS["needs"][key]["label"]
               for key in ("too_loud", "more_time", "break", "water", "help", "okay")}
ROUTES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/microphone.js": ("microphone.js", "text/javascript; charset=utf-8"),
    "/pulse-ui.js": ("pulse-ui.js", "text/javascript; charset=utf-8"),
    "/pulse-waveform.js": ("pulse-waveform.js", "text/javascript; charset=utf-8"),
    "/session-export.js": ("session-export.js", "text/javascript; charset=utf-8"),
    "/study": ("study.html", "text/html; charset=utf-8"),
    "/study.js": ("study.js", "text/javascript; charset=utf-8"),
    "/study-practice.json": ("study-practice.json", "application/json; charset=utf-8"),
    "/pilot": ("pilot.html", "text/html; charset=utf-8"),
    "/pilot.js": ("pilot.js", "text/javascript; charset=utf-8"),
    "/express": ("express.html", "text/html; charset=utf-8"),
    "/express.js": ("express.js", "text/javascript; charset=utf-8"),
    "/partner": ("partner.html", "text/html; charset=utf-8"),
    "/partner.js": ("partner.js", "text/javascript; charset=utf-8"),
    "/communicate": ("communicate.html", "text/html; charset=utf-8"),
    "/conversation": ("conversation.html", "text/html; charset=utf-8"),
    "/conversation.js": ("conversation.js", "text/javascript; charset=utf-8"),
    "/conversation-mic.js": ("conversation-mic.js", "text/javascript; charset=utf-8"),
    "/conversation.css": ("conversation.css", "text/css; charset=utf-8"),
    "/caregiver": ("caregiver.html", "text/html; charset=utf-8"),
    "/care.js": ("care.js", "text/javascript; charset=utf-8"),
    "/care.css": ("care.css", "text/css; charset=utf-8"),
    "/care-options.json": ("care-options.json", "application/json; charset=utf-8"),
    "/care-font/atkinson-next-latin.woff2": ("care-font/atkinson-next-latin.woff2", "font/woff2"),
}
for need in CARE_OPTIONS["needs"]:
    path = f"care-icons/{need}.png"
    ROUTES[f"/{path}"] = (path, "image/png")
PULSE_ACTIONS = {"connect", "disconnect", "baseline", "support", "dismiss"}
PULSE_RESERVED_MESSAGE = "Pulse is in use on a private communication screen."
EXPRESS_ACTIONS = {"start", "share", "clear", "close", "status", "respond"}
MAX_BODY_BYTES = 450_000
TRANSCRIPTION_OPTIONS = {"language": "en", "fp16": False, "temperature": 0, "condition_on_previous_text": False}
COMMUNICATION_ONLY_MESSAGE = "This session uses letters and symbols. Start the full EMpath app for captions and the sensor."
COMPANION_ASSETS = frozenset((
    "/style.css", "/conversation.css", "/conversation.js", "/conversation-mic.js",
    "/care-font/atkinson-next-latin.woff2", "/care-options.json",
    *(path for path in ROUTES if path.startswith("/care-icons/")),
))


class RequestHandler(BaseHTTPRequestHandler):
    def log_request(self, code="-", size="-"):
        if self.path.startswith(("/api/express/", "/api/care/", "/api/conversation/")):
            return
        if self.path != "/api/pulse" or code != 200:
            super().log_request(code, size)

    def send_bytes(self, content, mime_type, status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        try:
            self.end_headers()
            self.wfile.write(content)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def send_json(self, payload, status=200):
        self.send_bytes(json.dumps(payload).encode(), "application/json; charset=utf-8", status)

    def parse_request(self):
        if not super().parse_request():
            return False
        if self.headers.get("Host") not in self.allowed_hosts():
            self.send_json({"error": "Open EMpath on this Mac."}, 403)
            return False
        return True

    def allowed_hosts(self):
        return {f"{host}:{self.server.server_port}" for host in ("127.0.0.1", "localhost")}

    def do_GET(self):
        communication_only = self.server.model_name is None
        if self.path == "/api/health":
            self.send_json({"model": None, "communication_only": True} if communication_only
                           else {"model": self.server.model_name})
        elif communication_only and self.path == "/":
            self.send_response(303)
            self.send_header("Location", "/communicate")
            self.send_header("Content-Length", "0")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
        elif communication_only and (self.path in ("/express", "/partner", "/study") or
                                     self.path.startswith(("/api/pulse", "/api/express/"))):
            self.send_json({"error": COMMUNICATION_ONLY_MESSAGE}, 503)
        elif self.path.startswith(("/api/express/partner?", "/api/care/view?")):
            token = parse_qs(urlsplit(self.path).query).get("token", [""])[0]
            self.send_json(self.server.express.view(token, care=self.path.startswith("/api/care/")))
        elif self.path == "/api/pulse":
            reading = self.server.express.access_pulse(None, self.server.pulse.snapshot, allow_unclaimed=True)
            self.send_json(reading if reading is not None else
                           {"state": "reserved", "samples": [], "error": PULSE_RESERVED_MESSAGE})
        elif self.path == "/api/pulse/devices":
            self.send_json({"devices": self.server.pulse.devices()})
        elif self.path == "/api/pulse/bluetooth":
            import ble_pulse

            try:
                self.send_json({"devices": ble_pulse.devices()})
            except RuntimeError as error:
                self.send_json({"error": str(error)}, 503)
        elif self.path in ROUTES:
            filename, mime_type = ROUTES[self.path]
            self.send_bytes((STATIC / filename).read_bytes(), mime_type)
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path.startswith("/api/conversation/"):
            self.handle_conversation(self.path.removeprefix("/api/conversation/"))
            return
        if self.path.startswith("/api/care/"):
            self.handle_care(self.path.removeprefix("/api/care/"))
            return
        if self.server.model_name is None and (self.path == "/api/analyze" or
                                               self.path.startswith(("/api/pulse/", "/api/express/"))):
            self.send_json({"error": COMMUNICATION_ONLY_MESSAGE}, 503)
            return
        if self.path.startswith("/api/express/"):
            self.handle_express(self.path.removeprefix("/api/express/"))
            return
        action = self.path.removeprefix("/api/pulse/")
        if self.path != "/api/analyze" and (not self.path.startswith("/api/pulse/") or action not in PULSE_ACTIONS):
            self.send_error(404)
            return
        if self.headers.get_content_type() != "application/json":
            self.send_json({"error": "Send requests as JSON."}, 415)
            return
        if action in PULSE_ACTIONS:
            self.handle_pulse(action)
            return
        self.handle_analysis()

    def handle_analysis(self):
        import numpy as np

        from cues import SAMPLE_RATE, analyze_cues

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json({"error": "Invalid content length."}, 400)
            return
        if not 0 < length <= MAX_BODY_BYTES:
            self.send_json({"error": "This audio clip is too large or empty."}, 413)
            return
        try:
            request = json.loads(self.rfile.read(length))
            pcm = base64.b64decode(request["pcm"], validate=True)
            history = request.get("history", [])
            if len(pcm) % 2 or not 0 < len(pcm) <= 9 * SAMPLE_RATE * 2:
                raise ValueError("Invalid PCM length")
            if not isinstance(history, list) or len(history) > 3 or not all(isinstance(t, str) for t in history):
                raise ValueError("Invalid context")
        except (AttributeError, binascii.Error, KeyError, TypeError, ValueError):
            self.send_json({"error": "Invalid audio or conversation context."}, 400)
            return

        started = time.perf_counter()
        audio = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
        if len(audio) < SAMPLE_RATE // 4 or np.sqrt(np.mean(audio**2)) < 0.0025:
            self.send_json({"transcript": ""})
            return
        try:
            transcript = transcribe(self.server.model, self.server.inference_lock, audio)
            response = {"transcript": transcript}
            if transcript:
                try:
                    response.update(analyze_cues(transcript, audio, history))
                except Exception as error:
                    self.log_error("Cue analysis failed: %s", type(error).__name__)
            response["processing_ms"] = round((time.perf_counter() - started) * 1000)
            self.send_json(response)
        except Exception as error:
            self.log_error("Analysis failed: %s", type(error).__name__)
            self.send_json({"error": "Analysis failed. Try speaking again."}, 500)

    def handle_pulse(self, action):
        pulse = self.server.pulse
        port_path = None
        if action == "connect":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 <= length < 1024:
                    raise ValueError()
                body = json.loads(self.rfile.read(length)) if length else {}
                port_path = body.get("port")
                if port_path is not None and not isinstance(port_path, str):
                    raise ValueError()
            except (AttributeError, ValueError):
                self.send_json({"error": "Choose a USB serial device."}, 400)
                return

        def change_pulse():
            if action == "connect":
                pulse.start(port_path)
            elif action == "disconnect":
                pulse.stop()
            elif action == "baseline" and not pulse.set_baseline():
                raise ValueError("Hold your fingertip still until the pulse estimate is available.")
            elif action in ("support", "dismiss"):
                pulse.set_support("manual" if action == "support" else None)
            return pulse.snapshot()

        try:
            reading = self.server.express.access_pulse(None, change_pulse, allow_unclaimed=True)
            if reading is None:
                raise ValueError(PULSE_RESERVED_MESSAGE)
            self.send_json(reading)
        except ValueError as error:
            self.send_json({"error": str(error)}, 409)

    def local_origin(self):
        origin = self.headers.get("Origin")
        origins = {f"http://{host}:{self.server.server_port}" for host in ("127.0.0.1", "localhost")}
        if not origin or origin in origins:
            return True
        self.send_json({"error": "Open EMexpress on this Mac."}, 403)
        return False

    def session_body(self):
        length = int(self.headers.get("Content-Length", "0"))
        if self.headers.get_content_type() != "application/json" or not 0 < length < 4096:
            raise ValueError("Invalid sharing request.")
        try:
            body = json.loads(self.rfile.read(length))
        except (UnicodeError, json.JSONDecodeError) as error:
            raise ValueError("Invalid sharing request.") from error
        if not isinstance(body, dict):
            raise ValueError("Invalid sharing request.")
        return body

    def handle_conversation(self, action):
        if not self.local_origin():
            return
        if action == "transcribe":
            self.handle_conversation_clip()
            return
        if action == "listen":
            self.handle_conversation_listen()
            return
        try:
            body = self.session_body()
            sessions, box = self.server.talk, self.server.talk_box
            token = body.get("token")
            if action == "assist":
                result = assist(body.get("mode"), body.get("text"), body.get("context", ""))
            elif action == "companion-invite":
                origin = self.server.companion_origin
                if not origin:
                    raise ValueError("Start EMpath with companion access to invite another device.")
                url = f"{origin}/companion#{sessions.make_invite(token)}"
                result = {"url": url, "qr": companion_qr(url), "expires_in": INVITE_SECONDS}
            elif action == "companion-revoke":
                invite = body.get("invite")
                if not isinstance(invite, str) or len(invite) != 48:
                    raise ValueError("Choose an active partner link.")
                sessions.revoke_invite(token, invite)
                result = {"revoked": True}
            elif action == "start":
                result = sessions.start()
                result["companion_enabled"] = bool(self.server.companion_origin)
            elif action == "box-ports":
                if not sessions.action(token, "status")["active"]:
                    raise ValueError("Open an active conversation first.")
                try:
                    from box3 import ports
                except ImportError as error:
                    raise ValueError("Install the EMpath requirements to use the BOX-3.") from error
                result = {"ports": ports()}
            elif action in ("box-connect", "box-disconnect", "box-voice", "box-discard"):
                if action == "box-connect":
                    box.connect(token, body.get("port"), voice=voice_preset(body))
                elif action == "box-voice":
                    if not sessions.action(token, "status")["active"]:
                        raise ValueError("Open an active conversation first.")
                    box.set_voice(token, voice_preset(body))
                elif action == "box-discard":
                    box.discard_draft(token, body.get("draft_id"))
                else:
                    sessions.action(token, "status")
                    box.disconnect(token)
                result = box.snapshot(token)
            elif action in ("status", "send", "confirm", "end"):
                if action == "send" and body.get("box_draft_id") is not None:
                    result = box.share_draft(token, body["box_draft_id"], body.get("text"))
                else:
                    result = sessions.action(token, action, text=body.get("text"), message_id=body.get("message_id"),
                                             request_id=body.get("request_id"), reply_to=body.get("reply_to"))
                if action != "status" or not result["active"]:
                    box.sync()
                result.update(box=box.snapshot(token), box_audio=self.server.model is not None)
                result["companion_enabled"] = bool(self.server.companion_origin)
            else:
                self.send_json({"error": "Unknown conversation action."}, 404)
                return
            self.send_json(result)
        except (UnicodeError, ValueError) as error:
            self.send_json({"error": str(error)}, 400)

    def handle_conversation_clip(self):
        if self.server.model is None:
            self.send_json({"error": "Start the full EMpath app to use the microphone."}, 503)
            return
        if self.headers.get_content_type() != "application/octet-stream":
            self.send_json({"error": "Send a PCM audio clip."}, 415)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length % 2 or not SAMPLE_RATE // 2 <= length <= MAX_CAPTURE_BYTES:
                raise ValueError("Record between a quarter second and eight seconds.")
            pcm = self.rfile.read(length)
            if len(pcm) != length:
                raise ValueError("The audio clip did not arrive completely. Try recording again.")
            transcript, signal = transcribe_box(self.server.model, self.server.inference_lock, pcm)
            if not transcript:
                message = "That clip was too quiet." if signal.get("reason") == "low activity" else "No words recognized."
                self.send_json({"error": f"{message} Try again or type the words."}, 422)
                return
            self.send_json({"transcript": transcript[:MESSAGE_LIMIT]})
        except ValueError as error:
            self.send_json({"error": str(error)}, 400)
        except RuntimeError:
            self.send_json({"error": "Speech recognition failed. Try again or type the words."}, 500)

    def handle_conversation_listen(self):
        from box3 import synthesize_pcm

        try:
            body = self.session_body()
            pcm = synthesize_pcm(body.get("text"), voice=voice_preset(body))
            output = BytesIO()
            with wave.open(output, "wb") as recording:
                recording.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
                recording.writeframes(pcm)
            self.send_bytes(output.getvalue(), "audio/wav")
        except (UnicodeError, ValueError) as error:
            self.send_json({"error": str(error)}, 400)
        except RuntimeError:
            self.send_json({"error": "The local voice is unavailable. Try again."}, 503)

    def handle_express(self, action):
        if action not in EXPRESS_ACTIONS:
            self.send_json({"error": "Unknown partner action."}, 404)
            return
        if not self.local_origin():
            return
        try:
            body = self.session_body()
            if action == "start":
                self.send_json(self.server.express.create())
                return
            if action == "respond":
                viewer, message_id, reply = (body.get(key) for key in ("viewer", "message_id", "response"))
                if not isinstance(viewer, str) or not isinstance(message_id, str) or reply not in ("understood", "clarify"):
                    raise ValueError("Invalid partner reply.")
                if not self.server.express.respond(viewer, message_id, reply):
                    self.send_json({"error": "That message is no longer visible."}, 409)
                    return
                self.send_json({"accepted": True})
                return
            owner = body.get("owner")
            if not isinstance(owner, str) or len(owner) != 48:
                raise ValueError("Open a partner view first.")
            text = body.get("text")
            guidance = body.get("guidance", "")
            if action == "share":
                if not isinstance(text, str) or not 0 < len(text.strip()) <= 280:
                    raise ValueError("Write a message between 1 and 280 characters.")
                if not isinstance(guidance, str) or len(guidance.strip()) > 160:
                    raise ValueError("Keep the optional request under 160 characters.")
                text, guidance = text.strip(), guidance.strip() or None
            self.send_json(self.server.express.update(owner, action, text, guidance))
        except ValueError as error:
            self.send_json({"error": str(error)}, 400)

    def handle_care(self, action):
        if action not in {"start", "status", "share", "clear", "close", "context", "respond", "feedback",
                          "pulse", "dismiss-pulse", "box-ports", "box-connect", "box-disconnect", "box-listen", "rehearsal-scene",
                          "rehearsal-live", "pulse-baseline", "pulse-source"}:
            self.send_json({"error": "Unknown caregiver action."}, 404)
            return
        if not self.local_origin():
            return
        if self.server.pulse is None and action in ("pulse", "dismiss-pulse", "pulse-baseline", "pulse-source"):
            self.send_json({"error": COMMUNICATION_ONLY_MESSAGE}, 503)
            return
        if self.server.model is None and action.startswith("box-"):
            self.send_json({"error": "Start the full EMpath app to connect the BOX-3."}, 503)
            return
        if action == "rehearsal-scene" and not self.server.demo_fusion:
            self.send_json({"error": "Use the synthetic rehearsal to change replay inputs."}, 503)
            return
        try:
            body = self.session_body()
            result = self.care_action(action, body)
            if result is None:
                self.send_json({"error": "That shared item is no longer current."}, 409)
            else:
                if "pulse_notice" in result:
                    self.apply_turtle_notice(body["owner"], result)
                if action in ("respond", "share", "clear", "close"):
                    self.server.care_box.sync()
                self.send_json(result)
        except ValueError as error:
            self.send_json({"error": str(error)}, 400)

    def care_action(self, action, body):
        sessions = self.server.express
        if action == "start":
            return sessions.create(care=True)
        token_key = "viewer" if action in ("context", "respond") else "owner"
        token = body.get(token_key)
        if not isinstance(token, str) or len(token) != 48:
            raise ValueError("Open an active caregiver view first.")
        owner_update = partial(sessions.update, token, care=True, read_notice=self.care_pulse_notice)
        if action in ("status", "box-ports", "box-connect", "box-disconnect", "box-listen", "rehearsal-scene", "rehearsal-live"):
            state = owner_update("status")
            if action != "status" and not state["active"]:
                raise ValueError("Open an active caregiver view first.")
            box = self.server.care_box
            if action == "box-ports":
                return {"ports": box_ports()}
            if action == "box-connect":
                box.connect(token, body.get("port"), preference=care_option(body, "preference", "preferences", default=""))
            elif action == "box-disconnect":
                box.disconnect(token)
            elif action == "box-listen":
                if "enabled" in body and type(body["enabled"]) is not bool:
                    raise ValueError("Choose whether to enable AI feedback.")
                box.configure_listen(token, enabled=body.get("enabled"), endpoint=body.get("endpoint"),
                                     model=body.get("model"), api_key=body.get("api_key", ""),
                                     preference=body.get("preference"))
            elif action == "rehearsal-live":
                enabled = body.get("enabled")
                if type(enabled) is not bool:
                    raise ValueError("Choose whether to sample room sound and turtle motion.")
                box.set_room_monitor(token, enabled, recalibrate=body.get("recalibrate") is True)
            elif action == "rehearsal-scene":
                scene = body.get("scene")
                if not isinstance(scene, str) or (scene and scene not in SCENES):
                    raise ValueError("Choose a rehearsal scene.")
                if not sessions.set_sense_scene(token, scene):
                    return None
                state["sense_scene"] = scene
            return {**state, "box": box.snapshot(token)}
        message_id = body.get("message_id")
        if action == "context":
            context = care_option(body, "context", "contexts")
            observation = care_option(body, "observation", "observations") if "observation" in body else None
            return sessions.view(token, care=True) if sessions.set_context(token, context, observation) else None
        if action == "respond":
            text = None
            if body.get("response") == "custom":
                response = "custom"
                text = body.get("text")
                if not isinstance(text, str) or not 0 < len(text.strip()) <= 160:
                    raise ValueError("Write a response between 1 and 160 characters.")
                text = text.strip()
            else:
                response = care_option(body, "response", "actions")
            return sessions.view(token, care=True) if sessions.respond(token, message_id, response, care=True, text=text) else None
        if action == "feedback":
            feedback = care_option(body, "feedback", "feedback")
            if not sessions.leave_feedback(token, message_id, body.get("response_id"), feedback):
                return None
            return owner_update("status")
        if action == "pulse":
            enabled = body.get("enabled")
            if not isinstance(enabled, bool):
                raise ValueError("Choose whether to enable private pulse check-ins.")
            if not sessions.attach_pulse(token, enabled, self.server.pulse.reset_care_calibration):
                return None
            return owner_update("status")
        if action in ("pulse-baseline", "pulse-source"):
            pulse = self.server.pulse
            if action == "pulse-baseline":
                if not sessions.access_pulse(token, pulse.set_baseline):
                    raise ValueError("Enable pulse check-ins and hold still for a stable reading first.")
            else:
                paired = self.server.care_box.snapshot(token)["ready"]
                select_source = partial(self.select_care_pulse, body.get("source"), paired=paired)
                if not sessions.access_pulse(token, select_source, allow_unclaimed=paired):
                    raise ValueError("Pair the turtle or enable pulse check-ins on this screen first.")
            return owner_update("status")
        if action == "dismiss-pulse":
            if not self.server.care_box.dismiss_checkin(token) and not sessions.dismiss_pulse(
                token, self.server.pulse.clear_private_invitation,
            ):
                return None
            return owner_update("status")
        if action != "share":
            return owner_update(action)

        need = care_option(body, "need", "needs")
        text = CARE_OPTIONS["needs"][need]["label"]
        if need == "other":
            text = body.get("text", "")
            if not isinstance(text, str) or len(text.strip()) > 160:
                raise ValueError("Use at most 160 characters for your message.")
            text = text.strip() or CARE_OPTIONS["needs"][need]["label"]
        preference = care_option(body, "preference", "preferences", default="")
        details = {"need": need, "preference": preference or None}
        return owner_update("share", text, details=details, include_observation=body.get("include_checkin") is True)

    def select_care_pulse(self, source, *, paired):
        pulse = self.server.pulse
        if source == "replay" and self.server.demo_fusion:
            reading = pulse.snapshot()
            if reading["port"] and not (reading.get("simulated") or reading["box_integrated"]):
                raise ValueError("Disconnect the separate pulse reader before starting replay.")
            pulse.start("synthetic")
        elif source == "live":
            if not (paired and pulse.use_box()) and pulse.snapshot()["port"] == "synthetic":
                pulse.stop()
        else:
            raise ValueError("Choose live pulse or the labeled demo replay.")
        return True

    def care_pulse_notice(self):
        return pulse_notice(self.server.pulse.snapshot()) if self.server.pulse is not None else None

    def apply_turtle_notice(self, owner, state):
        notice = state["pulse_notice"]
        live = self.server.care_box.live_status(owner)
        box = state.get("box")
        if box is None:
            box = self.server.care_box.snapshot(owner)
        attached = box.get("attached")
        reading = None
        if self.server.pulse is not None and (attached or live is not None or state["pulse_enabled"]):
            reading = self.server.express.access_pulse(owner, self.server.pulse.snapshot,
                                                      allow_unclaimed=bool(attached))
            if reading is None:
                state["pulse_notice"] = notice = None
            else:
                names = ("state", "port", "simulated", "box_available", "box_integrated", "quality", "pulse_bpm", "baseline_bpm")
                state["pulse_reading"] = {name: reading.get(name) for name in names}
                state["pulse_reading"]["samples"] = reading["samples"][::2]
        if self.server.demo_fusion or live is not None or attached:
            state["turtle_rehearsal"] = None
            state["demo_pulse_reference"] = DEMO_BASELINE_BPM if self.server.demo_fusion else None
        decision = None
        if live is not None:
            decision, notice = live
        elif self.server.demo_fusion and state["sense_scene"]:
            scene = state["sense_scene"]
            decision = rehearsal_checkin(scene, raised=notice in ("rehearsal", "pulse"))
            draft = box.get("draft")
            decision["draft_busy"] = bool(draft and not draft.get("listen"))
            action = "waiting" if decision["draft_busy"] else decision["action"]
            offered, decision["dismissed"] = self.server.express.replay_invitation(owner, scene, action)
            if notice != "button":
                if offered == "sound":
                    notice = notice or "sound"
                elif offered != "general":
                    notice = None
        if decision is not None:
            state["turtle_rehearsal"] = decision
        state["pulse_notice"] = notice
        state["emsense"] = sense_diagnostics(decision, notice, reading, enabled=state["pulse_enabled"],
                                             context=state["context"])
        if live is None:
            summary = NOTICE_TEXT.get(notice, "")
            if notice in ("sound", "rehearsal", "pulse") and decision and decision["action"] == "sound":
                summary = "The replay shows a louder room."
            words = decision["quick_words"] if decision else DEFAULT_QUICK_WORDS
            self.server.care_box.set_private_notice(owner, summary, words)


def voice_preset(body):
    voice = body.get("voice")
    if voice in (None, ""):
        return None
    if voice not in VOICE_PRESETS:
        raise ValueError("Choose one of the available voices.")
    return voice


def care_option(body, name, group, *, default=None):
    value = body.get(name, default)
    if not isinstance(value, str) or value not in CARE_OPTIONS[group]:
        raise ValueError(f"Choose a valid {name}.")
    return value


def load_caption_model(name):
    import numpy as np
    import torch
    import whisper

    from cues import SAMPLE_RATE

    torch.set_num_threads(min(4, os.cpu_count() or 1))
    print(f"Loading Whisper {name}. The first run downloads the model.", flush=True)
    model = whisper.load_model(name, device="cpu")
    with torch.inference_mode():
        model.transcribe(np.zeros(SAMPLE_RATE, dtype=np.float32), **TRANSCRIPTION_OPTIONS)
    return model


def transcribe(model, lock, audio):
    import torch

    with lock, torch.inference_mode():
        result = model.transcribe(audio, **TRANSCRIPTION_OPTIONS)
    return result["text"].strip()


def prepare_box_pcm(pcm):
    """Remove DC and raise quiet speech without changing the clip's timing."""
    import numpy as np

    if len(pcm) % 2 or not SAMPLE_RATE // 2 <= len(pcm) <= MAX_CAPTURE_BYTES:
        return None, {"reason": "clip length"}
    audio = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
    audio -= audio.mean()
    peak = float(np.max(np.abs(audio)))
    rms = float(np.sqrt(np.mean(audio * audio)))
    frame_size = SAMPLE_RATE // 50
    frames = audio[:len(audio) // frame_size * frame_size].reshape(-1, frame_size)
    active_rms = np.sqrt(np.mean(frames * frames, axis=1))
    metrics = {"duration_ms": round(len(audio) * 1000 / SAMPLE_RATE), "peak": round(peak, 5), "rms": round(rms, 5),
               "active_frames": int(np.count_nonzero(active_rms >= 0.003))}
    if metrics["active_frames"] < 3:
        return None, {**metrics, "reason": "low activity"}
    gain = min(6.0, 0.03 / rms, 0.95 / peak) if rms < 0.03 else 1.0
    metrics["gain"] = round(gain, 2)
    return np.clip(audio * gain, -1, 1), metrics


def transcribe_box(model, lock, pcm, *, analyze_delivery=False, pitch_method="legacy"):
    if model is None:
        raise ValueError("Start the full EMpath app for BOX-3 microphone input.")
    audio, signal = prepare_box_pcm(pcm)
    if audio is None:
        return "", signal
    transcript = transcribe(model, lock, audio)
    if transcript and analyze_delivery:
        from listen_acoustics import listen_acoustics

        signal["delivery"] = listen_acoustics(audio, transcript, recorded_rms=signal["rms"], pitch_method=pitch_method)
    return transcript, signal


def companion_qr(url):
    try:
        from qrcode import make
        from qrcode.image.svg import SvgPathImage
    except ImportError:
        return ""
    image = make(url, image_factory=SvgPathImage)
    return "data:image/svg+xml;base64," + base64.b64encode(image.to_string()).decode("ascii")


class CompanionHandler(RequestHandler):
    def setup(self):
        self.request.settimeout(5)
        super().setup()

    def allowed_hosts(self):
        return {self.server.address_label}

    def end_headers(self):
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        super().end_headers()

    def do_GET(self):
        page = "/conversation" if self.path == "/companion" else self.path
        if self.path != "/companion" and self.path not in COMPANION_ASSETS:
            self.send_json({"error": "Open the partner link from the host."}, 404)
            return
        filename, mime_type = ROUTES[page]
        self.send_bytes((STATIC / filename).read_bytes(), mime_type)

    def do_POST(self):
        action = self.path.removeprefix("/api/conversation/")
        if action not in ("join", "status", "send", "confirm", "end", "assist"):
            self.send_json({"error": "This action is only available on the host."}, 404)
            return
        if self.headers.get("Origin") != f"http://{self.server.address_label}":
            self.send_json({"error": "Open the partner link directly."}, 403)
            return
        try:
            body = self.session_body()
            if "box_draft_id" in body:
                raise ValueError("Review the BOX-3 draft on the host.")
            sessions = self.server.talk
            token = body.get("token")
            if action == "join":
                result = sessions.join(body.get("invite"))
            elif action == "assist":
                if not sessions.action(token, "status", companion=True)["active"]:
                    raise ValueError("Open an active conversation.")
                result = assist(body.get("mode"), body.get("text"), body.get("context", ""))
            else:
                result = sessions.action(token, action, text=body.get("text"),
                                         message_id=body.get("message_id"), companion=True,
                                         request_id=body.get("request_id"), reply_to=body.get("reply_to"))
                if action != "status":
                    self.server.on_change()
            self.send_json(result)
        except (UnicodeError, ValueError) as error:
            self.send_json({"error": str(error)}, 400)


class CompanionServer(ThreadingHTTPServer):
    slots = 16

    def __init__(self, address, talk, on_change):
        self.admission = threading.BoundedSemaphore(self.slots)
        super().__init__(address, CompanionHandler)
        self.address_label = f"{self.server_address[0]}:{self.server_port}"
        self.talk = talk
        self.on_change = on_change

    def process_request(self, request, client_address):
        if not self.admission.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.admission.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.admission.release()


def companion_address(value):
    try:
        address = IPv4Address(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("Enter one private IPv4 interface address.") from error
    if not address.is_private or address.is_unspecified or address.is_reserved:
        raise argparse.ArgumentTypeError("Enter one private IPv4 interface address.")
    return str(address)


@contextmanager
def companion_listener(bind, port, talk, on_change):
    if bind is None:
        yield ""
        return
    with CompanionServer((bind, port), talk, on_change) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"http://{server.address_label}"
        finally:
            server.shutdown()
            worker.join()


class EMpathServer(ThreadingHTTPServer):
    companion_origin = ""

    def service_actions(self):
        self.talk_box.expire()
        self.care_box.expire()
        self.care_box.update_turtle()


def main(*, pulse_factory=None, default_port=8765, demo_fusion=False):
    parser = argparse.ArgumentParser(description="Run EMpath on this computer.")
    parser.add_argument("--port", type=int, default=default_port)
    parser.add_argument("--model", default="tiny.en", choices=("tiny.en", "base.en", "small.en"))
    parser.add_argument("--communication-only", action="store_true", help="Start without captions, a model or the sensor.")
    parser.add_argument("--companion-bind", type=companion_address, help="Enable partner devices on one private IPv4 interface.")
    parser.add_argument("--companion-port", type=int, default=8791, help="Partner-device HTTP port.")
    args = parser.parse_args()
    model = pulse = None
    if not args.communication_only:
        if pulse_factory is None:
            from pulse import PulseReader

            pulse_factory = PulseReader
        model = load_caption_model(args.model)
        pulse = pulse_factory()
    with EMpathServer(("127.0.0.1", args.port), RequestHandler) as server:
        server.model = model
        server.model_name = None if args.communication_only else args.model
        server.inference_lock = threading.Lock()
        server.pulse = pulse
        server.demo_fusion = demo_fusion
        server.express = ExpressSessions()
        server.talk = TalkSessions()
        transcribe_clip = partial(transcribe_box, model, server.inference_lock)
        pitch_method = os.environ.get("EMPATH_LISTEN_PITCH", "legacy")
        listen_mode = os.environ.get("EMPATH_LISTEN_INFERENCE", ACOUSTIC_ENHANCED)
        server.talk_box = TalkBox(server.talk, transcribe_clip, BOX_PHRASES)
        clear_invitation = pulse.clear_private_invitation if pulse is not None else None
        server.care_box = TalkBox(CareBoxSession(server.express, CARE_OPTIONS, BOX_PHRASES, pulse=pulse,
                                                clear_invitation=clear_invitation),
                                  partial(transcribe_clip, analyze_delivery=True, pitch_method=pitch_method),
                                  BOX_PHRASES, transcript_limit=160, listen_settings=ListenSettings.from_environment(),
                                  listen_mode=listen_mode)
        suffix = "/communicate (communication only)" if args.communication_only else ""
        try:
            with companion_listener(args.companion_bind, args.companion_port, server.talk, server.talk_box.sync) as origin:
                server.companion_origin = origin
                print(f"EMpath is listening at http://127.0.0.1:{server.server_port}{suffix}", flush=True)
                if origin:
                    print(f"Partner-device listener active at {origin}/companion", flush=True)
                server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.talk_box.disconnect()
            server.care_box.disconnect()
            if pulse is not None:
                pulse.stop()


if __name__ == "__main__":
    main()
