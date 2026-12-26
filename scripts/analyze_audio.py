"""Analyze a local song for simai charting (four beats per bar, tempo may change).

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

Tempo changes were tested on official songs that were sped up or slowed down at a
bar line, because only 4 official songs with a change have local audio. At least
90% of the song landed within 20 ms of the half-beat grid in 59 of 61 songs with
one change and 55 of 61 with a change there and back; bar lines stayed right to
the end in 84 of these 122. One of 61 constant songs got a false change. Parts
under about 10 s and gradual changes are mostly missed.

On ten official Master charts, onset alignment averaged 92.46% versus 61.71%
for uniformly random times, unchanged from the original detector. Steady
hi-hat hints use the map grid and are excluded from this independent check.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, replace
from fractions import Fraction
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
TEMPO_WINDOW_S = 10.0
TEMPO_SWITCH_COST = 1.2
PHASE_WINDOW_S = 6.0
PHASE_SWITCH_COST = 1.5
MEET_WEIGHT = 12.0
BAR_WEIGHT = 4.0
MELODY_WINDOW_S = 0.07
MELODY_LOW, MELODY_HIGH = 60, 96  # C4 to C7
START_CLICKS = 4  # Majdata clicks on the first four beats of the chart, whatever &first says.
BANDS = ("low", "mid", "high")
BAND_WEIGHTS = np.array([1.15, 1.0, 0.85])

# Modern official constant-tempo charts with local audio. The quiet bin (0–3)
# uses p10–p75 to catch filling rests; other bins use p8–p92 to keep overall
# warnings near 20%. Bounds are rounded outward. Re:Master uses Master.
DENSITY_RANGES = {
    4: ((0.07, 0.56), (0.21, 1.13), (0.20, 1.17), (0.49, 1.40),
        (0.63, 1.47), (0.68, 1.50), (0.83, 1.57)),
    5: ((0.04, 0.61), (0.36, 1.32), (0.12, 1.25), (0.39, 1.44),
        (0.57, 1.54), (0.61, 1.56), (0.75, 1.62)),
}
# The first 8 measures after the music stops and comes back loud: hits per second
# compared with the whole chart, p20 / p50 / p90 of 47 Expert and 59 Master returns.
RETURN_BARS = 8
RETURN_RANGES = {4: (1.00, 1.16, 1.48), 5: (0.90, 1.09, 1.63)}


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


def read_audio(path: Path) -> tuple[np.ndarray, int, dict[str, str]]:
    import soundfile as sf

    with sf.SoundFile(path) as source:
        tags = {key: " ".join(value.split()) for key, value in source.copy_metadata().items()
                if key in ("title", "artist") and value.strip()}
        rate = source.samplerate
        audio = source.read(dtype="float32", always_2d=True)
    if len(audio) == 0:
        raise ValueError("audio is empty")
    return audio[:, 0] if audio.shape[1] == 1 else audio.mean(axis=1), rate, tags


def decode(path: Path) -> AudioFeatures:
    return extract_features(*read_audio(path))


def add_silence(path: Path, out: Path, seconds: float) -> None:
    """Write a copy of the track that starts `seconds` later."""
    import soundfile as sf

    audio, rate = sf.read(path, dtype="float32", always_2d=True)
    silence = np.zeros((round(seconds * rate), audio.shape[1]), dtype=np.float32)
    quality = {"compression_level": 0.0, "bitrate_mode": "VARIABLE"} if out.suffix.lower() == ".mp3" else {}
    with out.open("xb") as target:
        sf.write(target, np.concatenate([silence, audio]), rate, format=out.suffix[1:].upper(), **quality)


@dataclass
class MelodyNote:
    sec: float
    pitch: int  # MIDI number, 60 = C4
    strength: float  # 1 = the strongest note start within about 2 seconds
    unsure: bool  # two neighboring semitones sound at once: beats or a trill


def melody_notes(mono: np.ndarray, rate: int, start: float, stop: float) -> list[MelodyNote]:
    """Starts of the most prominent pitched notes, also soft ones that no onset band shows."""
    window, step = round(MELODY_WINDOW_S * rate) // 2 * 2, max(1, round(0.003 * rate))
    begin = round((start - 0.1) * rate)
    size = round((stop - start + 0.2) * rate)
    padded = np.zeros(size + window, dtype=np.float32)
    source = np.arange(len(padded)) + begin - window // 2
    inside = (source >= 0) & (source < len(mono))
    padded[inside] = mono[source[inside]]
    frames = np.lib.stride_tricks.sliding_window_view(padded, window)[::step]
    pitches = np.arange(MELODY_LOW - 1, MELODY_HIGH + 2)

    def pitch_bins(length: int) -> list[slice]:
        edges = 440 * 2 ** ((np.append(pitches, pitches[-1] + 1) - 69.5) / 12) * length / rate
        return [slice(math.ceil(a), max(math.ceil(a) + 1, math.ceil(b))) for a, b in zip(edges, edges[1:])]

    bins = pitch_bins(4 * window)
    taper = np.hanning(window).astype(np.float32)
    level = np.empty((len(frames), len(pitches)), dtype=np.float32)
    for lo in range(0, len(frames), 256):
        spectrum = np.abs(np.fft.rfft(frames[lo:lo + 256] * taper, 4 * window, axis=1))
        for column, part in enumerate(bins):
            level[lo:lo + 256, column] = spectrum[:, part].max(axis=1)
    lag = max(1, round(0.025 * rate / step))
    rise = np.zeros_like(level)
    rise[lag // 2:len(level) - lag + lag // 2] = np.maximum(level[lag:] - level[:-lag], 0)
    after = np.vstack([level[lag:], np.zeros((lag, level.shape[1]), dtype=np.float32)])
    loudest = rise.max(axis=1)
    reach, near = round(2.1 * rate / step), round(0.03 * rate / step)

    long = round(0.25 * rate)
    long_bins = pitch_bins(4 * long)
    long_taper = np.hanning(long)

    def two_semitones(sec: float, column: int) -> bool:
        at = max(0, round((sec - 0.075) * rate))
        part = mono[at:at + long]
        if len(part) < long:
            return False
        spectrum = np.abs(np.fft.rfft(part * long_taper, 4 * long))
        own = spectrum[long_bins[column]].max()
        for other in (column - 1, column + 1):
            bins_ = long_bins[other]
            peak = bins_.start + int(spectrum[bins_].argmax())
            # A real second tone has its own peak; the skirt of the first one has none.
            if (0.35 * own <= spectrum[peak] <= own / 0.35 and spectrum[peak - 1] < spectrum[peak]
                    and spectrum[peak + 1] < spectrum[peak]):
                return True
        return False

    notes: list[MelodyNote] = []
    for i in range(near, len(level) - near):
        if not loudest[i]:
            continue
        around = slice(i - near, i + near + 1)
        reference = loudest[max(0, i - reach):i + reach].max()
        floor = max(0.3 * reference, 0.5 * loudest[around].max())
        for column in np.flatnonzero(rise[i, 1:-1] >= floor) + 1:
            value = rise[i, column]
            if (value < rise[around, column].max() or after[i, column] < after[i, column - 1:column + 2].max()
                    or any(column - gap >= 1 and rise[around, column - gap].max() > 0.5 * value
                           for gap in (12, 19, 24))):  # an overtone of a lower note
                continue
            sec = (begin + i * step) / rate
            if not start - 0.02 <= sec < stop - 0.02:
                continue
            note = MelodyNote(sec, int(pitches[column]), float(value / reference), False)
            if notes and sec - notes[-1].sec < 0.03:
                if note.strength > notes[-1].strength:
                    notes[-1] = note
            else:
                notes.append(note)
    for note in notes:
        note.unsure = two_semitones(note.sec, note.pitch - int(pitches[0]))
    return notes


def extract_features(mono: np.ndarray, rate: int, tags: dict[str, str]) -> AudioFeatures:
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


def beat_weight(signal: np.ndarray) -> np.ndarray:
    # Positive deviations concentrate weight where timing is observable.
    return np.maximum(signal - np.median(signal), 0)


def infer_tempo(flux: np.ndarray, step: float, given: float | None) -> list[Tempo]:
    signal = flux @ BAND_WEIGHTS
    if len(signal) < 2 or np.ptp(signal) == 0:
        if given is None:
            raise ValueError("no rhythmic signal; supply --bpm to use a fixed grid")
        return [Tempo(given, 0.0, GRID_BIAS_S)]
    weight = beat_weight(signal)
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


@dataclass
class TempoMap:
    """Beat positions and times. Beat 0 is the first bar; each BPM holds until the next change."""
    beats: np.ndarray
    times: np.ndarray
    bpms: np.ndarray

    @classmethod
    def from_changes(cls, first: float, changes: list[tuple[float, float]]) -> TempoMap:
        beats, bpms = np.array(changes, dtype=float).T
        return cls(beats, first + np.r_[0, np.cumsum(np.diff(beats) * 60 / bpms[:-1])], bpms)

    def moved(self, shift: float = 0.0, delay: float = 0.0) -> TempoMap:
        """Count from `shift` beats later and move the whole grid by `delay` seconds."""
        start = float(self.time_at(shift))
        later = self.beats > max(shift, 0)
        bpm = self.bpms[max(0, np.searchsorted(self.beats, shift, side="right") - 1)]
        return TempoMap(np.r_[0.0, self.beats[later] - shift], np.r_[start, self.times[later]] + delay,
                        np.r_[bpm, self.bpms[later]])

    def time_at(self, beats: np.ndarray) -> np.ndarray:
        i = np.maximum(np.searchsorted(self.beats, beats, side="right") - 1, 0)
        return self.times[i] + (beats - self.beats[i]) * (60 / self.bpms[i])

    def beat_at(self, times: np.ndarray) -> np.ndarray:
        i = np.maximum(np.searchsorted(self.times, times, side="right") - 1, 0)
        return self.beats[i] + (times - self.times[i]) / (60 / self.bpms[i])


@dataclass
class TempoSpan:
    lo: float
    hi: float
    bpm: float
    phase: float = 0.0


def follow_best(score: np.ndarray, cost: float) -> tuple[np.ndarray, np.ndarray]:
    """Best state per window when each switch costs evidence; returns run edges and states."""
    total, back = score[0], np.zeros(score.shape, dtype=int)
    for i in range(1, len(score)):
        jump = int(total.argmax())
        stay = total >= total[jump] - cost
        back[i] = np.where(stay, np.arange(score.shape[1]), jump)
        total = np.where(stay, total, total[jump] - cost) + score[i]
    path = [int(total.argmax())]
    for row in back[:0:-1]:
        path.append(int(row[path[-1]]))
    path = np.array(path[::-1])
    edges = np.r_[0, np.flatnonzero(np.diff(path)) + 1, len(path)]
    return edges, path[edges[:-1]]


def local_tempos(signal: np.ndarray, step: float) -> list[TempoSpan]:
    """Follow the strongest tempo through overlapping windows."""
    width, hop = round(TEMPO_WINDOW_S / step), round(1 / step)
    if len(signal) < 2 * width:
        return []
    frames = np.lib.stride_tricks.sliding_window_view(smooth(signal, 0.010 / step), width)[::hop]
    bpms = np.exp(np.arange(math.log(BPM_MIN), math.log(BPM_MAX), 0.004))
    score = np.zeros((len(frames), len(bpms)))
    for start in range(0, len(frames), 32):
        block = frames[start:start + 32]
        spectrum = np.fft.rfft(block - block.mean(axis=1, keepdims=True), n=1 << (2 * width - 1).bit_length())
        ac = np.fft.irfft(np.abs(spectrum) ** 2)[:, :width]
        ac /= np.maximum(ac[:, :1], 1e-9) * (1 - np.arange(width) / width)
        for multiple in (1, 2, 4):
            lag = multiple * 60 / (bpms * step)
            index = lag.astype(int)
            score[start:start + 32] += (ac[:, index] * (index + 1 - lag) + ac[:, index + 1] * (lag - index)) / 3
    edges, states = follow_best(score, TEMPO_SWITCH_COST)
    times = (edges - 0.5) * hop * step + TEMPO_WINDOW_S / 2
    times[0], times[-1] = 0, len(signal) * step
    return [TempoSpan(float(a), float(b), float(bpms[state]))
            for a, b, state in zip(times[:-1], times[1:], states)]


def split_shifted_beats(span: TempoSpan, weight: np.ndarray, step: float) -> list[TempoSpan]:
    """Split a span of one tempo where its half-beat grid moves and stays moved."""
    lo, hi = round(span.lo / step), min(round(span.hi / step), len(weight))
    width, hop = round(PHASE_WINDOW_S / step), round(1 / step)
    if hi - lo < 2 * width:
        return [span]
    bins, half = 24, 30 / span.bpm
    phase = ((np.arange(lo, hi) * step - span.phase) % half) * (bins / half)
    left = phase.astype(int)
    folded = np.zeros((hi - lo, bins))
    rows = np.arange(hi - lo)
    folded[rows, left % bins] = weight[lo:hi] * (left + 1 - phase)
    folded[rows, (left + 1) % bins] += weight[lo:hi] * (phase - left)
    total = np.cumsum(np.vstack([np.zeros(bins), folded]), axis=0)
    starts = np.arange(0, hi - lo - width + 1, hop)
    profile = total[starts + width] - total[starts]
    profile = profile @ on_grid((np.arange(bins)[:, None] - np.arange(bins)) * (half / bins), half)
    profile /= np.maximum(profile.mean(axis=1, keepdims=True), 1e-9)
    edges, _ = follow_best(profile, PHASE_SWITCH_COST)
    times = span.lo + (edges - 0.5) * hop * step + PHASE_WINDOW_S / 2
    times[0], times[-1] = span.lo, span.hi
    return [TempoSpan(float(a), float(b), span.bpm) for a, b in zip(times[:-1], times[1:])]


def on_grid(offset: np.ndarray, period: float) -> np.ndarray:
    """1 on the grid, falling to 0 within a few frames."""
    distance = np.abs((offset + period / 2) % period - period / 2)
    return np.exp(-0.5 * (distance / 0.015) ** 2)


def find_tempo_changes(flux: np.ndarray, step: float) -> list[TempoSpan]:
    """Split the song where its beat grid stops fitting; empty for one constant tempo."""
    signal = flux @ BAND_WEIGHTS
    weight = beat_weight(signal)
    time = np.arange(len(signal)) * step

    def part(span: TempoSpan) -> slice:
        # Windows blur the edges, so fit and compare on the inside of a span.
        margin = min(3.0, (span.hi - span.lo) / 5)
        return slice(round((span.lo + margin) / step), round((span.hi - margin) / step))

    def fit(span: TempoSpan) -> TempoSpan:
        inside = part(span)
        t, w = time[inside], weight[inside]
        if not w.any():
            return span
        bpm, reach = span.bpm, 0.008
        for _ in range(3):
            tries = bpm * np.linspace(1 - reach, 1 + reach, 21)
            bpm = max((best_phase(t, w, step, b)[0], b) for b in tries)[1]
            reach /= 8
        if abs(bpm - round(bpm)) <= 0.05 + 1.5 / (span.hi - span.lo):
            bpm = float(round(bpm))
        return TempoSpan(span.lo, span.hi, float(bpm), best_phase(t, w, step, bpm)[1])

    def lift(grid: TempoSpan, over: TempoSpan) -> float:
        """How much more flux than average falls on this half-beat grid during `over`."""
        inside = part(over)
        near = on_grid(time[inside] - grid.phase, 30 / grid.bpm)
        total = weight[inside].sum()
        return float(near @ weight[inside] / total / near.mean() - 1) if total else 0.0

    def shared_grid(a: TempoSpan, b: TempoSpan) -> TempoSpan | None:
        """The span whose grid explains both, or None if the beat really changes."""
        if a.hi - a.lo < b.hi - b.lo:
            a, b = b, a
        own_a, own_b = lift(a, a), lift(b, b)
        # A few seconds, an ending that rings out, or a passage without a clear
        # beat of its own cannot prove a change.
        shortest = TEMPO_WINDOW_S if b.hi >= time[-1] else 6
        if b.hi - b.lo < shortest or own_b < 0.2 or lift(a, b) >= 0.5 * own_b:
            return a
        return b if own_a < 0.2 or lift(b, a) >= 0.5 * own_a else None

    spans = [fit(span) for span in local_tempos(signal, step)]
    if not spans:
        return []
    # Compare tempos in one octave: half and double describe the same grid.
    main = max(spans, key=lambda s: s.hi - s.lo)
    octave = infer_tempo(flux[part(main)], step, None)[0].bpm
    spans = [fit(TempoSpan(s.lo, s.hi, min((s.bpm * m for m in (0.5, 1, 2)), key=lambda b: abs(math.log(b / octave)))))
             for s in spans]
    spans = [fit(piece) for span in spans for piece in split_shifted_beats(span, weight, step)]

    def join(i: int, count: int, grid: TempoSpan) -> None:
        spans[i:i + count] = [fit(TempoSpan(spans[i].lo, spans[i + count - 1].hi, grid.bpm))]

    changed = True
    while changed and len(spans) > 1:
        changed = False
        # Remove the least convincing change first, starting from the shortest span.
        for i in sorted(range(len(spans) - 1), key=lambda i: min(s.hi - s.lo for s in spans[i:i + 2])):
            if grid := shared_grid(spans[i], spans[i + 1]):
                join(i, 2, grid)
                changed = True
                break
        else:
            # A soft passage can sound late. Its tempo is the same, and the song
            # returns to exactly the old grid, which a real change would not do.
            for i in range(len(spans) - 2):
                a, b, c = spans[i:i + 3]
                if max(a.bpm, b.bpm, c.bpm) / min(a.bpm, b.bpm, c.bpm) < 1.001 and (grid := shared_grid(a, c)):
                    join(i, 3, grid)
                    changed = True
                    break
    if len(spans) < 2:
        return []
    return spans


def join_tempo_spans(spans: list[TempoSpan], first: float, weight: np.ndarray, step: float) -> TempoMap:
    """Place each change on a beat and join the grids into one count of beats from `first`."""
    changes = [(0.0, spans[0].bpm)]
    beat, now = 0, first
    for old, new in zip(spans, spans[1:]):
        period, half = 60 / old.bpm, 30 / new.bpm
        begin = new.phase - GRID_BIAS_S
        lo = max(now + period, old.lo, old.hi - TEMPO_WINDOW_S / 2)
        hi = max(lo + period, min(new.hi, old.hi + TEMPO_WINDOW_S / 2))
        counts = np.arange(math.ceil((lo - now) / period - 1e-6), math.floor((hi - now) / period + 1e-6) + 1)
        ends = now + counts * period
        # Flux on the old beats before the change and on the new beats after it.
        near = np.arange(round(lo / step), min(round(hi / step) + 1, len(weight)))
        time = near * step - GRID_BIAS_S
        gain = np.r_[0, np.cumsum(weight[near] * (on_grid(time - now, period) - on_grid(time - begin, 2 * half)))]
        per_beat = max(1e-9, float(weight[near] @ on_grid(time - now, period)) / len(counts))
        score = gain[np.clip(np.rint((ends + GRID_BIAS_S) / step).astype(int) - near[0], 0, len(near))] / per_beat
        # Where music changes tempo, both beats fall together, usually on a bar line.
        score += MEET_WEIGHT * on_grid(begin - ends, half) + BAR_WEIGHT * ((beat + counts) % 4 == 0)
        count, end = int(counts[score.argmax()]), float(ends[score.argmax()])
        gap = (begin - end + half / 2) % half - half / 2
        if abs(gap) > 0.020:
            gap = (begin - end + half) % (2 * half) - half
        if abs(gap) > 0.004:
            # One beat of an in-between tempo lands exactly on the new grid.
            changes.append((beat + count - 1, 60 / (period + gap)))
        beat, now = beat + count, end + (gap if abs(gap) > 0.004 else 0)
        changes.append((beat, new.bpm))
    return TempoMap.from_changes(first, list(dict(changes).items()))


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


def opening_part(features: AudioFeatures, flux: np.ndarray, end: float) -> tuple[AudioFeatures, np.ndarray]:
    if end >= features.duration:
        return features, flux
    frames, chroma_frames = round(end / features.step), round(end / features.chroma_step)
    return replace(features, flux=features.flux[:frames], power=features.power[:frames],
                   chroma=features.chroma[:chroma_frames], duration=end), flux[:frames]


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


def grid_fit(peaks: list[tuple[np.ndarray, np.ndarray]], grid: TempoMap, duration: float) -> list[dict]:
    """Typical distance of strong onsets from the half-beat grid, per four measures."""
    onsets = np.sort(np.concatenate([times[heights >= STRONG_ONSET] for times, heights in peaks]))
    beats = grid.beat_at(onsets)
    late = onsets - grid.time_at(np.rint(2 * beats) / 2)
    tries = np.arange(-120, 121) / 1000
    rows = []
    for lo in range(0, math.ceil(grid.beat_at(duration) / 4), 4):
        near = late[(beats >= 4 * lo - 0.25) & (beats < 4 * lo + 15.75)]
        votes = np.exp(-0.5 * ((near[:, None] - tries) / 0.010) ** 2).sum(axis=0)
        # Triplets and syncopation spread out; a grid that fits gathers one peak.
        clear = len(near) >= 8 and votes.max() >= 0.35 * len(near)
        rows.append({"start": lo + 1, "end": lo + 4,
                     "late_ms": round(1000 * float(tries[votes.argmax()])) if clear else None})
    return rows


def mark_steady_hats(slots: np.ndarray, high_flux: np.ndarray, step: float, grid: TempoMap) -> None:
    if len(slots) < 5:
        return
    values = smooth(high_flux, 0.005 / step)
    peaks = local_peaks(values)
    shape = values[peaks] - smooth(values, 0.018 / step)[peaks]
    positions = 4 * grid.beat_at(peaks * step - GRID_BIAS_S)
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
    grid: TempoMap,
) -> Measures:
    count = max(0, math.ceil(grid.beat_at(features.duration) / 4))
    beats = grid.time_at(np.arange(count * 4 + 1))
    start, end = beats[:-1:4], beats[4::4]
    slots = np.zeros((count * 16, len(BANDS)))
    for i, (times, heights) in enumerate(peaks):
        index = np.rint(4 * grid.beat_at(times)).astype(int)
        valid = (index >= 0) & (index < len(slots))
        np.maximum.at(slots[:, i], index[valid], heights[valid])
    mark_steady_hats(slots[:, 2], flux[:, 2], features.step, grid)
    rms_db = db(interval_means(features.power, features.step, start, end))
    band = interval_means(flux, features.step, start, end)
    chroma = interval_means(features.chroma, features.chroma_step, beats[:-1], beats[1:])
    loudness, top = relative_loudness(rms_db)
    quiet = np.zeros(count, dtype=bool)
    if count:
        # Find sustained stops without assuming that they line up with a beat.
        # A run touching only the edge of a bar is assigned to its other bar.
        threshold = 10 ** ((top - 30) / 10)
        for lo, hi in runs(smooth(features.power, 0.010 / features.step) <= threshold):
            begin, stop = grid.beat_at(np.array([lo * features.step, min(hi * features.step, features.duration)]))
            if stop - begin >= 0.75:
                left = max(0, math.floor((begin + 0.30) / 4))
                right = min(count, math.floor((stop - 0.30) / 4) + 1)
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


def measure_beat(beat: Fraction) -> str:
    """Position as simai.py prints it: 17.3+1/2 is half a beat after beat 3 of measure 17."""
    local = beat % 4 + 1
    return f"{beat // 4 + 1}.{int(local)}" + (f"+{local % 1}" if local % 1 else "")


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


def loud_returns(per_bar: np.ndarray, loudness: np.ndarray, times: np.ndarray, diff: int) -> list[dict]:
    """Density where the music comes back loud right after a stop or a quiet measure."""
    low, middle, high = RETURN_RANGES[5 if diff == 6 else diff]
    count = len(per_bar)
    digits = np.rint(loudness)
    average = per_bar.sum() / (times[count] - times[0])
    rows = []
    for bar in range(4, count - RETURN_BARS + 1):
        end = bar + RETURN_BARS
        if (digits[bar] >= 8 and digits[bar + 1] >= 7 and digits[bar - 1] <= 4
                and digits[bar:end].mean() >= 7 and average):
            ratio = float(per_bar[bar:end].sum() / (times[end] - times[bar]) / average)
            rows.append({"start": bar + 1, "end": end, "ratio": ratio, "official_range": [low, middle, high],
                         "status": "under" if ratio < low else "ok"})
    return rows


def chart_density(
    chart: Chart, hits: dict[float, list[Note]], first: float, diff: int, features: AudioFeatures,
) -> tuple[list[dict], list[dict]]:
    ranges = DENSITY_RANGES.get(5 if diff == 6 else diff)
    if ranges is None:
        return [], []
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
        return [], []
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
    return blocks, loud_returns(per_bar, loudness, times, diff)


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
            coordinate = measure_beat(notes[0].beat)
            for label in kinds:
                spellings = dict.fromkeys(note.token for note, kind in zip(notes, labels) if kind == label)
                unmatched[label].append({"measure_beat": coordinate, "sec": float(time),
                                         "token": "/".join(spellings), "kind": label})
    for group in groups.values():
        group["share"] = group["matched"] / group["hit_instants"] if group["hit_instants"] else None
    matched = int(np.count_nonzero(matches))
    launch_matches = int(np.count_nonzero(matching_instants(np.array(list(launches)), onsets, duration)))
    density, returns = chart_density(chart, hits, first, diff, features)
    return {"chart_first": first, "chart_first_field": key, "hit_instants": len(hits), "matched": matched,
            "share": matched / len(hits) if hits else None,
            "unmatched": unmatched["touch"] + unmatched["other"],
            "touch": groups["touch"], "other": groups["other"],
            "launch_instants": len(launches), "launch_matched": launch_matches,
            "launch_share": launch_matches / len(launches) if launches else None,
            "random_share": random_match_share(onsets, duration), "tolerance_s": MATCH_S,
            "density": density, "loud_returns": returns,
            "chart_parse_errors": len(chart.errors)}


def print_onsets(
    peaks: list[tuple[np.ndarray, np.ndarray]], grid: TempoMap, last_measure: int, lo: int, hi: int,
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
        position = round(float(grid.beat_at(time)), 2)
        measure = math.floor(position / 4) + 1
        if measure in rows:
            rows[measure].append(f"{position - 4 * (measure - 1) + 1:.2f}{marks}")
    print("onsets as beats (1.00-4.99); l/m/h = band, capital = strong; "
          "thirds .33 .67, 16ths .25 .50 .75, 24ths .17 .83, 32nds .12 .38 .62 .88")
    for measure, onsets in rows.items():
        print(f"m{measure:03d} | " + ("  ".join(onsets) or "none"))


def print_melody(notes: list[MelodyNote], grid: TempoMap, lo: int, hi: int) -> None:
    names = "C C# D D# E F F# G G# A A# B".split()
    rows: dict[int, list[str]] = {m: [] for m in range(lo, hi + 1)}
    for note in notes:
        position = round(float(grid.beat_at(note.sec)), 2)
        measure = math.floor(position / 4) + 1
        if measure in rows:
            rows[measure].append(f"{position - 4 * (measure - 1) + 1:.2f} {names[note.pitch % 12]}{note.pitch // 12 - 1}"
                                 + ("~" if note.unsure else "") + ("" if note.strength >= 0.5 else "-"))
    print("melody as beat and pitch (C4 = middle C; - = soft, "
          "~ = two neighboring semitones at once, held notes that beat or a trill)")
    for measure, items in rows.items():
        print(f"m{measure:03d} | " + ("  ".join(items) or "none"))


def accent_profile(mono: np.ndarray, rate: int, grid: TempoMap, measures: list[int]) -> np.ndarray:
    """How strongly pitched sounds start on each 16th, averaged over measures (1 = usual)."""
    window, step = round(0.032 * rate) // 2 * 2, max(1, round(0.0027 * rate))
    size = 8 * window
    edges = 440 * 2 ** ((np.arange(55, 90) - 69.5) / 12) * size / rate
    parts = [slice(math.ceil(a), max(math.ceil(a) + 1, math.ceil(b))) for a, b in zip(edges, edges[1:])]
    taper = np.hanning(window).astype(np.float32)
    lag = max(1, round(0.02 * rate / step))
    reach = round(0.022 * rate / step)
    rows = []
    for measure in measures:
        slots = grid.time_at(4 * (measure - 1) + np.arange(16) / 4)
        begin = round((slots[0] - 0.06) * rate)
        source = np.arange(round((slots[-1] - slots[0] + 0.14) * rate) + window) + begin - window // 2
        padded = np.where((source >= 0) & (source < len(mono)), mono[np.clip(source, 0, len(mono) - 1)], 0)
        frames = np.lib.stride_tricks.sliding_window_view(padded, window)[::step]
        spectrum = np.abs(np.fft.rfft(frames * taper, size, axis=1))
        level = np.stack([spectrum[:, part].max(axis=1) for part in parts], axis=1)
        level = np.log1p(20 * level / max(float(np.percentile(level, 99)), 1e-9))
        rise = np.maximum(level[lag:] - level[:-lag], 0).sum(axis=1)
        at = np.rint(((slots - 0.01) * rate - begin) / step).astype(int)
        row = np.array([rise[max(0, i - reach):i + reach + 1].max() for i in at])
        # In a sparse measure the median is silence, so the mean sets a floor. Without the
        # floor and the cap, one such repeat would outvote all the others.
        usual = max(float(np.median(row)), 0.7 * float(row.mean()), 1e-9)
        rows.append(np.minimum(row / usual, 6))
    return np.mean(rows, axis=0)


def measure_list(text: str) -> list[int]:
    try:
        measures = sorted({int(part) for part in text.split(",")})
    except ValueError:
        measures = []
    if not measures or measures[0] < 1:
        raise argparse.ArgumentTypeError("use a list of measures such as 18,20,22")
    return measures


def music_start(features: AudioFeatures) -> float:
    """First moment louder than 2% of the loudest one."""
    return int(np.argmax(features.power > features.power.max() * 4e-4)) * features.step


def print_start(features: AudioFeatures, first: float, beat: float, owner: str) -> None:
    start = music_start(features)
    clicks = sum(first + i * beat > start - 0.02 for i in range(START_CLICKS))
    text = f"start: music begins at {start:.2f} s, {(start - first) / beat:.1f} beats after the start of {owner}; "
    if clicks:
        text += (f"{clicks} of the {START_CLICKS} start clicks play over it: put a measure of silence in front "
                 f"({4 * beat:.4f} s, --lead-in OUT)")
    else:
        text += "start clicks ok"
    print(text)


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
    for row in check["loud_returns"]:
        low, middle, high = row["official_range"]
        print(f"music returns loud at m{row['start']:03d}: m{row['start']:03d}-{row['end']:03d} has {row['ratio']:.2f} "
              f"of the chart mean, official {low:.2f}/{middle:.2f}/{high:.2f} (p20/p50/p90): {row['status']}")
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


def bpm_changes(text: str) -> list[tuple[Fraction, float]]:
    """Parse `150` or `150,17:225,29.3+1/2:150` into (beat, BPM) pairs."""
    changes = []
    for i, part in enumerate(text.split(",")):
        place, colon, value = part.strip().rpartition(":")
        try:
            bpm = float(value)
            measure, _, local = place.partition(".")
            beat = 4 * (int(measure) - 1) + sum(map(Fraction, (local or "1").split("+"))) - 1 if colon else Fraction(0)
        except (ValueError, ZeroDivisionError):
            raise argparse.ArgumentTypeError("use BPM or BPM,MEASURE:BPM,... such as 150,17:225,29.3:150") from None
        if not math.isfinite(bpm) or bpm <= 0:
            raise argparse.ArgumentTypeError("BPM must be a positive finite number")
        if bool(colon) != (i > 0) or changes and beat <= changes[-1][0]:
            raise argparse.ArgumentTypeError("start with the first BPM, then list later measures in order")
        changes.append((beat, bpm))
    return changes


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("track", type=Path)
    parser.add_argument("--bpm", type=bpm_changes, metavar="B[,M:B...]",
                        help="fixed BPM, or a tempo map: 150,17:225,29.3:150 changes at measure 17 and at 29, beat 3")
    parser.add_argument("--shift", type=float, choices=tuple(i / 2 for i in range(-7, 8)), metavar="K",
                        help="move the bar lines by K beats in half-beat steps (-3.5 to 3.5), wrapping to the first "
                             "bar; tempo changes keep their time")
    parser.add_argument("--first", type=finite_offset, metavar="S", help="set the map's first bar to S seconds")
    parser.add_argument("--fit", action="store_true",
                        help="show how late the sounds are on the grid; always shown with a tempo map")
    parser.add_argument("--json", type=Path, metavar="OUT")
    parser.add_argument("--check", type=Path, metavar="MAIDATA")
    parser.add_argument("--diff", type=int, choices=range(1, 8))
    parser.add_argument("--map", action="store_true", help="include the map with --check")
    parser.add_argument("--onsets", type=measure_range, metavar="A-B",
                        help="list exact onset beats for measures A-B instead of the map")
    parser.add_argument("--melody", type=measure_range, metavar="A-B",
                        help="list the melody notes of measures A-B, also soft ones, instead of the map")
    parser.add_argument("--accents", type=measure_list, metavar="M,M,...",
                        help="average measures that repeat one figure and show its accents on the 16 slots")
    parser.add_argument("--lead-in", type=Path, metavar="OUT",
                        help="write a copy of the track with one measure of silence in front")
    args = parser.parse_args()
    if (args.check is None) != (args.diff is None):
        parser.error("--check and --diff must be used together")
    try:
        mono, rate, tags = read_audio(args.track)
        features = extract_features(mono, rate, tags)
        if args.melody is None and args.accents is None:
            del mono
        flux = normalized_flux(features.flux)
        spans = find_tempo_changes(flux, features.step) if args.bpm is None or len(args.bpm) == 1 else []
        opening = features.duration
        if args.bpm is not None:
            if len(args.bpm) > 1:
                opening = float(args.bpm[1][0]) * 60 / args.bpm[0][1]
        elif spans:
            opening = spans[0].hi
        # The first bar belongs to the opening tempo, so estimate it from that part.
        intro, intro_flux = opening_part(features, flux, opening)
        given = args.bpm[0][1] if args.bpm else spans[0].bpm if spans else None
        tempos = infer_tempo(intro_flux, features.step, given)
        best = tempos[0]
        downbeat = find_downbeat(intro, intro_flux, best)
        period = 60 / best.bpm
        first = downbeat.first if args.first is None else args.first
        if args.bpm is None and spans:
            grid = join_tempo_spans(spans, downbeat.first, beat_weight(flux @ BAND_WEIGHTS), features.step)
            half_beats = round(2 * (first - downbeat.first) / period) / 2
            grid = grid.moved(half_beats, first - float(grid.time_at(half_beats)))
        else:
            grid = TempoMap.from_changes(first, args.bpm or [(0.0, best.bpm)])
        if args.shift is not None:
            moved = grid_origin(first + args.shift * period, period, features.step)
            half_beats = round(2 * (moved - first) / period) / 2
            grid = grid.moved(half_beats, moved - float(grid.time_at(half_beats)))
            first = moved
        changes = [(Fraction(round(24 * beat), 24), float(bpm)) for beat, bpm in zip(grid.beats, grid.bpms)]
        rival = next((candidate for candidate in tempos[1:] if not half_double(best.bpm, candidate.bpm)), None)
        if args.bpm is not None:
            confidence = "supplied"
        elif spans:
            confidence = "low"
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
                  "tempo_changes": [{"measure_beat": measure_beat(beat), "sec": float(time), "bpm": bpm}
                                    for (beat, bpm), time in zip(changes[1:], grid.times[1:])],
                  "candidates": candidates, **features.tags}
        if args.check is not None:
            report["check"] = check_chart(args.check, args.diff, best.bpm, peaks, features)
        if args.lead_in is not None:
            add_silence(args.track, args.lead_in, 4 * 60 / changes[0][1])
        if args.map or (args.check is None and args.onsets is None and args.melody is None and args.accents is None):
            measures = summarize_measures(features, flux, peaks, grid)
            report.update(sections=find_sections(measures), repeats=find_repeats(measures), measures=measures.rows())
        if args.fit or len(changes) > 1:
            report["fit"] = grid_fit(peaks, grid, features.duration)
        if args.json is not None:
            args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except ImportError as exc:
        if exc.name == "soundfile":
            parser.exit(2, "soundfile is required: follow Setup in SKILL.md\n")
        raise
    except (OSError, RuntimeError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    if args.lead_in is not None:
        print(f"wrote {args.lead_in}: {4 * 60 / changes[0][1]:.4f} s of silence in front, "
              "so every sound is one measure later and `first` stays the same")
    print(f"bpm: {best.bpm:.3f}  first: {first:.4f}  confidence: {confidence}  duration: {features.duration:.2f}s")
    if report["tempo_changes"]:
        print("tempo changes (measure.beat time BPM): " + ", ".join(
            f"{c['measure_beat']} {c['sec']:.2f}s {c['bpm']:.6g}" for c in report["tempo_changes"]))
    if len(changes) > 1 and (args.bpm is None or args.shift is not None):
        print("tempo map to keep or correct: --first " + f"{first:.4f} --bpm "
              + ",".join((f"{measure_beat(beat)}:" if beat else "") + f"{bpm:.6g}" for beat, bpm in changes))
    elif spans:
        print("warning: the beat grid seems to change near " + ", ".join(f"{s.lo:.1f}s" for s in spans[1:])
              + "; run without --bpm to see a tempo map")
    elif args.bpm is None:
        print("tempo candidates (BPM:score): " + ", ".join(
            f"{c['bpm']:.3f}:{c['score']:.3f}"
            + (f" ({'half' if c['bpm'] < c['half_double_of'] else 'double'} of {c['half_double_of']:.3f})"
               if c['half_double_of'] is not None else "") for c in candidates))
    if features.tags:
        print("  ".join(f"{key}: {features.tags[key]}" for key in ("title", "artist") if key in features.tags))
    text = f"downbeat confidence: {downbeat.confidence} (beat phase: {downbeat.phase_confidence})"
    if args.first is not None or args.shift is not None:
        correction = " ".join(text for text, value in (("--first", args.first), (f"--shift {args.shift or 0:+g}", args.shift))
                              if value is not None)
        text += f" (estimate {downbeat.first:.4f}s; using {correction})"
    if downbeat.runner_up_shift is not None:
        text += f"; runner-up: --shift {downbeat.runner_up_shift:+g} from estimate"
    print(text)
    if "fit" in report:
        print("grid fit (ms the strong sounds come after the grid; - = before, * = over 25 ms, ? = no clear beat):")
        cells = [f"m{row['start']:03d}-{row['end']:03d} "
                 + ("   ?" if row["late_ms"] is None else
                    f"{row['late_ms']:+4d}" + ("*" if abs(row["late_ms"]) > 25 else "")) for row in report["fit"]]
        for i in range(0, len(cells), 6):
            print("  " + " | ".join(f"{cell:<14}" for cell in cells[i:i + 6]).rstrip())
    if args.check is not None:
        print_start(features, report["check"]["chart_first"], period, "the chart")
        print_check(report["check"])
    else:
        print_start(features, first, period, "m001")
    last_measure = math.ceil(grid.beat_at(features.duration) / 4)
    if args.onsets is not None:
        print_onsets(peaks, grid, last_measure, *args.onsets)
    if args.melody is not None:
        lo, hi = args.melody[0], min(args.melody[1], last_measure)
        if lo <= hi:
            print_melody(melody_notes(mono, rate, *map(float, grid.time_at(np.array([4 * (lo - 1), 4 * hi])))),
                         grid, lo, hi)
    if args.accents is not None:
        measures = [measure for measure in args.accents if measure <= last_measure]
        if measures:
            print("accents of measures " + ",".join(map(str, measures))
                  + " (1.0 = usual; clearly higher = the figure hits here)")
            print("slot  " + " ".join(f"{slot:4d}" for slot in range(1, 17)))
            print("      " + " ".join(f"{value:4.1f}" for value in accent_profile(mono, rate, grid, measures)))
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
