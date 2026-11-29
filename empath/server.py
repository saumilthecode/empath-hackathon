import argparse
import base64
import binascii
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import threading
import time
from urllib.parse import parse_qs, urlsplit

from box3 import MAX_CAPTURE_BYTES, SAMPLE_RATE, ports as box_ports
from care_box import CareBoxSession, NOTICE_TEXT, pulse_notice, sense_diagnostics
from conversation import TEXT_LIMIT, recording_refusal
from express import ExpressSessions
from listen_feedback import ListenSettings
from talk_box import ACOUSTIC_ENHANCED, CONTEXT_FIRST, TalkBox
from turtle_checkin import DEFAULT_QUICK_WORDS


STATIC = Path(__file__).with_name("web")
CARE_OPTIONS = json.loads((STATIC / "care-options.json").read_text(encoding="utf-8"))
BOX_PHRASES = {key: CARE_OPTIONS["needs"][key]["label"]
               for key in ("too_loud", "more_time", "break", "water", "help", "okay")}
ROUTES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/microphone.js": ("microphone.js", "text/javascript; charset=utf-8"),
    "/pulse-waveform.js": ("pulse-waveform.js", "text/javascript; charset=utf-8"),
    "/session-export.js": ("session-export.js", "text/javascript; charset=utf-8"),
    "/pilot": ("pilot.html", "text/html; charset=utf-8"),
    "/pilot.js": ("pilot.js", "text/javascript; charset=utf-8"),
    "/communicate": ("communicate.html", "text/html; charset=utf-8"),
    "/conversation-mic.js": ("conversation-mic.js", "text/javascript; charset=utf-8"),
    "/caregiver": ("caregiver.html", "text/html; charset=utf-8"),
    "/care.js": ("care.js", "text/javascript; charset=utf-8"),
    "/care.css": ("care.css", "text/css; charset=utf-8"),
    "/care-options.json": ("care-options.json", "application/json; charset=utf-8"),
    "/care-font/atkinson-next-latin.woff2": ("care-font/atkinson-next-latin.woff2", "font/woff2"),
}
for need in CARE_OPTIONS["needs"]:
    path = f"care-icons/{need}.png"
    ROUTES[f"/{path}"] = (path, "image/png")
PULSE_RESERVED_MESSAGE = "Pulse is in use on a private communication screen."
MAX_BODY_BYTES = 450_000
TRANSCRIPTION_OPTIONS = {"language": "en", "fp16": False, "temperature": 0, "condition_on_previous_text": False}
COMMUNICATION_ONLY_MESSAGE = "This session uses letters and symbols. Start the full EMpath app for captions and the sensor."


class RequestHandler(BaseHTTPRequestHandler):
    def log_request(self, code="-", size="-"):
        if self.path.startswith("/api/care/"):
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
        elif communication_only and self.path in ("/api/pulse", "/api/pulse/devices"):
            self.send_json({"error": COMMUNICATION_ONLY_MESSAGE}, 503)
        elif self.path.startswith("/api/care/view?"):
            token = parse_qs(urlsplit(self.path).query).get("token", [""])[0]
            self.send_json(self.server.express.view(token, care=True))
        elif self.path == "/api/pulse":
            reading = self.server.express.access_pulse(None, self.server.pulse.snapshot, allow_unclaimed=True)
            self.send_json(reading if reading is not None else
                           {"state": "reserved", "samples": [], "error": PULSE_RESERVED_MESSAGE})
        elif self.path == "/api/pulse/devices":
            self.send_json({"devices": self.server.pulse.devices()})
        elif self.path in ROUTES:
            filename, mime_type = ROUTES[self.path]
            self.send_bytes((STATIC / filename).read_bytes(), mime_type)
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path.startswith("/api/care/"):
            self.handle_care(self.path.removeprefix("/api/care/"))
            return
        if self.path == "/api/conversation/transcribe":
            if self.local_origin():
                self.handle_clip_transcription()
            return
        if self.path != "/api/analyze":
            self.send_error(404)
            return
        if self.server.model_name is None:
            self.send_json({"error": COMMUNICATION_ONLY_MESSAGE}, 503)
            return
        if self.headers.get_content_type() != "application/json":
            self.send_json({"error": "Send requests as JSON."}, 415)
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
            if transcript and recording_refusal(transcript):
                self.send_json({"transcript": "", "recording_refused": True})
                return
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

    def local_origin(self):
        origin = self.headers.get("Origin")
        origins = {f"http://{host}:{self.server.server_port}" for host in ("127.0.0.1", "localhost")}
        if not origin or origin in origins:
            return True
        self.send_json({"error": "Open EMpath on this Mac."}, 403)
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

    def handle_clip_transcription(self):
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
            self.send_json({"transcript": transcript[:TEXT_LIMIT]})
        except ValueError as error:
            self.send_json({"error": str(error)}, 400)
        except RuntimeError:
            self.send_json({"error": "Speech recognition failed. Try again or type the words."}, 500)

    def handle_care(self, action):
        if action not in {"start", "status", "share", "clear", "close", "context", "respond", "feedback",
                          "pulse", "dismiss-pulse", "box-ports", "box-connect", "box-disconnect",
                          "box-listen", "room-monitor", "pulse-baseline"}:
            self.send_json({"error": "Unknown caregiver action."}, 404)
            return
        if not self.local_origin():
            return
        if self.server.pulse is None and action in ("pulse", "dismiss-pulse", "pulse-baseline"):
            self.send_json({"error": COMMUNICATION_ONLY_MESSAGE}, 503)
            return
        if self.server.model is None and action.startswith("box-"):
            self.send_json({"error": "Start the full EMpath app to connect the BOX-3."}, 503)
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
        if action in ("status", "box-ports", "box-connect", "box-disconnect", "box-listen", "room-monitor"):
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
            elif action == "room-monitor":
                enabled = body.get("enabled")
                if type(enabled) is not bool:
                    raise ValueError("Choose whether to sample room sound and turtle motion.")
                box.set_room_monitor(token, enabled, recalibrate=body.get("recalibrate") is True)
            screen_view, screen_after = body.get("screen_view"), body.get("screen_after", "")
            if (action == "status" and state["active"] and type(screen_view) is int and 0 < screen_view < 2**32
                    and isinstance(screen_after, str) and len(screen_after) <= 32):
                return {**state, "box": box.snapshot(token, screen_view=screen_view, screen_after=screen_after)}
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
        if action == "pulse-baseline":
            if not sessions.access_pulse(token, self.server.pulse.set_baseline):
                raise ValueError("Enable pulse check-ins and hold still for a stable reading first.")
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

    def care_pulse_notice(self):
        if self.server.pulse is None:
            return None
        reading = self.server.pulse.snapshot()
        return pulse_notice(reading, absolute=reading["box_integrated"])

    def apply_turtle_notice(self, owner, state):
        live = self.server.care_box.live_status(owner)
        decision, notice = live if live is not None else (None, state["pulse_notice"])
        reading = None
        if self.server.pulse is not None and state["pulse_enabled"]:
            reading = self.server.express.access_pulse(owner, self.server.pulse.snapshot)
            if reading is None:
                notice = None
            else:
                names = ("state", "box_integrated", "quality", "pulse_bpm", "baseline_bpm", "samples", "bpm_wait_seconds")
                state["pulse_reading"] = {name: reading[name] for name in names}
        state["pulse_notice"] = notice
        state["pulse_observation_available"] = bool(reading and pulse_notice(reading, absolute=reading["box_integrated"]))
        state["emsense"] = sense_diagnostics(decision, notice, reading, enabled=state["pulse_enabled"],
                                             context=state["context"])
        if live is None:
            self.server.care_box.set_private_notice(owner, NOTICE_TEXT.get(notice, ""), DEFAULT_QUICK_WORDS)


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
    if analyze_delivery:
        from listen_acoustics import listen_acoustics

        signal["delivery"] = listen_acoustics(audio, transcript, recorded_rms=signal["rms"], pitch_method=pitch_method)
    return transcript, signal


class EMpathServer(ThreadingHTTPServer):
    def service_actions(self):
        self.care_box.expire()
        self.care_box.update_turtle()


def main():
    parser = argparse.ArgumentParser(description="Run EMpath on this computer.")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--model", default="tiny.en", choices=("tiny.en", "base.en", "small.en"))
    parser.add_argument("--printer-demo", action="store_true",
                        help="Use the scripted reply for the two-turn printer rehearsal.")
    parser.add_argument("--communication-only", action="store_true", help="Start without captions, a model or the sensor.")
    args = parser.parse_args()
    pitch_method = os.environ.get("EMPATH_LISTEN_PITCH", "praat")
    listen_mode = os.environ.get("EMPATH_LISTEN_INFERENCE", CONTEXT_FIRST)
    model = pulse = None
    if not args.communication_only:
        if pitch_method not in ("legacy", "praat"):
            parser.error("EMPATH_LISTEN_PITCH must be legacy or praat")
        if listen_mode not in (ACOUSTIC_ENHANCED, CONTEXT_FIRST):
            parser.error("EMPATH_LISTEN_INFERENCE must be acoustic-enhanced or context-first")
        from pulse import PulseReader

        model = load_caption_model(args.model)
        pulse = PulseReader()
    with EMpathServer(("127.0.0.1", args.port), RequestHandler) as server:
        server.model = model
        server.model_name = None if args.communication_only else args.model
        server.inference_lock = threading.Lock()
        server.pulse = pulse
        server.express = ExpressSessions()
        transcribe_clip = partial(transcribe_box, model, server.inference_lock, analyze_delivery=True,
                                  pitch_method=pitch_method)
        clear_invitation = pulse.clear_private_invitation if pulse is not None else None
        server.care_box = TalkBox(CareBoxSession(server.express, CARE_OPTIONS, BOX_PHRASES, pulse=pulse,
                                                clear_invitation=clear_invitation),
                                  transcribe_clip,
                                  BOX_PHRASES, transcript_limit=160, listen_settings=ListenSettings.from_environment(),
                                  listen_mode=listen_mode, printer_demo=args.printer_demo)
        suffix = "/communicate (communication only)" if args.communication_only else ""
        try:
            print(f"EMpath is listening at http://127.0.0.1:{server.server_port}{suffix}", flush=True)
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.care_box.disconnect()


if __name__ == "__main__":
    main()
