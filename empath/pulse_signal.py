import numpy as np


SAMPLE_RATE = 60
MIN_WINDOW_SECONDS = 9.5
RECENT_SIGNAL_SECONDS = 2.0
MIN_PERIOD_SECONDS = 0.38
MAX_PERIOD_SECONDS = 1.5


def strongest_period(signal):
    signal = signal - signal.mean()
    if np.std(signal) < 1.2:
        return None
    # Include peaks outside the estimate range so their multiples cannot masquerade as a slower pulse.
    lags = np.arange(round(0.18 * SAMPLE_RATE), round(1.7 * SAMPLE_RATE) + 1)
    energy = np.r_[0, np.cumsum(signal**2)]
    total = len(signal)
    overlap = np.sqrt(energy[total - lags] * (energy[-1] - energy[lags]))
    correlation = np.correlate(signal, signal, mode="full")[total - 1 + lags]
    power = correlation / np.maximum(overlap, 1e-6)
    peaks = np.flatnonzero((power[1:-1] >= power[:-2]) & (power[1:-1] > power[2:])) + 1
    if not len(peaks):
        return None
    strong = peaks[power[peaks] >= max(0.42, power[peaks].max() * 0.87)]
    if not len(strong):
        return None
    lag = lags[strong[0]]
    if not round(MIN_PERIOD_SECONDS * SAMPLE_RATE) <= lag <= round(MAX_PERIOD_SECONDS * SAMPLE_RATE):
        return None
    return lag / SAMPLE_RATE


def _confirmed_period(uniform, smoothing_width, recent_correlation):
    smooth = np.convolve(uniform, np.ones(smoothing_width) / smoothing_width, mode="valid")
    span = 61
    baseline = np.convolve(smooth, np.ones(span) / span, mode="valid")
    start = span // 2
    signal = smooth[start:start + len(baseline)] - baseline
    # Check the newest samples before accepting rhythm from older data in the window.
    recent_count = round(RECENT_SIGNAL_SECONDS * SAMPLE_RATE)
    prior_low, prior_high = np.percentile(signal[:-recent_count], [10, 90])
    if np.std(smooth[-recent_count:]) < max(0.8, (prior_high - prior_low) * 0.08):
        return None
    periods = [strongest_period(chunk) for chunk in np.array_split(signal, 2)]
    if any(period is None for period in periods) or abs(periods[0] - periods[1]) > 0.1:
        return None

    # Recent noise can have enough energy even after the optical rhythm is gone.
    period = sum(periods) / 2
    lag = round(period * SAMPLE_RATE)
    newest = signal[-recent_count:]
    preceding = signal[-recent_count - lag:-lag]
    newest = newest - newest.mean()
    preceding = preceding - preceding.mean()
    energy = np.linalg.norm(newest) * np.linalg.norm(preceding)
    if energy == 0 or np.dot(newest, preceding) / energy < recent_correlation:
        return None
    return period


def estimate_pulse(samples):
    """Estimate a recurring optical pulse that is still present in recent samples."""
    if len(samples) < 20:
        return None, "gathering"
    times, raw = np.asarray(samples).T
    saturated = (raw <= 3) | (raw >= 4092)
    recent = times >= times[-1] - RECENT_SIGNAL_SECONDS
    if times[-1] - times[0] >= 0.6 and np.mean(saturated[recent]) > 0.15:
        return None, "adjust"
    if len(samples) < MIN_WINDOW_SECONDS * 20 or times[-1] - times[0] < MIN_WINDOW_SECONDS:
        return None, "gathering"
    if np.max(np.diff(times)) > 0.25 or np.mean(saturated) > 0.05:
        return None, "adjust"

    timeline = np.arange(times[0], times[-1], 1 / SAMPLE_RATE)
    period = _confirmed_period(np.interp(timeline, times, raw), 5, 0.25)
    if period is None:
        # Remove isolated ADC spikes before interpolation spreads them across samples.
        neighbors = np.lib.stride_tricks.sliding_window_view(np.pad(raw, 1, mode="edge"), 3)
        despiked = np.median(neighbors, axis=1)
        # Stronger smoothing also smooths noise, so require a stronger recent match.
        period = _confirmed_period(np.interp(timeline, times, despiked), 7, 0.42)
    if period is None:
        return None, "adjust"
    return round(60 / period), "stable"
