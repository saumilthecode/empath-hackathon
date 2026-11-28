import asyncio
from contextlib import contextmanager, suppress
import struct


SERVICE = "4b8787d2-192b-4ee0-8644-df38a36a6800"
NOTIFY = "4b8787d2-192b-4ee0-8644-df38a36a6801"
CONTROL = "4b8787d2-192b-4ee0-8644-df38a36a6802"
PATH_PREFIX = "ble:"
BATCH_SIZE = 5
SAMPLE_INTERVAL = 0.010


def decode_notification(data):
    """Convert a version-one EMband notification to serial records."""
    if data == b"\x02":
        return [(b"BUTTON PRESS\n", False)]
    if data == b"\x03\x01":
        return [(b"EMPATH EMBAND 1\n", False)]
    if len(data) != 1 + BATCH_SIZE * 2 or data[0] != 1:
        return []
    samples = struct.unpack_from(f"<{BATCH_SIZE}H", data, 1)
    if any(sample > 4095 for sample in samples):
        return []
    return [(f"{sample}\n".encode(), True) for sample in samples]


def devices():
    """Discover boards advertising the EMband service."""
    try:
        from bleak import BleakScanner
    except ImportError:
        return []

    try:
        found = asyncio.run(BleakScanner.discover(timeout=2.0, service_uuids=[SERVICE]))
    except Exception as exc:
        raise RuntimeError("Bluetooth discovery failed. Check macOS Bluetooth and app permissions.") from exc
    return [{"path": PATH_PREFIX + device.address, "label": f"{device.name or 'EMband'} (Bluetooth)"}
            for device in sorted(found, key=lambda device: device.address)]


class BlePulsePort:
    def __init__(self, path, runner, client):
        self.port = path
        self._runner = runner
        self._client = client
        self._records = asyncio.Queue(maxsize=128)
        self._partial = b""
        self._sample_due = 0.0

    def on_notification(self, _characteristic, data):
        for record in decode_notification(data):
            if self._records.full():
                self._records.get_nowait()
            self._records.put_nowait(record)

    def reset_input_buffer(self):
        self._partial = b""
        self._sample_due = 0.0
        while not self._records.empty():
            self._records.get_nowait()

    def write(self, data):
        if data != b"?":
            raise ValueError("The EMband Bluetooth control accepts only '?'.")
        try:
            self._runner.run(asyncio.wait_for(self._client.write_gatt_char(CONTROL, data, response=True), 2.0))
        except Exception as exc:
            raise RuntimeError("The EMband did not accept the Bluetooth probe. Reconnect and retry.") from exc
        return len(data)

    async def _read_record(self):
        if not self._client.is_connected:
            raise RuntimeError("The Bluetooth EMband disconnected. Check its power and reconnect.")
        try:
            line, sample = await asyncio.wait_for(self._records.get(), 0.15)
        except TimeoutError:
            return b""
        if sample:
            # Preserve the ADC cadence when notifications deliver samples as a batch.
            loop = asyncio.get_running_loop()
            now = loop.time()
            due = max(self._sample_due, now - SAMPLE_INTERVAL / 2)
            wait = due - now
            if wait > 0:
                await asyncio.sleep(wait)
            self._sample_due = due + SAMPLE_INTERVAL
        return line

    def read_until(self, size=None):
        data = self._partial or self._runner.run(self._read_record())
        if size is None:
            size = len(data)
        self._partial = data[size:]
        return data[:size]


@contextmanager
def open_device(path):
    """Open a Bluetooth EMband with the pulse reader's serial interface."""
    address = path.removeprefix(PATH_PREFIX)
    if not path.startswith(PATH_PREFIX) or not address:
        raise RuntimeError("Select a Bluetooth EMband, then retry.")
    try:
        from bleak import BleakClient, BleakScanner
    except ImportError as exc:
        raise RuntimeError("Install Bleak to connect a Bluetooth EMband.") from exc

    with asyncio.Runner() as runner:
        client = None

        async def connect():
            nonlocal client
            device = await BleakScanner.find_device_by_address(address, timeout=5.0, service_uuids=[SERVICE])
            if device is None:
                return None
            client = BleakClient(device, timeout=5.0, services=[SERVICE])
            await asyncio.wait_for(client.connect(), 8.0)
            # On macOS, accessing an authenticated characteristic opens the system pairing prompt.
            try:
                version = await asyncio.wait_for(client.read_gatt_char(CONTROL), 45.0)
            except Exception as exc:
                raise PairingError("Bluetooth pairing did not finish. Connect over USB, request the PIN, and try again.") from exc
            if version != b"\x01":
                raise PairingError("Unexpected Bluetooth EMband protocol. Check the firmware version.")
            port = BlePulsePort(path, runner, client)
            await asyncio.wait_for(client.start_notify(NOTIFY, port.on_notification), 5.0)
            return port

        try:
            try:
                port = runner.run(connect())
            except PairingError:
                raise
            except Exception as exc:
                raise RuntimeError("Could not connect to the Bluetooth EMband. Check Bluetooth permission and board power.") from exc
            if port is None:
                raise RuntimeError("Bluetooth EMband was not found. Power it on and refresh the device list.")
            yield port
        finally:
            if client is not None:
                with suppress(Exception):
                    runner.run(asyncio.wait_for(client.disconnect(), 3.0))


class PairingError(RuntimeError):
    pass
