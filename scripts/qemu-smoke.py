"""Boot Arduino firmware and check the UART protocol without a physical board."""

import argparse
import os
from pathlib import Path
import selectors
import subprocess
import sys
import time


QEMU_TARGETS = {
    "esp32": ("esp-qemu-system-xtensa", []),
    "esp32s3": ("esp-qemu-system-xtensa", []),
    "esp32c3": ("esp-qemu-system-riscv32", ["-icount", "3"]),
}


def wait_for(output, expected, timeout):
    deadline = time.monotonic() + timeout
    with selectors.DefaultSelector() as selector:
        selector.register(output, selectors.EVENT_READ)
        received = bytearray()
        while selector.select(max(0, deadline - time.monotonic())):
            chunk = os.read(output.fileno(), 4096)
            if not chunk:
                raise RuntimeError(f"QEMU exited before emitting {expected!r}")
            sys.stdout.buffer.write(chunk)
            sys.stdout.buffer.flush()
            received.extend(chunk)
            if expected in received:
                return
            if time.monotonic() >= deadline:
                break
    raise RuntimeError(f"Timed out waiting for UART output {expected!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=QEMU_TARGETS)
    parser.add_argument("flash_image", type=Path)
    args = parser.parse_args()
    emulator, extra_args = QEMU_TARGETS[args.target]
    image_size = args.flash_image.stat().st_size
    if image_size not in {2 * 1024**2, 4 * 1024**2, 8 * 1024**2, 16 * 1024**2}:
        parser.error(f"Expected a padded SPI flash image, got {image_size} bytes")

    command = [
        emulator, "-machine", args.target, *extra_args,
        "-display", "none", "-monitor", "none", "-serial", "stdio",
        "-nic", "none", "-snapshot",
        "-drive", f"file={args.flash_image},if=mtd,format=raw",
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT) as qemu:
        try:
            wait_for(qemu.stdout, b"WTH READY\r\n", 30)
            for request, expected in [(b"?", b"WTH PONG"),
                                      (b"1", b"WTH LED ON"),
                                      (b"0", b"WTH LED OFF")]:
                qemu.stdin.write(request)
                qemu.stdin.flush()
                wait_for(qemu.stdout, expected + b"\r\n", 5)
        finally:
            if qemu.poll() is None:
                qemu.kill()
    print(f"PASS: {args.target} boot and UART responses")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError) as error:
        sys.exit(str(error))
