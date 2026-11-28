from concurrent.futures import ThreadPoolExecutor
from threading import Event
import time
import unittest
from unittest.mock import patch

import numpy as np

from pulse import PulseReader
from pulse_signal import estimate_pulse


def waveform(bpm, times, amplitude=40, phase=0):
    return 1500 + amplitude * np.sin(2 * np.pi * bpm * times / 60 + phase)


def reading(times, values):
    return estimate_pulse(list(zip(times, np.rint(values))))


class PulseSignalTests(unittest.TestCase):
    def setUp(self):
        self.times = np.arange(1200) / 100

    def test_faint_periodic_contact_is_retained(self):
        for rate, amplitude in ((40, 3), (65, 1.6), (75, 2.0), (100, 2.5), (150, 2.5)):
            with self.subTest(rate=rate, amplitude=amplitude):
                bpm, quality = reading(self.times, waveform(rate, self.times, amplitude))
                self.assertEqual(quality, "stable")
                self.assertLessEqual(abs(bpm - rate), 2)

    def test_older_rhythm_cannot_hide_a_flat_or_noisy_tail(self):
        tail = self.times >= 9.5
        for noise in (0, 2, 4):
            with self.subTest(noise=noise):
                data = waveform(100, self.times)
                data[tail] = 1500 + noise * np.random.default_rng(1).standard_normal(sum(tail))
                self.assertEqual(reading(self.times, data), (None, "adjust"))

    def test_spike_filter_recovers_a_repeating_pulse_and_rejects_noise(self):
        times = np.arange(780) / 65
        for seed, bpm_expected in ((4, 84), (75, None), (144, None)):
            with self.subTest(seed=seed):
                random = np.random.default_rng(seed)
                data = 2000 + random.normal(0, 16, len(times))
                if bpm_expected is not None:
                    data += waveform(bpm_expected, times, amplitude=21) - 1500
                spikes = random.choice(len(times), 9, replace=False)
                data[spikes] += random.choice((-360, 360), len(spikes))
                bpm, quality = reading(times, data)
                if bpm_expected is None:
                    self.assertEqual((bpm, quality), (None, "adjust"))
                else:
                    self.assertEqual(quality, "stable")
                    self.assertAlmostEqual(bpm, bpm_expected, delta=2)

    def test_recent_noise_clears_a_valid_older_pulse(self):
        times = np.arange(780) / 65
        noise = np.random.default_rng(26).normal(0, 16, len(times))
        data = 2000 + noise + np.where(times < 9, waveform(84, times, amplitude=42) - 1500, 0)
        self.assertEqual(reading(times, data), (None, "adjust"))

    def test_short_clipping_at_end_of_window_is_rejected(self):
        data = waveform(100, self.times)
        data[self.times >= 11.6] = 4095
        self.assertLess(np.mean(data == 4095), 0.05)
        self.assertEqual(reading(self.times, data), (None, "adjust"))

    def test_railed_input_is_reported_during_initial_collection(self):
        times = self.times[:80]
        for level in (0, 3, 4092, 4095):
            self.assertEqual(reading(times, np.full_like(times, level)), (None, "adjust"))
        self.assertEqual(reading(times, waveform(75, times, 3)), (None, "gathering"))

    def test_contact_loss_suppresses_an_imminent_automatic_invitation(self):
        times = np.arange(3801) / 100
        phase = 2 * np.pi * np.cumsum(np.where(times < 12, 75, 100)) / 6000
        step_waveform = 1500 + 40 * np.sin(phase)
        for lose_contact in (False, True):
            with self.subTest(lose_contact=lose_contact):
                data = step_waveform.copy()
                if lose_contact:
                    data[times >= 25] = 1500
                reader = PulseReader()
                reader.state = "streaming"
                prompted = False
                for second in range(12, 38):
                    window = (times > second - 12) & (times <= second)
                    bpm, quality = reading(times[window], data[window])
                    reader.update_estimate(bpm, quality, float(second))
                    if second == 12:
                        self.assertTrue(reader.set_baseline())
                    prompted |= reader.support_reason == "baseline"
                self.assertEqual(prompted, not lose_contact)

    def test_new_attachment_requires_a_fresh_estimate_and_baseline(self):
        reader = PulseReader()
        reader.state = "streaming"
        reader.update_estimate(75, "stable", 0)
        self.assertTrue(reader.set_baseline())
        reader.update_estimate(100, "stable", 1)
        reader.update_estimate(100, "stable", 7)
        reader.set_support("button")
        reader.samples.append(1500)
        reader.window.append((7, 1500))
        reader.reset_care_calibration()
        self.assertFalse(reader.set_baseline())
        self.assertIsNone(reader.pulse_bpm)
        self.assertIsNone(reader.baseline_bpm)
        self.assertEqual(reader.quality, "gathering")
        self.assertFalse(reader.samples)
        self.assertFalse(reader.window)
        self.assertIsNone(reader.support_reason)
        reader.update_estimate(100, "stable", 8)
        reader.update_estimate(100, "stable", 15)
        self.assertIsNone(reader.support_reason)
        self.assertTrue(reader.set_baseline())
        reader.update_estimate(125, "stable", 16)
        reader.update_estimate(125, "stable", 23)
        self.assertEqual(reader.support_reason, "baseline")
        reader.clear_private_invitation()
        self.assertIsNone(reader.support_reason)
        self.assertEqual(reader.baseline_bpm, 100)
        self.assertEqual(reader.pulse_bpm, 125)


class FakePulsePort:
    port = "fixture"

    def __init__(self, reader, chunks, *, elapsed_per_read=0):
        self.reader = reader
        self.chunks = iter(chunks)
        self.elapsed_per_read = elapsed_per_read
        self.clock = 0

    def reset_input_buffer(self):
        pass

    def write(self, command):
        pass

    def read_until(self, *, size):
        self.clock += self.elapsed_per_read
        chunk = next(self.chunks, None)
        if chunk is None:
            self.reader.stop_requested.set()
            return b""
        return chunk


class PulseRecordTests(unittest.TestCase):
    def test_box_pulse_uses_device_timing_and_clears_a_paused_signal(self):
        reader = PulseReader()
        connection = object()
        times = np.arange(1200) / 100
        values = np.rint(waveform(75, times)).astype(int)
        clock = 0
        with patch("pulse.time.monotonic", side_effect=lambda: clock):
            for first in range(0, len(values), 12):
                last = first + 11
                clock = times[last] + (0.08 if first % 24 == 0 else 0)
                tick = (0xFFFFFFF0 + 10 * last) & 0xFFFFFFFF
                batch = [(10 * (last - i), int(values[i])) for i in range(first, last + 1)]
                reader.feed_box(connection, "turtle", tick, batch)
            current = reader.snapshot()
            self.assertEqual(current["quality"], "stable")
            self.assertAlmostEqual(current["pulse_bpm"], 75, delta=2)
            self.assertTrue(reader.set_baseline())

            clock += 1
            paused = reader.snapshot()
            self.assertIsNone(paused["pulse_bpm"])
            self.assertEqual(paused["baseline_bpm"], current["pulse_bpm"])
            self.assertEqual(paused["samples"], [])
            self.assertTrue(paused["stale"])

    def test_unusable_estimate_cannot_calibrate_or_trigger_a_prompt(self):
        reader = PulseReader()
        reader.state = "streaming"
        reader.update_estimate(70, "adjust", 0)
        self.assertFalse(reader.set_baseline())
        reader.update_estimate(70, "stable", 1)
        self.assertTrue(reader.set_baseline())
        for now in (2, 10):
            reader.update_estimate(100, "adjust", now)
        self.assertIsNone(reader.support_reason)
        self.assertIsNone(reader.pulse_bpm)

    def test_reset_drops_an_in_flight_estimate_without_waiting_on_it(self):
        reader = PulseReader()
        reader.last_poll = time.monotonic()
        port = FakePulsePort(reader, (b"EMPATH EMBAND 1\n", b"1500\n"))
        started, finish = Event(), Event()

        def delayed_estimate(_):
            started.set()
            if not finish.wait(timeout=3):
                raise AssertionError("Fixture estimator was not released")
            return 75, "stable"

        with patch("pulse.estimate_pulse", side_effect=delayed_estimate), ThreadPoolExecutor(max_workers=2) as workers:
            stream = workers.submit(reader.stream, port)
            try:
                self.assertTrue(started.wait(timeout=2))
                workers.submit(reader.reset_care_calibration).result(timeout=1)
            finally:
                finish.set()
            stream.result(timeout=2)
        self.assertEqual(reader.state, "streaming")
        self.assertIsNone(reader.pulse_bpm)
        self.assertFalse(reader.set_baseline())
        self.assertFalse(reader.window)

    def test_fragments_are_joined_and_overlong_record_is_discarded(self):
        reader = PulseReader()
        reader.last_poll = time.monotonic()
        port = FakePulsePort(reader, (b"EMPATH EM", b"", b"BAND 1\n", b"15", b"", b"00\r\n",
                                      b"x" * 64, b"123\n", b"1870\n", b"BUTTON ", b"PRESS\n"))
        reader.stream(port)
        self.assertEqual(reader.state, "streaming")
        self.assertEqual(list(reader.samples), [1500, 1870])
        self.assertEqual(reader.support_reason, "button")
        reader.clear_private_invitation()
        self.assertIsNone(reader.support_reason)

    def test_unterminated_samples_do_not_keep_a_dead_stream_alive(self):
        reader = PulseReader()
        port = FakePulsePort(reader, [b"EMPATH EMBAND 1\n"] + [b"12"] * 16, elapsed_per_read=0.5)
        with patch("pulse.time.monotonic", side_effect=lambda: port.clock):
            with self.assertRaisesRegex(RuntimeError, "stopped sending pulse samples"):
                reader.stream(port)
        self.assertEqual(list(reader.samples), [])


if __name__ == "__main__":
    unittest.main()
