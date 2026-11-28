#!/usr/bin/env python3
"""Check EMpath's localhost pages, sensor listing and stage files without changing state."""

import argparse
from contextlib import closing
from dataclasses import dataclass
import hashlib
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import re
import shutil
import subprocess
from zipfile import BadZipFile, ZipFile


HOST = "127.0.0.1"
ROOT = Path(__file__).resolve().parents[1]
ROUTES = {
    "/": ("text/html", None),
    "/communicate": ("text/html", b'data-care-role="child"'),
    "/conversation": ("text/html", b'id="conversation-title"'),
    "/caregiver": ("text/html", b'data-care-role="caregiver"'),
    "/pilot": ("text/html", b"Paired adult pilot"),
    "/pilot.js": ("text/javascript", None),
    "/style.css": ("text/css", b"Atkinson Next"),
    "/care.css": ("text/css", b".choice-board"),
    "/conversation.css": ("text/css", None),
    "/care.js": ("text/javascript", None),
    "/care-options.json": ("application/json", None),
    "/care-font/atkinson-next-latin.woff2": ("font/woff2", b"wOF2"),
    "/care-icons/too_loud.png": ("image/png", b"\x89PNG\r\n\x1a\n"),
}
DECK = "hackathon/empath-pitch-offline.pdf"
VIDEO = "hackathon/empath-demo-backup.mp4"
PLATE = "hardware/hw502-case/hw502-cradle-p1s.3mf"
PAPER = "hackathon/emexpress-paper-board.pdf"
PILOT_CARDS = "hackathon/empath-pilot-cards.pdf"
HARDWARE_CARD = "hackathon/empath-hardware-card.pdf"


@dataclass(frozen=True)
class Check:
    label: str
    detail: str
    status: str = "PASS"


def localhost_get(port, route, content_type):
    # A direct loopback connection bypasses proxy environment settings and redirects.
    with closing(HTTPConnection(HOST, port, timeout=2.5)) as connection:
        connection.request("GET", route)
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"HTTP {response.status}")
        if response.headers.get_content_type() != content_type:
            raise ValueError(f"expected {content_type}, received {response.headers.get_content_type()}")
        body = response.read(2_000_001)
    if not 0 < len(body) <= 2_000_000:
        raise ValueError("empty or oversized response")
    return body


def localhost_json(port, route):
    payload = json.loads(localhost_get(port, route, "application/json"))
    if not isinstance(payload, dict):
        raise ValueError("expected a JSON object")
    return payload


def check_app(port, mode):
    try:
        health = localhost_json(port, "/api/health")
        model = health.get("model")
        communication_only = health.get("communication_only") is True
        if communication_only:
            if mode != "manual":
                raise ValueError("communication-only mode is running. Use --mode manual for this instance")
            description = "Communication-only mode is active."
        else:
            if not isinstance(model, str) or not model.strip():
                raise ValueError("no loaded model reported")
            description = f"Loaded model {model}."
    except (OSError, HTTPException, ValueError) as error:
        commands = {"wired": "make empath", "manual": "make empath-communication", "rehearsal": "make empath-rehearsal"}
        command = commands[mode]
        return [Check("Local app", f"{error}. Start it with {command}, then rerun.", "FAIL")]

    results = [Check("Local app", f"http://{HOST}:{port} is answering. {description}")]
    route_failures = []
    for route, (content_type, marker) in ROUTES.items():
        if communication_only and route == "/":
            continue
        try:
            body = localhost_get(port, route, content_type)
            if marker and marker not in body:
                raise ValueError("the expected page or asset marker is missing")
            if route == "/care-options.json":
                choices = json.loads(body)
                if not isinstance(choices, dict) or not all(choices.get(key) for key in ("contexts", "needs", "actions")):
                    raise ValueError("missing choices")
        except (OSError, HTTPException, ValueError) as error:
            route_failures.append(Check(route, str(error), "FAIL"))
    if not route_failures:
        pages = "Quick Words, caregiver, pilot and conversation" if communication_only else "Listen, Quick Words, caregiver, pilot and conversation"
        results.append(Check("Demo pages", f"{pages} pages serve their local scripts and choices."))
    return results + route_failures


def check_sensor(port, mode, expected_port):
    if mode == "manual":
        return Check("Sensor", "Manual check-in selected. No device query.", "SKIP")
    try:
        devices = localhost_json(port, "/api/pulse/devices").get("devices")
        if not isinstance(devices, list) or any(
            not isinstance(device, dict) or not isinstance(device.get("path"), str)
            for device in devices
        ):
            raise ValueError("invalid device listing")
    except (OSError, HTTPException, ValueError) as error:
        return Check("Sensor", f"Could not read the device listing. {error}", "FAIL")

    paths = {device["path"]: device.get("label") for device in devices}
    if mode == "rehearsal":
        label = paths.get("synthetic")
        if not isinstance(label, str) or "synthetic" not in label.casefold():
            return Check("Rehearsal sensor", "Use the labeled source from make empath-rehearsal.", "FAIL")
        return Check("Rehearsal sensor", f"{label} is listed. Connect it in the browser to rehearse.")

    usb_ports = sorted(path for path in paths if path.startswith("/dev/"))
    if expected_port and expected_port not in usb_ports:
        available = ", ".join(usb_ports) if usb_ports else "none"
        return Check("Wired sensor", f"{expected_port} is missing. USB ports listed: {available}.", "FAIL")
    if not usb_ports:
        return Check("Wired sensor", "No USB serial port is listed. Check the cable or rerun with --mode manual.", "FAIL")
    if not expected_port and len(usb_ports) > 1:
        return Check("Wired sensor", f"Multiple ports: {', '.join(usb_ports)}. Recheck with --usb and the board's port.", "WARN")
    selected = expected_port or usb_ports[0]
    label = paths[selected]
    device = f"{label} ({selected})" if isinstance(label, str) and label else selected
    return Check("Wired sensor", f"{device} is listed. Confirm board identity and pulse in the browser.")


def run_probe(command, *args):
    result = subprocess.run([command, *args], capture_output=True, text=True, timeout=8)
    if result.returncode:
        raise ValueError(f"{Path(command).name} could not read the file")
    return result.stdout


def check_pdf(path, label, allowed_counts):
    with path.open("rb") as deck:
        if not deck.read(8).startswith(b"%PDF-"):
            raise ValueError("missing PDF signature")
    pdfinfo = shutil.which("pdfinfo")
    if not pdfinfo:
        return Check(label, "PDF signature found. Open the file to check its pages.", "WARN")
    info = run_probe(pdfinfo, str(path))
    pages = re.search(r"^Pages:\s+([1-9][0-9]*)\b", info, re.MULTILINE)
    if not pages or int(pages[1]) not in allowed_counts:
        expected = str(allowed_counts[0]) if len(allowed_counts) == 1 else f"{allowed_counts[0]}–{allowed_counts[-1]}"
        raise ValueError(f"expected {expected} readable pages, found {pages[1] if pages else 'none'}")
    return Check(label, f"{pages[1]} pages reported by pdfinfo.")


def check_video(path):
    with path.open("rb") as clip:
        if clip.read(12)[4:8] != b"ftyp":
            raise ValueError("missing MP4 file type box")
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return Check("Backup video", "MP4 signature found. Play the recording through to the end.", "WARN")
    info = json.loads(run_probe(
        ffprobe, "-v", "error", "-protocol_whitelist", "file", "-select_streams", "v:0",
        "-show_entries", "format=duration:stream=width,height,codec_name", "-of", "json", str(path),
    ))
    streams = info.get("streams", [])
    duration = float(info.get("format", {}).get("duration", 0))
    if len(streams) != 1 or not 0 < duration < float("inf"):
        raise ValueError("no timed video stream")
    video = streams[0]
    width, height = video.get("width", 0), video.get("height", 0)
    if width <= 0 or height <= 0:
        raise ValueError("invalid picture dimensions")
    return Check("Backup video", f"{duration:.1f} s, {width} × {height}, {video.get('codec_name', 'unknown codec')}.")


def check_plate(path):
    with ZipFile(path) as plate:
        if plate.testzip() is not None:
            raise ValueError("a corrupted archive member was found")
        if not plate.read("3D/3dmodel.model"):
            raise ValueError("the model is empty")
        settings = json.loads(plate.read("Metadata/project_settings.config"))
        profile = settings.get("printer_settings_id")
        toolpath = plate.read("Metadata/plate_1.gcode")
        checksum = plate.read("Metadata/plate_1.gcode.md5").strip().lower()
        actual = hashlib.md5(toolpath, usedforsecurity=False).hexdigest().encode("ascii")
        if not toolpath or actual != checksum:
            raise ValueError("the sliced toolpath does not match its embedded checksum")
        if not isinstance(profile, str) or not profile:
            raise ValueError("no printer profile recorded")
    return Check("Sliced cradle", f"3MF model and toolpath checksum verified. Profile: {profile}.")


def check_manifest(root):
    manifest = root / "SHA256SUMS.txt"
    if not manifest.exists():
        return []
    try:
        entries = {}
        for line in manifest.read_text(encoding="utf-8").splitlines():
            if line:
                digest, filename = line.split("  ", 1)
                entries[filename] = digest
        for filename in (DECK, VIDEO, PLATE, PAPER, PILOT_CARDS, HARDWARE_CARD):
            digest = hashlib.sha256((root / filename).read_bytes()).hexdigest()
            if entries.get(filename) != digest:
                raise ValueError(f"checksum mismatch for {filename}")
    except (OSError, ValueError) as error:
        return [Check("Bundle checksums", str(error), "FAIL")]
    return [Check("Bundle checksums", "The offline stage files match SHA256SUMS.txt.")]


def check_files(root):
    results = []
    for relative, label, probe in (
        (DECK, "Offline slides", lambda path: check_pdf(path, "Offline slides", range(1, 11))),
        (PAPER, "Paper choice board", lambda path: check_pdf(path, "Paper choice board", (1,))),
        (PILOT_CARDS, "Pilot role cards", lambda path: check_pdf(path, "Pilot role cards", (3,))),
        (HARDWARE_CARD, "EMband bench card", lambda path: check_pdf(path, "EMband bench card", (1,))),
        (VIDEO, "Backup video", check_video),
        (PLATE, "Sliced cradle", check_plate),
    ):
        try:
            results.append(probe(root / relative))
        except (OSError, ValueError, KeyError, TypeError, AttributeError, BadZipFile, subprocess.TimeoutExpired) as error:
            results.append(Check(label, f"{relative}: {error}", "FAIL"))
    return results + check_manifest(root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("wired", "manual", "rehearsal"), default="wired")
    parser.add_argument("--port", type=int, help="Local server port (8765, or 8766 for rehearsal).")
    parser.add_argument("--usb", metavar="PATH", help="Expected USB port, e.g. /dev/cu.usbmodem1101.")
    parser.add_argument("--files-only", action="store_true", help="Check the offline assets without contacting the app.")
    parser.add_argument("--root", type=Path, default=ROOT, help="Project or extracted EMpath directory for the asset checks.")
    args = parser.parse_args()
    if args.port is not None and not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if args.usb and (args.mode != "wired" or args.files_only or not args.usb.startswith("/dev/")):
        parser.error("--usb requires a wired app check and a /dev/ device path")

    results = []
    if not args.files_only:
        port = args.port or (8766 if args.mode == "rehearsal" else 8765)
        app_results = check_app(port, args.mode)
        results.extend(app_results)
        if app_results[0].status == "PASS":
            results.append(check_sensor(port, args.mode, args.usb))
    results.extend(check_files(args.root.resolve()))
    for result in results:
        print(f"[{result.status}] {result.label} · {result.detail}")

    failures = sum(result.status == "FAIL" for result in results)
    if failures:
        print(f"\nFailed checks: {failures}. Review those items before the pitch.")
    else:
        print("\nAutomated checks passed. The operator checks still need a rehearsal.")
    if not args.files_only:
        print(f"Start Quick Words at http://{HOST}:{port}/communicate and open the caregiver view from there.")
    print("Operator checks: Play the backup, project only the caregiver window, and time the spoken pitch.")
    if not args.files_only and args.mode == "wired":
        print("Confirm the correct board, steady waveform and sensor contact in the live app.")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
