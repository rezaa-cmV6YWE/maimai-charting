"""Analyze a local song for simai charting (constant tempo, four beats per bar).

Corpus calibration: 61 of 65 non-Utage tracks with audio and charts had a
single chart tempo. At 0.1% tolerance, the first and top-three results each
matched 61/61 counting half/double tempos. On 62 songs, 57 first results matched
exactly (55 before results above 230 BPM gave way to a half that scores at least
90% as well); the other 5 are half or double. Confidence does not resolve aliases.

At known BPM on 62 official songs, the downbeat matched the chart's &first beat
class on 51 (was 46); 2 were off by a fractional beat (was 6) and 9 by whole
beats (was 10). Classes use the nearest half beat; four songs had a residual
over 15 ms after that rounding, worst 30 ms. Leave-one-song-out calibration of
the entrance weight and confidence cutoffs gave the same 51/2/9 counts. Of 33
held-out high-confidence downbeats, 0 missed by half beats and 2 missed by whole
beats. Neither error occurred in the 31 high-confidence calibration results
with the final cutoffs. A chart's start need not be a musical downbeat, and
high confidence does not guarantee millisecond timing or resolve tempo octaves.

On ten official Master charts, onset alignment averaged 92.46% versus 61.71%
for uniformly random times, unchanged from the original detector. Steady
hi-hat hints use the map grid and are excluded from this independent check.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import sys
from typing import TYPE_CHECKING

try:
    import numpy as np
except ModuleNotFoundError as exc:
    if exc.name != "numpy":
        raise
    print("numpy is required: follow Setup in SKILL.md", file=sys.stderr)
    raise SystemExit(2) from None

if TYPE_CHECKING:
    from simai import Chart, Note

FFT_SIZE = 1024
HOP = 256
CHROMA_FFT = 8192
CHROMA_HOP = 2048
GRID_BIAS_S = 0.002674
MATCH_S = 0.04
STRONG_ONSET = 0.72
BPM_MIN, BPM_MAX = 60, 320
BANDS = ("low", "mid", "high")

# Modern official constant-tempo charts with local audio. The quiet bin (0–3)
# uses p10–p75 to catch filling rests; other bins use p8–p92 to keep overall
# warnings near 20%. Bounds are rounded outward. Re:Master uses Master.
DENSITY_RANGES = {
    4: ((0.07, 0.56), (0.21, 1.13), (0.20, 1.17), (0.49, 1.40),
        (0.63, 1.47), (0.68, 1.50), (0.83, 1.57)),
    5: ((0.04, 0.61), (0.36, 1.32), (0.12, 1.25), (0.39, 1.44),
        (0.57, 1.54), (0.61, 1.56), (0.75, 1.62)),
}


@dataclass
class AudioFeatures:
    flux: np.ndarray
    power: np.ndarray
    step: float
    duration: float
    chroma: np.ndarray
    chroma_step: float
    tags: dict[str, str]


@dataclass
class Tempo:
    bpm: float
    score: float
    phase: float


def harmonic_chroma(mono: np.ndarray, rate: int) -> np.ndarray:
    """Fold interpolated spectral peaks from a longer FFT into pitch classes."""
    padded = np.pad(mono, CHROMA_FFT // 2)
    frames = np.lib.stride_tricks.sliding_window_view(padded, CHROMA_FFT)[::CHROMA_HOP]
    chroma = np.zeros((len(frames), 12), dtype=np.float32)
    window = np.hanning(CHROMA_FFT).astype(np.float32)
    bin_hz = rate / CHROMA_FFT
    lo, hi = math.ceil(75 / bin_hz), min(CHROMA_FFT // 2, math.floor(4200 / bin_hz))
    for start in range(0, len(frames), 256):
        mag = np.abs(np.fft.rfft(frames[start:start + 256] * window)[:, lo - 1:hi + 1])
        left, center, right = mag[:, :-2], mag[:, 1:-1], mag[:, 2:]
        row, peak = np.nonzero((center > left) & (center >= right)
                              & (center > 0.06 * mag.max(axis=1, keepdims=True)))
        # Refine pitch between FFT bins, then share the weight between the two
        # nearest semitones for recordings that are slightly out of tune.
        a, b, c = (np.log(np.maximum(values[row, peak], 1e-12)) for values in (left, center, right))
        curvature = 2 * b - a - c
        displacement = np.divide(0.5 * (c - a), curvature, out=np.zeros_like(b), where=curvature > 0)
        pitch = 69 + 12 * np.log2((peak + lo + displacement) * bin_hz / 440)
        lower = np.floor(pitch).astype(int)
        frac = pitch - lower
        strength = np.exp(0.7 * b)
        frame_chroma = chroma[start:start + len(mag)]
        np.add.at(frame_chroma, (row, lower % 12), strength * (1 - frac))
        np.add.at(frame_chroma, (row, (lower + 1) % 12), strength * frac)
        total = frame_chroma.sum(axis=1, keepdims=True)
        np.divide(frame_chroma, total, out=frame_chroma, where=total > 0)
    return chroma


def decode(path: Path) -> AudioFeatures:
    import soundfile as sf

    with sf.SoundFile(path) as source:
        tags = {key: " ".join(value.split()) for key, value in source.copy_metadata().items()
                if key in ("title", "artist") and value.strip()}
        rate = source.samplerate
        audio = source.read(dtype="float32", always_2d=True)
    if len(audio) == 0:
        raise ValueError("audio is empty")
    mono = audio[:, 0] if audio.shape[1] == 1 else audio.mean(axis=1)
    del audio
    frame_count = (len(mono) + HOP - 1) // HOP
    tail = len(mono) % HOP
    power = np.empty(frame_count, dtype=np.float32)
    blocks = mono[:len(mono) - tail].reshape(-1, HOP)
    power[:len(blocks)] = np.einsum("ij,ij->i", blocks, blocks) / HOP
    if tail:
        power[-1] = np.dot(mono[-tail:], mono[-tail:]) / tail
    duration = len(mono) / rate
    chroma = harmonic_chroma(mono, rate)
    padded = np.pad(mono, FFT_SIZE // 2)
    del mono
    window = np.hanning(FFT_SIZE).astype(np.float32)
    frames = np.lib.stride_tricks.sliding_window_view(padded, FFT_SIZE)[::HOP][:frame_count]
    frequencies = np.fft.rfftfreq(FFT_SIZE, 1 / rate)
    cutoffs = (np.searchsorted(frequencies, 200), np.searchsorted(frequencies, 2000, side="right"))
    flux = np.zeros((frame_count, len(BANDS)), dtype=np.float32)
    previous = np.zeros(1 + FFT_SIZE // 2, dtype=np.float32)
    for start in range(0, frame_count, 2048):
        log_mag = np.abs(np.fft.rfft(frames[start:start + 2048] * window))
        np.log1p(log_mag, out=log_mag)
        rise = np.empty_like(log_mag)
        np.subtract(log_mag[0], previous, out=rise[0])
        np.subtract(log_mag[1:], log_mag[:-1], out=rise[1:])
        previous = log_mag[-1].copy()
        np.maximum(rise, 0, out=rise)
        for band, bins in enumerate(np.split(rise, cutoffs, axis=1)):
            if bins.shape[1]:
                flux[start:start + len(rise), band] = bins.mean(axis=1)
    return AudioFeatures(flux, power, HOP / rate, duration, chroma, CHROMA_HOP / rate, tags)


def normalized_flux(flux: np.ndarray) -> np.ndarray:
    # Equalize the bands rather than letting the jumpiest band decide every beat.
    scale = np.percentile(flux, 95, axis=0)
    return np.minimum(flux / np.where(scale > 0, scale, 1), 4.0)


def smooth(values: np.ndarray, sigma: float) -> np.ndarray:
    radius = math.ceil(3 * sigma)
    offsets = np.arange(-radius, radius + 1)
    kernel = np.exp(-0.5 * (offsets / sigma) ** 2)
    kernel /= kernel.sum()
    return np.convolve(np.pad(values, radius), kernel, mode="valid")


def periodicity(signal: np.ndarray, step: float) -> tuple[np.ndarray, np.ndarray]:
    min_lag = 60 / (BPM_MAX * step)
    max_lag = min(60 / (BPM_MIN * step), (len(signal) - 1) / 2)
    center = signal - signal.mean()
    spectrum = np.fft.rfft(center, n=1 << (2 * len(center) - 1).bit_length())
    ac = np.fft.irfft(np.abs(spectrum) ** 2)[:len(center)]
    ac /= ac[0]
    ac /= 1 - np.arange(len(ac)) / len(ac)
    lags = np.arange(max(1, round(min_lag)), min(round(max_lag), len(ac) - 2) + 1)
    peaks = lags[(ac[lags] >= ac[lags - 1]) & (ac[lags] >= ac[lags + 1])]
    peaks = peaks[np.argsort(-ac[peaks], kind="stable")[:8]]
    # A parabolic peak estimate avoids hopping a whole FFT frame at high BPM.
    denom = 2 * ac[peaks] - ac[peaks - 1] - ac[peaks + 1]
    lag = peaks + np.divide(
        0.5 * (ac[peaks + 1] - ac[peaks - 1]), denom,
        out=np.zeros(len(peaks)), where=denom > 0,
    )
    return np.clip(60 / (lag * step), BPM_MIN, BPM_MAX), ac


def best_phase(
    time: np.ndarray, weight: np.ndarray, step: float, bpm: float,
) -> tuple[float, float]:
    """Fold all flux onto one beat and take its strongest grid alignment."""
    period = 60 / bpm
    bins = max(32, round(2 * period / step))
    indices = np.remainder(time, period) * (bins / period)
    left = indices.astype(np.intp)
    frac = indices - left
    profile = np.bincount(left % bins, weight * (1 - frac), minlength=bins)
    profile += np.bincount((left + 1) % bins, weight * frac, minlength=bins)
    # Smooth circularly: beats close to the 0/period boundary are one cluster.
    radius = min(bins // 2, math.ceil(0.036 * bins / period))
    changes = np.arange(-radius, radius + 1)
    kernel = np.exp(-0.5 * (changes * period / (0.012 * bins)) ** 2)
    profile = np.convolve(np.pad(profile, radius, mode="wrap"), kernel / kernel.sum(), mode="valid")
    peak = int(np.argmax(profile))
    return float(profile[peak] / profile.mean()), peak * period / bins


def infer_tempo(flux: np.ndarray, step: float, given: float | None) -> list[Tempo]:
    signal = flux @ np.array([1.15, 1.0, 0.85])
    if len(signal) < 2 or np.ptp(signal) == 0:
        if given is None:
            raise ValueError("no rhythmic signal; supply --bpm to use a fixed grid")
        return [Tempo(given, 0.0, GRID_BIAS_S)]
    # Positive deviations concentrate weight where timing is observable.
    weight = np.maximum(signal - np.median(signal), 0)
    time = np.arange(len(signal)) * step
    mask = weight > 0
    time, weight = time[mask], weight[mask]
    if given is not None:
        score, phase = best_phase(time, weight, step, given)
        return [Tempo(given, score, phase)]

    candidates, ac = periodicity(smooth(signal, 0.010 / step), step)
    if not len(candidates):
        raise ValueError("no repeating beat found; supply --bpm")
    results = []
    for candidate in candidates:
        lo, hi = max(BPM_MIN, candidate * 0.99), min(BPM_MAX, candidate * 1.01)
        search = np.linspace(lo, hi, 21)
        score, phase, bpm = max((*best_phase(time, weight, step, b), b) for b in search)
        span = (hi - lo) / 20
        finer = np.linspace(max(lo, bpm - span), min(hi, bpm + span), 21)
        score, phase, bpm = max((score, phase, bpm), max(
            (*best_phase(time, weight, step, b), b) for b in finer
        ))
        rounded = round(bpm)
        if abs(bpm - rounded) <= 0.05:
            bpm = float(rounded)
            score, phase = best_phase(time, weight, step, bpm)
        lag = 60 / (bpm * step)
        lower = int(lag)
        strength = max(0.0, ac[lower] + (lag - lower) * (ac[lower + 1] - ac[lower]))
        # A regular grid seen on more beats carries more evidence. The modest,
        # octave-wide prior reflects arcade chart tempos without ruling any out.
        relative_bpm = bpm / 180
        prior = 0.5 + 0.5 * math.exp(-0.5 * math.log2(relative_bpm) ** 2)
        rank = (score - 1) * (0.3 + strength) * relative_bpm ** 0.25 * prior
        results.append(Tempo(float(bpm), float(rank), phase))
    results.sort(key=lambda candidate: -candidate.score)
    unique = []
    for candidate in results:
        if not any(abs(candidate.bpm / existing.bpm - 1) <= 0.001 for existing in unique):
            unique.append(candidate)
    # Official tempos above 230 BPM are rare, and a doubled tempo scores about as
    # well as the real one. Take the half unless the fast grid is clearly better.
    if unique[0].bpm > 230:
        half = next((i for i, candidate in enumerate(unique)
                     if candidate.bpm < unique[0].bpm and half_double(candidate.bpm, unique[0].bpm)
                     and candidate.score >= 0.9 * unique[0].score), None)
        if half is not None:
            unique.insert(0, unique.pop(half))
    return unique


def half_double(a: float, b: float) -> bool:
    return abs(max(a, b) / min(a, b) - 2) <= 0.01


def interval_means(values: np.ndarray, step: float, left: np.ndarray, right: np.ndarray) -> np.ndarray:
    ends = np.clip(np.rint(right / step).astype(int), 0, len(values))
    starts = np.clip(np.rint(left / step).astype(int), 0, len(values))
    prefix = np.zeros((len(values) + 1, *values.shape[1:]))
    np.cumsum(values, axis=0, dtype=float, out=prefix[1:])
    widths = (ends - starts).reshape((-1,) + (1,) * (values.ndim - 1))
    return (prefix[ends] - prefix[starts]) / np.maximum(widths, 1)


def window_sides(
    values: np.ndarray, step: float, points: np.ndarray, width: float, gap: float = 0,
) -> tuple[np.ndarray, np.ndarray]:
    both = interval_means(values, step, np.r_[points - width, points + gap],
                          np.r_[points - gap, points + width])
    return both[:len(points)], both[len(points):]


def db(power: np.ndarray) -> np.ndarray:
    return 10 * np.log10(np.maximum(power, 1e-10))


def relative_loudness(rms_db: np.ndarray) -> tuple[np.ndarray, float]:
    if not len(rms_db):
        return rms_db, -70
    top = max(-70, float(np.percentile(rms_db, 90)))
    active = rms_db[rms_db > top - 30]
    floor = min(top - 8, float(np.percentile(active, 10))) if len(active) else top - 30
    return np.rint(9 * np.clip((rms_db - floor) / (top - floor), 0, 1)), top


def grid_origin(first: float, period: float, step: float) -> float:
    first %= 4 * period
    # At audio start, a shift smaller than one frame is indistinguishable from 0.
    return 0.0 if min(first, 4 * period - first) <= step else first


def downbeat_evidence(
    features: AudioFeatures, flux: np.ndarray, tempo: Tempo,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    period = 60 / tempo.bpm
    half_beat = period / 2
    phase = (tempo.phase - GRID_BIAS_S) % half_beat
    grid = phase + half_beat * np.arange(2 * max(4, math.ceil(features.duration / period)))
    frames = np.arange(len(flux))
    samples = (grid + GRID_BIAS_S) / features.step
    accents = np.column_stack([
        np.interp(samples, frames, smooth(band, 0.025 / features.step), left=0, right=0)
        for band in flux.T
    ])

    # Widths on both sides tolerate a few milliseconds of phase error.
    p_left, p_right = window_sides(features.power, features.step, grid, period, 0.10 * period)
    rms_jump = db(p_right) - db(p_left)
    returns = np.clip(rms_jump / 18, 0, 2)
    rms_novelty = np.minimum(np.abs(rms_jump) / 9, 2) ** 2
    chroma_before, chroma_after = window_sides(features.chroma, features.chroma_step, grid, 2 * period)
    # Changes in a reliably audible pitch distribution, not standing silence.
    chroma_change = 0.5 * np.sum((np.sqrt(chroma_after) - np.sqrt(chroma_before)) ** 2, axis=1)
    chroma_change *= (chroma_before.sum(axis=1) > 0.5) & (chroma_after.sum(axis=1) > 0.5)
    chroma_change **= 1.5
    band_before, band_after = window_sides(flux, features.step, grid, 2 * period)
    band_change = np.sum(np.abs(np.sqrt(band_after) - np.sqrt(band_before)), axis=1)

    def fold(values: np.ndarray) -> np.ndarray:
        return np.array([values[i::8].sum() for i in range(8)])

    bass = fold(accents[:, 0])
    harmony = fold(chroma_change)
    # Stronger mid/high than bass on beats 2 and 4 supports that bar alignment.
    snare = fold(accents[:, 1:].mean(axis=1) - accents[:, 0])
    backbeat = np.roll(snare, 2) + np.roll(snare, -2) - snare - np.roll(snare, 4)
    bar = np.array([bass, fold(rms_novelty), fold(returns), harmony, fold(band_change ** 2), backbeat])

    # A broadband attack anchors phase. Mid-band transients and changes in
    # harmony support it; a lone high-band pulse could just be an offbeat hat.
    before, after = window_sides(features.power, features.step, grid, 0.060, 0.006)
    attack = np.clip((db(after) - db(before)) / 12, 0, 3)
    mid = np.interp(samples, frames, smooth(flux[:, 1], 0.009 / features.step), left=0, right=0)
    phase_bands = np.array([fold(attack), fold(mid), harmony, bass, fold(accents[:, 2])])
    phase_by_parity = phase_bands.reshape(-1, 4, 2).sum(axis=1)
    total = phase_by_parity.sum(axis=1, keepdims=True)
    normalized = np.divide(phase_by_parity, total, out=np.zeros_like(phase_by_parity), where=total > 0)
    phase_score = np.array([1.0, 0.5, 0.25, 0.15, -0.10]) @ normalized

    # The first audible entrance is a weak tie-breaker, not a rule against pickups.
    envelope = smooth(features.power, 0.009 / features.step)
    threshold = 1e-3 * np.percentile(envelope, 90)
    audible = envelope > threshold
    if audible.any():
        distance = (int(audible.argmax()) * features.step - grid[:2] + half_beat) % period - half_beat
        phase_score += 0.04 * np.exp(-0.5 * (distance / 0.034) ** 2)
    return grid[:8], bar, phase_score


@dataclass
class Downbeat:
    first: float
    confidence: str
    runner_up_shift: float | None
    phase_confidence: str


def find_downbeat(features: AudioFeatures, flux: np.ndarray, tempo: Tempo) -> Downbeat:
    grid, evidence, phase_score = downbeat_evidence(features, flux, tempo)
    # Compare the four bar starts within each beat phase separately.
    evidence = evidence.reshape(-1, 4, 2)
    centered = evidence - evidence.mean(axis=1, keepdims=True)
    spread = np.linalg.norm(centered, axis=1, keepdims=True)
    np.divide(centered, spread, out=centered, where=spread > 0)
    scores = np.einsum("i,ijk->jk", np.array([1.0, 0.6, 0.3, 0.6, 0.4, 0.2]), centered)
    ranked = np.argsort(-scores, axis=0, kind="stable")
    parity = int(np.argmax(phase_score))
    best, next_bar = (int(i) for i in ranked[:2, parity])
    phase_close = abs(phase_score[0] - phase_score[1]) < 0.20
    bar_close = scores[best, parity] - scores[next_bar, parity] < 1.05
    if phase_close:
        # Show the other phase even if a full-beat shift has a better bar score.
        runner_up = int(ranked[0, 1 - parity]) + (1 - parity) / 2
    elif bar_close:
        runner_up = next_bar + parity / 2
    else:
        runner_up = None
    shift = (runner_up - (best + parity / 2) + 2) % 4 - 2 if runner_up is not None else None
    first = grid_origin(float(grid[2 * best + parity]), 60 / tempo.bpm, features.step)
    return Downbeat(first, "low" if phase_close or bar_close else "high", shift,
                    "low" if phase_close else "high")


def local_peaks(values: np.ndarray) -> np.ndarray:
    return np.flatnonzero((values[1:-1] >= values[:-2]) & (values[1:-1] > values[2:])) + 1


def onset_peaks(flux: np.ndarray, step: float) -> list[tuple[np.ndarray, np.ndarray]]:
    output = []
    for band_flux in flux.T:
        values = smooth(band_flux, 0.005 / step)
        baseline = smooth(band_flux, 0.075 / step)
        peaks = local_peaks(values)
        height = values[peaks] - 0.7 * baseline[peaks]
        keep = (values[peaks] >= 0.66) & (height >= 0.40)
        output.append((peaks[keep] * step - GRID_BIAS_S, height[keep]))
    return output


def mark_steady_hats(slots: np.ndarray, high_flux: np.ndarray, step: float, first: float, slot_s: float) -> None:
    if len(slots) < 5:
        return
    values = smooth(high_flux, 0.005 / step)
    peaks = local_peaks(values)
    shape = values[peaks] - smooth(values, 0.018 / step)[peaks]
    positions = (peaks * step - GRID_BIAS_S - first) / slot_s
    index = np.rint(positions).astype(int)
    valid = ((values[peaks] >= 0.45) & (shape >= 0.08) & (np.abs(positions - index) <= 0.23)
             & (index >= 0) & (index < len(slots)))
    occupied = np.zeros(len(slots), dtype=np.int8)
    occupied[index[valid]] = 1
    # Only mark a real transient supported by a local run of sixteenth pulses.
    # These are map hints, not independent evidence for check_chart().
    steady = np.convolve(occupied, np.ones(5, dtype=np.int8), mode="same") >= 4
    np.maximum(slots, 0.40 * (steady & (occupied != 0)), out=slots)


@dataclass
class Measures:
    start: np.ndarray
    loudness: np.ndarray
    quiet: np.ndarray
    band: np.ndarray
    chroma: np.ndarray
    slots: np.ndarray

    def rows(self) -> list[dict]:
        return [{"measure": i + 1, "start": float(start), "loudness": int(self.loudness[i]),
                 **{name: "".join("X" if v >= STRONG_ONSET else "x" if v else "." for v in group)
                    for name, group in zip(BANDS, self.slots[i].T)}}
                for i, start in enumerate(self.start)]


def summarize_measures(
    features: AudioFeatures, flux: np.ndarray, peaks: list[tuple[np.ndarray, np.ndarray]],
    bpm: float, first: float,
) -> Measures:
    measure_s = 240 / bpm
    count = max(0, math.ceil((features.duration - first) / measure_s))
    start = first + measure_s * np.arange(count)
    slots = np.zeros((count * 16, len(BANDS)))
    for i, (times, heights) in enumerate(peaks):
        index = np.rint((times - first) / (measure_s / 16)).astype(int)
        valid = (index >= 0) & (index < len(slots))
        np.maximum.at(slots[:, i], index[valid], heights[valid])
    mark_steady_hats(slots[:, 2], flux[:, 2], features.step, first, measure_s / 16)
    rms_db = db(interval_means(features.power, features.step, start, start + measure_s))
    band = interval_means(flux, features.step, start, start + measure_s)
    beat_s = measure_s / 4
    beats = first + beat_s * np.arange(count * 4)
    chroma = interval_means(features.chroma, features.chroma_step, beats, beats + beat_s)
    loudness, top = relative_loudness(rms_db)
    quiet = np.zeros(count, dtype=bool)
    if count:
        # Find sustained stops without assuming that they line up with a beat.
        # A run touching only the edge of a bar is assigned to its other bar.
        threshold = 10 ** ((top - 30) / 10)
        for lo, hi in runs(smooth(features.power, 0.010 / features.step) <= threshold):
            begin, end = lo * features.step, min(hi * features.step, features.duration)
            if end - begin >= 0.75 * beat_s:
                left = max(0, math.floor((begin + 0.30 * beat_s - first) / measure_s))
                right = min(count, math.floor((end - 0.30 * beat_s - first) / measure_s) + 1)
                if left < right:
                    quiet[left:right] = True
        quiet |= rms_db <= top - 30
    return Measures(start, loudness, quiet, band, chroma.reshape(count, 4, 12),
                    slots.reshape(count, 16, len(BANDS)))


def runs(mask: np.ndarray):
    edges = np.flatnonzero(np.diff(np.pad(mask, 1)))
    return zip(edges[::2], edges[1::2])


def find_sections(measures: Measures) -> list[dict]:
    count = len(measures.start)
    if not count:
        return []
    boundaries = {0, count}
    for lo, hi in runs(measures.quiet):
        boundaries.update((int(lo), int(hi)))
    # Compare the four measures on either side. Score on each bar so phrases
    # need not start on the analyzer's initial four-bar grid.
    points = np.arange(4, count - 3)
    if len(points):
        chroma = measures.chroma.mean(axis=1)
        band = np.sqrt(measures.band)
        novelty = np.array([
            2.0 * np.linalg.norm(np.sqrt(chroma[i - 4:i].mean(axis=0))
                                 - np.sqrt(chroma[i:i + 4].mean(axis=0)))
            + np.linalg.norm(band[i - 4:i].mean(axis=0) - band[i:i + 4].mean(axis=0))
            + 0.5 * abs(measures.loudness[i - 4:i].mean() - measures.loudness[i:i + 4].mean()) / 9
            for i in points
        ])
        floor = max(0.10, float(np.percentile(novelty, 55)))
        for j in np.argsort(-novelty, kind="stable"):
            if novelty[j] < floor:
                break
            i = int(points[j])
            if not measures.quiet[i] and all(abs(i - other) >= 4 for other in boundaries):
                boundaries.add(i)
    edges = sorted(boundaries)
    sections = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        loudness = measures.loudness[lo:hi].mean()
        quiet = bool(measures.quiet[lo])
        energy = "low" if quiet or loudness < 4 else "mid" if loudness < 7 else "high"
        sections.append({"start": lo + 1, "end": hi, "energy": energy, "quiet": quiet})
    return sections


def cosine_rows(flat: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(flat, axis=1, keepdims=True)
    return np.divide(flat, norms, out=np.zeros_like(flat), where=norms > 0)


def find_repeats(measures: Measures) -> list[dict]:
    count = len(measures.start)
    if count < 8:
        return []
    chroma = cosine_rows(measures.chroma.reshape(count, -1))
    onset = cosine_rows(np.minimum(measures.slots, 1).reshape(count, -1))
    similarity = 0.8 * (chroma @ chroma.T) + 0.2 * (onset @ onset.T)
    similarity[measures.quiet, :] = 0
    similarity[:, measures.quiet] = 0
    candidates = []
    for lag in range(4, count - 3):
        diagonal = np.diagonal(similarity, offset=lag)
        windows = np.lib.stride_tricks.sliding_window_view(diagonal, 4)
        good = (windows.mean(axis=1) >= 0.83) & (windows.min(axis=1) >= 0.69)
        for lo, hi in runs(good):
            length = min(int(hi - lo + 3), lag)
            choices = np.lib.stride_tricks.sliding_window_view(diagonal[lo:hi + 3], length)
            quality = choices.mean(axis=1)
            begin = int(lo + quality.argmax())
            score = float(quality.max())
            candidates.append((math.log2(length) * (score - 0.65), begin + lag, begin, length, score))
    repeats = []
    for _, start, source, length, score in sorted(candidates, reverse=True):
        if any(start + 1 <= r["end"] and start + length >= r["start"] for r in repeats):
            continue
        repeats.append({"start": start + 1, "end": start + length, "source_start": source + 1,
                        "source_end": source + length, "score": min(1.0, score)})
        if len(repeats) == 3:
            break
    return repeats


def matching_instants(times: np.ndarray, onsets: np.ndarray, duration: float) -> np.ndarray:
    if not len(onsets):
        return np.zeros(len(times), dtype=bool)
    index = np.searchsorted(onsets, times)
    before = np.abs(times - onsets[np.maximum(index - 1, 0)])
    after = np.abs(times - onsets[np.minimum(index, len(onsets) - 1)])
    return (np.minimum(before, after) <= MATCH_S) & (times >= 0) & (times <= duration)


def random_match_share(onsets: np.ndarray, duration: float) -> float:
    # Baseline is the exact union of tolerance windows, clipped to audio bounds.
    covered = 0.0
    end = 0.0
    for onset in onsets:
        right = min(duration, float(onset) + MATCH_S)
        left = max(end, float(onset) - MATCH_S)
        if right > left:
            covered += right - left
            end = right
    return covered / duration


def chart_density(
    chart: Chart, hits: dict[float, list[Note]], first: float, diff: int, features: AudioFeatures,
) -> list[dict]:
    ranges = DENSITY_RANGES.get(5 if diff == 6 else diff)
    if ranges is None:
        return []
    # One bar index per hit instant, regardless of how many notes it contains.
    hit_bars = np.fromiter((int(notes[0].beat // 4) for notes in hits.values()), dtype=int, count=len(hits))
    count = max(math.ceil(chart.length_beats / 4), int(hit_bars.max()) + 1 if hits else 0)
    bar_beats = 4 * np.arange(count + 1)
    tempo_beats, bpms = np.asarray(chart.tempo_changes, dtype=float).T
    beat_seconds = 60 / bpms
    tempo_times = np.r_[first, first + np.cumsum(np.diff(tempo_beats) * beat_seconds[:-1])]
    tempo_index = np.searchsorted(tempo_beats, bar_beats, side="right") - 1
    times = tempo_times[tempo_index] + (bar_beats - tempo_beats[tempo_index]) * beat_seconds[tempo_index]
    # Use chart downbeats (including BPM changes), not the analyzer estimate.
    count = min(count, int(np.searchsorted(times, features.duration)))
    if not count:
        return []
    per_bar = np.bincount(hit_bars[hit_bars < count], minlength=count)
    average = float(per_bar.mean())
    loudness, _ = relative_loudness(db(interval_means(
        features.power, features.step, times[:count], times[1:count + 1],
    )))

    blocks = []
    for lo in range(0, max(1, count - 3), 4):
        # Merge a tail of 1–3 measures into the last full block.
        hi = lo + 4 if lo + 8 <= count else count
        density = float(per_bar[lo:hi].mean())
        energy = int(np.rint(loudness[lo:hi].mean()))
        ratio = density / average if average else 0.0
        lower, upper = ranges[max(3, energy) - 3]
        status = "over" if ratio > upper else "under" if ratio < lower else "ok"
        blocks.append({"start": lo + 1, "end": hi, "loudness": energy, "instants_per_measure": density,
                       "ratio": ratio, "official_range": [lower, upper], "status": status})
    return blocks


def check_chart(
    path: Path, diff: int, bpm: float, peaks: list[tuple[np.ndarray, np.ndarray]], features: AudioFeatures,
) -> dict:
    from simai import parse_chart, read_maidata

    fields = read_maidata(path)
    text = fields.get(f"inote_{diff}", "").strip()
    if not text:
        raise ValueError(f"{path}: missing &inote_{diff}")
    key = f"first_{diff}" if f"first_{diff}" in fields else "first"
    first = float(fields.get(key, "").strip() or 0)
    if not math.isfinite(first):
        raise ValueError(f"{path}: invalid chart offset")
    chart = parse_chart(text, default_bpm=bpm)
    hits: dict[float, list[Note]] = {}
    launches = set()
    for note in chart.notes:
        if note.kind != "slide":
            hits.setdefault(note.sec + first, []).append(note)
        elif note.launch_sec is not None:
            launches.add(note.launch_sec + first)

    onsets = np.unique(np.concatenate([times for times, _ in peaks]))
    times = np.array(sorted(hits))
    duration = features.duration
    matches = matching_instants(times, onsets, duration)
    groups = {label: {"hit_instants": 0, "matched": 0} for label in ("touch", "other")}
    unmatched = {label: [] for label in groups}
    for time, match in zip(times, matches):
        notes = hits[time]
        labels = ["touch" if note.kind.startswith("touch") else "other" for note in notes]
        kinds = set(labels)
        for label in kinds:
            group = groups[label]
            group["hit_instants"] += 1
            group["matched"] += int(match)
        if not match:
            beat = notes[0].beat
            measure = int(beat // 4) + 1
            local = beat % 4 + 1
            integer = int(local)
            coordinate = f"{measure}.{integer}" + (f"+{local - integer}" if local != integer else "")
            for label in kinds:
                spellings = dict.fromkeys(note.token for note, kind in zip(notes, labels) if kind == label)
                unmatched[label].append({"measure_beat": coordinate, "sec": float(time),
                                         "token": "/".join(spellings), "kind": label})
    for group in groups.values():
        group["share"] = group["matched"] / group["hit_instants"] if group["hit_instants"] else None
    matched = int(np.count_nonzero(matches))
    launch_matches = int(np.count_nonzero(matching_instants(np.array(list(launches)), onsets, duration)))
    return {"chart_first": first, "chart_first_field": key, "hit_instants": len(hits), "matched": matched,
            "share": matched / len(hits) if hits else None,
            "unmatched": unmatched["touch"] + unmatched["other"],
            "touch": groups["touch"], "other": groups["other"],
            "launch_instants": len(launches), "launch_matched": launch_matches,
            "launch_share": launch_matches / len(launches) if launches else None,
            "random_share": random_match_share(onsets, duration), "tolerance_s": MATCH_S,
            "density": chart_density(chart, hits, first, diff, features),
            "chart_parse_errors": len(chart.errors)}


def print_onsets(
    peaks: list[tuple[np.ndarray, np.ndarray]], first: float, period: float, last_measure: int, lo: int, hi: int,
) -> None:
    """List onsets as exact beats, one line per measure; bands within 20 ms are one onset."""
    found = sorted((float(t), "lmh"[band].upper() if h >= STRONG_ONSET else "lmh"[band])
                   for band, (times, heights) in enumerate(peaks) for t, h in zip(times, heights))
    clusters: list[tuple[float, str]] = []
    for time, mark in found:
        if clusters and time - clusters[-1][0] <= 0.02:
            clusters[-1] = (clusters[-1][0], clusters[-1][1] + mark)
        else:
            clusters.append((time, mark))
    rows: dict[int, list[str]] = {m: [] for m in range(lo, min(hi, last_measure) + 1)}
    for time, marks in clusters:
        # Round before splitting so an onset just ahead of a bar line opens the next bar.
        position = round((time - first) / period, 2)
        measure = math.floor(position / 4) + 1
        if measure in rows:
            rows[measure].append(f"{position - 4 * (measure - 1) + 1:.2f}{marks}")
    print("onsets as beats (1.00-4.99); l/m/h = band, capital = strong; "
          "thirds .33 .67, 16ths .25 .50 .75, 24ths .17 .83, 32nds .12 .38 .62 .88")
    for measure, onsets in rows.items():
        print(f"m{measure:03d} | " + ("  ".join(onsets) or "none"))


def measure_range(text: str) -> tuple[int, int]:
    low, _, high = text.partition("-")
    try:
        lo, hi = int(low), int(high or low)
    except ValueError:
        raise argparse.ArgumentTypeError("use A-B, for example 57-60") from None
    if not 1 <= lo <= hi:
        raise argparse.ArgumentTypeError("use A-B with 1 <= A <= B")
    return lo, hi


def print_check(check: dict) -> None:
    print(f"chart &{check['chart_first_field']}={check['chart_first']:.4f} (independent of analyzer first)")
    share = check["share"]
    print(f"onset match ±40 ms: {share:.1%}" if share is not None else "onset match ±40 ms: n/a (no hits)",
          f"({check['matched']}/{check['hit_instants']} hit instants); random over audio: {check['random_share']:.1%}")
    for key, label in (("touch", "touch (incl. touch hold)"), ("other", "other hits")):
        group = check[key]
        share = group["share"]
        rate = f"{share:.1%}" if share is not None else "n/a"
        print(f"{label} onset match: {rate} ({group['matched']}/{group['hit_instants']} hit instants)")
    launches = check["launch_share"]
    print(f"slide launch onset match: {launches:.1%}" if launches is not None else "slide launch onset match: n/a",
          f"({check['launch_matched']}/{check['launch_instants']} launch instants)")
    if check["density"]:
        print("density by chart measures | loudness | hit instants/measure | ratio to chart mean | official range | status")
        for row in check["density"]:
            lo, hi = row["official_range"]
            print(f"m{row['start']:03d}-{row['end']:03d} | {row['loudness']:>2d} | "
                  f"{row['instants_per_measure']:>5.2f} | {row['ratio']:>4.2f} | {lo:.2f}–{hi:.2f} | {row['status']}")
    for key, label in (("touch", "touches"), ("other", "other hits")):
        misses = [miss for miss in check["unmatched"] if miss["kind"] == key]
        print(f"unmatched {label} (chart measure.beat token):" if misses else f"unmatched {label}: none")
        for i in range(0, len(misses), 6):
            print("  " + " | ".join(f"{miss['measure_beat']} {miss['token']}" for miss in misses[i:i + 6]))
    if check["chart_parse_errors"]:
        print(f"note: chart had {check['chart_parse_errors']} parse errors; unparsed notes are not counted",
              file=sys.stderr)


def finite_offset(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):
        raise argparse.ArgumentTypeError("first must be finite")
    return value


def positive_bpm(text: str) -> float:
    bpm = float(text)
    if not math.isfinite(bpm) or bpm <= 0:
        raise argparse.ArgumentTypeError("BPM must be a positive finite number")
    return bpm


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("track", type=Path)
    parser.add_argument("--bpm", type=positive_bpm)
    offset = parser.add_mutually_exclusive_group()
    offset.add_argument("--shift", type=float, choices=tuple(i / 2 for i in range(-7, 8)), metavar="K",
                        help="move the grid by K beats in half-beat steps (-3.5 to 3.5), wrapping to the first bar")
    offset.add_argument("--first", type=finite_offset, metavar="S", help="set the map's first bar to S seconds")
    parser.add_argument("--json", type=Path, metavar="OUT")
    parser.add_argument("--check", type=Path, metavar="MAIDATA")
    parser.add_argument("--diff", type=int, choices=range(1, 8))
    parser.add_argument("--map", action="store_true", help="include the map with --check")
    parser.add_argument("--onsets", type=measure_range, metavar="A-B",
                        help="list exact onset beats for measures A-B instead of the map")
    args = parser.parse_args()
    if (args.check is None) != (args.diff is None):
        parser.error("--check and --diff must be used together")
    try:
        features = decode(args.track)
        flux = normalized_flux(features.flux)
        tempos = infer_tempo(flux, features.step, args.bpm)
        best = tempos[0]
        downbeat = find_downbeat(features, flux, best)
        period = 60 / best.bpm
        first = downbeat.first
        if args.first is not None:
            first = args.first
        elif args.shift is not None:
            first = grid_origin(first + args.shift * period, period, features.step)
        rival = next((candidate for candidate in tempos[1:] if not half_double(best.bpm, candidate.bpm)), None)
        if args.bpm is not None:
            confidence = "supplied"
        else:
            confidence = "high" if rival is not None and best.score >= 1.15 * rival.score else "low"
        candidates = []
        for candidate in tempos[:3]:
            related = next((earlier["bpm"] for earlier in candidates
                            if half_double(candidate.bpm, earlier["bpm"])), None)
            candidates.append({"bpm": candidate.bpm, "score": candidate.score, "half_double_of": related})
        peaks = onset_peaks(flux, features.step)
        report = {"bpm": best.bpm, "first": first, "confidence": confidence, "duration": features.duration,
                  "downbeat": {"estimated_first": downbeat.first, "confidence": downbeat.confidence,
                               "phase_confidence": downbeat.phase_confidence,
                               "runner_up_shift": downbeat.runner_up_shift, "shift": args.shift,
                               "manual_first": args.first},
                  "candidates": candidates, **features.tags}
        if args.check is not None:
            report["check"] = check_chart(args.check, args.diff, best.bpm, peaks, features)
        if args.map or (args.check is None and args.onsets is None):
            measures = summarize_measures(features, flux, peaks, best.bpm, first)
            report.update(sections=find_sections(measures), repeats=find_repeats(measures), measures=measures.rows())
        if args.json is not None:
            args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except ImportError as exc:
        if exc.name == "soundfile":
            parser.exit(2, "soundfile is required: follow Setup in SKILL.md\n")
        raise
    except (OSError, RuntimeError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    print(f"bpm: {best.bpm:.3f}  first: {first:.4f}  confidence: {confidence}  duration: {features.duration:.2f}s")
    if args.bpm is None:
        print("tempo candidates (BPM:score): " + ", ".join(
            f"{c['bpm']:.3f}:{c['score']:.3f}"
            + (f" ({'half' if c['bpm'] < c['half_double_of'] else 'double'} of {c['half_double_of']:.3f})"
               if c['half_double_of'] is not None else "") for c in candidates))
    if features.tags:
        print("  ".join(f"{key}: {features.tags[key]}" for key in ("title", "artist") if key in features.tags))
    text = f"downbeat confidence: {downbeat.confidence} (beat phase: {downbeat.phase_confidence})"
    if args.first is not None or args.shift is not None:
        correction = "--first" if args.first is not None else f"--shift {args.shift:+g}"
        text += f" (estimate {downbeat.first:.4f}s; using {correction})"
    if downbeat.runner_up_shift is not None:
        text += f"; runner-up: --shift {downbeat.runner_up_shift:+g} from estimate"
    print(text)
    if args.check is not None:
        print_check(report["check"])
    if args.onsets is not None:
        print_onsets(peaks, first, period, math.ceil((features.duration - first) / (4 * period)), *args.onsets)
    if "measures" in report:
        print("sections: " + ", ".join(
            f"m{s['start']:03d}-{s['end']:03d} {s['energy']}" + (" (break)" if s["quiet"] else "")
            for s in report["sections"]))
        print("repeats: " + ("; ".join(
            f"m{r['start']:03d}-{r['end']:03d} ~ m{r['source_start']:03d}-{r['source_end']:03d} ({r['score']:.2f})"
            for r in report["repeats"]) or "none"))
        print("measure start loudness (0–9) | low <200 Hz | mid 200–2000 Hz | high >2000 Hz | "
              "16 slots: X strong, x weak (incl. map-only steady hats), . none")
        for m in report["measures"]:
            print(f"m{m['measure']:03d} {m['start']:.2f}s {m['loudness']} | {m['low']} | {m['mid']} | {m['high']} |")
    return 0


if __name__ == "__main__":
    try:
        code = main()
        sys.stdout.flush()
    except OSError:  # the reader closed the pipe, for example `| head`
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        code = 0
    raise SystemExit(code)
