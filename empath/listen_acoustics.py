"""Extract compact acoustic measurements for an intentional Listen clip."""

from functools import lru_cache

import numpy as np

from cues import SAMPLE_RATE, audio_features, words


@lru_cache(maxsize=1)
def mel_projection():
    # 26 triangular HTK mel filters over the 512-point spectrum.
    mel_limits = 2595 * np.log10(1 + np.array([40, 7600]) / 700)
    edges = 700 * (np.power(10, np.linspace(*mel_limits, 28) / 2595) - 1)
    bins = np.fft.rfftfreq(512, d=1 / SAMPLE_RATE)[:, None]
    rising = (bins - edges[:-2]) / (edges[1:-1] - edges[:-2])
    falling = (edges[2:] - bins) / (edges[2:] - edges[1:-1])
    filters = np.maximum(0, np.minimum(rising, falling))
    cosine = np.cos(np.pi / 26 * (np.arange(26)[:, None] + 0.5) * np.arange(13))
    cosine *= np.sqrt(2 / 26)
    cosine[:, 0] /= np.sqrt(2)
    return filters, cosine


def spectrum_summary(samples):
    if len(samples) < 400:
        return {"mfcc_mean": None, "mfcc_sd": None, "spectral_flux": None}
    frames = np.lib.stride_tricks.sliding_window_view(samples, 400)[::160]
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    active = rms >= max(0.003, float(np.percentile(rms, 85)) * 0.12)
    if np.count_nonzero(active) < 3:
        return {"mfcc_mean": None, "mfcc_sd": None, "spectral_flux": None}
    emphasized = np.c_[frames[:, :1], frames[:, 1:] - 0.97 * frames[:, :-1]]
    magnitude = np.abs(np.fft.rfft(emphasized * np.hanning(400), n=512, axis=1))
    filters, cosine = mel_projection()
    mfcc = np.log(np.maximum((magnitude[active] ** 2) @ filters, 1e-10)) @ cosine
    spectrum = magnitude / np.maximum(magnitude.sum(axis=1, keepdims=True), 1e-8)
    adjacent = active[1:] & active[:-1]
    flux = np.maximum(0, np.diff(spectrum, axis=0)).sum(axis=1)[adjacent]
    return {"mfcc_mean": np.round(mfcc.mean(axis=0), 3).tolist(),
            "mfcc_sd": np.round(mfcc.std(axis=0), 3).tolist(),
            "spectral_flux": round(float(flux.mean()), 4) if flux.size else None}


def cycle_perturbation(samples):
    """Measure local jitter and shimmer on the longest usable voiced run."""
    missing = {"jitter_local_pct": None, "shimmer_local_pct": None}
    try:
        import parselmouth
        from parselmouth.praat import call
    except ImportError:
        return missing
    pitch_min, pitch_max = 75, 450
    min_period, max_period = 1 / pitch_max, 1 / pitch_min
    try:
        sound = parselmouth.Sound(samples, sampling_frequency=SAMPLE_RATE)
        pulses = call(sound, "To PointProcess (periodic, cc)", pitch_min, pitch_max)
        points = np.array([call(pulses, "Get time from index", i)
                           for i in range(1, call(pulses, "Get number of points") + 1)])
        periods = np.diff(points)
        boundaries = np.flatnonzero((periods < min_period) | (periods > max_period)) + 1
        runs = np.split(points, boundaries)
        usable = [run for run in runs if len(run) >= 12 and run[-1] - run[0] >= 0.20]
        if not usable:
            return missing
        run = max(usable, key=lambda part: part[-1] - part[0])
        limits = (float(run[0]), float(run[-1]), min_period, max_period, 1.3)
        jitter = call(pulses, "Get jitter (local)", *limits)
        shimmer = call([sound, pulses], "Get shimmer (local)", *limits, 1.6)
    except parselmouth.PraatError:
        return missing
    return {"jitter_local_pct": round(float(jitter * 100), 3) if np.isfinite(jitter) else None,
            "shimmer_local_pct": round(float(shimmer * 100), 3) if np.isfinite(shimmer) else None}


def listen_acoustics(samples, transcript, *, recorded_rms=None):
    samples = np.asarray(samples)
    delivery = audio_features(samples, len(words(transcript)), recorded_rms=recorded_rms)
    summary = spectrum_summary(samples)
    perturbation = (cycle_perturbation(samples) if delivery["f0_mean_hz"] is not None and
                    np.mean(np.abs(samples) >= 0.985) < 0.01 else
                    {"jitter_local_pct": None, "shimmer_local_pct": None})
    return {**delivery, **summary, **perturbation}
