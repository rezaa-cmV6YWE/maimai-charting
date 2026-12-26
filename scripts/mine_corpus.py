"""Mine official maimai DX charts into data/profiles.json and data/patterns.jsonl.

Usage: mine_corpus.py CORPUS_DIR [--exclude NAME ...] [--out DIR] [--workers N]
                                [--era modern|all]

Reads every maidata.txt under CORPUS_DIR, keeps difficulties 4 (Expert), 5 (Master)
and 6 (Re:Master) that have a numeric level, and skips Utage folders (names that
start with "[x]"). A song is excluded when NAME equals its &title or any folder on
its path below CORPUS_DIR (case-insensitive). Exclude folders that hold charts you
or an agent wrote: only official charts belong in the data. The output files are
deterministic.

Writes:
  profiles.json  per-level metric percentiles, the level model, placement tables
  patterns.jsonl one-or-two-measure snippets that contain a detected pattern tag
Prints a Markdown report for the selected era (modern by default) on stdout.
Both eras are mined and written regardless of the report setting.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import statistics
import sys
import unicodedata
import zlib
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from itertools import groupby
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import simai  # noqa: E402

DIFF_GROUP = {4: "expert", 5: "master", 6: "remaster"}
GROUPS = ("expert", "master", "remaster")
UTAGE = re.compile(r"^\[.\]")
LEVEL_RE = re.compile(r"^[0-9]+\+?$")
VERSION_RE = re.compile(r"^([0-9]+)(?:[A-Za-z]*\.)?\s*(.*)$")
PERCENTILES = ("p5", "p10", "p50", "p90", "p95")
PERCENT_Q = (5, 10, 50, 90, 95)
MIN_CHARTS = 5
RIDGE_PENALTY = 3.0
CV_FOLDS = 5
BANDS = simai.REACH_BANDS
SNIPPET_CAP = 30
OLDER_SNIPPET_CAP = 10
SNIPPET_POOL = 400
WINDOWS_PER_TAG = 6
SONG_CAP = 2
SIGNIFICANT = 3  # digits kept in reports
WAIT_TOLERANCE = 0.004  # seconds
LAUNCH_TOLERANCE = 0.002
SHARE_TOL = 1e-9


def sig(x: float, digits: int = 6) -> float:
    return float(f"{x:.{digits}g}")


def canonical_designer(name: str | None) -> str:
    if name is None:
        return ""
    name = " ".join(unicodedata.normalize("NFKC", name).split())
    return "" if name in ("-", "") else name


COLLAB = re.compile(r"&|\bvs\.?\b|×|\brespects for\b|／|/", re.IGNORECASE)


def is_collab(name: str) -> bool:
    return bool(COLLAB.search(name))


# ---------------------------------------------------------------------------
# Per-chart analysis (runs in worker processes)
# ---------------------------------------------------------------------------

def frac_class(beat: Fraction) -> str:
    f = beat % 1
    if f == 0:
        return "beat"
    if f == Fraction(1, 2):
        return "half"
    if f.denominator == 4:
        return "16th"
    if f.denominator == 8:
        return "32nd"
    if f.denominator == 3:
        return "triplet"
    if f.denominator == 6:
        return "24th"
    return "other"


def button_distance(a: str, b: str) -> int:
    d = abs(int(a) - int(b)) % 8
    return min(d, 8 - d)


def measure_key(group, base):
    key = []
    for beat, items in groupby(group, key=lambda n: n.beat):
        key.append((beat - base, tuple(sorted(
            (n.kind, n.pos, n.brk, n.ex, n.star, n.dur_beats, tuple(n.segs),
             round((n.launch_sec - n.sec) * n.bpm / 60, 2) if n.launch_sec is not None else 0)
            for n in items))))
    return tuple(key)


def rhythm_key(group, base):
    return tuple((beat - base, tuple(sorted((n.kind, n.star, n.brk) for n in items)))
                 for beat, items in groupby(group, key=lambda n: n.beat))


def placement_tally(chart):
    notes = chart.notes
    hits = simai._hit_groups(notes)
    t = {
        "each_pairs": Counter(), "movement": defaultdict(Counter), "shapes": Counter(),
        "slide_offsets": defaultdict(Counter), "slide_travel": Counter(),
        "slide_start": Counter(), "beat_pos": defaultdict(Counter), "hold_beats": Counter(),
        "touch_zone": Counter(), "launch": Counter(), "launch_dist": Counter(),
        "break_kinds": Counter(), "ending": Counter(), "reuse": Counter(),
        "tap_button": Counter(), "kinds": Counter(),
    }
    # Pairs and movement between consecutive single button hits.
    prev = None
    for beat, group in hits:
        buttons = [n for n in group if n.kind in simai.BUTTON_KINDS]
        if len(buttons) == 2:
            a, b = sorted(int(n.pos) for n in buttons)
            t["each_pairs"][f"{a}/{b}"] += 1
        single = group[0] if len(group) == 1 and group[0].kind in simai.BUTTON_KINDS else None
        if prev is not None and single is not None:
            gap = beat - prev[0]
            if 0 < gap <= 2:
                t["movement"][str(gap)][button_distance(prev[1].pos, single.pos)] += 1
        prev = (beat, single) if single is not None else None
    for note in notes:
        t["kinds"][note.kind + ("-star" if note.star else "")] += 1
        if note.kind == "tap" and not note.star:
            t["tap_button"][note.pos] += 1
        key = "star" if note.kind == "tap" and note.star else note.kind
        t["beat_pos"][key][frac_class(note.beat)] += 1
        if note.brk:
            t["break_kinds"]["slide" if note.kind == "slide" else
                             "star-head" if note.star else note.kind] += 1
        if note.kind in simai.HOLD_KINDS:
            t["hold_beats"][str(note.dur_beats)] += 1
        if note.kind in simai.TOUCH_KINDS:
            t["touch_zone"][note.pos[0]] += 1
        if note.kind == "slide":
            op = note.segs[0][0] if len(note.segs) == 1 else "chain"
            t["shapes"][op] += 1
            t["slide_travel"][str(note.dur_beats)] += 1
            t["slide_start"][note.pos] += 1
            if len(note.segs) == 1:
                shape, start, turn, end = note.segs[0]
                offset = (int(end) - int(start)) % 8
                if shape == "V":
                    t["slide_offsets"]["V" + str((int(turn) - int(start)) % 8)][offset] += 1
                else:
                    t["slide_offsets"][shape][offset] += 1
    # What sounds when a slide launches.
    hit_secs = [group[0].sec for _, group in hits]
    start_secs = sorted(n.sec for n in notes if n.kind == "slide")
    for note in notes:
        if note.kind != "slide":
            continue
        launch = note.launch_sec
        lo = bisect_left(hit_secs, launch - LAUNCH_TOLERANCE)
        present = []
        while lo < len(hit_secs) and hit_secs[lo] <= launch + LAUNCH_TOLERANCE:
            present.extend(hits[lo][1])
            lo += 1
        i = bisect_left(start_secs, launch - LAUNCH_TOLERANCE)
        slide_starts = i < len(start_secs) and start_secs[i] <= launch + LAUNCH_TOLERANCE
        if any(n.kind == "tap" and n.star for n in present) or slide_starts:
            label = "star"
        elif any(n.kind == "tap" for n in present):
            label = "tap"
        elif any(n.kind == "hold" for n in present):
            label = "hold"
        elif present:
            label = "touch"
        else:
            label = "nothing"
        t["launch"][label] += 1
        for n in present:
            if n.kind in simai.BUTTON_KINDS:
                t["launch_dist"][button_distance(n.pos, note.pos)] += 1
    # Density and BREAK curve by tenth of the chart.
    if len(hits) >= 20:
        t0, t1 = hits[0][1][0].sec, hits[-1][1][0].sec
        span = t1 - t0
        if span > 0:
            def tenth(sec):
                return min(9, max(0, int((sec - t0) / span * 10)))
            hit_t = [0] * 10
            note_t = [0] * 10
            brk_t = [0] * 10
            for _, group in hits:
                hit_t[tenth(group[0].sec)] += len(group)
            for n in notes:
                note_t[tenth(n.sec)] += 1
                brk_t[tenth(n.sec)] += n.brk
            t["density_hits"] = [x / max(hit_t) for x in hit_t]
            t["density_notes"] = [x / max(note_t) for x in note_t]
            t["break_tenths"] = brk_t
    # Last note.
    if notes:
        last = [n for n in notes if n.beat == notes[-1].beat]
        touch = [n for n in last if n.kind in simai.TOUCH_KINDS]
        if touch:
            label = touch[0].kind
        elif any(n.brk for n in last):
            brk = next(n for n in last if n.brk)
            label = "break-" + ("slide" if brk.kind == "slide" else brk.kind)
        else:
            label = last[0].kind
        t["ending"][label] += 1
    # Measure reuse against any earlier measure.
    seen_exact: set = set()
    seen_rhythm: set = set()
    for measure, items in groupby(notes, key=lambda n: n.beat // 4):
        group = list(items)
        if len(group) < 4:
            continue
        base = 4 * measure
        exact = measure_key(group, base)
        rhythm = rhythm_key(group, base)
        t["reuse"]["measures"] += 1
        if exact in seen_exact:
            t["reuse"]["exact"] += 1
        else:
            for label, op in (("mirror-lr", "mirror-lr"), ("rot180", "rot180"), ("mirror-ud", "mirror-ud")):
                if measure_key(simai.transform(group, op), base) in seen_exact:
                    t["reuse"][label] += 1
                    break
            else:
                if rhythm in seen_rhythm:
                    t["reuse"]["rhythm"] += 1
        seen_exact.add(exact)
        seen_rhythm.add(rhythm)
    t["movement"] = {k: dict(v) for k, v in t["movement"].items()}
    t["beat_pos"] = {k: dict(v) for k, v in t["beat_pos"].items()}
    t["slide_offsets"] = {k: dict(v) for k, v in t["slide_offsets"].items()}
    return t


def tempo_at(chart, beat):
    changes = chart.tempo_changes
    i = bisect_right(changes, beat, key=lambda c: c[0]) - 1
    return changes[max(i, 0)][1]


def spread(items, cap):
    if len(items) <= cap:
        return items
    return [items[round(i * (len(items) - 1) / (cap - 1))] for i in range(cap)]


def note_signature(n, base):
    return (n.beat - base, n.kind, n.pos, n.brk, n.ex, n.star, n.dur_beats, tuple(n.segs))


def same_notes(window_notes, base, snippet_chart):
    a = sorted(window_notes, key=lambda n: (n.beat, n.kind, n.pos, repr(n.segs)))
    b = sorted(snippet_chart.notes, key=lambda n: (n.beat, n.kind, n.pos, repr(n.segs)))
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if note_signature(x, base) != note_signature(y, 0):
            return False
        if x.kind == "slide" and (
                abs((x.end_sec - x.sec) - (y.end_sec - y.sec)) > WAIT_TOLERANCE
                or abs((x.launch_sec - x.sec) - (y.launch_sec - y.sec)) > WAIT_TOLERANCE):
            return False
    return True


def gather_candidates(chart, patterns, meta):
    notes = chart.notes
    beats = [n.beat for n in notes]
    by_tag = defaultdict(list)
    for tag, lo, hi in patterns:
        by_tag[tag].append((lo, hi))
    windows = set()
    for tag in sorted(by_tag):
        instances = by_tag[tag]
        if tag != "touch-hold":
            instances = spread(instances, WINDOWS_PER_TAG)
        elif meta["version_index"] < simai.RECENT_VERSION:
            continue
        for lo, hi in instances:
            m0, m1 = int(lo // 4), int(hi // 4)
            if m1 == m0:
                windows.add((m0, m0 + 1))
                if tag == "touch-hold" and m0:
                    windows.add((m0 - 1, m0 + 1))
            elif m1 == m0 + 1:
                windows.add((m0, m0 + 2))
            else:
                windows.add((m0, m0 + 2))
                windows.add((m1 - 1, m1 + 1))
    long_notes = [n for n in notes if n.kind in simai.HOLD_KINDS or n.kind == "slide"]
    out = []
    for m0, m1 in sorted(windows):
        lo, hi = Fraction(4 * m0), Fraction(4 * m1)
        left, right = bisect_left(beats, lo), bisect_left(beats, hi)
        window = notes[left:right]
        if len(window) < 4 and not any(
                n.kind == "touchhold" and n.pos != "C" and meta["version_index"] >= simai.RECENT_VERSION
                for n in window):
            continue
        counts = Counter(int(n.beat // 4) for n in window)
        if counts[m0] < 1 or counts[m1 - 1] < 1:
            continue
        if any(lo < b < hi for b, _ in chart.tempo_changes):
            continue
        first = window[0]
        ws_sec = first.sec - float(first.beat - lo) * 60 / first.bpm
        if any(n.sec < ws_sec - simai.EPS and simai._note_end(n) > ws_sec + LAUNCH_TOLERANCE
               for n in long_notes if n.beat < lo):
            continue
        try:
            text = simai.emit(notes, range(m0 + 1, m1 + 1), include_bpm=False)
        except ValueError:
            continue
        bpm = tempo_at(chart, lo)
        bpm_text = simai._number_text(bpm)
        snippet = simai.parse_chart(f"({bpm_text}){text}\nE")
        if snippet.errors or not same_notes(window, lo, snippet):
            continue
        if any(f.code.startswith("E") for f in simai.check_chart(snippet)):
            continue
        found = [pattern for pattern in simai.detect_patterns(snippet)
                 if pattern[0] != "touch-hold" or meta["version_index"] >= simai.RECENT_VERSION]
        if not found:
            continue
        instants = len({n.beat for n in snippet.notes})
        cover = {}
        for tag, a, b in found:
            covered = len({n.beat for n in snippet.notes if a <= n.beat <= b})
            cover[tag] = max(cover.get(tag, 0.0), covered / instants)
        gaps = Counter(str(y - x) for x, y in zip(sorted({n.beat for n in window}),
                                                    sorted({n.beat for n in window})[1:]))
        shapes = sorted({(n.segs[0][0] if len(n.segs) == 1 else "chain")
                         for n in window if n.kind == "slide"})
        touch_features = {}
        if "touch-hold" in cover:
            moments = defaultdict(list)
            for n in window:
                if n.kind == "touchhold" and n.pos != "C":
                    moments[n.beat].append(n)
            touch_features = {
                "sensor": tuple(sorted({n.pos for group in moments.values() for n in group})),
                "length": tuple(sorted({n.dur_beats for group in moments.values() for n in group})),
                "group_size": tuple(sorted({len(group) for group in moments.values()})),
            }
        out.append({
            "id": f"{meta['path']}#{meta['diff']}#{m0}-{m1}",
            "version": meta["version"], "version_index": meta["version_index"],
            "touch_features": touch_features,
            "tags": sorted(cover),
            "cover": {k: round(v, 3) for k, v in cover.items()},
            "simai": text,
            "bpm": float(bpm) if bpm.denominator != 1 else int(bpm),
            "song": meta["title"], "designer": meta["designer"],
            "group": meta["group"], "level": meta["level"], "band": simai.level_band(meta["level"]),
            "notes": len(window),
            "max_divisor": max(int(m) for m in re.findall(r"\{(\d+)\}", text)),
            "start": min(first_group_positions(window)),
            "shapes": "+".join(shapes) or "none",
            "rhythm": (gaps.most_common(1)[0][0] if gaps else "-")
                      + ("/off" if any(n.beat % 1 for n in window) else "/on"),
            "bpm_bucket": round(float(bpm) / 15),
            "song_id": meta["song_id"],
        })
    return out


def chart_version(rel):
    match = VERSION_RE.fullmatch(rel.parts[0]) if len(rel.parts) > 1 else None
    return (int(match[1]), match[2]) if match else (0, None)


def touch_hold_tally(hits):
    """Measure off-center holds by note, and simultaneous starts by moment."""
    tally = {key: Counter() for key in (
        "notes", "moments", "zones", "sensors", "lengths", "groups", "together", "during", "after", "distance")}
    notes, moments = tally["notes"], tally["moments"]
    secs = [group[0].sec for _, group in hits]
    for i, (beat, group) in enumerate(hits):
        holds = [n for n in group if n.kind == "touchhold" and n.pos != "C"]
        notes["center"] += sum(n.kind == "touchhold" and n.pos == "C" for n in group)
        if not holds:
            continue
        tally["groups"][len(holds)] += 1
        moments["on_beat"] += beat % 1 == 0
        moments["firework"] += any(n.firework for n in holds)
        longest = max(holds, key=lambda n: n.dur_sec)
        tally["lengths"][str(longest.dur_beats)] += 1
        for note in holds:
            notes["off_center"] += 1
            notes["firework"] += note.firework
            notes["on_beat"] += beat % 1 == 0
            tally["zones"][note.pos[0]] += 1
            tally["sensors"][note.pos] += 1
        other = {n.kind for n in group if n.kind != "touchhold" or n.pos == "C"}
        tally["together"].update(other or {"alone"})
        end = simai._note_end(longest)
        j = bisect_left(secs, end - simai.EPS, lo=i + 1)
        between = hits[i + 1:j]
        tally["during"][sum(len(ns) for _, ns in between)] += 1
        if j < len(secs):
            tally["after"][max(0.0, secs[j] - end) if secs[j] > end + simai.EPS else 0.0] += 1
        if len(holds) == 1:
            tally["distance"].update(button_distance(n.pos, longest.pos[-1]) for _, ns in between
                                     for n in ns if n.kind in simai.BUTTON_KINDS)
    return tally


def first_group_positions(window):
    beat = window[0].beat
    return [n.pos for n in window if n.beat == beat]


def analyze_file(args):
    path, root, excludes = args
    fields = simai.read_maidata(path)
    title = fields.get("title", "")
    folder = Path(path).parent.name
    rel = Path(path).relative_to(root)
    if UTAGE.match(folder):
        return []
    lowered = {e.lower() for e in excludes}
    if title.lower() in lowered or any(part.lower() in lowered for part in rel.parts[:-1]):
        return []
    try:
        default_bpm = float(fields["wholebpm"]) if "wholebpm" in fields else None
    except ValueError:
        default_bpm = None
    results = []
    version_index, version = chart_version(rel)
    rel = rel.as_posix()
    for diff, group in DIFF_GROUP.items():
        body = fields.get(f"inote_{diff}")
        level = (fields.get(f"lv_{diff}") or "").strip()
        if not body or not LEVEL_RE.match(level):
            continue
        chart = simai.parse_chart(body, default_bpm)
        hits = simai._hit_groups(chart.notes)
        if len(hits) < 2 or chart.notes[-1].sec == chart.notes[0].sec:
            continue
        patterns = simai.detect_patterns(chart)
        metrics = simai.chart_metrics(chart, tags=patterns)
        designer = canonical_designer(fields.get(f"des_{diff}"))
        if f"des_{diff}" not in fields:
            designer = canonical_designer(fields.get("des"))
        meta = {"path": rel, "diff": diff, "group": group, "level": level, "title": title,
                "designer": designer, "song_id": rel.rsplit("/", 1)[0],
                "version": version, "version_index": version_index}
        tag_counts = Counter(tag for tag, _, _ in patterns)
        tag_bpm = defaultdict(list)
        for tag, lo, _ in patterns:
            tag_bpm[tag].append(float(tempo_at(chart, lo)))
        touch_count, _, touch_sites = simai.touch_timing(chart)
        results.append({
            "meta": meta,
            "metrics": metrics,
            "habits": simai.chart_habits(chart),
            "reach": Counter((move.kind, simai.reach_bucket(move.ms), move.distance)
                             for move in simai.reach_transitions(chart)),
            "touch_timing": (touch_count, {kind: len(spans) for kind, spans in touch_sites.items()}),
            "tags": dict(tag_counts),
            "tag_bpm": {k: statistics.median(v) for k, v in tag_bpm.items()},
            "bpm": statistics.median(n.bpm for n in chart.notes),
            "errors": len(chart.errors),
            "placement": placement_tally(chart),
            "ad_touch": any(n.kind == "touch" and n.pos[0] in "AD" for n in chart.notes),
            "touch_holds": touch_hold_tally(hits),
            "linked_slides": len(simai.linked_slides(chart)),
            "candidates": gather_candidates(chart, patterns, meta),
        })
    return results


# ---------------------------------------------------------------------------
# Profiles and the level model
# ---------------------------------------------------------------------------

def profile_of(rows, key, names):
    if not rows:
        return {"n": 0, "metrics": {}}
    metrics = {}
    for name in names:
        values = np.array([r[key][name] for r in rows if name in r[key]], dtype=float)
        if not values.size:
            continue
        pct = np.percentile(values, PERCENT_Q)
        metrics[name] = {key: sig(v) for key, v in zip(PERCENTILES, pct)}
    return {"n": len(rows), "metrics": metrics}


def build_profiles(rows, key, names):
    groups = {"expert": {}, "master": {}}
    for group in groups:
        levels = defaultdict(list)
        for r in rows:
            if r["meta"]["group"] == group:
                levels[r["meta"]["level"]].append(r)
        for level in sorted(levels, key=simai.level_number):
            if len(levels[level]) >= MIN_CHARTS:
                groups[group][level] = profile_of(levels[level], key, names)
    remaster = [r for r in rows if r["meta"]["group"] == "remaster"]
    return groups, profile_of(remaster, key, names)


def fit_ridge(x, y):
    mean = x.mean(axis=0)
    dev = x.std(axis=0)
    dev[dev == 0] = 1.0
    z = (x - mean) / dev
    intercept = y.mean()
    w = np.linalg.solve(z.T @ z + RIDGE_PENALTY * np.eye(z.shape[1]), z.T @ (y - intercept))
    return mean, dev, w, intercept


def level_model(rows, *, include_touch_hold=True):
    def inputs(row):
        metrics = row["metrics"]
        if not include_touch_hold and "touch-hold" in row["tags"]:
            metrics = metrics | {"distinct_tags": metrics["distinct_tags"] - 1}
        return simai.level_features(metrics)

    x = np.array([inputs(r) for r in rows], dtype=float)
    y = np.array([simai.level_number(r["meta"]["level"]) for r in rows], dtype=float)
    songs = sorted({r["meta"]["song_id"] for r in rows})
    random.Random(0).shuffle(songs)
    fold_of = {s: i % CV_FOLDS for i, s in enumerate(songs)}
    folds = np.array([fold_of[r["meta"]["song_id"]] for r in rows])
    pred = np.zeros(len(rows))
    for fold in range(CV_FOLDS):
        train, test = folds != fold, folds == fold
        mean, dev, w, b = fit_ridge(x[train], y[train])
        pred[test] = b + ((x[test] - mean) / dev) @ w
    err = np.abs(pred - y)
    cv = {
        "folds": CV_FOLDS, "split": "by song", "penalty": RIDGE_PENALTY, "n": len(rows),
        "mean_abs_error": sig(err.mean(), 4), "within_1": sig((err <= 1 + SHARE_TOL).mean(), 4),
        "within_0_5": sig((err <= .5 + SHARE_TOL).mean(), 4),
        "baseline_mean_abs_error": sig(np.abs(y - y.mean()).mean(), 4),
    }
    for group in GROUPS:
        mask = np.array([r["meta"]["group"] == group for r in rows])
        if mask.any():
            cv["mean_abs_error_" + group] = sig(err[mask].mean(), 4)
    mean, dev, w, b = fit_ridge(x, y)
    fitted = b + ((x - mean) / dev) @ w
    cv["in_sample_mean_abs_error"] = sig(np.abs(fitted - y).mean(), 4)
    model = {
        "feature_names": list(simai.FEATURE_NAMES),
        "means": [sig(v, 9) for v in mean], "deviations": [sig(v, 9) for v in dev],
        "weights": [sig(v, 9) for v in w], "intercept": sig(float(b), 9), "cv": cv,
    }
    return model, pred - y


def era_bias(rows, errors):
    by_level = {g: defaultdict(list) for g in ("expert", "master")}
    for row, error in zip(rows, errors, strict=True):
        meta = row["meta"]
        if meta["group"] in by_level:
            by_level[meta["group"]][meta["level"]].append(error)
    return {
        group: {level: {"n": len(values[level]), "error": sig(float(np.mean(values[level])), 3)}
                for level in sorted(values, key=simai.level_number) if len(values[level]) >= MIN_CHARTS}
        for group, values in by_level.items()
    }


def linked_slide_shares(rows):
    counts = {g: defaultdict(list) for g in ("expert", "master")}
    for row in rows:
        meta = row["meta"]
        if meta["group"] in counts:
            counts[meta["group"]][meta["level"]].append(row["linked_slides"] > 0)
    return {group: {level: {"n": len(found), "share": sig(sum(found) / len(found), 3)}
                    for level, found in sorted(levels.items(), key=lambda item: simai.level_number(item[0]))
                    if len(found) >= MIN_CHARTS}
            for group, levels in counts.items()}


def touch_hold_profiles(recent):
    profile = {"since": "CiRCLE PLUS"}
    for group in ("expert", "master"):
        values = [r["tags"].get("touch-hold", 0) for r in recent if r["meta"]["group"] == group]
        profile[group] = {
            "n": len(values),
            "share_of_charts": sig(sum(v > 0 for v in values) / len(values)) if values else 0,
            **{f"p{q}": simai.percentile(values, q / 100) if values else 0 for q in (10, 50, 90)},
        }
    return profile


def reach_limits(tallies, tail, pooled=None):
    """Smallest distance that less than `tail` of official joins reach, by time gap."""
    counts = Counter()
    for tally in tallies:
        counts.update(tally)
    tables = {}
    for kind in simai.REACH_KINDS:
        limits = []
        for index in range(len(simai.REACH_MS)):
            by_distance = [counts[kind, index, d] for d in range(5)]
            total = sum(by_distance)
            if total < 150:
                # Back off to the difficulty group for sparse time buckets.
                # Do not infer that a move is rare from a handful of examples.
                limit = pooled[kind][index] if pooled else 5
            else:
                limit = next((d for d in range(2, 5) if sum(by_distance[d:]) / total < tail), 5)
            limits.append(limit)
        tables[kind] = limits
    return tables


def touch_limits(rows):
    examples = [(total, counts) for total, counts in rows if total]
    if not examples:
        return {}
    return {
        kind: {
            "count": sig(np.percentile([c.get(kind, 0) for _, c in examples], 95)),
            "share": sig(np.percentile([c.get(kind, 0) / total for total, c in examples], 95)),
        }
        for kind in ("isolated_half", "isolated_other", "run_crossing", "run_within")
    }


def timing_profiles(rows):
    reach = {"gap_upper_ms": simai.REACH_MS, "warning": {}, "habit": {}}
    touch = {}
    for group in GROUPS:
        grouped = [r for r in rows if r["meta"]["group"] == group]
        by_band = defaultdict(list)
        for row in grouped:
            by_band[simai.level_band(row["meta"]["level"])].append(row)
        for kind, tail in (("warning", .03), ("habit", .07)):
            pooled = reach_limits((r["reach"] for r in grouped), tail)
            reach[kind][group] = {
                "pooled": pooled,
                "levels": {
                    band: reach_limits((r["reach"] for r in by_band[band]), tail, pooled)
                    for band in BANDS if band in by_band
                },
            }
        touch[group] = {
            "pooled": touch_limits(r["touch_timing"] for r in grouped),
            "levels": {
                band: touch_limits(r["touch_timing"] for r in by_band[band])
                for band in BANDS if sum(bool(r["touch_timing"][0]) for r in by_band.get(band, ())) >= 15
            },
        }
    return reach, touch


def add_reach_habit(row, reach):
    meta = row["meta"]
    limits = simai.reach_limits(reach, meta["diff"], meta["level"])
    far = total = 0
    for (kind, index, distance), count in row["reach"].items():
        total += count
        if index < len(simai.REACH_MS) and distance >= limits[kind][index]:
            far += count
    return row | {"habits": row["habits"] | {"far_moves": far / total if total else 0.0}}


def era_block(rows, errors, touch_holds):
    groups, remaster = build_profiles(rows, "metrics", simai.METRIC_NAMES)
    reach, touch = timing_profiles(rows)
    habits, remaster_habits = build_profiles([add_reach_habit(r, reach["habit"]) for r in rows],
                                            "habits", simai.HABIT_NAMES)
    habits["remaster"] = remaster_habits
    placement = {g: placement_of([r for r in rows if r["meta"]["group"] == g]) for g in GROUPS}
    return {"n": len(rows), "groups": groups, "remaster": remaster, "placement": placement,
            "habits": habits, "bias": era_bias(rows, errors), "touch_holds": touch_holds,
            "linked_slides": linked_slide_shares(rows),
            "reach": reach, "touch_timing": touch}


# ---------------------------------------------------------------------------
# Placement tables
# ---------------------------------------------------------------------------

def merge(tallies, key):
    total = Counter()
    for t in tallies:
        total.update(t[key])
    return total


def merge_nested(tallies, key):
    total = defaultdict(Counter)
    for t in tallies:
        for k, v in t[key].items():
            total[k].update(v)
    return total


def shares(counter, ndigits=4):
    n = sum(counter.values())
    return {str(k): round(v / n, ndigits) for k, v in sorted(counter.items(), key=lambda kv: str(kv[0]))} if n else {}


def sorted_shares(counter, ndigits=4, minimum=0.0):
    n = sum(counter.values())
    items = [(k, v) for k, v in counter.items() if n and v / n >= minimum]
    items.sort(key=lambda kv: (-kv[1], str(kv[0])))
    return {str(k): round(v / n, ndigits) for k, v in items}


def placement_of(rows):
    tallies = [r["placement"] for r in rows]
    out = {"charts": len(rows)}
    out["each_pairs"] = sorted_shares(merge(tallies, "each_pairs"))
    movement = merge_nested(tallies, "movement")
    out["movement_by_spacing_beats"] = {
        k: {"n": sum(v.values()), "distance_share": {str(d): round(v.get(d, 0) / sum(v.values()), 4)
                                                      for d in range(5)}}
        for k, v in sorted(movement.items(), key=lambda kv: Fraction(kv[0]))
        if sum(v.values()) >= 200
    }
    out["slide_shapes"] = sorted_shares(merge(tallies, "shapes"))
    offsets = merge_nested(tallies, "slide_offsets")
    out["slide_end_offsets"] = {k: shares(v) for k, v in sorted(offsets.items())}
    out["slide_travel_beats"] = sorted_shares(merge(tallies, "slide_travel"), minimum=0.005)
    out["slide_start_button"] = shares(merge(tallies, "slide_start"))
    out["tap_button"] = shares(merge(tallies, "tap_button"))
    beat_pos = merge_nested(tallies, "beat_pos")
    out["beat_position"] = {k: sorted_shares(v) for k, v in sorted(beat_pos.items())}
    out["hold_beats"] = sorted_shares(merge(tallies, "hold_beats"), minimum=0.01)
    out["touch_zone"] = sorted_shares(merge(tallies, "touch_zone"))
    out["slide_launch_content"] = sorted_shares(merge(tallies, "launch"))
    out["slide_launch_button_distance_to_slide_start"] = shares(merge(tallies, "launch_dist"))
    out["break_kinds"] = sorted_shares(merge(tallies, "break_kinds"))
    out["note_kinds"] = sorted_shares(merge(tallies, "kinds"))
    out["last_note"] = sorted_shares(merge(tallies, "ending"))
    reuse = merge(tallies, "reuse")
    m = reuse["measures"] or 1
    out["measure_reuse"] = {k: round(reuse[k] / m, 4)
                            for k in ("exact", "mirror-lr", "rot180", "mirror-ud", "rhythm")}
    for name, key in (("density_by_tenth", "density_hits"), ("density_by_tenth_all_notes", "density_notes")):
        arrays = [t[key] for t in tallies if key in t]
        out[name + "_relative_to_chart_peak"] = [round(float(np.mean([a[i] for a in arrays])), 3)
                                                  for i in range(10)] if arrays else []
        out[name + "_relative_to_peak_tenth"] = (lambda v: [round(x / max(v), 3) for x in v])(
            [float(np.mean([a[i] for a in arrays])) for i in range(10)]) if arrays else []
    breaks = np.array([t["break_tenths"] for t in tallies if "break_tenths" in t], dtype=float)
    out["break_share_by_tenth"] = ([round(float(x), 4) for x in breaks.sum(axis=0) / breaks.sum()]
                                   if breaks.sum() else [])
    return out


# ---------------------------------------------------------------------------
# Snippet selection
# ---------------------------------------------------------------------------

def crc(text: str) -> float:
    return zlib.crc32(text.encode("utf-8")) / 2**32


def canonical_text(text: str) -> str:
    """Smallest spelling of a measure under the 16 rotations and mirrorings."""
    variants = []
    for mirrored in (False, True):
        base = simai._transform_text(text, "mirror-lr") if mirrored else text
        for k in range(8):
            variants.append(simai._transform_text(base, f"rotate:{k}"))
    return min(variants)


def measure_lines(text: str):
    """Lines of a snippet that contain at least one note."""
    return [line for line in text.split("\n") if re.sub(r"\{\d+\}|,", "", line)]


def select_snippets(cands):
    canon = set()
    modern, older = [], []
    for c in cands:
        (modern if c["version_index"] >= simai.MODERN_VERSION else older).append(c)
    return _select_snippets(modern, SNIPPET_CAP, canon) + _select_snippets(older, OLDER_SNIPPET_CAP, canon)


def _select_snippets(cands, cap, canon):
    cands.sort(key=lambda c: c["id"])
    by_key = defaultdict(list)
    for i, c in enumerate(cands):
        for tag in c["tags"]:
            by_key[(tag, c["band"])].append(i)
    totals = Counter()
    for (tag, _), idx in by_key.items():
        totals[tag] += len(idx)
    pools = {}
    for key, idx in by_key.items():
        if key[0] == "touch-hold":
            pools[key] = idx
            continue
        per_song = Counter()
        pool = []
        for i in sorted(idx, key=lambda i: crc(cands[i]["id"])):
            song = cands[i]["song_id"]
            if per_song[song] < 4:
                per_song[song] += 1
                pool.append(i)
            if len(pool) >= SNIPPET_POOL:
                break
        pools[key] = pool
    count = Counter()
    song_count = Counter()
    used = defaultdict(Counter)
    admitted: dict[int, None] = {}
    rejected: set[int] = set()
    weights = (("song_id", 3.0), ("start", 2.0), ("shapes", 2.0), ("rhythm", 2.0),
               ("designer", 1.0), ("bpm_bucket", 1.0), ("level", 1.0))
    order = sorted(totals, key=lambda t: (totals[t], t))
    phases = []
    if "touch-hold" in totals:
        phases.append((cap, ("touch-hold",)))
        order.remove("touch-hold")
    if cap > 12:
        phases.append((12, order))
    phases.append((cap, order))
    for goal, tags in phases:
        for tag in tags:
            for band in BANDS:
                key = (tag, band)
                while count[key] < goal:
                    best = None
                    best_score = -math.inf
                    for i in pools.get(key, ()):
                        if i in admitted or i in rejected:
                            continue
                        c = cands[i]
                        if any(count[(t, band)] >= cap
                               or song_count[(t, band, c["song_id"])] >= SONG_CAP for t in c["tags"]):
                            continue
                        score = sum(w / (1 + used[key][(f, c[f])]) for f, w in weights)
                        if tag == "touch-hold":
                            score += 2 * sum(sum(1 / (1 + used[key][(f, v)]) for v in values) / len(values)
                                             for f, values in c["touch_features"].items())
                        score += 1.0 * c["cover"].get(tag, 0.0) - c["notes"] / 60 - 0.2 * (len(c["tags"]) - 1)
                        score -= 1.0 * (c["max_divisor"] > 32)
                        score += 0.01 * crc("t" + c["id"])
                        if score > best_score:
                            best, best_score = i, score
                    if best is None:
                        break
                    c = cands[best]
                    keys = {canonical_text(line) for line in measure_lines(c["simai"])}
                    if keys & canon:
                        rejected.add(best)
                        continue
                    canon |= keys
                    admitted[best] = None
                    for t in c["tags"]:
                        tkey = (t, band)
                        count[tkey] += 1
                        song_count[(t, band, c["song_id"])] += 1
                        for f, _ in weights:
                            used[tkey][(f, c[f])] += 1
                    for f, values in c["touch_features"].items():
                        used[("touch-hold", band)].update((f, v) for v in values)
    return [cands[i] for i in admitted]


def write_snippets(path, chosen):
    chosen.sort(key=lambda c: (c["tags"][0], simai.level_number(c["level"]), c["group"],
                               c["song"], c["id"]))
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for n, c in enumerate(chosen, 1):
            record = {"id": f"p{n:04d}", "tags": c["tags"], "group": c["group"], "level": c["level"],
                      "bpm": c["bpm"], "song": c["song"], "designer": c["designer"],
                      "version": c["version"], "modern": c["version_index"] >= simai.MODERN_VERSION,
                      "simai": c["simai"]}
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------------------
# Markdown report
# ---------------------------------------------------------------------------

def md_table(headers, rows):
    lines = ["| " + " | ".join(map(str, headers)) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(map(str, r)) + " |" for r in rows]
    return "\n".join(lines)


def pct(x, d=1):
    return f"{100 * x:.{d}f}%"


def dict_row(d, keys, d_digits=1):
    return [pct(d.get(k, 0), d_digits) for k in keys]


def median_by(rows, group, level):
    sel = [r for r in rows if r["meta"]["group"] == group and r["meta"]["level"] == level]
    return ({name: float(np.median([r["metrics"][name] for r in sel])) for name in simai.METRIC_NAMES}
            if sel else {}), len(sel)


def profile_report(w, label, groups, remaster):
    quantiles = ("p10", "p50", "p90")
    w(f"## {label} p10 / p50 / p90 by level\n")
    for group in ("expert", "master"):
        levels = groups[group]
        if not levels:
            continue
        w(f"### {group.title()}\n")
        names = next(iter(levels.values()))["metrics"]
        w(md_table(["metric"] + [f"{k} (n={profile['n']})" for k, profile in levels.items()],
                   [[name] + ["/".join(f"{profile['metrics'][name][p]:.4g}" for p in quantiles)
                              for profile in levels.values()] for name in names]) + "\n")
    if remaster["n"]:
        w(f"### Re:Master (n={remaster['n']})\n")
        w(md_table(["metric", *quantiles], [[name] + [f"{bands[p]:.4g}" for p in quantiles]
                                           for name, bands in remaster["metrics"].items()]) + "\n")


def techniques_report(rows, w):
    w("## Modern techniques: share of charts containing at least one\n")
    table = []
    for group in GROUPS:
        by_level = defaultdict(list)
        for r in rows:
            if r["meta"]["group"] == group:
                breaks = r["placement"]["break_kinds"]
                by_level[r["meta"]["level"]].append((r["metrics"]["chains"] > 0, breaks["slide"] > 0,
                                                     breaks["hold"] > 0, r["ad_touch"]))
        populations = [("all levels", [entry for level in by_level.values() for entry in level])]
        populations.extend(sorted(by_level.items(), key=lambda p: simai.level_number(p[0])))
        for level, samples in populations:
            if samples:
                table.append([group, level, len(samples),
                              *(pct(sum(column) / len(samples)) for column in zip(*samples))])
    w(md_table(["group", "level", "charts", "chain", "BREAK slide", "BREAK hold", "A or D touch"], table) + "\n")


def touch_hold_report(rows, recent, touch_holds, w):
    w("## Touch holds since CiRCLE PLUS\n")
    stats = [r["touch_holds"] for r in recent]
    notes, zones, sensors, lengths, groups, together, during, after, distance, moments_by_kind = (
        merge(stats, key) for key in
        ("notes", "zones", "sensors", "lengths", "groups", "together", "during", "after", "distance", "moments"))
    moments = groups.total()
    old = sum(r["tags"].get("touch-hold", 0) for r in rows if r["meta"]["version_index"] < simai.RECENT_VERSION)
    w(f"{notes['off_center']} off-center notes in {moments} moments across "
      f"{sum('touch-hold' in r['tags'] for r in recent)} of {len(recent)} charts; "
      f"{notes['center']} center touch holds in the same charts. {old} off-center moments before CiRCLE PLUS.\n")
    table = []
    for group in GROUPS:
        subset = [r for r in recent if r["meta"]["group"] == group]
        used = sum("touch-hold" in r["tags"] for r in subset)
        quantiles = touch_holds.get(group, {})
        table.append([group, len(subset), used, *(quantiles.get(p, "-") for p in ("p10", "p50", "p90"))])
    w(md_table(["group", "recent charts", "with off-center", "p10 moments", "p50 moments", "p90 moments"], table) + "\n")
    if not moments:
        return
    w("Moment group sizes: " + ", ".join(f"{k}: {pct(v / moments)}" for k, v in sorted(groups.items())) + "\n")
    for title, counts in (("Zones (notes)", zones), ("Sensors (notes)", sensors),
                          ("Longest hold per moment (beats)", lengths)):
        w(title + ": " + ", ".join(f"{k} {pct(v)}" for k, v in sorted_shares(counts).items()) + "\n")
    w(f"On beat: {pct(notes['on_beat'] / notes['off_center'])} of off-center notes, "
      f"{pct(moments_by_kind['on_beat'] / moments)} of moments. "
      f"Firework: {pct(notes['firework'] / notes['off_center'])} of off-center notes, "
      f"{pct(moments_by_kind['firework'] / moments)} of moments.\n")
    w("Same-moment hits (categories can overlap): "
      + ", ".join(f"{k} {pct(v / moments)}" for k, v in together.most_common()) + "\n")
    w("Other hits strictly between each moment and its last release: "
      + ", ".join(f"{n}: {pct(count / moments)}" for n, count in sorted(during.items())) + "\n")
    if after:
        w(f"A hit at the last release: {after[0]} of {moments} moments ({pct(after[0] / moments)}). "
          f"Median wait to the next hit: {statistics.median(after.elements()) * 1000:.0f} ms "
          f"({after.total()} moments with a later hit).\n")
    if distance:
        w("Button hits during a single off-center hold, by distance from the sensor's numbered button "
          f"({distance.total()} hits): " + ", ".join(f"{d}: {n}" for d, n in sorted(distance.items())) + "\n")


def report(rows, profiles, model, before_tag, era):
    out = []
    w = out.append
    group_n = Counter(r["meta"]["group"] for r in rows)
    w(f"# Corpus tables: {era} (generated by mine_corpus.py)\n")
    w(f"Charts mined: {len(rows)} ({', '.join(f'{g} {group_n[g]}' for g in GROUPS)}). "
      f"Songs: {len({r['meta']['song_id'] for r in rows})}. Two held-out songs and Utage charts are excluded. "
      f"Parse errors in {sum(1 for r in rows if r['errors'])} charts.\n")
    w("Level numbers: `L` = L.3, `L+` = L.8. Percentages are shares of the listed notes or events.\n")

    w("## Reference medians\n")
    for group, level in (("master", "13"), ("expert", "10")):
        med, n = median_by(rows, group, level)
        if not n:
            continue
        w(f"{group.title()} {level} (n={n}): " + ", ".join(
            f"{k}={med[k]:.4g}" for k in ("notes", "nps", "peak2", "each_ratio", "slide_share", "breaks",
                                           "hold_share", "touch_share", "ex_share", "distinct_tags")) + "\n")

    cv = model["cv"]
    w("## Level model\n")
    w(f"Ridge regression, penalty {cv['penalty']}, {len(model['feature_names'])} features, "
      f"{cv['folds']}-fold cross-validation split by song, n={cv['n']}: "
      f"mean error {cv['mean_abs_error']}, within 1.0 {pct(cv['within_1'])}, within 0.5 {pct(cv['within_0_5'])}. "
      f"Predicting the overall mean level gives error {cv['baseline_mean_abs_error']}. "
      f"By group: " + ", ".join(f"{g} {cv['mean_abs_error_' + g]}" for g in GROUPS
                               if "mean_abs_error_" + g in cv) +
      f". In-sample error of the shipped fit {cv['in_sample_mean_abs_error']}.\n")
    w(f"Without `touch-hold` in `distinct_tags` (same folds): mean error {before_tag['mean_abs_error']}, "
      f"within 1.0 {pct(before_tag['within_1'])}, within 0.5 {pct(before_tag['within_0_5'])}.\n")

    w("## Chart counts per level\n")
    levels = sorted({(r['meta']['group'], r['meta']['level']) for r in rows},
                    key=lambda gl: (GROUPS.index(gl[0]), simai.level_number(gl[1])))
    w(md_table(["group", "level", "charts", "in profile"],
               [(g, l, sum(1 for r in rows if r['meta']['group'] == g and r['meta']['level'] == l),
                 "yes" if (g == "remaster" or l in profiles["groups"].get(g, {})) else "no (<5)")
                for g, l in levels]) + "\n")

    profile_report(w, "Metrics", profiles["groups"], profiles["remaster"])
    profile_report(w, "Habits", profiles["habits"], profiles["habits"]["remaster"])

    for group in GROUPS:
        p = profiles["placement"][group]
        w(f"## Placement: {group} ({p['charts']} charts)\n")
        w("**EACH pairs** (instants with exactly two tap/hold buttons; share): "
          + ", ".join(f"{k} {pct(v)}" for k, v in p["each_pairs"].items()) + "\n")
        w("**Movement between consecutive single button hits**, by spacing in beats "
          "(0.125 beat = 32nd, 1/6 = 24th, 0.25 = 16th, 1/3 = 12th, 0.5 = 8th, 1 = quarter); "
          "share by button distance 0-4:\n")
        w(md_table(["spacing", "n", "0", "1", "2", "3", "4"],
                   [[f"{Fraction(k)} ({float(Fraction(k)):.3g})", v["n"]] + dict_row(v["distance_share"], "01234")
                    for k, v in p["movement_by_spacing_beats"].items()]) + "\n")
        w("**Slide shapes** (share of slides; `chain` = 2+ segments): "
          + ", ".join(f"`{k}` {pct(v)}" for k, v in p["slide_shapes"].items()) + "\n")
        w("**Slide end offset** (end - start mod 8) per single-segment shape:\n")
        w(md_table(["shape"] + list("01234567"),
                   [[f"`{k}`"] + dict_row(v, "01234567", 0) for k, v in p["slide_end_offsets"].items()]) + "\n")
        w("**Slide travel time (beats)**: " + ", ".join(f"{k} {pct(v)}" for k, v in p["slide_travel_beats"].items()) + "\n")
        w("**Slide start button**: " + ", ".join(f"{k} {pct(v)}" for k, v in p["slide_start_button"].items()) + "\n")
        w("**Beat position** (on = integer beat, half, 16th = quarter-beat offset, 32nd, 24th, triplet):\n")
        cols = ["beat", "half", "16th", "32nd", "24th", "triplet", "other"]
        w(md_table(["note"] + cols, [[k] + dict_row(v, cols) for k, v in p["beat_position"].items()]) + "\n")
        w("**What sounds when a slide launches** (priority star, tap, hold, touch): "
          + ", ".join(f"{k} {pct(v)}" for k, v in p["slide_launch_content"].items())
          + ". Button distance between a launch-time hit and the slide's start button: "
          + ", ".join(f"{k}: {pct(v)}" for k, v in p["slide_launch_button_distance_to_slide_start"].items()) + "\n")
        w("**Hold length (beats)**: " + ", ".join(f"{k} {pct(v)}" for k, v in p["hold_beats"].items())
          + ". **Touch zone**: " + ", ".join(f"{k} {pct(v)}" for k, v in p["touch_zone"].items()) + "\n")
        w("**Note kinds**: " + ", ".join(f"{k} {pct(v)}" for k, v in p["note_kinds"].items())
          + ". **BREAK on**: " + ", ".join(f"{k} {pct(v)}" for k, v in p["break_kinds"].items()) + "\n")
        w("**Last note of the chart**: " + ", ".join(f"{k} {pct(v)}" for k, v in p["last_note"].items()) + "\n")
        w("**Measure reuse** (measures with 4+ notes versus any earlier measure; each measure counted once, "
          "first match in this order): " + ", ".join(f"{k} {pct(v)}" for k, v in p["measure_reuse"].items()) + "\n")
        w("**Density by tenth of the chart** (hits; mean of each chart's tenth divided by its own peak tenth): "
          + " ".join(f"{x:.2f}" for x in p["density_by_tenth_relative_to_chart_peak"])
          + "; same, divided by the highest tenth of the mean curve: "
          + " ".join(f"{x:.2f}" for x in p["density_by_tenth_relative_to_peak_tenth"]) + "\n")
        w("**Share of all BREAKs by tenth**: " + " ".join(pct(x, 0) for x in p["break_share_by_tenth"]) + "\n")
    return out


def tag_report(rows, w):
    tags = sorted({t for r in rows for t in r["tags"]})
    w("## Pattern tags in official charts\n")
    w("Share of charts containing the tag, by level (`.` = no charts or fewer than 5). Level medians are over "
      "charts that contain the tag. BPM range = p10-p90 of the tag's BPM across charts "
      "(each chart contributes the median BPM at its instances).\n")
    for group in ("expert", "master"):
        levels = sorted({r["meta"]["level"] for r in rows if r["meta"]["group"] == group},
                        key=simai.level_number)
        levels = [l for l in levels if sum(1 for r in rows if r["meta"]["group"] == group
                                           and r["meta"]["level"] == l) >= MIN_CHARTS]
        w(f"### {group.title()} (columns are levels)\n")
        table = []
        for tag in tags:
            line = [tag]
            for level in levels:
                sel = [r for r in rows if r["meta"]["group"] == group and r["meta"]["level"] == level]
                line.append(pct(sum(tag in r["tags"] for r in sel) / len(sel), 0))
            table.append(line)
        w(md_table(["tag"] + levels, table) + "\n")
    rem = [r for r in rows if r["meta"]["group"] == "remaster"]
    w("### Summary\n")
    table = []
    for tag in tags:
        with_tag = [r for r in rows if tag in r["tags"]]
        lv = [simai.level_number(r["meta"]["level"]) for r in with_tag]
        bpm = [r["tag_bpm"][tag] for r in with_tag]
        per_k = [1000 * r["tags"][tag] / r["metrics"]["notes"] for r in with_tag]
        by_group = {g: [simai.level_number(r["meta"]["level"]) for r in with_tag if r["meta"]["group"] == g]
                    for g in ("expert", "master")}
        table.append([tag, len(with_tag), pct(len(with_tag) / len(rows), 0),
                      f"{statistics.median(by_group['expert']):.1f}" if by_group["expert"] else "-",
                      f"{statistics.median(by_group['master']):.1f}" if by_group["master"] else "-",
                      pct(sum(tag in r["tags"] for r in rem) / len(rem), 0) if rem else "-",
                      f"{np.percentile(bpm, 10):.0f}-{np.percentile(bpm, 90):.0f}",
                      f"{statistics.median(per_k):.1f}",
                      f"{statistics.median(sorted(r['tags'][tag] for r in with_tag)):.0f}"])
    w(md_table(["tag", "charts", "share of all", "median level (expert)", "median level (master)",
                "re:master share", "BPM p10-p90", "instances per 1000 notes (median)",
                "instances per chart (median)"], table) + "\n")


def designer_report(rows, w, top=8):
    counts = Counter()
    collab = Counter()
    for r in rows:
        d = r["meta"]["designer"]
        if not d:
            continue
        (collab if is_collab(d) else counts)[d] += 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:top]
    w("## Designers\n")
    w("Names come from `&des_N` (falling back to `&des` when `&des_N` is missing); they are whitespace- and "
      "width-normalised only. Names that contain `&`, `vs`, `x` or `/` are collaborations and are listed "
      "separately, not credited to anyone. Close spellings (for example `Safata.Hz` and `サファ太`) are NOT merged.\n")
    w("Charts with no designer: {}. Collaboration charts: {} across {} credits.\n".format(
        sum(1 for r in rows if not r["meta"]["designer"]), sum(collab.values()), len(collab)))
    w("Collaboration credits: " + "; ".join(f"{k} ({v})" for k, v in sorted(collab.items())) + "\n")
    w("Most charts (non-collaboration): " + ", ".join(f"{k} {v}" for k, v in counts.most_common(20)) + "\n")
    ref_cache = {}

    def reference(group, level):
        key = (group, level)
        if key not in ref_cache:
            sel = [r for r in rows if r["meta"]["group"] == group and r["meta"]["level"] == level]
            ref_cache[key] = (
                {name: float(np.median([r["metrics"][name] for r in sel])) for name in simai.METRIC_NAMES},
                {tag: sum(tag in r["tags"] for r in sel) / len(sel)
                 for tag in {t for r in rows for t in r["tags"]}})
        return ref_cache[key]

    shown = ("notes", "nps", "peak2", "each_ratio", "hold_share", "slide_share", "touch_share",
             "ex_share", "breaks", "distinct_tags", "repeat_ratio", "slides_per_sec")
    stats_out = {}
    for name, n in ranked:
        mine = [r for r in rows if r["meta"]["designer"] == name]
        group_count = Counter(r["meta"]["group"] for r in mine)
        levels = sorted((simai.level_number(r["meta"]["level"]) for r in mine))
        refs = [reference(r["meta"]["group"], r["meta"]["level"]) for r in mine]
        w(f"### {name} ({n} charts: " + ", ".join(f"{g} {c}" for g, c in group_count.items())
          + f"; levels {levels[0]:.1f}-{levels[-1]:.1f}, median {statistics.median(levels):.1f})\n")
        trs = []
        for metric in shown:
            values = [r["metrics"][metric] for r in mine]
            ref_values = [ref[0][metric] for ref in refs]
            ratios = [v / rv for v, rv in zip(values, ref_values) if rv > 0]
            trs.append([metric, f"{np.median(values):.4g}", f"{np.median(ref_values):.4g}",
                        f"{np.median(ratios):.2f}" if ratios else "-"])
        w(md_table(["metric", "designer median", "same-level median", "median ratio"], trs) + "\n")
        tags = sorted({t for r in rows for t in r["tags"]})
        trs = []
        for tag in tags:
            observed = sum(tag in r["tags"] for r in mine) / n
            expected = float(np.mean([ref[1][tag] for ref in refs]))
            trs.append((tag, observed, expected))
        trs.sort(key=lambda x: (-(x[1] - x[2]), x[0]))
        w("Tag presence (share of this designer's charts versus the share at the same group and level): "
          + ", ".join(f"{t} {pct(o, 0)} vs {pct(e, 0)}" for t, o, e in trs if abs(o - e) >= 0.15) + "\n")
        sel_tags = [(t, o, e) for t, o, e in trs if o >= 0.3]
        w("Tags in 30%+ of their charts: " + ", ".join(f"{t} {pct(o, 0)}" for t, o, _ in
                                                        sorted(sel_tags, key=lambda x: -x[1])) + "\n")
        stats_out[name] = {"charts": n}
    return stats_out


def snippet_report(chosen, w):
    w("## Snippets in patterns.jsonl\n")
    counts = defaultdict(Counter)
    for c in chosen:
        for tag in c["tags"]:
            counts[tag][c["band"]] += 1
    w(f"{len(chosen)} snippets. Counts per tag and level band:\n")
    w(md_table(["tag"] + list(BANDS) + ["total"],
               [[tag] + [counts[tag][b] for b in BANDS] + [sum(counts[tag].values())]
                for tag in sorted(counts)]) + "\n")


# ---------------------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--exclude", action="append", default=[], metavar="NAME")
    parser.add_argument("--out", type=Path, default=simai.DATA_DIR)
    parser.add_argument("--workers", type=int, default=None)
    parser.add_argument("--era", choices=simai.ERAS, default=simai.DEFAULT_ERA,
                        help="era for the printed report; files always contain both eras")
    args = parser.parse_args(argv)
    root = args.corpus.resolve()
    files = sorted(root.rglob("maidata.txt"), key=lambda p: p.relative_to(root).as_posix())
    jobs = [(str(p), str(root), tuple(args.exclude)) for p in files]
    with ProcessPoolExecutor(args.workers) as pool:
        results = list(pool.map(analyze_file, jobs, chunksize=4))
    rows = [r for file_rows in results for r in file_rows]
    rows.sort(key=lambda r: (r["meta"]["path"], r["meta"]["diff"]))
    if not rows:
        print("mine_corpus: no charts found", file=sys.stderr)
        return 2

    modern_mask = np.array([r["meta"]["version_index"] >= simai.MODERN_VERSION for r in rows])
    modern = [r for r, keep in zip(rows, modern_mask) if keep]
    recent = [r for r in modern if r["meta"]["version_index"] >= simai.RECENT_VERSION]
    touch_holds = touch_hold_profiles(recent)
    model, errors = level_model(rows)
    before_tag, _ = level_model(rows, include_touch_hold=False)
    profiles = {"default_era": simai.DEFAULT_ERA, "eras": {
        "modern": era_block(modern, errors[modern_mask], touch_holds),
        "all": era_block(rows, errors, touch_holds),
    }, "level_model": model}
    chosen = select_snippets(c for r in rows for c in r["candidates"])

    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "profiles.json").open("w", encoding="utf-8", newline="\n") as f:
        json.dump(profiles, f, ensure_ascii=False, sort_keys=False, indent=1)
        f.write("\n")
    write_snippets(args.out / "patterns.jsonl", chosen)

    sys.stdout.reconfigure(encoding="utf-8")
    block = profiles["eras"][args.era]
    if args.era == simai.DEFAULT_ERA:
        rows = modern
    pooled = placement_of([r for r in rows if r["meta"]["group"] in ("master", "remaster")])
    lines = report(rows, block, model, before_tag["cv"], args.era)
    w = lines.append
    if args.era == simai.DEFAULT_ERA:
        techniques_report(rows, w)
    touch_hold_report(rows, recent, touch_holds, w)
    w("## Pooled Master + Re:Master placement (for comparison with the plan's oracles)\n")
    w("Movement by spacing: " + "; ".join(
        f"{Fraction(k)}: " + "/".join(f"{100 * v['distance_share'][str(d)]:.0f}" for d in range(5))
        for k, v in pooled["movement_by_spacing_beats"].items()) + "\n")
    w("EACH pairs: " + ", ".join(f"{k} {pct(v)}" for k, v in pooled["each_pairs"].items()) + "\n")
    w("Slide shapes: " + ", ".join(f"{k} {pct(v)}" for k, v in pooled["slide_shapes"].items()) + "\n")
    w("Launch content: " + ", ".join(f"{k} {pct(v)}" for k, v in pooled["slide_launch_content"].items()) + "\n")
    w("Beat position: " + "; ".join(f"{k}: " + ", ".join(f"{a} {pct(b, 0)}" for a, b in v.items())
                                    for k, v in pooled["beat_position"].items()) + "\n")
    w("Reuse: " + ", ".join(f"{k} {pct(v)}" for k, v in pooled["measure_reuse"].items()) + "\n")
    w("Density (per chart peak): " + " ".join(f"{x:.2f}" for x in pooled["density_by_tenth_relative_to_chart_peak"])
      + " | (peak tenth) " + " ".join(f"{x:.2f}" for x in pooled["density_by_tenth_relative_to_peak_tenth"])
      + " | notes (chart peak) " + " ".join(f"{x:.2f}" for x in pooled["density_by_tenth_all_notes_relative_to_chart_peak"])
      + " | BREAK share " + " ".join(pct(x, 0) for x in pooled["break_share_by_tenth"]) + "\n")
    w("Last note: " + ", ".join(f"{k} {pct(v)}" for k, v in pooled["last_note"].items()) + "\n")
    tag_report(rows, w)
    designer_report(rows, w)
    snippet_report([c for c in chosen if args.era == "all" or c["version_index"] >= simai.MODERN_VERSION], w)
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
