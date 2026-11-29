#!/usr/bin/env python3
"""Run the production turtle sketch against a native display and touch fixture."""

import argparse
import hashlib
import os
from pathlib import Path
import shlex
import struct
import subprocess
import zlib


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WIDTH = 320
HEIGHT = 240
REFERENCES = HERE / "screenshots.sha256"
FRAMES = {
    "home-disconnected", "home", "listen-recording", "listen-processing", "listen-review", "listen-transcript",
    "listen-delivery-bottom", "listen-long-question", "pulse-live", "pulse-adjust-contact", "pulse-waiting",
    "check-in", "quick-words", "all-words-first", "all-words-last", "quick-words-fixed",
}


def png(rgb):
    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    row_size = WIDTH * 3
    assert len(rgb) == row_size * HEIGHT
    rows = b"".join(b"\0" + rgb[start:start + row_size] for start in range(0, len(rgb), row_size))
    header = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def render(executable, directory, chip):
    directory.mkdir(exist_ok=True)
    subprocess.run([executable, directory, chip], check=True, cwd=directory)
    hashes = {}
    for name in sorted(FRAMES):
        path = directory / (name + ".rgb")
        frame = path.read_bytes()
        (directory / (name + ".png")).write_bytes(png(frame))
        path.unlink()
        hashes[name] = hashlib.sha256(frame).hexdigest()
    return hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--update-snapshots", action="store_true", help="Replace the expected pixel hashes after review")
    args = parser.parse_args()
    output = ROOT / ".build" / "box3-ui"
    output.mkdir(parents=True, exist_ok=True)
    arduino_user = subprocess.check_output(["arduino-cli", "config", "get", "directories.user"], text=True).strip()
    libraries = Path(arduino_user) / "libraries"
    gfx = libraries / "Adafruit_GFX_Library"
    json = libraries / "ArduinoJson" / "src"
    if not (gfx / "Adafruit_GFX.cpp").is_file() or not (json / "ArduinoJson.h").is_file():
        raise SystemExit("Install the project’s pinned Adafruit GFX and ArduinoJson libraries first.")

    executable = output / "box-ui-test"
    compiler = shlex.split(os.environ.get("CXX", "c++"))
    subprocess.run([
        *compiler, "-std=c++17", "-Wall", "-Wextra", "-DARDUINO=10819", "-DARDUINOJSON_ENABLE_ARDUINO_STREAM=0",
        "-DARDUINOJSON_ENABLE_ARDUINO_PRINT=0", "-DARDUINOJSON_ENABLE_PROGMEM=0", "-I", HERE / "host",
        "-isystem", gfx, "-isystem", json, HERE / "box_ui_test.cpp", gfx / "Adafruit_GFX.cpp", "-o", executable,
    ], check=True)
    goodix = render(executable, output / "gt911", "gt911")
    touch = render(executable, output / "tt21100", "tt21100")
    if goodix != touch:
        raise SystemExit(f"Touch controller fixtures produced different pixels. Inspect {output}.")
    expected = "".join(f"{digest}  {name}.png\n" for name, digest in goodix.items())
    if args.update_snapshots:
        REFERENCES.write_text(expected, encoding="ascii")
    elif not REFERENCES.exists() or REFERENCES.read_text(encoding="ascii") != expected:
        raise SystemExit(f"Screenshot regression. Inspect {output} and update references only after visual review.")
    print(f"{len(goodix)} pixel references verified. Screenshots are in {output}.")


if __name__ == "__main__":
    main()
