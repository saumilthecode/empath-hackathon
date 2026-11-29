from importlib.util import find_spec
import unittest
from unittest.mock import patch

import numpy as np

from cues import SAMPLE_RATE
from listen_acoustics import listen_acoustics


PITCH_FIELDS = ("pitch_span", "f0_mean_hz", "f0_sd_hz", "f0_slope_hz_per_second")


class ListenPitchTest(unittest.TestCase):
    @unittest.skipUnless(find_spec("parselmouth"), "requires the optional Praat runtime")
    def test_changing_harmonics_and_noise_do_not_create_an_octave_jump(self):
        time = np.arange(2 * SAMPLE_RATE) / SAMPLE_RATE
        phase = 2 * np.pi * 181 * time
        second = np.where(time < 1, 0.07, 0.18)
        samples = 0.03 * np.sin(phase) + second * np.sin(2 * phase) + 0.015 * np.sin(3 * phase)
        gap = (time >= 0.8) & (time < 1.2)
        samples[gap] = np.random.default_rng(1).normal(0, 0.14, gap.sum())

        legacy = listen_acoustics(samples, "First sound, second sound.")
        self.assertGreater(legacy["pitch_span"], 10)
        tracked = listen_acoustics(samples, "First sound, second sound.", pitch_method="praat")
        self.assertAlmostEqual(tracked["f0_mean_hz"], 181, delta=2)
        self.assertLess(tracked["pitch_span"], 0.5)
        self.assertEqual(tracked["words_per_second"], legacy["words_per_second"])
        self.assertEqual(tracked["rms_full_scale"], legacy["rms_full_scale"])

    @unittest.skipUnless(find_spec("parselmouth"), "requires the optional Praat runtime")
    def test_praat_keeps_actual_pitch_changes(self):
        time = np.arange(2 * SAMPLE_RATE) / SAMPLE_RATE
        samples = 0.18 * np.sin(2 * np.pi * (140 * time + 17.5 * time**2))
        tracked = listen_acoustics(samples, "Pitch changes here.", pitch_method="praat")
        self.assertAlmostEqual(tracked["f0_mean_hz"], 175, delta=3)
        self.assertAlmostEqual(tracked["f0_slope_hz_per_second"], 35, delta=2)
        self.assertGreater(tracked["pitch_span"], 4)

    @unittest.skipUnless(find_spec("parselmouth"), "requires the optional Praat runtime")
    def test_pitch_is_unavailable_without_enough_usable_voiced_audio(self):
        time = np.arange(2 * SAMPLE_RATE) / SAMPLE_RATE
        noise = np.random.default_rng(8).normal(0, 0.08, time.size)
        brief = noise.copy()
        short = (time >= 0.45) & (time < 0.57)
        brief[short] = 0.24 * np.sin(2 * np.pi * 196 * time[short])
        clipped = np.clip(2 * np.sin(2 * np.pi * 151 * time), -1, 1)
        for samples in (noise, brief, clipped):
            with self.subTest(clip_rms=round(np.sqrt(np.mean(samples**2)), 4)):
                features = listen_acoustics(samples, "Any words here?", pitch_method="praat")
                self.assertTrue(all(features[field] is None for field in PITCH_FIELDS))
                self.assertIsNone(features["jitter_local_pct"])
                self.assertIsNone(features["shimmer_local_pct"])
                self.assertGreater(features["rms_full_scale"], 0)

    def test_praat_mode_keeps_other_delivery_features_without_the_optional_runtime(self):
        time = np.arange(SAMPLE_RATE) / SAMPLE_RATE
        samples = 0.18 * np.sin(2 * np.pi * 180 * time)
        with patch.dict("sys.modules", {"parselmouth": None}):
            features = listen_acoustics(samples, "I can wait.", pitch_method="praat")
        self.assertTrue(all(features[field] is None for field in PITCH_FIELDS))
        self.assertEqual(len(features["mfcc_mean"]), 13)
        self.assertGreater(features["words_per_second"], 0)
