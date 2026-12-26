"""Read, write, transform and inspect maimai DX charts in simai notation."""

from __future__ import annotations

import argparse
import errno
import json
import math
import os
import random
import re
import stat
import sys
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from dataclasses import dataclass, field, replace
from fractions import Fraction
from functools import cache
from itertools import groupby
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_ERA = "modern"
ERAS = (DEFAULT_ERA, "all")
MODERN_VERSION = 20  # FESTiVAL
RECENT_VERSION = 27  # CiRCLE PLUS
EFFORT_NAMES = ("peak15", "longest_run", "run_share")
METRIC_NAMES = (
    "notes", "duration", "nps", "peak2", "peak8", "each_ratio", "hold_share",
    "slide_share", "touch_share", "ex_share", "breaks", "slides_per_sec", "chains",
    "slide_beats_median", "min_gap_p5", "jack_gap", "bound_gap_p5", "bound_rate",
    "repeat_ratio", "distinct_tags",
) + EFFORT_NAMES
# The effort metrics did not improve the level estimate on unseen songs, so it leaves them out.
FEATURE_NAMES = METRIC_NAMES[:-len(EFFORT_NAMES)] + (
    "log_nps", "log_peak8", "inv_bound_gap_p5", "inv_jack_gap")
BUTTON_KINDS = {"tap", "hold"}
TOUCH_KINDS = {"touch", "touchhold"}
HOLD_KINDS = {"hold", "touchhold"}
RUN_GAP = 0.12  # Seconds: 16ths from 125 BPM up, 8ths only from 250 BPM up.
RUN_HITS = 8  # Hits before a fast run counts as sustained.
LINKED_SLIDES = 3  # Separate slides, end to start, before they read as one line.
RUN_PAIR_GAP = 0.09  # Seconds: closer than this, official alternating runs rarely touch a pair.
EPS = 1e-7  # Seconds: distinguish genuine timing gaps from float accumulation.
ZERO = Fraction(0)
Segment = tuple[str, str, str | None, str]
DIFF_GROUPS = {4: "expert", 5: "master", 6: "remaster"}
HABIT_NAMES = (
    "mirror_pairs", "neighbor_pairs", "mirror_run", "short_lines", "ring_slides",
    "rests", "sparse_measures", "rhythm_reuse", "grouped_stars", "lone_breaks",
    "instants_per_sec", "touch_on_beat", "far_moves",
)
REACH_BANDS = ("<11", "11-12+", "13", "13+", "14+")
REACH_MS = (110, 135, 160, 190, 220, 260, 330, 450)
REACH_KINDS = ("tap-pair", "pair-pair")


@dataclass(frozen=True, slots=True)
class _LineSpan:
    line: int
    beat: Fraction
    sec: float
    beats: Fraction
    grid: bool
    tempo_change: bool


@dataclass(slots=True)
class Note:
    kind: str
    pos: str
    beat: Fraction
    sec: float
    bpm: float
    brk: bool = False
    ex: bool = False
    firework: bool = False
    star: bool = False
    dur_beats: Fraction = ZERO
    dur_sec: float = 0.0
    token: str = ""
    line: int = 0
    segs: list[Segment] = field(default_factory=list)
    launch_sec: float | None = None
    end_sec: float | None = None
    end: str | None = None
    # Spelling information needed to emit equivalent note and tempo syntax.
    _durations: tuple[str | None, ...] = ()
    _head_style: str = ""
    _part: int | None = None
    _tempo: tuple[tuple[Fraction, Fraction], ...] = ()


@dataclass(slots=True)
class Chart:
    notes: list[Note] = field(default_factory=list)
    errors: list[tuple[int, str, str]] = field(default_factory=list)
    end_marked: bool = False
    length_sec: float = 0.0
    length_beats: Fraction = ZERO
    tempo_changes: tuple[tuple[Fraction, Fraction], ...] = ()
    _parse_findings: list[Finding] = field(default_factory=list)
    _lines: list[_LineSpan] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Finding:
    code: str
    beat: Fraction
    sec: float
    token: str
    message: str
    line: int = 0


_FIELD = re.compile(r"^&([^=\s]+)=(.*)$")
_SPACE = re.compile(r"\s+")
_LEX = re.compile(r"\([^(),{}/`]*\)?|\{[^(){},/`]*\}?|[),/`}]|[^(){},/`]+")
_SPEED = re.compile(r"<(?:HS|SV)\*[+-]?(?:\d+(?:\.\d*)?|\.\d+)>")
_BUTTONS = "12345678"
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")
_HEAD = re.compile(r"([1-8]|[ABDE][1-8]|C[12]?)([bxhf$@?!]*)")
_SEG = re.compile(r"(pp|qq|[-^v<>pqszwV])([1-8]{1,2})([bx]*)(?:\[([^\[\]]*)\])?([bx]*)")
_HOLD = re.compile(r"(?:\[([^\[\]]*)\])?([bxhf$@?!]*)$")
_LEGAL = {
    "-": {2, 3, 4, 5, 6}, "^": {1, 2, 3, 5, 6, 7}, "v": {1, 2, 3, 5, 6, 7},
    "s": {4}, "z": {4}, "w": {4},
}
_V_LEGAL = {2: {4, 5, 6, 7}, 6: {1, 2, 3, 4}}
_MIRROR_SHAPE = {"p": "q", "q": "p", "pp": "qq", "qq": "pp", "s": "z", "z": "s"}
_UPPER = {"7", "8", "1", "2"}


def read_maidata(path: str | Path) -> dict[str, str]:
    """Read UTF-8 maidata fields, including multiline chart bodies."""
    fields: dict[str, str] = {}
    key = None
    lines: list[str] = []
    with Path(path).open(encoding="utf-8-sig") as f:
        for line in f:
            match = _FIELD.match(line)
            if match:
                if key is not None:
                    fields[key] = "".join(lines).strip()
                key, value = match.groups()
                lines = [value + "\n"]
            elif key is not None:
                lines.append(line)
    if key is not None:
        fields[key] = "".join(lines).strip()
    return fields


def _lex(text: str):
    starts = []
    parts = []
    offset = 0
    for line in text.splitlines():
        starts.append(offset)
        part = _SPACE.sub("", line.partition("||")[0]).lstrip("\ufeff")
        offset += len(part)
        parts.append(part)
    compact = "".join(parts)
    for match in _LEX.finditer(compact):
        token = match[0]
        line = bisect_right(starts, match.start())
        if token == "," or token in ("/", "`") or token[0] in "({":
            yield token, line
            continue
        # A speed declaration can precede a note or another declaration.
        start = 0
        while speed := _SPEED.match(token, start):
            yield speed[0], bisect_right(starts, match.start() + start)
            start = speed.end()
        if start < len(token):
            yield token[start:], bisect_right(starts, match.start() + start)


def _is_end(token: str) -> bool:
    return token[0] == "E" and (len(token) == 1 or token[1] not in _BUTTONS)


def _number(text: str, *, positive: bool = False) -> Fraction:
    if not _NUMBER.fullmatch(text):
        raise ValueError(f"expected a number, got {text!r}")
    number = Fraction(text)
    converted = float(number)
    if not math.isfinite(converted) or number < 0 or (positive and converted <= 0):
        raise ValueError("number must be finite and " + ("positive" if positive else "nonnegative"))
    return number


def _travel(body: str, beat_seconds: Fraction, *, seconds_ok: bool) -> Fraction:
    if ":" in body:
        divisor, count = body.split(":", 1)
        return 4 * _number(count) / _number(divisor, positive=True) * beat_seconds
    if seconds_ok:
        return _number(body)
    raise ValueError("expected a divisor:count duration")


def _duration(body: str, beat_seconds: Fraction, *, slide: bool) -> tuple[Fraction, Fraction]:
    """Return (explicit/default wait, travel), both in seconds."""
    if "##" in body:
        if not slide:
            raise ValueError("only slides can have a wait")
        wait_text, travel = body.split("##", 1)
        wait = _number(wait_text)
        if "#" in travel:
            bpm, length = travel.split("#", 1)
            return wait, _travel(length, 60 / _number(bpm, positive=True), seconds_ok=False)
        return wait, _travel(travel, beat_seconds, seconds_ok=True)
    if "#" in body:
        bpm, travel = body.split("#", 1)
        if bpm:
            unit = 60 / _number(bpm, positive=True)
            return unit, _travel(travel, unit, seconds_ok=True)
        if slide:
            raise ValueError("slides need a BPM or wait before seconds")
        return ZERO, _number(travel)
    return beat_seconds, _travel(body, beat_seconds, seconds_ok=False)


def _parse_note(token: str, line: int, beat: Fraction, sec: float, bpm: float,
                beat_seconds: Fraction, part: int) -> list[Note]:
    if len(token) > 1 and all(c in _BUTTONS for c in token):
        return [Note("tap", c, beat, sec, bpm, token=token, line=line, _part=part) for c in token]
    head = _HEAD.match(token)
    if not head:
        raise ValueError("expected a button or touch sensor")
    pos, mods = head.groups()
    touch = len(pos) > 1 or pos == "C"
    if pos.startswith("C"):
        pos = "C"
    tail = token[head.end():]
    if not tail or tail.startswith("["):
        hold = _HOLD.fullmatch(tail)
        if hold is None:
            raise ValueError("invalid hold duration or modifiers")
        duration, suffix = hold.groups()
        mods += suffix
        # Older converted charts sometimes omit h on a timed touch.
        sustained = "h" in mods or (touch and duration is not None)
        if duration is not None and not sustained:
            raise ValueError("a duration needs a hold or slide")
        if any(c in mods for c in "?!") or (touch and any(c in mods for c in "$@")):
            raise ValueError("invalid head modifier without a slide")
        length = _duration(duration, beat_seconds, slide=False)[1] if duration is not None else ZERO
        kind = ("touchhold" if sustained else "touch") if touch else ("hold" if sustained else "tap")
        style = "$$" if "$$" in mods else "$" if "$" in mods else "@" if "@" in mods else ""
        return [Note(kind, pos, beat, sec, bpm, "b" in mods, "x" in mods, "f" in mods,
                     "$" in mods and "@" not in mods, length / beat_seconds, float(length),
                     token, line, _durations=(duration,) if sustained else (),
                     _head_style=style, _part=part)]
    if touch:
        raise ValueError("invalid touch token")
    if "h" in mods or "f" in mods:
        raise ValueError("invalid slide head modifier")
    style = next((c for c in ("!", "?", "@", "$$", "$") if c in mods), "")
    notes = []
    if style not in ("?", "!"):
        notes.append(Note("tap", pos, beat, sec, bpm, "b" in mods, "x" in mods,
                          star=style != "@", token=token, line=line, _head_style=style, _part=part))
    for branch in tail.split("*"):
        end = pos
        segs: list[Segment] = []
        durations = []
        # Converted charts can mark a path on any segment or put a modifier
        # immediately after '*'. Normalize these to the end of the path.
        branch_shape = branch.lstrip("bx")
        flags = branch[:len(branch) - len(branch_shape)]
        branch = branch_shape
        i = 0
        while i < len(branch):
            seg = _SEG.match(branch, i)
            if not seg:
                raise ValueError("invalid slide segment")
            op, buttons, before, duration, after = seg.groups()
            if len(buttons) != (2 if op == "V" else 1):
                raise ValueError(f"wrong number of buttons for slide shape {op}")
            i = seg.end()
            flags += before + after
            segs.append((op, end, buttons[0] if op == "V" else None, buttons[-1]))
            end = buttons[-1]
            durations.append(duration)
        if not durations or durations[-1] is None or (
            any(d is None for d in durations) and any(d is not None for d in durations[:-1])
        ):
            raise ValueError("give a duration at the end of the slide or on every segment")
        length = ZERO
        wait = beat_seconds
        for j, duration in enumerate(d for d in durations if d is not None):
            segment_wait, travel = _duration(duration, beat_seconds, slide=True)
            if j == 0:
                wait = segment_wait
            length += travel
        launch = sec + float(wait)
        notes.append(Note("slide", pos, beat, sec, bpm, "b" in flags, "x" in flags,
                          dur_beats=length / beat_seconds, dur_sec=float(length), token=token,
                          line=line, segs=segs, launch_sec=launch, end_sec=launch + float(length),
                          end=end, _durations=tuple(durations), _head_style=style, _part=part))
    return notes


def parse_chart(text: str, default_bpm: float | None = None) -> Chart:
    """Read note events without applying playability rules. Bad tokens are localized."""
    chart = Chart()
    beat = ZERO
    sec = 0.0
    bpm = 0.0
    beat_seconds = None
    divisor = None
    fixed_seconds = None
    step = Fraction(1)
    step_sec = 0.0
    tempo = []
    part = 0
    line_number = 0
    line_beat = ZERO
    line_sec = 0.0
    line_grid = line_tempo = False

    def finish_line():
        if beat > line_beat:
            chart._lines.append(_LineSpan(line_number, line_beat, line_sec, beat - line_beat,
                                          line_grid, line_tempo))

    def error(code: str, token: str, line: int, message: str):
        chart.errors.append((line, token, message))
        chart._parse_findings.append(Finding(code, beat, sec, token, message, line))

    if default_bpm is not None:
        try:
            value = _number(str(default_bpm), positive=True)
            bpm, beat_seconds = float(value), 60 / value
            step_sec = float(beat_seconds)
            tempo.append((beat, value))
        except (ValueError, ArithmeticError):
            error("E01", str(default_bpm), 1, "invalid default BPM")
    for token, line in _lex(text):
        if line != line_number:
            finish_line()
            line_number, line_beat, line_sec = line, beat, sec
            line_grid = line_tempo = False
        if token in ("/", "`"):
            continue
        if token == "," or token[0] in "({" or _SPEED.fullmatch(token) or _is_end(token):
            if token == ",":
                beat += step
                sec += step_sec
                continue
            if token[0] == "E":
                chart.end_marked = True
                break
            if token[0] == "<":
                continue
            try:
                if token[0] == "(":
                    if not token.endswith(")"):
                        raise ValueError("unclosed BPM declaration")
                    value = _number(token[1:-1], positive=True)
                    if tempo and tempo[-1][1] != value:
                        line_tempo = True
                    bpm, beat_seconds = float(value), 60 / value
                    if tempo and tempo[-1][0] == beat:
                        tempo[-1] = (beat, value)
                    elif not tempo or tempo[-1][1] != value:
                        tempo.append((beat, value))
                else:
                    if not token.endswith("}"):
                        raise ValueError("unclosed divisor declaration")
                    if token.startswith("{#"):
                        fixed_seconds = _number(token[2:-1], positive=True)
                        divisor = None
                    else:
                        divisor = _number(token[1:-1], positive=True)
                        fixed_seconds = None
                        if beat == line_beat:
                            line_grid = True
                if beat_seconds is not None:
                    if fixed_seconds is not None:
                        step, step_sec = fixed_seconds / beat_seconds, float(fixed_seconds)
                    else:
                        step = 4 / divisor if divisor is not None else Fraction(1)
                        step_sec = float(step * beat_seconds)
            except (ValueError, ArithmeticError) as exc:
                error("E01", token, line, str(exc))
            continue
        if beat_seconds is None:
            error("E03", token, line, "set BPM before the first note (the initial divisor is 4)")
            continue
        try:
            chart.notes.extend(_parse_note(token, line, beat, sec, bpm, beat_seconds, part))
        except (ValueError, ArithmeticError) as exc:
            error("E01", token, line, str(exc))
        part += 1
    finish_line()
    clock = tuple(tempo)
    for note in chart.notes:
        note._tempo = clock
    chart.tempo_changes = clock
    chart.length_beats = beat
    chart.length_sec = max(sec, max((_note_end(n) for n in chart.notes), default=0.0))
    return chart


def _note_end(note: Note) -> float:
    return note.end_sec if note.end_sec is not None else note.sec + note.dur_sec


def _ratio_text(beats: Fraction) -> str:
    ratio = Fraction(beats) / 4
    return f"{ratio.denominator}:{ratio.numerator}"


def _number_text(n: Fraction | float) -> str:
    if not isinstance(n, Fraction):
        return str(n)
    if n.denominator == 1:
        return str(n.numerator)
    # Declaration numbers originate as finite decimals. Do not round a long one.
    whole, remainder = divmod(abs(n.numerator), n.denominator)
    digits = []
    while remainder:
        digit, remainder = divmod(remainder * 10, n.denominator)
        digits.append(str(digit))
    return ("-" if n < 0 else "") + f"{whole}." + "".join(digits)


def _slide_text(note: Note) -> str:
    brackets = note._durations or (None,) * (len(note.segs) - 1) + (_ratio_text(note.dur_beats),)
    return "".join(
        op + (turn or "") + end + (f"[{duration}]" if duration is not None else "")
        for (op, _, turn, end), duration in zip(note.segs, brackets)
    ) + ("b" if note.brk else "") + ("x" if note.ex else "")


def _note_text(note: Note) -> str:
    mods = ("b" if note.brk else "") + ("x" if note.ex else "") + ("f" if note.firework else "")
    if note.kind in HOLD_KINDS:
        duration = note._durations[0] if note._durations else _ratio_text(note.dur_beats)
        return note.pos + mods + "h" + (f"[{duration}]" if duration is not None else "")
    return note.pos + mods + (note._head_style or ("$" if note.star else ""))


def _parts(notes: list[Note]):
    """Yield independently spelled notes (including each shared star with its paths)."""
    for part, group in groupby(notes, key=lambda note: note._part):
        group_notes = list(group)
        if part is None:
            for note in group_notes:
                text = (note.pos + (note._head_style or "!") + _slide_text(note)
                        if note.kind == "slide" else _note_text(note))
                yield [note], text
            continue
        slides = [note for note in group_notes if note.kind == "slide"]
        if not slides:
            yield group_notes, "/".join(map(_note_text, group_notes))
            continue
        head = next((note for note in group_notes if note.kind != "slide"), None)
        prefix = (_note_text(head) if head is not None else
                  slides[0].pos + (slides[0]._head_style or "!"))
        if head is not None and head.star and not head._head_style:
            prefix = prefix.removesuffix("$")
        yield group_notes, prefix + "*".join(map(_slide_text, slides))


def _instants(notes):
    for beat, group in groupby(notes, key=lambda note: note.beat):
        yield beat, list(group)


def emit(notes: list[Note], measures: int | range, *, include_bpm: bool = True) -> str:
    """Emit whole measures from chronological notes, without an end mark.
    An int selects the first N; a consecutive 1-based range selects that span
    and starts it at time zero. Set include_bpm=False to inherit the initial BPM.
    """
    if isinstance(measures, int):
        measures = range(1, measures + 1)
    if not measures:
        return ""
    if measures.start < 1 or measures.step != 1:
        raise ValueError("select a consecutive 1-based measure range")
    lo, hi = 4 * (measures.start - 1), 4 * (measures.stop - 1)
    left = bisect_left(notes, lo, key=lambda n: n.beat)
    right = bisect_left(notes, hi, lo=left, key=lambda n: n.beat)
    by_beat = {beat: "/".join(_parts_text(group))
               for beat, group in _instants(notes[left:right])}
    all_changes = notes[0]._tempo if notes else ()
    if not all_changes:
        all_changes = tuple((n.beat, Fraction(str(n.bpm))) for n in notes)
    changes = {}
    if all_changes:
        first_change = max(0, bisect_right(all_changes, lo, key=lambda change: change[0]) - 1)
        previous = None
        for i in range(first_change, len(all_changes)):
            beat, bpm = all_changes[i]
            if beat >= hi:
                break
            if bpm != previous:
                changes[max(beat, lo)] = bpm
                previous = bpm
    if not include_bpm:
        changes.pop(lo, None)
    grid_points = defaultdict(set)
    for beat in by_beat.keys() | changes.keys():
        grid_points[int(beat // 4)].add(beat)
    lines = []
    for measure in measures:
        start = 4 * (measure - 1)
        divisor = math.lcm(*((Fraction(beat - start) / 4).denominator
                             for beat in grid_points[measure - 1]))
        if divisor > 96:
            raise ValueError(f"measure {measure} needs divisor {divisor} (maximum 96)")
        parts = []
        step = Fraction(4, divisor)
        beat = Fraction(start)
        for slot in range(divisor):
            if beat in changes:
                parts.append(f"({_number_text(changes[beat])})")
            if slot == 0:
                parts.append(f"{{{divisor}}}")
            parts.extend((by_beat.get(beat, ""), ","))
            beat += step
        lines.append("".join(parts))
    return "\n".join(lines)


def _transform_args(op: str) -> tuple[str, int]:
    if op in ("mirror-lr", "mirror-ud"):
        return op, 0
    if op == "rot180":
        return "rotate", 4
    if op.startswith("rotate:"):
        return "rotate", int(op.partition(":")[2]) % 8
    raise ValueError(f"unknown transform {op!r}")


def _wrap(n: int) -> str:
    return str((n - 1) % 8 + 1)


def _transform_pos(pos: str, mode: str, k: int) -> str:
    if pos == "C":
        return pos
    prefix, n = pos[:-1], int(pos[-1])
    boundary = prefix in ("D", "E")
    if mode == "mirror-lr":
        n = (10 if boundary else 9) - n
    elif mode == "mirror-ud":
        n = (6 if boundary else 5) - n
    else:
        n += k
    return prefix + _wrap(n)


def _transform_seg(seg: Segment, mode: str, k: int) -> Segment:
    shape, start, turn, end = seg
    new_start = _transform_pos(start, mode, k)
    mirrored = mode != "rotate"
    if shape in "><":
        clockwise = (shape == ">") == (start in _UPPER)
        clockwise ^= mirrored
        shape = ">" if clockwise == (new_start in _UPPER) else "<"
    elif mirrored:
        shape = _MIRROR_SHAPE.get(shape, shape)
    return (shape, new_start, _transform_pos(turn, mode, k) if turn else None,
            _transform_pos(end, mode, k))


def _rewrite_token(token: str, mode: str, k: int) -> str:
    if all(c in _BUTTONS for c in token):
        return "".join(_transform_pos(c, mode, k) for c in token)
    head = _HEAD.match(token)
    pos, mods = head.groups()
    mapped = pos if pos.startswith("C") else _transform_pos(pos, mode, k)
    tail = token[head.end():]
    if not tail or tail.startswith("["):
        return mapped + mods + tail
    branches = []
    for branch in tail.split("*"):
        i = len(branch) - len(branch.lstrip("bx"))
        parts = [branch[:i]]
        start = pos
        while i < len(branch):
            seg = _SEG.match(branch, i)
            op, buttons, *_ = seg.groups()
            turn = buttons[0] if op == "V" else None
            end = buttons[-1]
            new_op, _, new_turn, new_end = _transform_seg((op, start, turn, end), mode, k)
            parts.extend((new_op, new_turn or "", new_end, branch[seg.end(2):seg.end()]))
            start, i = end, seg.end()
        branches.append("".join(parts))
    return mapped + mods + "*".join(branches)


def transform(notes: list[Note], op: str) -> list[Note]:
    """Return notes at the same times with their positions and paths transformed."""
    mode, k = _transform_args(op)
    result = []
    tokens = {}
    for note in notes:
        segs = [_transform_seg(seg, mode, k) for seg in note.segs] if note.segs else note.segs
        if note.token not in tokens:
            tokens[note.token] = _rewrite_token(note.token, mode, k)
        result.append(replace(note, pos=_transform_pos(note.pos, mode, k), segs=segs,
                              end=segs[-1][3] if segs else None, token=tokens[note.token]))
    return result


def _slide_problem(note: Note) -> str | None:
    if len(note.segs) > 1 and any(op == "w" for op, *_ in note.segs):
        return "wifi cannot be part of a chain"
    for shape, start, turn, end in note.segs:
        offset = (int(end) - int(start)) % 8
        if shape == "V":
            if turn is None or offset not in _V_LEGAL.get((int(turn) - int(start)) % 8, ()):
                return f"illegal end or turn for {start}V{turn or ''}{end}"
        elif shape in _LEGAL and offset not in _LEGAL[shape]:
            return f"illegal end for {start}{shape}{end}"
    return None


def _activity(notes: list[Note]):
    """Return (start, end, position) intervals; None denotes a button hold."""
    for note in notes:
        if note.kind in HOLD_KINDS and note.dur_sec > 2 * EPS:
            yield note.sec, _note_end(note), note.pos if note.kind == "touchhold" else None
        elif note.kind == "slide" and note.end_sec - note.launch_sec > 2 * EPS:
            yield note.launch_sec, note.end_sec, note.pos


def _touch_sensor(pos: str | None) -> bool:
    return pos is not None and pos not in _BUTTONS


def _bound_activity(notes: list[Note]):
    """Keep a hand bound across overlapping holds on neighboring sensors."""
    pending = []
    for start, end, pos in _activity(notes):
        if not _touch_sensor(pos):
            yield start, end
            continue
        pending.append((start, end, _position(pos)))
    # Future holds need only be compared with sensors still held when they start.
    active = []
    bounds = []
    for start, end, point in pending:
        active = [(tail, anchor, group) for tail, anchor, group in active if tail > start + EPS]
        groups = set()
        for _, anchor, group in active:
            if _neighbors(point, anchor):
                while isinstance(bounds[group], int):
                    group = bounds[group]
                groups.add(group)
        if groups:
            group = min(groups)
            end_of_group = max(end, *(bounds[g][1] for g in groups))
            for g in groups - {group}:
                bounds[g] = group
            bounds[group] = bounds[group][0], end_of_group
        else:
            group = len(bounds)
            bounds.append((start, end))
        active.append((end, point, group))
    yield from (span for span in bounds if not isinstance(span, int))


def _fan_violations(notes: list[Note], fans: list[Note]):
    """Report fan slides that overlap a button hit or conflicting hand interval."""
    buttons = [n.sec for n in notes if n.kind in BUTTON_KINDS]
    by_start = defaultdict(list)
    for start, end, pos in sorted(_activity(notes), key=lambda interval: interval[0]):
        by_start[pos].append((start, end))
    index = {}
    for pos, intervals in by_start.items():
        starts = []
        ends = []
        latest = -math.inf
        for start, end in intervals:
            starts.append(start)
            latest = max(latest, end)
            ends.append(latest)
        index[pos] = starts, ends
    for fan in fans:
        launch, end = fan.launch_sec + EPS, fan.end_sec - EPS
        if launch >= end:
            continue
        i = bisect_right(buttons, launch)
        if i < len(buttons) and buttons[i] < end:
            yield fan
            continue
        for pos, (starts, ends) in index.items():
            j = bisect_left(starts, end) - 1
            if pos != fan.pos and j >= 0 and ends[j] > launch:
                yield fan
                break


def _hand_loads(notes: list[Note], events):
    starts = sorted(_activity(notes), key=lambda interval: interval[0])
    ends = sorted(starts, key=lambda interval: interval[1])
    slides: Counter[str] = Counter()
    sensors: Counter[str] = Counter()
    holds = i = j = 0
    for sec, group in events:
        while i < len(starts) and starts[i][0] < sec - EPS:
            pos = starts[i][2]
            if pos is None:
                holds += 1
            else:
                (sensors if _touch_sensor(pos) else slides)[pos] += 1
            i += 1
        while j < len(ends) and ends[j][1] <= sec + EPS:
            pos = ends[j][2]
            if pos is None:
                holds -= 1
            else:
                active = sensors if _touch_sensor(pos) else slides
                active[pos] -= 1
                if not active[pos]:
                    del active[pos]
            j += 1
        touch_load = 0
        if sensors or any(n.kind == "touchhold" for n in group):
            points = set(map(_position, sensors))
            points.update(_position(n.pos) for n in group if n.kind == "touchhold")
            touch_load = _touch_groups(points)
            touch_load += any(n.kind == "touch" and not _near_touch_hold(n.pos, points)
                              for n in group)
        else:
            touch_load = any(n.kind == "touch" for n in group)
        yield holds + len(slides) + sum(n.kind in BUTTON_KINDS for n in group) + touch_load


def _hit_groups(notes: list[Note]):
    return list(_instants(n for n in notes if n.kind != "slide"))


def _bound_gaps(notes: list[Note], secs: list[float]) -> list[float]:
    intervals = sorted(_bound_activity(notes))
    end = -math.inf
    i = 0
    gaps = []
    for prev, sec in zip(secs, secs[1:]):
        while i < len(intervals) and intervals[i][0] < prev - EPS:
            end = max(end, intervals[i][1])
            i += 1
        if end > sec + EPS:
            gaps.append(sec - prev)
    return gaps


def _grid_runs(items, minimum: int, max_step, predicate=lambda item: True):
    """Yield half-open spans of equally spaced, consecutive eligible instants."""
    start = 0
    step = None
    for i, item in enumerate(items):
        if not predicate(item):
            if i - start >= minimum:
                yield start, i
            start, step = i + 1, None
        elif i > start:
            gap = item[0] - items[i - 1][0]
            if gap <= 0 or gap > max_step or (step is not None and gap != step):
                if i - start >= minimum:
                    yield start, i
                start = i if gap <= 0 or gap > max_step else i - 1
                step = None if start == i else gap
            else:
                step = gap
    if len(items) - start >= minimum:
        yield start, len(items)


def _runs(things, stride: int, match):
    """Split a lane on a broken relation; adjacent runs share stride-1 items."""
    start = 0
    for i in range(stride, len(things)):
        if not match(things, i):
            yield start, i
            start = i - stride + 1
    yield start, len(things)


def detect_patterns(chart: Chart, *, activity_notes: list[Note] | None = None
                    ) -> list[tuple[str, Fraction, Fraction]]:
    """Find chart patterns as (tag, first beat, last beat), inclusive."""
    notes = chart.notes
    hits = _hit_groups(notes)
    tags = set()

    def add(tag, items, lo, hi):
        tags.add((tag, items[lo][0], items[hi - 1][0]))

    for lo, hi in _grid_runs(hits, 3, Fraction(1, 2), lambda x: (
            len(x[1]) == 1 and x[1][0].kind == "tap" and not x[1][0].star)):
        items = hits[lo:hi]
        pos = [int(group[0].pos) for _, group in items]
        gap = items[1][0] - items[0][0]
        covered = [0] * (len(pos) + 1)

        def tap_tag(tag, a, b, minimum):
            if b - a >= minimum:
                add(tag, items, a, b)
                covered[a] += 1
                covered[b] -= 1

        for a, b in _runs(pos, 1, lambda p, i: p[i] == p[i - 1]):
            tap_tag("jack", a, b, 3)
        if gap <= Fraction(34, 100):
            for a, b in _runs(pos, 2, lambda p, i: p[i] == p[i - 2] != p[i - 1]):
                tap_tag("trill", a, b, 4)
            for direction in (1, 7):
                for a, b in _runs(pos, 1, lambda p, i: (p[i] - p[i - 1]) % 8 == direction):
                    tap_tag("sweep", a, b, 4)
        for parity in (0, 1):
            pairs = list(zip(pos[parity::2], pos[parity + 1::2]))
            a = 0
            for i, (left, right) in enumerate(pairs):
                if left != right:
                    tap_tag("doubles", 2 * a + parity, 2 * i + parity, 6)
                    a = i + 1
                elif i > a and left == pairs[i - 1][0]:
                    tap_tag("doubles", 2 * a + parity, 2 * i + parity, 6)
                    a = i
            tap_tag("doubles", 2 * a + parity, 2 * len(pairs) + parity, 6)

            axis = pos[parity::2]
            for a, b in _runs(axis, 1, lambda p, i: p[i] == p[i - 1]):
                # The unfixed lane can lead or trail the fixed lane by one hit.
                x, y = max(0, 2 * a + parity - 1), min(len(pos), 2 * b + parity)
                if y - x >= 6 and len(set(pos[x + ((x % 2) == parity):y:2])) >= 2:
                    tap_tag("axis-trill", x, y, 6)
        if gap <= Fraction(1, 4):
            active = start = 0
            for i, change in enumerate(covered):
                active += change
                if active or i == len(pos):
                    if i - start >= 8:
                        add("stream", items, start, i)
                    start = i + 1

    def kinds(group, types):
        return any(note.kind in types for note in group)

    for tag, minimum, max_step, predicate in (
        ("each-run", 4, Fraction(1, 2), lambda x: len(x[1]) >= 2),
        ("touch-run", 4, Fraction(1, 2), lambda x: kinds(x[1], TOUCH_KINDS)),
        ("break-run", 3, 1, lambda x: any(n.brk for n in x[1])),
    ):
        items = list(_instants(notes)) if tag == "break-run" else hits
        for a, b in _grid_runs(items, minimum, max_step, predicate):
            add(tag, items, a, b)

    for a, b in _grid_runs(hits, 6, Fraction(1, 2), lambda x: (
            kinds(x[1], BUTTON_KINDS) != kinds(x[1], TOUCH_KINDS))):
        items = hits[a:b]
        button_lane = [kinds(group, BUTTON_KINDS) for _, group in items]
        for x, y in _runs(button_lane, 1, lambda lane, i: lane[i] != lane[i - 1]):
            if y - x >= 6:
                add("tap-touch", items, x, y)

    stars = []
    button_hits = {}
    for beat, group in _instants(notes):
        if any(n.kind in BUTTON_KINDS for n in group):
            button_hits[beat] = group[0].sec
        if any(n.kind == "touchhold" and n.pos != "C" for n in group):
            tags.add(("touch-hold", beat, beat))
        slides = [n for n in group if n.kind == "slide"]
        starts = {n.pos for n in group if n.kind == "tap" and n.star}
        if starts:
            stars.append((beat, starts, {n.end for n in slides if n.pos in starts}))
        by_start = defaultdict(set)
        branches = Counter()
        for n in slides:
            by_start[n.pos].add(tuple(n.segs))
            branches[(n.pos, n._part)] += 1
            if len(n.segs) > 1:
                tags.add(("chain", beat, beat))
            if n.segs[0][0] == "w":
                tags.add(("wifi", beat, beat))
            if n.dur_beats <= Fraction(1, 4):
                tags.add(("fast-slide", beat, beat))
            if n.dur_beats >= 3:
                tags.add(("slow-slide", beat, beat))
        if any(pos in starts and count >= 2 for (pos, _), count in branches.items()):
            tags.add(("same-head", beat, beat))
        # Twin slides must launch together as well as start on the same instant.
        if len(by_start) >= 2:
            by_launch = defaultdict(list)
            for n in slides:
                by_launch[round(n.launch_sec, 7)].append(n)
            for simultaneous in by_launch.values():
                by_start.clear()
                for n in simultaneous:
                    by_start[n.pos].add(tuple(n.segs))
                if len(by_start) < 2:
                    continue
                tags.add(("twin-slide", beat, beat))
                for tag, mode, k in (("twin-mirror", "mirror-lr", 0),
                                     ("twin-mirror", "mirror-ud", 0),
                                     ("twin-rot180", "rotate", 4)):
                    if any(_transform_pos(pos, mode, k) != pos and any(
                        tuple(_transform_seg(seg, mode, k) for seg in path)
                        in by_start.get(_transform_pos(pos, mode, k), ())
                        for path in paths
                    ) for pos, paths in by_start.items()):
                        tags.add((tag, beat, beat))

    for a, b in _runs(stars, 1, lambda s, i: s[i][0] - s[i - 1][0] == 1):
        length = b - a
        if length < 4:
            continue
        half = sum(stars[i][0] + Fraction(1, 2) in button_hits for i in range(a, b))
        links = sum(bool(stars[i - 1][2] & stars[i][1]) for i in range(a + 1, b))
        if half * 10 >= 7 * length:
            add("umiyuri", stars, a, b)
        if links * 10 > 7 * (length - 1):
            add("one-stroke", stars, a, b)
        if half * 10 < 7 * length and links * 10 <= 7 * (length - 1):
            add("star-stream", stars, a, b)

    beats = list(button_hits)
    secs = list(button_hits.values())
    for start, end in _bound_activity(notes if activity_notes is None else activity_notes):
        a, b = bisect_right(secs, start + EPS), bisect_left(secs, end - EPS)
        if b - a >= 4:
            tags.add(("bound-hand", beats[a], beats[b - 1]))
    return sorted(tags, key=lambda x: (x[1], x[2], x[0]))


def linked_slides(chart: Chart) -> list[list[Note]]:
    """Phrases of LINKED_SLIDES or more separate slides, each starting on the end button of the last.

    The next star comes between the launch of a slide and one beat after its end.
    """
    slides = [n for n in chart.notes if n.kind == "slide"]
    following = {}
    taken = set()
    for i, slide in enumerate(slides):
        for j in range(i + 1, len(slides)):
            if slides[j].sec > slide.end_sec + 60 / slide.bpm + EPS:
                break
            if slides[j].pos == slide.end and slides[j].sec >= slide.launch_sec - EPS and j not in taken:
                following[i] = j
                taken.add(j)
                break
    phrases = []
    for i in range(len(slides)):
        if i in taken:
            continue
        phrase = [i]
        while phrase[-1] in following:
            phrase.append(following[phrase[-1]])
        if len(phrase) >= LINKED_SLIDES:
            phrases.append([slides[k] for k in phrase])
    return phrases


def percentile(values, p: float):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(p * len(ordered)))]


def _peak(groups, seconds: int) -> float:
    counts = 0
    peak = left = 0
    for right, (sec, size) in enumerate(groups):
        counts += size
        while sec - groups[left][0] > seconds + EPS:
            counts -= groups[left][1]
            left += 1
        peak = max(peak, counts)
    return peak / seconds


def _fast_runs(secs: list[float]) -> list[tuple[int, int]]:
    """(first index, hits) of each run of instants that follow one another within RUN_GAP."""
    runs = []
    start = 0
    for i in range(1, len(secs) + 1):
        if i == len(secs) or secs[i] - secs[i - 1] > RUN_GAP + EPS:
            if i - start > 1:
                runs.append((start, i - start))
            start = i
    return runs


def _repeat_ratio(notes: list[Note]) -> float:
    seen = set()
    repeats = total = 0
    for measure, items in groupby(notes, key=lambda n: n.beat // 4):
        group = list(items)
        if len(group) < 4:
            continue
        total += 1
        # Compare note events, not spellings (e.g. 18 versus 1/8).
        key = tuple(
            (beat - 4 * measure, tuple(sorted(
                (n.kind, n.pos, n.brk, n.ex, n.firework, n.star, n.dur_beats,
                 n._head_style if n._head_style in ("?", "!", "$$") else "",
                 tuple(n.segs), round((n.launch_sec - n.sec) * n.bpm / 60, 8)
                 if n.launch_sec is not None else 0)
                for n in notes_at_beat
            )))
            for beat, notes_at_beat in _instants(group)
        )
        if key in seen:
            repeats += 1
        else:
            seen.add(key)
    return repeats / total if total else 0.0


def _parts_text(group: list[Note]):
    for _, text in _parts(group):
        yield text


def chart_metrics(chart: Chart, *, tags=None, activity_notes: list[Note] | None = None
                  ) -> dict[str, int | float]:
    notes = chart.notes
    hits = _hit_groups(notes)
    groups = [(group[0].sec, len(group)) for _, group in hits]
    secs = [time for time, _ in groups]
    duration = secs[-1] - secs[0] if len(secs) > 1 else 0.0
    gaps = [b - a for a, b in zip(secs, secs[1:])]
    jack = math.inf
    last = {}
    button_secs = []
    for _, group in hits:
        buttons = [n.pos for n in group if n.kind in BUTTON_KINDS]
        if buttons:
            sec = group[0].sec
            button_secs.append(sec)
            for pos in buttons:
                if pos in last:
                    jack = min(jack, sec - last[pos])
                last[pos] = sec
    bound = _bound_gaps(notes if activity_notes is None else activity_notes, button_secs)
    runs = [count for _, count in _fast_runs(secs)]
    counts = Counter(n.kind for n in notes)
    slides = [n for n in notes if n.kind == "slide"]
    count = len(notes)
    return dict(zip(METRIC_NAMES, (
        count, duration, count / duration if duration else 0.0,
        _peak(groups, 2), _peak(groups, 8),
        sum(size >= 2 for _, size in groups) / len(groups) if groups else 0.0,
        counts["hold"] / count if count else 0.0,
        counts["slide"] / count if count else 0.0,
        (counts["touch"] + counts["touchhold"]) / count if count else 0.0,
        sum(n.ex for n in notes) / count if count else 0.0,
        sum(n.brk for n in notes), len(slides) / duration if duration else 0.0,
        sum(len(n.segs) >= 2 for n in slides),
        float(percentile([n.dur_beats for n in slides], .5)) if slides else 0.0,
        percentile(gaps, .05) if gaps else 0.0, jack if last and math.isfinite(jack) else 9.0,
        percentile(bound, .05) if bound else 1.0,
        sum(g < 1 - EPS for g in bound) / duration if duration else 0.0,
        _repeat_ratio(notes), len({tag for tag, _, _ in (
            detect_patterns(chart, activity_notes=activity_notes) if tags is None else tags
        )}),
        _peak([(sec, 1) for sec in secs], 15), max(runs, default=0),
        sum(run for run in runs if run >= RUN_HITS) / len(secs) if secs else 0.0,
    )))


def chart_habits(chart: Chart, *, reach: dict | None = None, diff: int = 5,
                 level: str | float | None = None, transitions=None,
                 measures: range | None = None) -> dict[str, int | float]:
    """Compare arrangement habits without using them to estimate level."""
    hits_by_measure = defaultdict(set)
    breaks = Counter()
    pairs = mirrors = neighbors = mirror_run = current_run = 0
    slides = short_lines = ring_slides = rests = grouped_stars = stars = 0
    last_hit = None
    last_star = None
    star_had_neighbor = False
    first_sec = last_sec = None
    hit_instants = touch_instants = on_beat = 0

    for beat, group in _instants(chart.notes):
        measure, onset = divmod(beat, 4)
        buttons = set()
        hit = star = touch = False
        for n in group:
            if n.brk:
                breaks[measure] += 1
            if n.kind == "slide":
                slides += 1
                if len(n.segs) == 1:
                    shape, start, _, end = n.segs[0]
                    short_lines += shape == "-" and (int(end) - int(start)) % 8 in (2, 6)
                    ring_slides += shape in ("<", ">")
            else:
                hit = True
                star |= n.star
                if n.kind in BUTTON_KINDS:
                    buttons.add(int(n.pos))
                elif n.kind in TOUCH_KINDS:
                    touch = True
        if touch:
            touch_instants += 1
            on_beat += beat.denominator == 1
        if hit:
            hit_instants += 1
            last_sec = group[0].sec
            if first_sec is None:
                first_sec = last_sec
            hits_by_measure[measure].add(onset)
            if last_hit is not None and beat - last_hit >= 2:
                rests += 1
            last_hit = beat
        if star:
            stars += 1
            has_previous = last_star is not None and beat - last_star <= 4
            if has_previous:
                grouped_stars += 1 + (not star_had_neighbor)
            last_star = beat
            star_had_neighbor = has_previous
        if len(buttons) == 2:
            pairs += 1
            left, right = sorted(buttons)
            mirror = left + right == 9
            mirrors += mirror
            neighbors += bool(left % 2 and right - left == 1)
            current_run = current_run + 1 if mirror else 0
            mirror_run = max(mirror_run, current_run)

    measure_count = max(hits_by_measure) - min(hits_by_measure) + 1 if hits_by_measure else 0
    sparse = measure_count - sum(len(onsets) > 2 for onsets in hits_by_measure.values())
    seen = set()
    reuse = rhythm_measures = 0
    for onsets in hits_by_measure.values():
        if len(onsets) >= 3:
            rhythm_measures += 1
            key = frozenset(onsets)
            if key in seen:
                reuse += 1
            seen.add(key)
    duration = last_sec - first_sec if hit_instants > 1 else 0.0
    habits = {
        "mirror_pairs": mirrors / pairs if pairs else 0.0,
        "neighbor_pairs": neighbors / pairs if pairs else 0.0,
        "mirror_run": mirror_run,
        "short_lines": short_lines / slides if slides else 0.0,
        "ring_slides": ring_slides / slides if slides else 0.0,
        "rests": rests,
        "sparse_measures": sparse / measure_count if measure_count else 0.0,
        "rhythm_reuse": reuse / rhythm_measures if rhythm_measures else 0.0,
        "grouped_stars": grouped_stars / stars if stars else 0.0,
        "lone_breaks": sum(count == 1 for count in breaks.values()) / breaks.total() if breaks else 0.0,
        "instants_per_sec": hit_instants / duration if duration else 0.0,
    }
    if touch_instants >= 5:
        habits["touch_on_beat"] = on_beat / touch_instants
    if reach:
        limits = reach_limits(reach["habit"], diff, level)
        primary = reach_transitions(chart) if transitions is None else transitions
        if measures is not None:
            lo, hi = _measure_bounds(measures)
            primary = (move for move in primary if lo <= move.target.beat < hi)
        total = far = 0
        for move in primary:
            total += 1
            far += _reach_is_far(move, limits)
        habits["far_moves"] = far / total if total else 0.0
    return habits


def level_features(metrics: dict, feature_names=FEATURE_NAMES) -> tuple[float, ...]:
    """Model inputs in feature_names order, prior to standardization."""
    derived = {
        "log_nps": math.log(max(metrics["nps"], 1e-9)),
        "log_peak8": math.log(max(metrics["peak8"], 1e-9)),
        "inv_bound_gap_p5": 1 / max(.05, metrics["bound_gap_p5"]),
        "inv_jack_gap": 1 / max(.05, metrics["jack_gap"]),
    }
    return tuple(derived[name] if name in derived else metrics[name] for name in feature_names)


def load_profiles(era: str = DEFAULT_ERA) -> dict | None:
    """Load the selected era; fill missing levels from all versions."""
    try:
        with (DATA_DIR / "profiles.json").open(encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return None
    eras = data["eras"]
    block = eras[era]
    view = {key: block[key] for key in ("groups", "remaster", "placement", "habits", "touch_holds")}
    view.update(era=era, level_model=data["level_model"] | {"bias": block["bias"]})
    view.update({key: block.get(key, {}) for key in ("reach", "touch_timing", "linked_slides")})
    if era != "all":
        for key in ("groups", "habits"):
            selected, complete = block[key], eras["all"][key]
            view[key] = selected.copy()
            for group in ("expert", "master"):
                levels = selected[group]
                fallback = {level: profile | {"era": "all"} for level, profile in complete[group].items()
                            if level not in levels}
                view[key][group] = levels | fallback
        if not block["remaster"]["n"]:
            view["remaster"] = eras["all"]["remaster"] | {"era": "all"}
            view["habits"]["remaster"] = eras["all"]["habits"]["remaster"] | {"era": "all"}
    return view


def estimate_level(metrics: dict, *, profiles: dict | None = None) -> float | None:
    if profiles is None:
        profiles = load_profiles()
    if not profiles or not (model := profiles.get("level_model")):
        return None
    x = level_features(metrics, model["feature_names"])
    return model["intercept"] + sum(
        (value - mean) / deviation * weight
        for value, mean, deviation, weight in zip(
            x, model["means"], model["deviations"], model["weights"], strict=True
        )
    )


def level_bias(profiles: dict | None, diff: int, level: str | float) -> float:
    """Typical estimation error for official charts of this level (0 if unknown)."""
    levels = ((profiles or {}).get("level_model", {}).get("bias", {})
              .get(DIFF_GROUPS.get(diff), {}))
    entry = _closest_profile(levels, level)
    return entry["error"] if entry else 0.0


def level_number(level: str | float) -> float:
    if isinstance(level, str) and re.fullmatch(r"[0-9]+\+?", level):
        return int(level.rstrip("+")) + (.8 if level.endswith("+") else .3)
    result = float(level)
    if not math.isfinite(result):
        raise ValueError("level must be finite")
    return result


def _closest_profile(levels: dict, level: str | float | None) -> dict | None:
    if not levels or level is None:
        return None
    value = level_number(level)
    return levels[min(levels, key=lambda key: (abs(level_number(key) - value), level_number(key)))]


def get_profile(profiles: dict | None, diff: int, level: str | float) -> dict | None:
    if not profiles:
        return None
    if diff == 6:
        profile = profiles.get("remaster")
        return profile if profile and profile["n"] else None
    return _closest_profile(profiles["groups"].get(DIFF_GROUPS.get(diff), {}), level)


def level_band(level: str | float) -> str:
    value = level_number(level)
    return REACH_BANDS[bisect_right((11, 13, 13.5, 14), value)]


def _habit_profile(profiles: dict | None, diff: int, level: str | float | None) -> dict | None:
    group = (profiles or {}).get("habits", {}).get(DIFF_GROUPS.get(diff), {})
    return group if diff == 6 else _closest_profile(group, level)


@dataclass(frozen=True, slots=True)
class ReachMove:
    kind: str
    source: Note
    target: Note
    before: str
    after: str
    distance: int
    ms: float


def _button_gap(a: int, b: int) -> int:
    return min(abs(a - b), 8 - abs(a - b))


def reach_transitions(chart: Chart):
    """Yield how far a hand goes into each pair, read locally like a player does.

    Pair to pair: the easier way to share the buttons, then the longer of the two
    moves. Tap to pair: the hand that has just tapped, with the other hand coming
    from its own last button. Holds, slides and touches do not change the reading.
    """
    previous: tuple[Note, ...] = ()
    recent: list[tuple[float, tuple[int, ...]]] = []
    for _, group in _instants(n for n in chart.notes if n.kind in BUTTON_KINDS):
        buttons = tuple({n.pos: n for n in group}.values())
        sec = buttons[0].sec
        after = tuple(sorted(int(n.pos) for n in buttons))
        if len(after) == 2 and len(previous) in (1, 2):
            c, d = after
            before = recent[-1][1]
            gap = sec - recent[-1][0]
            if len(before) == 2:
                a, b = before
                distance = min(max(_button_gap(a, c), _button_gap(b, d)),
                               max(_button_gap(a, d), _button_gap(b, c)))
            else:
                a, = before
                other = next(((time, spare[-1]) for time, pressed in reversed(recent[:-1])
                              if sec - time <= 1 and (spare := [p for p in pressed if p != a])), None)

                def pace(tapped, waiting):
                    reach = _button_gap(a, tapped)
                    rest = _button_gap(other[1], waiting) / (sec - other[0]) if other else 0
                    return max(reach / gap, rest), reach

                distance = min(pace(c, d), pace(d, c))[1]
            yield ReachMove(REACH_KINDS[len(before) - 1], previous[0], buttons[0],
                            "/".join(n.pos for n in previous), "/".join(n.pos for n in buttons),
                            distance, 1000 * gap)
        previous = buttons
        recent = [entry for entry in recent if sec - entry[0] <= 1] + [(sec, after)]


def reach_bucket(ms: float) -> int:
    return bisect_right(REACH_MS, round(ms, 4))


def reach_limits(reach: dict, diff: int, level: str | float | None) -> dict:
    group = reach.get(DIFF_GROUPS.get(diff), {})
    tables = group.get("levels", {}).get(level_band(level)) if level is not None else None
    return tables or group.get("pooled", {})


def _reach_is_far(move: ReachMove, limits: dict) -> bool:
    distances = limits.get(move.kind, ())
    index = reach_bucket(move.ms)
    return index < len(distances) and move.distance >= distances[index]


def _reach_findings(chart: Chart, reach: dict, diff: int, level: str | float | None):
    limits = reach_limits(reach["warning"], diff, level)
    if not limits:
        return
    for move in reach_transitions(chart):
        if _reach_is_far(move, limits):
            n = move.target
            yield Finding("W12", n.beat, n.sec, move.after,
                          f"{_measure_beat(move.source.beat)} {move.before} → "
                          f"{_measure_beat(n.beat)} {move.after}: a hand goes "
                          f"{move.distance} buttons in {move.ms:.0f} ms", n.line)


def _run_pair_findings(chart: Chart) -> list[Finding]:
    """Pairs that touch a fast alternating run: one hand has to hit twice in a row.

    A sweep that glides into its half of the pair is fine, and so is a neighbor
    pair that the other hand can take with one palm.
    """
    groups = [group for _, group in _hit_groups(chart.notes)]
    findings = []

    def single(group):
        return int(group[0].pos) if len(group) == 1 and group[0].kind in BUTTON_KINDS else None

    for i, pair in enumerate(groups):
        if len(pair) != 2 or any(n.kind not in BUTTON_KINDS for n in pair):
            continue
        buttons = [int(n.pos) for n in pair]
        for step, text in ((-1, "right after"), (1, "right before")):
            if not 0 <= i + 2 * step < len(groups):
                continue
            near, far = groups[i + step], groups[i + 2 * step]
            a, b = single(near), single(far)
            gap = abs(pair[0].sec - near[0].sec)
            if (a is None or b is None or gap >= RUN_PAIR_GAP - EPS
                    or abs(near[0].sec - far[0].sec) >= RUN_PAIR_GAP - EPS):
                continue
            distances = [_button_gap(a, button) for button in buttons]
            sweep = _button_gap(a, b) == 1 and any(
                distance == 1 and _button_gap(b, button) == 2 for distance, button in zip(distances, buttons))
            if sweep and 0 <= i + 3 * step < len(groups):
                # 1,8,1,8 into 7 is a trill, although its last two notes point there.
                before = groups[i + 3 * step]
                sweep = abs(before[0].sec - far[0].sec) >= RUN_PAIR_GAP - EPS or single(before) != a
            palm = _button_gap(*buttons) == 1 and min(distances) >= 2
            if not sweep and not palm:
                findings.append(Finding("W15", pair[0].beat, pair[0].sec, "/".join(n.token for n in pair),
                                        f"pair {text} a fast run: the hand that takes {a} must hit again "
                                        f"within {gap * 1000:.0f} ms"))
    return findings


def touch_timing(chart: Chart):
    """Return touch instant counts and offbeat sites grouped by rhythm."""
    touch = [group[0] for _, group in _instants(n for n in chart.notes if n.kind in TOUCH_KINDS)]
    sites = defaultdict(list)
    start = 0
    half = Fraction(1, 2)
    for stop in range(1, len(touch) + 1):
        if stop < len(touch) and touch[stop].beat - touch[stop - 1].beat <= half:
            continue
        a, b = touch[start], touch[stop - 1]
        if a.beat.denominator != 1 and b.beat.denominator != 1:
            if stop - start == 1:
                kind = "isolated_half" if a.beat.denominator == 2 else "isolated_other"
            else:
                kind = "run_crossing" if a.beat // 1 != b.beat // 1 else "run_within"
            sites[kind].append((a, b))
        start = stop
    return len(touch), sum(n.beat.denominator == 1 for n in touch), sites


def _touch_findings(chart: Chart, profiles: dict, diff: int, level: str | float | None,
                    *, summarize: bool):
    group = profiles.get("touch_timing", {}).get(DIFF_GROUPS.get(diff), {})
    habit = _habit_profile(profiles, diff, level)
    share_bands = (habit or {}).get("metrics", {}).get("touch_on_beat")
    if not group and not share_bands:
        return
    total, on_beat, sites = touch_timing(chart)
    limits = ((group.get("levels", {}).get(level_band(level)) if level is not None else None)
              or group.get("pooled", {}))
    for kind, spans in sites.items():
        if kind not in limits:
            continue
        expected = limits[kind]
        allowance = int(max(expected["count"], expected["share"] * total) + EPS)
        excess = len(spans) - allowance
        if excess <= 0:
            continue
        # Spend the official allowance on recurring cues first, rather than
        # flagging every repetition as soon as a chart crosses the limit.
        phases = Counter((a.beat % 4, b.beat % 4) for a, b in spans)
        unusual = sorted(spans, key=lambda span: phases[span[0].beat % 4, span[1].beat % 4])
        for a, b in unusual[:excess]:
            message = ("isolated touch off the beat" if a is b else
                       f"touch run through {_measure_beat(b.beat)} neither starts nor ends on the beat")
            yield Finding("W13", a.beat, a.sec, a.token, message, a.line)
    if summarize and total >= 5 and share_bands and on_beat / total < share_bands["p10"] - EPS:
        yield Finding("W13", chart.length_beats, chart.length_sec, "-",
                      f"{on_beat}/{total} touch instants on the beat ({on_beat / total:.0%}); "
                      f"official p10 is {share_bands['p10']:.0%}")


def _measure_bounds(measures: range) -> tuple[int, int]:
    return 4 * (measures.start - 1), 4 * (measures.stop - 1)


def _bad_line(chart: Chart) -> Finding | None:
    # Only diagnose the measure-per-line convention, not the general simai
    # grammar. Establish it from independently gridded whole-measure lines.
    lines = chart._lines
    whole = [span.grid and not span.tempo_change and span.beats % 4 == 0 for span in lines]
    if len(lines) < 3 or sum(whole) * 4 < 3 * (len(lines) - 1):
        return None
    first_split = next((i for i, span in enumerate(lines) if span.beats % 4), len(lines))
    if not 0 < first_split < len(lines) - 1:
        return None  # A pickup or a partial closing line need not fill a measure.
    span = lines[first_split]
    before, after = lines[first_split - 1], lines[first_split + 1]
    drift = span.beats - before.beats
    # Adjacent irregular lines or a tempo transition can be intentional meter.
    if (not span.grid or span.tempo_change or not whole[first_split - 1]
            or not whole[first_split + 1] or after.beats != before.beats or abs(drift) > 1):
        return None
    offset = abs(drift)
    return Finding("W11", span.beat, span.sec, "-",
                   f"chart line {span.line} is {offset} beat{'s' if offset != 1 else ''} "
                   f"{'over' if drift > 0 else 'short of'} a measure boundary", span.line)


def _split_lines(chart: Chart) -> list[Finding]:
    """Every line that does not fill whole 4/4 measures.

    Only the line that carries the end mark may stop early. An unfinished chart
    has no end mark, so its last line is checked too.
    """
    findings = []
    for span in chart._lines[:-1] if chart.end_marked else chart._lines:
        extra = span.beats % 4
        if extra:
            findings.append(Finding(
                "W11", span.beat, span.sec, "-",
                f"chart line {span.line} has {_number_text(span.beats)} beats: "
                f"{_number_text(extra)} too many or {_number_text(4 - extra)} too few", span.line))
    return findings


def check_chart(chart: Chart, *, first: float = 0, diff: int = 5,
                level: str | float | None = None, profiles: dict | None = None,
                measures: range | None = None, strict_lines: bool = False,
                habit_level: str | float | None = None) -> list[Finding]:
    """Return parser and playability findings, including warnings."""
    findings = list(chart._parse_findings)
    notes = chart.notes
    tail_by_position = defaultdict(list)
    latest_hold = {}
    fans = []
    instants = list(_instants(notes))
    loads = _hand_loads(notes, ((group[0].sec, group) for _, group in instants))

    def add(code, message, note=None):
        findings.append(Finding(code, note.beat if note else chart.length_beats,
                                note.sec if note else chart.length_sec,
                                note.token if note else "-", message, note.line if note else 0))

    for note in notes:
        if note.kind != "slide":
            continue
        if problem := _slide_problem(note):
            add("E02", problem, note)
        tail_by_position[note.end].append(note.end_sec)
        if note.segs[0][0] == "w":
            fans.append(note)
        if abs(note.launch_sec - note.sec - 60 / note.bpm) > 0.002:  # charts write waits rounded to 0.1 ms
            add("W03", "slide wait is not one beat", note)
    for tails in tail_by_position.values():
        tails.sort()

    for (_, group), load in zip(instants, loads):
        buttons = [n for n in group if n.kind in BUTTON_KINDS]
        used = set()
        for note in buttons:
            if note.pos in used:
                add("E04", f"button {note.pos} is hit twice at this instant", note)
            if latest_hold.get(note.pos, -math.inf) >= note.sec - EPS:
                add("E06", f"button {note.pos} is hit before or at the end of a hold", note)
            used.add(note.pos)
            tails = tail_by_position.get(note.pos)
            if tails:
                index = bisect_left(tails, note.sec - .1 - EPS)
                if index < len(tails) and tails[index] <= note.sec + .1 + EPS:
                    add("E07", f"button {note.pos} is hit within 100 ms of a slide end", note)
        for note in buttons:
            if note.kind == "hold":
                latest_hold[note.pos] = max(_note_end(note), latest_hold.get(note.pos, -math.inf))
        if len(used) >= 3:
            add("E05", f"{len(used)} tap/hold buttons start together", group[0])
        if load >= 3:
            add("E08" if load >= 4 else "W02", f"hand load is {load}", group[0])

    if fans:
        for fan in _fan_violations(notes, fans):
            add("W10", "button hit, active hold, or another slide travelling during a fan (`w`) slide", fan)
    if strict_lines:
        findings.extend(_split_lines(chart))
    elif (line_finding := _bad_line(chart)) is not None:
        findings.append(line_finding)
    if measures is None and not chart.end_marked:
        add("W01", "missing E end mark")
    if notes and first + notes[0].sec < 1 - EPS:
        add("W06", "first note is less than 1 second after the audio starts", notes[0])
    if measures is None and not any(n.brk and not n.ex for n in notes):
        add("W07", "no BREAK without EX")
    findings.extend(_run_pair_findings(chart))
    if profiles is None and level is not None:
        profiles = load_profiles()
    if profiles:
        comparison_level = habit_level if habit_level is not None else level
        if reach := profiles.get("reach"):
            findings.extend(_reach_findings(chart, reach, diff, comparison_level))
        findings.extend(_touch_findings(chart, profiles, diff, comparison_level, summarize=measures is None))
    if level is not None and measures is None:
        profile = get_profile(profiles, diff, level)
        if profiles:
            metrics = chart_metrics(chart)
            if profile:
                for key, quantile, code, below in (
                    ("bound_gap_p5", "p5", "W04", True),
                    ("jack_gap", "p5", "W05", True),
                    ("repeat_ratio", "p95", "W09", False),
                ):
                    target = profile["metrics"][key][quantile]
                    value = metrics[key]
                    if (value < target - EPS) if below else (value > target + EPS):
                        add(code, f"{key} {value:.4g} is {'below' if below else 'above'} {quantile} {target:.4g}")
                low = [f"{key} {metrics[key]:.3g} < {profile['metrics'][key]['p10']:.3g}" for key in EFFORT_NAMES
                       if metrics[key] < profile["metrics"][key]["p10"] - EPS]
                if len(low) >= 2:
                    add("W14", f"too flat for {level}, whatever the average says: {', '.join(low)} "
                               "(p10 of official charts)")
            estimated = estimate_level(metrics, profiles=profiles)
            if estimated is not None:
                estimated -= level_bias(profiles, diff, level)
                if abs(estimated - level_number(level)) > 1 + EPS:
                    add("W08", f"estimated level {estimated:.2f} (corrected) differs from "
                               f"{level} ({level_number(level)}) by more than 1.0")
    if measures is not None:
        lo, hi = _measure_bounds(measures)
        findings = [f for f in findings if lo <= f.beat < hi]
    return sorted(findings, key=lambda f: (f.beat, f.code))


def _measure_beat(beat: Fraction) -> str:
    measure = int(beat // 4) + 1
    local = beat % 4 + 1
    integer = int(local)
    return f"{measure}.{integer}" + (f"+{local - integer}" if local != integer else "")


class _ChartClock:
    def __init__(self, chart: Chart):
        self.points = [(0.0, ZERO, Fraction(120))]
        for beat, bpm in chart.tempo_changes:
            sec, prev_beat, prev_bpm = self.points[-1]
            self.points.append((sec + float((beat - prev_beat) * 60 / prev_bpm), beat, bpm))
        self._secs = [point[0] for point in self.points]
        self._beats = [point[1] for point in self.points]

    def beat(self, sec: float) -> Fraction:
        start_sec, beat, bpm = self.points[bisect_right(self._secs, sec + EPS) - 1]
        passed = Fraction((sec - start_sec) * float(bpm) / 60)
        # Times are rounded, so prefer a position that can be written over a near miss.
        written = passed.limit_denominator(384)
        return beat + (written if abs(written - passed) < 1e-5 else passed.limit_denominator(1_000_000))

    def seconds(self, beat: Fraction) -> float:
        start_sec, start_beat, bpm = self.points[bisect_right(self._beats, beat) - 1]
        return start_sec + float((beat - start_beat) * 60 / bpm)


def _slide_families(notes: list[Note]):
    groups = defaultdict(list)
    for i, note in enumerate(notes):
        if note.kind == "slide":
            key = note._part if note._part is not None else -i - 1
            groups[(note.beat, key, note.pos)].append(note)
    return groups.values()


def _slide_event_loads(families):
    """Count hands tracing at a launch or release, including both endpoints."""
    starts = defaultdict(list)
    ends = defaultdict(list)
    for group in families:
        two = len(group) > 1 or group[0].segs[0][0] == "w"
        for note in group:
            family = id(group)
            starts[round(note.launch_sec, 7)].append((family, 2 if two else 1))
            ends[round(note.end_sec, 7)].append(family)
    active = Counter()
    loads = {}
    load = 0
    sizes = {}
    for sec in sorted(starts.keys() | ends.keys()):
        for family, size in starts[sec]:
            if not active[family]:
                sizes[family] = size
                load += size
            active[family] += 1
        loads[sec] = load
        for family in ends[sec]:
            active[family] -= 1
            if not active[family]:
                load -= sizes.pop(family)
                del active[family]
    return loads


def _show(chart: Chart, measures: range):
    lo, hi = _measure_bounds(measures)
    clock = _ChartClock(chart)
    events = [(group[0].sec, beat, group, "/".join(_parts_text(group)))
              for beat, group in _instants(chart.notes) if lo <= beat < hi]
    slide_loads = _slide_event_loads(_slide_families(chart.notes))
    for note in chart.notes:
        if note.kind == "slide":
            for sec, label in ((note.launch_sec, "launch"), (note.end_sec, "end")):
                beat = clock.beat(sec)
                if lo <= beat < hi:
                    events.append((sec, beat, [], f"{note.pos}→{note.end} {label}: {note.token}"))
    events.sort(key=lambda event: (round(event[0], 7), not event[2]))
    loads = _hand_loads(chart.notes, ((sec, group) for sec, _, group, _ in events))
    for (sec, beat, group, text), load in zip(events, loads):
        label = f"hand load {load}" if group else f"hands on slides {slide_loads[round(sec, 7)]}"
        print(f"{_measure_beat(beat)} {sec:.4f} {text} {label}")


# Geometry is in adjacent-button chord lengths ("button gaps"), not cabinet cm.
_HAND_RADII = {"": 1.0, "A": .97, "B": .50, "D": 1.0, "E": .72}
_GAP = 2 * math.sin(math.pi / 8)
_HAND_IDLE = 1.0   # A free hand can reset to its home after a second without work.
_HAND_HIT_WINDOW = .04  # A same-instant release/reach is not infinitely fast.
_HAND_HOMES = (-1., 1.)  # Negative x is left (5–8); positive x is right (1–4).
_HAND_CROSSING_COST = .75
_TOUCH_REACH = .88
_TOUCH_WINDOW = .065


def _ring(index: float, radius: float = 1.0) -> complex:
    angle = index * math.pi / 4
    return radius / _GAP * complex(math.sin(angle), math.cos(angle))


@cache
def _position(pos: str) -> complex:
    if pos == "C":
        return 0j
    row = pos[:-1]
    return _ring(int(pos[-1]) - (1 if row in ("D", "E") else .5), _HAND_RADII[row])


def _neighbors(a: complex, b: complex) -> bool:
    return abs(a - b) <= _TOUCH_REACH


def _near_touch_hold(pos: str, points: set[complex]) -> bool:
    point = _position(pos)
    return any(_neighbors(point, anchor) for anchor in points)


def _touch_groups(points: set[complex]) -> int:
    """Count connected components without mutating the caller's sensor set."""
    if len(points) <= 1:
        return len(points)
    pending = points.copy()
    groups = 0
    while pending:
        groups += 1
        reached = [pending.pop()]
        for anchor in reached:
            close = [point for point in pending if _neighbors(point, anchor)]
            reached.extend(close)
            pending.difference_update(close)
    return groups


def _slide_path(note: Note) -> tuple[complex, ...]:
    points = [_position(note.pos)]
    for shape, start, turn, end in note.segs:
        offset = (int(end) - int(start)) % 8
        if shape in "<>^":
            cw = (offset < 4 if shape == "^" else (shape == ">") == (start in _UPPER))
            count = (offset or 8) if cw else ((8 - offset) or 8)
            points.extend(_ring(int(start) - .5 + i * (1 if cw else -1))
                          for i in range(1, count))
        if turn:
            points.append(_position(turn))
        elif shape == "v":
            points.append(0j)
        points.append(_position(end))
    return tuple(points)


@dataclass(eq=False, slots=True)
class _Contact:
    sec: float
    ready: float
    path: tuple[complex, ...]
    label: str
    button: str | None = None
    sensors: tuple[tuple[complex, float], ...] = ()

    def brush(self, sec: float) -> tuple[complex, ...]:
        if len(self.path) == 1 or self.ready <= self.sec:
            return self.path[:1]
        count = len(self.path) - 1
        rate = count / (self.ready - self.sec)
        lo = min(count, max(0., (sec - _TOUCH_WINDOW - self.sec) * rate))
        hi = min(count, max(0., (sec + _TOUCH_WINDOW - self.sec) * rate))

        def at(i):
            part = min(count - 1, int(i))
            return self.path[part] + (i - part) * (self.path[part + 1] - self.path[part])

        return (at(lo), *self.path[math.ceil(lo):int(hi) + 1], at(hi))


@dataclass(frozen=True, slots=True)
class HandMove:
    sec: float
    hand: str
    source: str
    target: str
    distance: float
    seconds: float
    speed: float


@dataclass(frozen=True, slots=True)
class _HandFrame:
    sec: float
    left: str
    right: str
    moves: tuple[HandMove, ...] = ()
    unassigned: str = ""


@dataclass(slots=True)
class _HandRoute:
    effort: float
    forced: float
    frame: _HandFrame | None = None
    previous: _HandRoute | None = None


@dataclass(slots=True)
class HandPlan:
    frames: list[_HandFrame]
    forced_speed: float | None

    @property
    def moves(self):
        return [move for frame in self.frames for move in frame.moves]


def _hand_events(notes: list[Note]):
    events = defaultdict(lambda: ([], []))
    slide_jobs = defaultdict(list)
    for family in _slide_families(notes):
        for note in family:
            count = 2 if note.segs[0][0] == "w" else 1
            path = _slide_path(note)
            label = f"{note.pos}{_slide_text(note)} (launch →{note.end})"
            for _ in range(count):
                job = _Contact(note.launch_sec, note.end_sec, path, label, note.pos)
                slide_jobs[round(note.launch_sec, 7)].append(job)
    for note in notes:
        if note.kind == "slide":
            continue
        key = round(note.sec, 7)
        required, touches = events[key]
        if note.kind in TOUCH_KINDS:
            touches.append(note)
        elif note.kind in BUTTON_KINDS and not note.dur_sec and (launch := next(
                (job for job in slide_jobs.get(key, ()) if job.button == note.pos), None)):
            launch.label = f"{_note_text(note)} + {launch.label}"
        else:
            required.append(_Contact(note.sec, _note_end(note), (_position(note.pos),),
                                     _note_text(note), note.pos if note.kind in BUTTON_KINDS else None))
    for sec, slides in slide_jobs.items():
        events[sec][0].extend(slides)
    return sorted(events.items())


def _touch_splits(points: tuple[complex, ...]):
    """Enumerate small splits exactly; use geometric splits for touch spreads."""
    n = len(points)
    if n <= 5:
        return range(1 << n)
    # A hand covers a neighborhood, so try the separations induced by
    # assigning each touch to the nearer of two observed positions.
    splits = {0, (1 << n) - 1}
    for i, left in enumerate(points):
        for right in points[i + 1:]:
            mask = sum(1 << bit for bit, p in enumerate(points) if abs(p - left) <= abs(p - right))
            splits.add(mask)
            splits.add(((1 << n) - 1) ^ mask)
    return sorted(splits)


def _touch_reachable(positions: tuple[complex, ...], brush: tuple[complex, ...]) -> bool:
    """Allow a cluster of neighboring touches to be brushed as a group."""
    if not positions:
        return True
    reached = [p for p in positions if any(_neighbors(p, x) for x in brush)]
    if len(reached) == len(positions):
        return True
    if len(positions) < 3 or not reached:
        return False
    # For a spread, use adjacency rather than asking one fingertip to cover
    # every sensor from one point. This is a route estimate, not a timing check.
    pending = [p for p in positions if p not in reached]
    for anchor in reached:
        keep = []
        for pos in pending:
            if _neighbors(pos, anchor):
                reached.append(pos)
            else:
                keep.append(pos)
        if not keep:
            return True
        pending = keep
    return False


def _hand_options(sec: float, required: list[_Contact], touches: list[Note]):
    if len(required) > 2:
        return
    points = tuple(_position(n.pos) for n in touches)
    clusters = {0: ((), None)}
    all_touches = (1 << len(touches)) - 1

    def cluster(mask):
        if mask not in clusters:
            bits = [i for i in range(len(touches)) if mask & (1 << i)]
            group = tuple(points[i] for i in bits)
            label = "/".join(_note_text(touches[i]) for i in bits)
            sensors = tuple((points[i], end) for i in bits if touches[i].kind == "touchhold"
                            and (end := _note_end(touches[i])) > sec + EPS)
            ready = max((end for _, end in sensors), default=sec)
            anchors = {point for point, _ in sensors} if sensors else group
            center = sum(anchors) / len(anchors)
            clusters[mask] = (group, _Contact(sec, ready, (center,), label, sensors=sensors))
        return clusters[mask]

    primary = tuple(required) + (None,) * (2 - len(required))
    arrangements = (primary, primary[::-1]) if required else (primary,)
    if len(required) == 2 and all(job.button and job.ready <= sec + EPS for job in required):
        a, b = required
        if (int(a.button) - int(b.button)) % 8 in (1, 7):  # one hand can press neighbor taps
            both = _Contact(sec, sec, ((a.path[0] + b.path[0]) / 2,), f"{a.label}/{b.label}")
            arrangements += ((both, None), (None, both))
    for split in _touch_splits(points):
        left, right = cluster(split), cluster(all_touches ^ split)
        for requirements in arrangements:
            option = []
            for job, (positions, touch_job) in zip(requirements, (left, right)):
                if job is not None and positions and (
                        touch_job.sensors or not _touch_reachable(positions, job.brush(sec))):
                    break
                option.append((job, positions, touch_job))
            else:
                yield tuple(option)


def _hand_transition(previous: _Contact | None, option, sec: float, side: int):
    job, touches, touch_job = option
    if previous is not None and previous.ready > sec + EPS:
        if job is not None:
            return None
        if not touches:
            if previous.sensors and _touch_groups(
                    {point for point, end in previous.sensors if end > sec + EPS}) > 1:
                return None
            return previous, "", 0., 0., None
        if previous.sensors:
            active = tuple((point, end) for point, end in previous.sensors if end > sec + EPS)
            added = touch_job.sensors
            points = {point for point, _ in (*active, *added)}
            if _touch_groups(points) != 1 or any(
                    not any(_neighbors(touch, point) for point in points) for touch in touches):
                return None
            if added:
                previous = _Contact(sec, max(previous.ready, touch_job.ready),
                                    (sum(points) / len(points),), touch_job.label,
                                    sensors=active + added)
        elif touch_job.sensors or not _touch_reachable(touches, previous.brush(sec)):
            return None
        return previous, touch_job.label, 0., 0., None
    if job is None:
        if touch_job is None:
            return previous, "", 0., 0., None
        job = touch_job
        if job.sensors:
            points = {point for point, _ in job.sensors}
            if _touch_groups(points) != 1 or any(
                    not any(_neighbors(touch, point) for point in points) for touch in touches):
                return None
        elif not _touch_reachable(touches, job.path):
            return None
        touch_job = None
    label = job.label + (f" + {touch_job.label}" if touch_job else "")
    destination = job.path[0]
    home = _HAND_HOMES[side]
    effort = _HAND_CROSSING_COST * max(0., -destination.real * home) ** 2
    if previous is None:
        # A hand at home can prepare without a timed reach, but its path
        # still costs effort. This includes the initial stance at chart start.
        return job, label, effort + abs(destination - home) ** 2, 0., None
    distance = abs(previous.path[-1] - destination)
    if distance < EPS:
        return job, label, effort, 0., None
    elapsed = max(0., sec - previous.ready)
    speed = distance / max(_HAND_HIT_WINDOW, elapsed)
    move = HandMove(sec, "L" if side == 0 else "R", previous.label, job.label, distance, elapsed, speed)
    return job, label, effort + distance * speed, speed, move


def assign_hands(chart: Chart) -> HandPlan:
    """Minimize movement effort over both hand choices and find the minimum peak speed.

    The state holds each hand's latest contact and release time. Keep effort and
    minimax costs independently: the easiest overall route can have a faster
    single move than the route minimizing the peak. Unassignable events break
    the route until active contacts could have released.
    """
    frames = []
    peak = 0.
    blocked_until = -math.inf
    came_unassigned = False
    root = _HandRoute(0., 0.)
    routes = {(None, None): root}

    def finish():
        nonlocal peak
        peak = max(peak, min(route.forced for route in routes.values()))
        route = min(routes.values(), key=lambda r: r.effort)
        tail = []
        while route.frame is not None:
            tail.append(route.frame)
            route = route.previous
        frames.extend(reversed(tail))

    for sec, (required, touches) in _hand_events(chart.notes):
        choices = list(_hand_options(sec, required, touches)) if sec >= blocked_until - EPS else []
        current = {}
        if choices:
            steps = ({}, {})  # Reuse a hand's transitions across opposite-hand states.
            for old, route in routes.items():
                prior = tuple(job if job is not None and sec - job.ready < _HAND_IDLE else None
                              for job in old)
                for option in choices:
                    moves = []
                    labels = []
                    new = []
                    effort = route.effort
                    required_speed = route.forced
                    for side, (job, selection) in enumerate(zip(prior, option)):
                        cache = steps[side]
                        key = (job, selection)
                        if key not in cache:
                            cache[key] = _hand_transition(job, selection, sec, side)
                        transition = cache[key]
                        if transition is None:
                            break
                        contact, label, cost, speed, move = transition
                        new.append(contact)
                        labels.append(label)
                        effort += cost
                        required_speed = max(required_speed, speed)
                        if move is not None:
                            moves.append(move)
                    else:
                        state = tuple(new)
                        best = current.get(state)
                        if best is None or effort < best.effort:
                            current[state] = _HandRoute(
                                effort, min(required_speed, best.forced) if best else required_speed,
                                _HandFrame(sec, *labels, tuple(moves)), route)
                        else:
                            best.forced = min(best.forced, required_speed)
        if current:
            routes = current
            continue
        finish()
        blocked_until = max(blocked_until, max((job.ready for state in routes for job in state
                                                if job is not None), default=sec),
                            max((job.ready for job in required), default=sec),
                            max((_note_end(note) for note in touches), default=sec))
        came_unassigned = True
        labels = [job.label for job in required] + [_note_text(note) for note in touches]
        frames.append(_HandFrame(sec, "", "", unassigned=" / ".join(labels)))
        routes = {(None, None): root}
    finish()
    return HandPlan(frames, None if came_unassigned else peak)


def _show_hands(chart: Chart, measures: range | None, *, profiles: dict | None = None,
                diff: int = 5, level: str | None = None):
    plan = assign_hands(chart)
    lo, hi = _measure_bounds(_target_measures(chart, measures))
    if measures is None:
        hi = math.inf  # Include launches beyond the last grid comma.
    clock = _ChartClock(chart)
    moves = []
    for frame in plan.frames:
        beat = clock.beat(frame.sec)
        if not lo <= beat < hi:
            continue
        text = (f"unassigned (conflicting hand demands): {frame.unassigned}" if frame.unassigned else
                f"L: {frame.left or '–'} | R: {frame.right or '–'}")
        print(f"{_measure_beat(beat)} {frame.sec:.4f} {text}")
        moves.extend(frame.moves)
    print("Hardest moves (button gaps/s; rough estimates, not a full routing of every official chart):")
    if not moves:
        print("  none")
    # Break physically equal speeds chronologically, not by float roundoff.
    for move in sorted(moves, key=lambda m: (-round(m.speed, 7), m.sec))[:8]:
        print(f"  {_measure_beat(clock.beat(move.sec))} {move.hand} {move.source} → {move.target}: "
              f"{move.speed:.1f} gaps/s ({move.distance:.2f} gaps in {move.seconds * 1000:.0f} ms)")
    if measures is None and plan.forced_speed is not None:
        print(f"Model minimum peak reach: {plan.forced_speed:.1f} gaps/s")
    if reach := (profiles or {}).get("reach"):
        print("W12 local reach:")
        found = False
        for finding in _reach_findings(chart, reach, diff, level):
            if lo <= finding.beat < hi:
                print(f"  {finding.code} {finding.message}")
                found = True
        if not found:
            print("  none")


def _level_drivers(metrics: dict, profile: dict, model: dict):
    names = model["feature_names"]
    medians = {key: value["p50"] for key, value in profile["metrics"].items()}
    current = level_features(metrics, names)
    baseline = level_features(medians, names)
    contributions = defaultdict(float)
    for name, value, median, deviation, weight in zip(
            names, current, baseline, model["deviations"], model["weights"], strict=True):
        metric = name.removeprefix("inv_").removeprefix("log_")
        contributions[metric] += (value - median) / deviation * weight
    return sorted(contributions.items(), key=lambda item: -abs(item[1]))[:3]


def _target_measures(chart: Chart, measures: range | None) -> range:
    stop = max(math.ceil(chart.length_beats / 4),
               math.floor(chart.notes[-1].beat / 4) + 1 if chart.notes else 0) + 1
    return range(1 if measures is None else measures.start,
                 stop if measures is None else min(stop, measures.stop))


def _range_notes(notes: list[Note], measures: range) -> list[Note]:
    lo, hi = _measure_bounds(measures)
    return notes[bisect_left(notes, lo, key=lambda n: n.beat):
                 bisect_left(notes, hi, key=lambda n: n.beat)]


def _measure_stats(chart: Chart, measures: range, notes: list[Note], patterns):
    if not measures:
        return
    clock = _ChartClock(chart)
    hits = Counter()
    instants = Counter()
    slides = Counter()
    breaks = Counter()
    for beat, group in _instants(notes):
        measure = int(beat // 4) + 1
        hit_count = sum(n.kind != "slide" for n in group)
        hits[measure] += hit_count
        instants[measure] += bool(hit_count)
        slides[measure] += len(group) - hit_count
        breaks[measure] += sum(n.brk for n in group)

    block_tags = defaultdict(set)
    for tag, begin, end in patterns:
        a = max(0, (int(begin // 4) + 1 - measures.start) // 8)
        b = (min(int(end // 4) + 1, measures.stop - 1) - measures.start) // 8
        for block in range(a, b + 1):
            block_tags[block].add(tag)

    times = {m: clock.seconds(4 * (m - 1)) for m in range(measures.start, measures.stop + 1)}
    times[measures.stop] = clock.seconds(min(max(chart.length_beats,
        chart.notes[-1].beat if chart.notes else ZERO), 4 * (measures.stop - 1)))

    def rate(start, stop):
        elapsed = times[stop] - times[start]
        return sum(hits[m] for m in range(start, stop)) / elapsed if elapsed > EPS else 0.0

    for block, start in enumerate(range(measures.start, measures.stop, 8)):
        stop = min(start + 8, measures.stop)
        tag_text = ", ".join(sorted(block_tags[block])) or "none"
        print(f"Measures {start}-{stop - 1}: "
              f"{sum(instants[m] for m in range(start, stop)) / (stop - start):.2f} hit instants/measure, "
              f"{rate(start, stop):.2f} hits/s, {sum(slides[m] for m in range(start, stop))} slides, "
              f"{sum(breaks[m] for m in range(start, stop))} BREAKs; tags: {tag_text}")
    width = min(8, len(measures))
    best = max(range(measures.start, measures.stop - width + 1),
               key=lambda start: rate(start, start + width))
    print(f"Densest {width}-measure window: {best}-{best + width - 1} "
          f"({rate(best, best + width):.2f} hits/s)")

    hit_groups = _hit_groups(notes)
    runs = [run for run in _fast_runs([group[0].sec for _, group in hit_groups]) if run[1] >= RUN_HITS]
    text = ", ".join(f"{sum(count >= size for _, count in runs)} of {size}+ hits" for size in (8, 16, 32))
    longest = sorted(runs, key=lambda run: (-run[1], run[0]))[:3]
    print(f"Fast runs (gaps up to {RUN_GAP * 1000:.0f} ms): {text}"
          + ("; longest: " + ", ".join(f"{count} from {_measure_beat(hit_groups[i][0])}" for i, count in longest)
             if longest else ""))


def _show_stats(chart: Chart, diff: int, level: str | None, measures: range | None = None,
                *, habit_level: str | None = None, era: str = DEFAULT_ERA):
    target = _target_measures(chart, measures)
    scoped = replace(chart, notes=_range_notes(chart.notes, target)) if measures is not None else chart
    activity_notes = chart.notes if measures is not None else None
    patterns = detect_patterns(scoped, activity_notes=activity_notes)
    metrics = chart_metrics(scoped, tags=patterns, activity_notes=activity_notes)
    profiles = load_profiles(era)
    profile = get_profile(profiles, diff, level) if level is not None and measures is None else None
    if level is not None and profile is None and measures is None:
        print("Profile unavailable; no level bands to compare.")
    ok = 0
    for key, value in metrics.items():
        if profile:
            p = profile["metrics"][key]
            status = ("low" if value < p["p10"] - EPS else
                      "high" if value > p["p90"] + EPS else "ok")
            ok += status == "ok"
            print(f"{key}: {value:.6g}  p10/p50/p90 "
                  f"{p['p10']:.6g}/{p['p50']:.6g}/{p['p90']:.6g}  {status}")
        else:
            print(f"{key}: {value:.6g}")
    if profile:
        print(f"{ok}/{len(metrics)} metrics ok (profile: {profile['n']} charts, "
              f"era {profile.get('era', era)})")
    tags = Counter(tag for tag, _, _ in patterns)
    print("Tags:", ", ".join(f"{name}={count}" for name, count in sorted(tags.items())) or "none")
    center_holds = sum(n.kind == "touchhold" and n.pos == "C" for n in scoped.notes)
    group = DIFF_GROUPS.get(diff)
    touch_holds = (profiles or {}).get("touch_holds", {})
    recent = touch_holds.get(group)
    comparison = (f" (official {group.title()} charts since {touch_holds['since']}: "
                  f"{recent['share_of_charts']:.0%} use them, p50 {recent['p50']:g}, "
                  f"p90 {recent['p90']:g})" if recent and recent["n"] else "")
    linked = linked_slides(scoped)
    official_links = _closest_profile((profiles or {}).get("linked_slides", {}).get(group, {}), level)
    print(f"Linked slides: {len(linked)} phrases of {LINKED_SLIDES} or more separate slides, end to start"
          + (" (" + ", ".join(f"{len(p)} from {_measure_beat(p[0].beat)}" for p in linked) + ")" if linked else "")
          + (f"; {official_links['share']:.0%} of official charts have one" if official_links else ""))
    print(f"Touch holds: {center_holds} on C, {tags['touch-hold']} moments off center{comparison}")
    if measures is None:
        estimated = estimate_level(metrics, profiles=profiles or {})
        if estimated is None:
            print("Estimated level: unavailable (no level model)")
        elif profile:
            bias = level_bias(profiles, diff, level)
            goal = level_number(level)
            print(f"Estimated level: {estimated - bias:.2f} (raw {estimated:.2f}, usual error at "
                  f"{level} {bias:+.2f}); target {goal:.1f}, "
                  + ("within 0.5" if abs(estimated - bias - goal) <= .5 + EPS else
                     f"off by {estimated - bias - goal:+.2f}"))
        else:
            print(f"Estimated level: {estimated:.2f}")
        if profile and estimated is not None:
            drivers = _level_drivers(metrics, profile, profiles["level_model"])
            print("Level drivers vs. profile medians: "
                  + ", ".join(f"{name} {value:+.2f} levels" for name, value in drivers))
    else:
        print("Estimated level: unavailable for measure ranges")
    buttons = Counter(n.pos for n in scoped.notes if n.kind in BUTTON_KINDS)
    total_buttons = buttons.total()
    balance = (", ".join(f"{pos} {100 * buttons[pos] / total_buttons:.1f}%" for pos in _BUTTONS)
               if total_buttons else "no tap/hold hits")
    print("Button balance:", balance)
    shape_counts = Counter("chain" if len(n.segs) > 1 else n.segs[0][0]
                           for n in scoped.notes if n.kind == "slide")
    total_slides = shape_counts.total()
    official = ((profiles or {}).get("placement", {}).get(DIFF_GROUPS.get(diff), {})
                .get("slide_shapes", {}))
    if total_slides or official:
        def shape_share(shape):
            share = 100 * shape_counts[shape] / total_slides if total_slides else 0
            return f"{shape} {share:.1f}%" + (f"/{100 * official.get(shape, 0):.1f}%" if official else "")

        shapes = sorted(shape_counts.keys() | official.keys(),
                        key=lambda shape: (-shape_counts[shape], -official.get(shape, 0), shape))
        print(f"Slide shapes ({'chart/official' if official else 'chart'}): "
              + ", ".join(map(shape_share, shapes)))
    else:
        print("Slide shapes: no slides")
    _measure_stats(chart, target, scoped.notes, patterns)
    reach = (profiles or {}).get("reach", {})
    comparison_level = level or habit_level
    habits = chart_habits(scoped, reach=reach, diff=diff, level=comparison_level,
                          transitions=reach_transitions(chart) if measures is not None else None,
                          measures=target if measures is not None else None)
    reference = _habit_profile(profiles, diff, comparison_level) if measures is None else None
    relative = (f" (official p10/p50/p90; {reference['n']} charts, era {reference.get('era', era)})"
                if reference else "")
    print(f"Habits{relative}:")
    ok = compared = 0
    for name, value in habits.items():
        if reference and (bands := reference["metrics"].get(name)) is not None:
            status = ("low" if value < bands["p10"] - EPS else
                      "high" if value > bands["p90"] + EPS else "ok")
            ok += status == "ok"
            compared += 1
            print(f"  {name}: {value:.3g}  {bands['p10']:.3g}/{bands['p50']:.3g}/{bands['p90']:.3g}  {status}")
        else:
            print(f"  {name}: {value:.3g}")
    if "touch_on_beat" not in habits:
        print("  touch_on_beat: skipped (fewer than 5 touch instants)")
    if compared:
        print(f"{ok}/{compared} habits ok")


def _patterns(args) -> int:
    with (DATA_DIR / "patterns.jsonl").open(encoding="utf-8") as f:
        entries = [json.loads(line) for line in f if line.strip()]
    if args.tag is not None and not any(args.tag in entry["tags"] for entry in entries):
        raise ValueError(f"unknown pattern tag {args.tag!r}")
    if args.era == DEFAULT_ERA:
        entries = [entry for entry in entries if entry["modern"]]
    if args.diff is not None:
        group = DIFF_GROUPS[args.diff]
        entries = [entry for entry in entries if entry["group"] == group]
    if args.tag is None:
        counts = Counter(tag for entry in entries for tag in entry["tags"])
        for tag, count in sorted(counts.items()):
            print(f"{tag}: {count}")
        return 0
    matches = [entry for entry in entries if args.tag in entry["tags"]]
    if not matches:
        group_label = f" {group}" if args.diff is not None else ""
        raise ValueError(f"no {args.tag!r} snippets for era {args.era}{group_label}")
    if not args.limit:
        return 0
    target = level_number(args.level) if args.level is not None else None
    if args.bpm is not None and not (math.isfinite(args.bpm) and args.bpm > 0):
        raise ValueError("--bpm must be finite and positive")

    def rank(entry):
        return (round(abs(level_number(entry["level"]) - target), 8) if target is not None else 0,
                abs(math.log(entry["bpm"] / args.bpm)) if args.bpm is not None else 0)

    matches.sort(key=rank)
    pool = []
    songs = set()
    cutoff = None
    for entry in matches:
        if cutoff is not None and rank(entry) != cutoff:
            break
        pool.append(entry)
        songs.add(entry["song"])
        if len(pool) >= 4 * args.limit and len(songs) >= args.limit:
            cutoff = rank(entry)
    random.Random(args.seed).shuffle(pool)
    songs.clear()
    for entry in pool:
        if entry["song"] in songs:
            continue
        songs.add(entry["song"])
        title = entry["song"]
        designer = entry["designer"]
        credit = f" — {designer}" if designer else ""
        print(f"{entry['id']} {title}{credit} ({entry['group']} {entry['level']}, "
              f"{entry['bpm']:g} BPM, {entry['version'] or 'unknown version'})\n{entry['simai']}")
        if len(songs) == args.limit:
            break
    return 0


def _transform_text(text: str, op: str) -> str:
    mode, k = _transform_args(op)
    chart = parse_chart(text, default_bpm=120)
    if chart.errors:
        line, token, why = chart.errors[0]
        raise ValueError(f"line {line}: {token}: {why}")
    # A standalone fragment can omit a divisor. Map tokens without regridding
    # so custom seconds grids and arbitrary divisions survive the transform.
    result = []
    for token, _ in _lex(text):
        if _is_end(token):
            result.append("E")
            break
        if token[0] not in "({,/`" and not _SPEED.fullmatch(token):
            token = _rewrite_token(token, mode, k)
        result.append(token)
    return "".join(result)


def _measure_range(text: str) -> range:
    match = re.fullmatch(r"([1-9][0-9]*)(?:-([1-9][0-9]*))?", text)
    if not match:
        raise argparse.ArgumentTypeError("expected a 1-based measure or range A-B")
    start, end = int(match[1]), int(match[2] or match[1])
    if end < start:
        raise argparse.ArgumentTypeError("measure range must be increasing")
    return range(start, end + 1)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("check", "stats", "show", "hands"):
        p = commands.add_parser(command)
        p.add_argument("file", type=Path)
        p.add_argument("--diff", type=int, choices=range(1, 8), required=True)
        if command != "show":
            p.add_argument("--level")
            p.add_argument("--era", choices=ERAS, default=DEFAULT_ERA)
        if command == "check":
            p.add_argument("--json", action="store_true")
            p.add_argument("--strict-lines", action="store_true",
                           help="report every line that does not fill whole 4/4 measures")
        p.add_argument("--measures", type=_measure_range, required=command == "show")
    p = commands.add_parser("patterns")
    p.add_argument("--era", choices=ERAS, default=DEFAULT_ERA)
    p.add_argument("--tag")
    p.add_argument("--level")
    p.add_argument("--bpm", type=float)
    p.add_argument("--limit", type=int, default=8)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--diff", type=int, choices=DIFF_GROUPS)
    p = commands.add_parser("transform")
    p.add_argument("--op", required=True)
    p.add_argument("snippet")
    args = parser.parse_args(argv)
    try:
        if args.command == "patterns":
            if args.limit < 0:
                raise ValueError("--limit must be nonnegative")
            return _patterns(args)
        if args.command == "transform":
            print(_transform_text(args.snippet, args.op))
            return 0
        fields = read_maidata(args.file)
        name = f"inote_{args.diff}"
        if not fields.get(name):
            raise ValueError(f"{args.file}: missing &{name}")
        chart = parse_chart(fields[name])
        label = fields.get(f"lv_{args.diff}", "")
        habit_level = label if re.fullmatch(r"[0-9]+\+?", label) else None
        if args.command == "show":
            _show(chart, args.measures)
        elif args.command == "stats":
            _show_stats(chart, args.diff, args.level, args.measures, era=args.era,
                        habit_level=habit_level)
        elif args.command == "hands":
            _show_hands(chart, args.measures, profiles=load_profiles(args.era),
                        diff=args.diff, level=args.level or habit_level)
        else:
            first = float(fields.get(f"first_{args.diff}") or fields.get("first") or 0)
            level = args.level if args.measures is None else None
            profiles = load_profiles(args.era)
            if level is not None:
                profile = get_profile(profiles, args.diff, level)
                if not profiles:
                    print("Profile data unavailable; skipped level and profile checks.", file=sys.stderr)
                elif profile is None:
                    print("No matching group profile; skipped percentile checks.", file=sys.stderr)
                elif profile.get("era", args.era) != args.era:
                    print(f"Using {profile['era']} era profile for level {level}.", file=sys.stderr)
            findings = check_chart(chart, first=first, diff=args.diff, level=level,
                                   profiles=profiles or {}, measures=args.measures,
                                   strict_lines=args.strict_lines,
                                   habit_level=args.level or habit_level)
            if args.json:
                print(json.dumps([
                    {"code": f.code, "measure_beat": _measure_beat(f.beat), "beat": str(f.beat),
                     "sec": f.sec, "line": f.line, "token": f.token, "message": f.message}
                    for f in findings
                ], ensure_ascii=False))
            else:
                for f in findings:
                    print(f"{f.code} {_measure_beat(f.beat)} {f.sec:.4f} {f.token} {f.message}")
                if not findings:
                    print("check: no findings", file=sys.stderr)
            return int(any(f.code.startswith("E") for f in findings))
    except (OSError, ValueError) as exc:
        print(f"simai: {exc}", file=sys.stderr)
        return 2
    return 0


class _ClosedStdout(Exception):
    """The CLI's output consumer closed the pipe early."""


class _CommandOutput:
    """Identify stdout errors before main's input-file error handler sees them."""

    def __init__(self, stream):
        self.stream = stream

    def _call(self, operation, *args):
        try:
            return operation(*args)
        except OSError as exc:
            # Windows' C runtime can report a closed anonymous pipe as EINVAL.
            if exc.errno == errno.EPIPE or (
                os.name == "nt" and exc.errno == errno.EINVAL
                and stat.S_ISFIFO(os.fstat(self.stream.fileno()).st_mode)
            ):
                raise _ClosedStdout from None
            raise

    def write(self, text):
        return self._call(self.stream.write, text)

    def flush(self):
        return self._call(self.stream.flush)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    output = _CommandOutput(sys.stdout)
    try:
        with redirect_stdout(output):
            status = main()
            output.flush()
    except _ClosedStdout:
        # Prevent a second broken-pipe error at interpreter shutdown.
        with open(os.devnull, "wb") as sink:
            os.dup2(sink.fileno(), sys.stdout.fileno())
        status = 0
    raise SystemExit(status)
