"""Corpus-independent tests for simai.py, analyze_audio.py, mine_corpus.py and majdata.py."""

import argparse
import io
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

import numpy as np

import analyze_audio
import majdata
import mine_corpus
import simai


UMIYURI = "{8}7-2[8:1],7,4-1[8:1],4,5-8[8:1],5,1>8[8:3],1,8b,,,,"
ONE_STROKE = "{4}8<4[4:1],4>8[4:1],8<4[4:1],4-8[4:1],8>4[4:1],4<8[4:1],8,2b,"


def parse(body):
    return simai.parse_chart("(120)" + body)


def codes(chart):
    return [finding.code for finding in simai.check_chart(chart, first=1)]


def profile_document(modern, all_versions=None, *, model=None):
    empty = {
        "n": 0, "groups": {"expert": {}, "master": {}}, "remaster": {"n": 0, "metrics": {}},
        "placement": {}, "habits": {"expert": {}, "master": {}, "remaster": {"n": 0, "metrics": {}}},
        "bias": {}, "touch_holds": {},
    }
    return {"default_era": "modern", "eras": {"modern": empty | modern,
            "all": empty | (modern if all_versions is None else all_versions)}, "level_model": model or {}}


class ParseTests(unittest.TestCase):
    def test_slide_durations(self):
        cases = {
            "8:3": (.5, .75), "160#8:3": (.375, .5625), "160#2": (.375, 2),
            "3##1.5": (3, 1.5), "3##8:3": (3, .75), "3##160#8:3": (3, .5625),
        }
        for bracket, (wait, travel) in cases.items():
            with self.subTest(bracket=bracket):
                chart = parse(f"{{4}},1-4[{bracket}],E")
                self.assertFalse(chart.errors)
                path = chart.notes[1]
                self.assertEqual(path.kind, "slide")
                self.assertAlmostEqual(path.launch_sec - path.sec, wait)
                self.assertAlmostEqual(path.end_sec - path.launch_sec, travel)
                self.assertAlmostEqual(path.dur_beats, travel * 2)
        self.assertIn("E01", codes(parse("{4}1-4[#1],E")))

    def test_hold_durations_and_chain(self):
        chart = parse("{1}C2fh[#0.8]/2xh[160#8:2],1-4[8:1]q7[8:2],E")
        center, hold, head, path = chart.notes
        self.assertEqual((center.kind, center.pos, center.firework), ("touchhold", "C", True))
        self.assertAlmostEqual(center.dur_sec, .8)
        self.assertAlmostEqual(hold.dur_sec, .375)
        self.assertTrue(hold.ex)
        self.assertTrue(head.star)
        self.assertEqual(path.segs, [("-", "1", None, "4"), ("q", "4", None, "7")])
        self.assertAlmostEqual(path.dur_sec, .75)
        self.assertEqual(path.dur_sec, parse("{4}1-4q7[8:3],E").notes[1].dur_sec)

    def test_sensor_is_distinct_from_end_mark(self):
        chart = parse("{4}<HS*1.25><SV*.5>E 5,\n|| E3 is just a comment\nC1/C2`18,E,\n7,8,")
        self.assertTrue(chart.end_marked)
        self.assertFalse(chart.errors)
        self.assertEqual([n.pos for n in chart.notes], ["E5", "C", "C", "1", "8"])
        self.assertEqual([n.beat for n in chart.notes[1:]], [1, 1, 1, 1])

    def test_break_head_and_break_path(self):
        chart = parse("{1}1b-4[8:1],1-4[8:1]b,1-4b[8:1]*-6[8:1],E")
        self.assertEqual([n.brk for n in chart.notes], [True, False, False, True, False, True, False])
        self.assertEqual([n.kind for n in chart.notes], ["tap", "slide", "tap", "slide", "tap", "slide", "slide"])

    def test_head_types(self):
        chart = parse("{1}1@-4[8:1],2!-5[8:1],3?-6[8:1],4$$,E")
        self.assertEqual([(n.kind, n.pos, n.star) for n in chart.notes], [
            ("tap", "1", False), ("slide", "1", False), ("slide", "2", False),
            ("slide", "3", False), ("tap", "4", True),
        ])

    def test_fixed_seconds_grid_and_bpm_change(self):
        chart = parse("{#.25}1,(180)2,3,{4}4,E")
        self.assertEqual([n.beat for n in chart.notes], [0, Fraction(1, 2), Fraction(5, 4), 2])
        self.assertEqual([n.sec for n in chart.notes], [0, .25, .5, .75])

    def test_default_divisor_and_recovery(self):
        chart = parse(",1,banana,2,),E")
        self.assertEqual([(n.pos, n.beat, n.sec) for n in chart.notes], [("1", 1, .5), ("2", 3, 1.5)])
        self.assertEqual([error[1] for error in chart.errors], ["banana", ")"])

    def test_read_maidata(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "maidata.txt"
            file.write_text("\ufeff&title=日本語\n&inote_5=(120){4}\nE5,\nE\n&lv_5=12+\n", encoding="utf-8")
            self.assertEqual(simai.read_maidata(file), {
                "title": "日本語", "inote_5": "(120){4}\nE5,\nE", "lv_5": "12+",
            })


class CheckTests(unittest.TestCase):
    def test_offset_table(self):
        cases = [
            ("1-3", "1-2"), ("1^8", "1^5"), ("1v2", "1v1"),
            ("1s5", "1s6"), ("1z5", "1z4"), ("1w5", "1w4"),
            ("1V35", "1V34"), ("1V73", "1V76"), ("1V74", "1V28"),
        ]
        for legal, illegal in cases:
            with self.subTest(shape=legal):
                self.assertNotIn("E02", codes(parse(f"{{4}}{legal}[4:1],E")))
                self.assertIn("E02", codes(parse(f"{{4}}{illegal}[4:1],E")))
        for shape in ("<", ">", "p", "q", "pp", "qq"):
            with self.subTest(shape=shape):
                for end in "12345678":
                    self.assertNotIn("E02", codes(parse(f"{{4}}1{shape}{end}[4:1],E")))
                self.assertIn("E01", codes(parse(f"{{4}}1{shape}9[4:1],E")))

    def test_each_error(self):
        cases = {
            "E01": "(120){4}1-4,E", "E02": "(120){4}1w5-2[4:1],E",
            "E03": "{4}1,E", "E04": "(120){4}1`1,E", "E05": "(120){4}135,E",
            "E06": "(120){4}1h[4:1],1,E", "E07": "(120){4}1-4[8:1],{8},4,E",
            "E08": "(120){8}1h[2:1]/2h[2:1],3/4,E",
        }
        for code, text in cases.items():
            with self.subTest(code=code):
                self.assertIn(code, codes(simai.parse_chart(text)))

    def test_slide_wait_and_shared_end_are_not_conflicts(self):
        chart = parse("{8}1-4[4:1]/7-4[4:1],1,1,,,,E")
        self.assertFalse(any(code.startswith("E") for code in codes(chart)))

    def test_slide_end_window_on_both_sides(self):
        for delay, expected in ((.64, False), (.65, True), (.85, True), (.86, False)):
            with self.subTest(delay=delay):
                chart = parse(f"{{#{delay}}}1-4[8:1],4,E")
                self.assertEqual("E07" in codes(chart), expected)

    def test_same_start_slides_only_bind_one_hand(self):
        chart = parse("{8}1-4[2:1]*-5[2:1],,,2,E")
        self.assertNotIn("W02", codes(chart))
        chart = parse("{8}1-4[2:1]/2-5[2:1],,,3,E")
        self.assertIn("W02", codes(chart))

    def test_fan_travel(self):
        cases = [
            ("{8}1w5[4:1],,2/E1,E4,3,E", False),
            ("{8}1w5[4:1],,,2,E", True),
            ("{8}1w5[4:1]/Ch[2:1],,,,E", True),
            ("{8}1w5[4:1]/2-6[4:1],,,,E", True),
            ("{8}1w5[4:1]*-6[4:1],,,,E", False),
            ("{8}1w5[4:1]/Ch[4:1],,,,E", False),
            ("{8}1w5[4:1]/B4h[2:1]/B5h[2:1]/E5h[2:1],,,,E", True),
            ("{8}1w5[4:1]/B4h[4:1]/B5h[4:1]/E5h[4:1],,,,E", False),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual("W10" in codes(parse(text)), expected)


    def test_w11_reports_first_suspicious_line_with_offset(self):
        chart = parse("{4}1,2,3,4,\n{8}1,2,3,4,5,6,7,\n{4}4,3,2,1,\n"
                      "{4}1,2,3,\n{4}1,2,3,4,E")
        findings = [f for f in simai.check_chart(chart) if f.code == "W11"]
        self.assertEqual([(f.line, f.beat) for f in findings], [(2, 4)])
        self.assertIn("1/2 beats short", findings[0].message)

    def test_strict_lines_report_every_bad_line_except_the_last(self):
        chart = parse("{4}1,2,3,4,5,6,\n{4}1,2,3,4,\n{8}1,2,3,4,5,6,7,\n{4}1,2,E")
        self.assertNotIn("W11", codes(chart))
        draft = simai.parse_chart("(120){4}1,2,3,4,\n{4}1,2,3,\n")
        self.assertEqual([f.line for f in simai.check_chart(draft, strict_lines=True) if f.code == "W11"], [2])
        findings = [f for f in simai.check_chart(chart, strict_lines=True) if f.code == "W11"]
        self.assertEqual([f.line for f in findings], [1, 3])
        self.assertIn("2 too many", findings[0].message)

    def test_level_bias_corrects_estimate_warning(self):
        profiles = {"level_model": {"bias": {"expert": {"9": {"n": 9, "error": .4}}}}}
        self.assertEqual(simai.level_bias(profiles, 4, "9"), .4)
        self.assertEqual(simai.level_bias(profiles, 5, "13"), 0)
        self.assertEqual(simai.level_bias({}, 4, "9"), 0)

    def test_w11_does_not_enforce_layout_at_pickups_splits_or_ending(self):
        examples = [
            "{4}1,\n{4}1,2,3,4,\n{4}1,2,3,4,\n{4}1,2,3,4,E",
            "{4}1,2,3,4,\n{4}1,2,3,\n{4}4,\n{4}1,2,3,4,E",
            "{4}1,2,3,4,1,2,3,4,\n{4}1,2,3,4,\n{4}1,2,3,E",
            "{4}1,2,3,4,\n(180){4}1,2,3,\n{4}1,2,3,4,E",
            "{4}1,2,3,4,\n{4}1,2,3,\n(180){4}1,2,3,4,\n{4}1,2,3,4,E",
            "{4}1,2,3,4,\n{8}1,2,3,4,5,6,7,8,1,\n{8}1,2,3,4,5,6,7,8,1,\n{4}1,2,3,4,E",
        ]
        for text in examples:
            with self.subTest(text=text):
                self.assertNotIn("W11", codes(parse(text)))

    def test_check_range_preserves_context_and_skips_whole_chart_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "maidata.txt"
            file.write_text("&inote_5=(120){4}1-2[8:1],,,5h[2:1],\n{4}5,,,2,\n",
                            encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output), patch.object(simai, "load_profiles", return_value={}), \
                    patch.object(simai, "chart_metrics", side_effect=AssertionError("whole-chart rule")):
                status = simai.main(["check", str(file), "--diff", "5", "--level", "13",
                                     "--measures", "2-2", "--json"])
            self.assertEqual(status, 1)
            self.assertEqual([f["code"] for f in json.loads(output.getvalue())], ["E06"])


class HandTests(unittest.TestCase):
    def test_hand_load_clusters_simultaneous_and_staggered_touch_holds(self):
        cases = [
            ("{8}B4h[2:1]/B5h[2:1]/E5h[2:1],1/E6,1/D2,E", (1, 2, 3)),
            ("{8}E7h[2:1],E6h[8:3]/1,E5h[4:1]/2,3,E", (1, 2, 2, 2)),
            ("{8}E3h[2:1]/E7h[2:1],1/2,E", (2, 4)),
            ("{8}E3h[2:1]/E4h[8:1]/E5h[2:1],1,E", (1, 3)),
        ]
        for text, expected in cases:
            with self.subTest(chart=text):
                chart = parse(text)
                out = io.StringIO()
                with redirect_stdout(out):
                    simai._show(chart, range(1, 2))
                loads = tuple(int(line.rsplit(" ", 1)[1]) for line in out.getvalue().splitlines())
                self.assertEqual(loads, expected)
                self.assertEqual("W02" in codes(chart), 3 in expected)
                self.assertEqual("E08" in codes(chart), 4 in expected)

    def test_hands_assigns_neighboring_touch_holds_to_one_hand(self):
        for text in ("{8}B4h[2:1]/B5h[2:1]/E5h[2:1]/1,2,1,2,E",
                     "{8}E7h[2:1]/1,E6h[8:3]/2,E5h[4:1]/1,2,E"):
            with self.subTest(chart=text):
                plan = simai.assign_hands(parse(text))
                self.assertTrue(all(not frame.unassigned for frame in plan.frames))
                self.assertEqual(len({side for frame in plan.frames for side in ("left", "right")
                                      if "h[" in getattr(frame, side)}), 1)
        apart = simai.assign_hands(parse("{8}E3h[2:1]/E7h[2:1],1,E")).frames
        self.assertTrue(apart[0].left and apart[0].right)
        self.assertEqual(apart[1].unassigned, "1")
        split = simai.assign_hands(parse("{8}E3h[2:1]/E4h[8:1]/E5h[2:1]/1,2,E")).frames
        self.assertEqual(split[1].unassigned, "2")

    def test_show_handles_slide_launch_and_end(self):
        for text, size in (("1-4[8:1]", 1), ("1w5[8:1]", 2), ("1-4[8:1]*-6[8:1]", 2)):
            with self.subTest(text=text):
                out = io.StringIO()
                with redirect_stdout(out):
                    simai._show(parse(f"{{4}}{text},,,,E"), range(1, 2))
                lines = out.getvalue().splitlines()
                self.assertIn("hand load 1", lines[0])
                for event in lines[1:]:
                    self.assertIn(f"hands on slides {size}", event)
                self.assertEqual(len(lines), 5 if "*" in text else 3)

    def test_hand_route_distinguishes_reaches(self):
        def plan(body):
            return simai.assign_hands(simai.parse_chart("(180)" + body + ",E"))

        hard = plan("{16}1,2,3,4,5,6,2/8,,,,,,,,,,")
        easy = plan("{16}4,3,2,5,6,7,2/8,,,,,,,,,,")
        jump = plan("{8}4/6,1/7,,,")
        self.assertGreater(hard.forced_speed, easy.forced_speed * 1.5)
        self.assertGreater(max(move.distance for move in jump.moves), 2)
        self.assertGreater(jump.forced_speed, 14)

    def test_hands_start_at_home_but_can_cross_when_bound(self):
        plan = simai.assign_hands(parse("{8}7h[2:1],8,1,2,3h[2:1],4,5,6,E"))
        self.assertEqual([(f.left, f.right) for f in plan.frames], [
            ("7h[2:1]", ""), ("", "8"), ("", "1"), ("", "2"),
            ("", "3h[2:1]"), ("4", ""), ("5", ""), ("6", ""),
        ])
        home = simai.assign_hands(parse("{1}2/7,E")).frames[0]
        self.assertEqual((home.left, home.right), ("7", "2"))

    def test_one_hand_can_press_neighbor_taps(self):
        frames = simai.assign_hands(parse("{4}1/2,7/8,5/6,3/4,E")).frames
        self.assertEqual([(f.left, f.right) for f in frames],
                         [("", "1/2"), ("7/8", ""), ("5/6", ""), ("", "3/4")])
        held = simai.assign_hands(parse("{4}7h[2:1],1/2,,,E")).frames
        self.assertEqual((held[1].left, held[1].right), ("", "1/2"))
        apart = simai.assign_hands(parse("{4}2/4,E")).frames[0]
        self.assertTrue(apart.left and apart.right)

    def test_hands_range_keeps_previous_measure_hold(self):
        chart = parse("{4},,,2h[2:1],\n{4}1,2,3,4,E")
        out = io.StringIO()
        with redirect_stdout(out):
            simai._show_hands(chart, range(2, 3))
        self.assertEqual(out.getvalue().splitlines()[0], "2.1 2.0000 L: 1 | R: –")

    def test_hold_and_slide_lock_hands(self):
        chart = parse("{8}1h[2:1]/7-4[4:1],2,,8,,,,E")
        plan = simai.assign_hands(chart)
        first, during_hold, launch, overlap = plan.frames
        hold_hand = "left" if "1h" in first.left else "right"
        self.assertFalse(getattr(during_hold, hold_hand))
        self.assertFalse(getattr(launch, hold_hand))
        self.assertEqual(overlap.unassigned, "8")
        self.assertIsNone(plan.forced_speed)

    def test_hands_cli_ranges_and_two_hand_slides(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "maidata.txt"
            file.write_text("&inote_5=(120){4}1,,,,\n{4}2w6[4:1],,,8b,\nE",
                            encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(simai.main(["hands", str(file), "--diff", "5", "--measures", "2-2"]), 0)
            lines = out.getvalue().splitlines()
            self.assertTrue(lines[0].startswith("2.1 "))
            launch = next(line for line in lines if "launch" in line)
            self.assertEqual(launch.count("2w6"), 2)
            self.assertIn("rough estimates", out.getvalue())


class CommandOutputTests(unittest.TestCase):
    def test_closed_stdout_is_normal_but_missing_file_is_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            chart = Path(tmp) / "maidata.txt"
            chart.write_text("&inote_5=(120){4}" + "1,2,3,4,\n" * 500 + "E\n",
                             encoding="utf-8")
            command = [sys.executable, "-B", simai.__file__, "show"]
            for target, expected in ((chart, 0), (chart.with_name("missing.txt"), 2)):
                with self.subTest(target=target.name), subprocess.Popen(
                    [*command, str(target), "--diff", "5", "--measures", "1-500"],
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                ) as process:
                    process.stdout.close()
                    self.assertEqual(process.wait(timeout=10), expected)
                    stderr = process.stderr.read().decode("utf-8")
                    if expected:
                        self.assertIn("missing.txt", stderr)
                    else:
                        self.assertEqual(stderr, "")


class EmitTransformTests(unittest.TestCase):
    def test_transforms_and_inverse(self):
        for snippet, tag in ((UMIYURI, "umiyuri"), (ONE_STROKE, "one-stroke")):
            chart = parse(snippet + "E")
            self.assertIn(tag, {name for name, _, _ in simai.detect_patterns(chart)})
            for transform, inverse in (("mirror-lr", "mirror-lr"), ("mirror-ud", "mirror-ud"),
                                        ("rot180", "rot180"), ("rotate:3", "rotate:-3")):
                with self.subTest(tag=tag, transform=transform):
                    notes = simai.transform(chart.notes, transform)
                    self.assertEqual(simai.transform(notes, inverse), chart.notes)

    def test_ring_direction_and_touch_positions(self):
        notes = parse("{4}1>4[4:1]/1>4[4:1]`D1/E2/A8/B1/C,E").notes
        for op, expected in (("mirror-lr", "8<5[4:1]"), ("rot180", "5<8[4:1]")):
            self.assertEqual(simai.transform(notes, op)[0].token, expected)
        for op, expected in (("mirror-lr", ["D1", "E8", "A1", "B8", "C"]),
                             ("mirror-ud", ["D5", "E4", "A5", "B4", "C"]),
                             ("rotate:1", ["D2", "E3", "A1", "B2", "C"])):
            self.assertEqual([n.pos for n in simai.transform(notes, op)[-5:]], expected)

    def test_emit_minimum_divisor_and_tempo_changes(self):
        chart = parse("{8}18,,(150)C2fh[#.2],,,1b-4[8:1]*-5[4:1]b,,,E")
        emitted = simai.emit(chart.notes, 1)
        self.assertTrue(emitted.startswith("(120){8}"))
        remade = simai.parse_chart(emitted + "E")
        self.assertFalse(remade.errors)
        for before, after in zip(chart.notes, remade.notes, strict=True):
            for attr in ("kind", "beat", "sec", "pos", "segs", "dur_sec", "brk", "star", "launch_sec", "end_sec"):
                self.assertEqual(getattr(before, attr), getattr(after, attr), attr)
        self.assertEqual(simai.emit(parse("{8}1,,,2,,,,,E").notes, 1), "(120){8}1,,,2,,,,,")
        self.assertEqual(simai.emit(parse("{8}1,,,2,,,,,E").notes, 1, include_bpm=False), "{8}1,,,2,,,,,")
        with self.assertRaisesRegex(ValueError, "maximum 96"):
            simai.emit(parse("{97},1,E").notes, 1)


class AnalysisTests(unittest.TestCase):
    def test_pattern_shapes(self):
        cases = {
            "trill": "{16}1,8,1,8,", "axis-trill": "{8}4,1,4,2,4,3,",
            "sweep": "{16}7,8,1,2,", "jack": "{8}1,1,1,",
            "doubles": "{8}1,1,8,8,2,2,", "stream": "{16}1,7,3,6,4,8,4,2,",
            "each-run": "{8}1/8,2/7,3/6,4/5,", "star-stream": "{4}1-4[8:1],2-5[8:1],3-6[8:1],4-7[8:1],",
            "twin-slide": "{4}1-4[8:1]/2-5[8:1],", "twin-mirror": "{4}1-4[8:1]/8-5[8:1],",
            "twin-rot180": "{4}1>4[8:1]/5<8[8:1],", "same-head": "{4}1-4[8:1]*-6[8:1],",
            "chain": "{4}1-4q7[8:1],", "wifi": "{4}1w5[8:1],", "fast-slide": "{4}1-4[16:1],",
            "slow-slide": "{4}1-4[4:3],", "bound-hand": "{8}1h[1:1],8,8,8,8,",
            "touch-run": "{8}C,B1,B2,B3,", "tap-touch": "{8}1,C,2,B1,3,B2,",
            "break-run": "{4}1b,2b,3b,",
        }
        for expected, snippet in cases.items():
            with self.subTest(tag=expected):
                self.assertIn(expected, {tag for tag, _, _ in simai.detect_patterns(parse(snippet + "E"))})

    def test_touch_hold_tag_and_staggered_bound_hand(self):
        chart = parse("{4}B2h[2:1]/E2h[2:1],Ch[2:1],B2h[2:1],E")
        self.assertEqual([(a, b) for tag, a, b in simai.detect_patterns(chart) if tag == "touch-hold"],
                         [(0, 0), (2, 2)])
        self.assertEqual(simai.chart_metrics(parse("{4}B2h[2:1],E"))["distinct_tags"], 1)
        self.assertEqual(simai.chart_metrics(parse("{4}Ch[2:1],E"))["distinct_tags"], 0)
        staggered = parse("{8}E7h[8:3],1,2/E6h[2:1],1,2,E")
        self.assertIn(("bound-hand", 0.5, 2), simai.detect_patterns(staggered))
        self.assertEqual(simai.chart_metrics(staggered)["bound_gap_p5"], .25)

    def test_metrics(self):
        chart = parse("{8}1h[2:1]/8,8,8,8,,,,,1h[2:1]/8,8,8,8,E")
        metrics = simai.chart_metrics(chart)
        self.assertEqual(tuple(metrics), simai.METRIC_NAMES)
        self.assertEqual(metrics["notes"], 10)
        self.assertEqual(metrics["duration"], 2.75)
        self.assertEqual(metrics["min_gap_p5"], .25)
        self.assertEqual(metrics["jack_gap"], .25)
        self.assertEqual(metrics["bound_gap_p5"], .25)
        self.assertAlmostEqual(metrics["bound_rate"], 4 / 2.75)
        self.assertEqual(metrics["repeat_ratio"], .5)
        self.assertEqual(metrics["each_ratio"], .25)

    def test_effort_metrics_see_runs_the_average_hides(self):
        # Both have 32 hits in 8 beats at 120 BPM; only the second runs without a break.
        broken = simai.chart_metrics(parse("{32}" + "1,8,1,8,1,8,1,8,,,,,,,,," * 4 + "E"))
        steady = simai.chart_metrics(parse("{16}" + "1,8,1,8,1,8,1,8," * 4 + "E"))
        self.assertEqual((broken["longest_run"], broken["run_share"]), (8, 1))
        self.assertEqual((steady["longest_run"], steady["run_share"]), (0, 0))  # 125 ms apart
        faster = simai.chart_metrics(simai.parse_chart("(130){16}" + "1,8,1,8,1,8,1," * 4 + ",1,E"))
        self.assertEqual((faster["longest_run"], faster["run_share"]), (28, 28 / 29))
        pairs = simai.chart_metrics(simai.parse_chart("(130){16}1/8,2/7,1/8,2/7,1/8,2/7,1/8,E"))
        self.assertEqual((pairs["longest_run"], pairs["run_share"]), (7, 0))
        self.assertEqual(pairs["peak15"], 7 / 15)

    def test_w15_reports_pairs_that_touch_a_fast_alternating_run(self):
        def pairs(body, bpm=200):  # a 16th is 75 ms
            chart = simai.parse_chart(f"({bpm}){{16}}{body},E")
            return [f.beat for f in simai.check_chart(chart, first=2, profiles={}) if f.code == "W15"]

        self.assertEqual(pairs("1,8,1,8,2/7"), [1])
        self.assertEqual(pairs("1/8,7,2,6,3"), [0])
        self.assertEqual(pairs("1,8,1,8,2/7", bpm=160), [])  # 94 ms
        self.assertEqual(pairs("1,8,1,8,,2/7"), [])  # the last 16th before the pair is empty
        self.assertEqual(pairs("8,1,2,3,4/6"), [])  # the sweep glides into 4
        self.assertEqual(pairs("8,1,8,1,5/6"), [])  # the other palm takes the pair
        self.assertEqual(pairs("8,1,8,1,2"), [])

    def test_linked_slides_need_three_separate_slides_end_to_start(self):
        def lengths(body):
            return [len(phrase) for phrase in simai.linked_slides(parse(body + "E"))]

        self.assertEqual(lengths("{4}8<4[4:1],4>8[4:1],8-5[4:1],5-1[4:1],,,"), [4])
        self.assertEqual(lengths("{4}8<4[4:1],4>8[4:1],,,,"), [])  # only two
        self.assertEqual(lengths("{4}8<4[4:1],5>1[4:1],2-5[4:1],,,"), [])  # not on the end button
        self.assertEqual(lengths("{4}8-4-1-5[4:3],,,,,"), [])  # one slide with corners
        self.assertEqual(lengths("{4}8-4-1[4:1],1-5[4:1],5-2[4:1],,,"), [3])  # it can start the phrase
        self.assertEqual(lengths("{4}8-4[4:1],,,,4-1[4:1],,,,1-5[4:1],,,"), [])  # two beats too late

    def test_flat_chart_warning_needs_two_low_metrics(self):
        bands = dict(p5=0, p10=0, p50=0, p90=1e9, p95=1e9)
        metrics = {name: bands for name in simai.METRIC_NAMES}
        chart = simai.parse_chart("(130){16}1,8,1,8,1,8,1,8,E")
        for limits, flat in (({"longest_run": 9}, False), ({"longest_run": 9, "peak15": 1}, True),
                             ({"longest_run": 8, "peak15": 1}, False)):
            with self.subTest(limits):
                profile = {"n": 9, "metrics": metrics | {k: bands | {"p10": v} for k, v in limits.items()}}
                profiles = {"groups": {"master": {"14": profile}, "expert": {}}}
                codes = [f.code for f in simai.check_chart(chart, first=2, level="14", profiles=profiles)]
                self.assertEqual("W14" in codes, flat)

    def test_profile_lookup_and_model_features(self):
        metrics = simai.chart_metrics(parse("{4}1,,1,E"))
        names = ("notes", "log_nps", "inv_jack_gap")
        self.assertEqual(simai.level_features(metrics, names), (2, 0.6931471805599453, 1))
        profile = {"n": 10, "metrics": {}}
        group = {"groups": {"expert": {"10": profile}, "master": {}}}
        data = profile_document(group, model={
            "feature_names": names, "means": [0, 0, 0], "deviations": [2, 1, 1],
            "weights": [.3, 0, .5], "intercept": 10,
        })
        with tempfile.TemporaryDirectory() as tmp, patch.object(simai, "DATA_DIR", Path(tmp)):
            self.assertIsNone(simai.estimate_level(metrics))
            (Path(tmp) / "profiles.json").write_text(json.dumps(data), encoding="utf-8")
            self.assertAlmostEqual(simai.estimate_level(metrics), 10.8)
            self.assertEqual(simai.get_profile(simai.load_profiles(), 4, "9+"), profile)

    def test_missing_modern_level_falls_back_to_same_level_in_all(self):
        low = {"n": 25, "metrics": {}}
        near = {"n": 12, "metrics": {}}
        modern = {"groups": {"expert": {"10": near}, "master": {}},
                  "bias": {"expert": {"10": {"n": 12, "error": .17}}}}
        full = {"groups": {"expert": {"8+": low, "10": near | {"n": 45}}, "master": {}},
                "bias": {"expert": {"10": {"n": 45, "error": -.07}}}}
        with tempfile.TemporaryDirectory() as tmp, patch.object(simai, "DATA_DIR", Path(tmp)):
            (Path(tmp) / "profiles.json").write_text(json.dumps(profile_document(modern, full)),
                                                     encoding="utf-8")
            view = simai.load_profiles()
            all_view = simai.load_profiles("all")
        self.assertEqual(view["era"], "modern")
        self.assertEqual(simai.get_profile(view, 4, "8+"), low | {"era": "all"})
        self.assertEqual(simai.get_profile(view, 4, "9+"), near)
        self.assertEqual(simai.get_profile(all_view, 4, "10")["n"], 45)
        self.assertEqual(simai.level_bias(view, 4, "10"), .17)
        self.assertEqual(simai.level_bias(all_view, 4, "10"), -.07)

    def test_check_and_stats_explain_when_a_level_uses_all(self):
        bands = {q: 0 for q in ("p5", "p10", "p50", "p90", "p95")}
        profile = {"n": 10, "metrics": {key: bands for key in simai.METRIC_NAMES}}
        full = {"groups": {"expert": {"8+": profile}, "master": {}}}
        with tempfile.TemporaryDirectory() as tmp, patch.object(simai, "DATA_DIR", Path(tmp)):
            file = Path(tmp) / "maidata.txt"
            file.write_text("&first=1\n&inote_4=(120){4}1b,1,,,E", encoding="utf-8")
            model = {"feature_names": ["notes"], "means": [0], "deviations": [1],
                     "weights": [0], "intercept": 9}
            (file.parent / "profiles.json").write_text(json.dumps(profile_document({}, full, model=model)),
                                                       encoding="utf-8")
            for flags, expected in (([], "Using all era profile for level 8+."),
                                    (["--era", "all"], "")):
                out = io.StringIO()
                err = io.StringIO()
                with redirect_stdout(out), redirect_stderr(err):
                    self.assertEqual(simai.main(["check", str(file), "--diff", "4", "--level", "8+",
                                                 "--json", *flags]), 0)
                self.assertIsInstance(json.loads(out.getvalue()), list)
                self.assertEqual(err.getvalue().strip(), expected)
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(simai.main(["stats", str(file), "--diff", "4", "--level", "8+"]), 0)
            self.assertIn("profile: 10 charts, era all", out.getvalue())

    def test_patterns_cli_filters_ranks_and_samples_distinct_songs(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(simai, "DATA_DIR", Path(tmp)):
            choices = Path(tmp) / "patterns.jsonl"
            base = {"tags": ["trill"], "level": "13", "bpm": 180, "designer": "",
                    "group": "master", "simai": "{16}1,8,1,8,", "version": "FESTiVAL", "modern": True}
            entries = [base | {"id": f"near{i}", "song": f"S{i // 2}", "bpm": 180 + i}
                       for i in range(8)]
            entries += [
                base | {"id": "other-tag", "tags": ["sweep"], "song": "Other"},
                base | {"id": "far-level", "level": "12+", "song": "FarL"},
                base | {"id": "far-bpm", "bpm": 200, "song": "FarB"},
                base | {"id": "other-diff", "group": "expert", "song": "OtherD"},
                base | {"id": "older", "tags": ["older-trill"], "version": "DX", "modern": False, "song": "Older"},
                base | {"id": "unknown", "tags": ["older-trill"], "version": None, "modern": False,
                        "song": "Unknown"},
            ]
            with choices.open("w", encoding="utf-8") as file:
                for entry in entries:
                    print(json.dumps(entry), file=file)

            def select(seed):
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(simai.main(["patterns", "--tag", "trill", "--level", "13",
                                                 "--bpm", "180", "--limit", "2", "--diff", "5",
                                                 "--seed", str(seed)]), 0)
                headers = out.getvalue().splitlines()[::2]
                self.assertEqual(len(headers), 2)
                self.assertTrue(all(line.startswith("near") for line in headers))
                self.assertTrue(all("FESTiVAL" in line for line in headers))
                self.assertEqual(len({line.split()[1] for line in headers}), 2)
                return headers

            self.assertEqual(select(0), select(0))
            self.assertNotEqual(select(0), select(1))
            with redirect_stderr(io.StringIO()):
                self.assertEqual(simai.main(["patterns", "--tag", "unknown"]), 2)
                self.assertEqual(simai.main(["patterns", "--tag", "older-trill"]), 2)
            older = io.StringIO()
            with redirect_stdout(older):
                self.assertEqual(simai.main(["patterns", "--tag", "older-trill", "--era", "all"]), 0)
            self.assertIn("180 BPM, DX)", older.getvalue())
            self.assertIn("180 BPM, unknown version)", older.getvalue())

    def test_arrangement_habits(self):
        chart = parse("{4}1b/8,2-4[8:1],3/6,4,\n"
                      "{4}1/2,5>6[8:1]b,7/8,8b,\n"
                      "{1},\n{1}2$,E")
        self.assertEqual(simai.chart_habits(chart), {
            "mirror_pairs": .5, "neighbor_pairs": .5, "mirror_run": 2,
            "short_lines": .5, "ring_slides": .5, "rests": 1, "sparse_measures": .5,
            "rhythm_reuse": .5, "grouped_stars": 2/3, "lone_breaks": 1/3,
            "instants_per_sec": 1.5,
        })

    def test_stats_compares_habits_and_shapes_separately_from_level(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(simai, "DATA_DIR", Path(tmp)):
            root = Path(tmp)
            file = root / "maidata.txt"
            file.write_text("&lv_5=13\n&inote_5=(120){4}1-3[8:1],2,3,4,\n{1}8b,\nE",
                            encoding="utf-8")
            bands = dict(p5=0, p10=0, p50=1, p90=4, p95=5)
            profile = {"n": 8, "metrics": {n: bands for n in simai.METRIC_NAMES}}
            profile["metrics"]["jack_gap"] = bands | {"p90": 10, "p95": 10}
            data = {
                "groups": {"master": {"13": profile}, "expert": {}},
                "placement": {"master": {"slide_shapes": {"-": .5, "^": .5}}},
                "habits": {"expert": {}, "master": {"13": {"n": 8, "metrics": {
                    "short_lines": {"p10": .1, "p50": .2, "p90": .9}}}}, "remaster": {}},
                "touch_holds": {"since": "CiRCLE PLUS",
                                "master": {"n": 39, "share_of_charts": 28/39, "p50": 2, "p90": 10}},
            }
            profile_file = root / "profiles.json"
            model = {"feature_names": ["notes", "nps", "log_nps", "breaks"], "means": [0, 0, 0, 0],
                     "deviations": [1, 1, 1, 1], "weights": [.2, .2, .2, 0], "intercept": 10}
            profile_file.write_text(json.dumps(profile_document(data, model=model)), encoding="utf-8")

            def stats(*flags):
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(simai.main(["stats", str(file), "--diff", "5", *flags]), 0)
                return out.getvalue()

            full = stats("--level", "13")
            self.assertIn("22/23 metrics ok", full)
            self.assertIn("Level drivers vs. profile medians: notes +1.00 levels, nps +0.62 levels", full)
            self.assertIn("Slide shapes (chart/official): - 100.0%/50.0%", full)
            self.assertIn("short_lines: 1  0.1/0.2/0.9  high", full)
            self.assertIn("short_lines: 1  0.1/0.2/0.9  high", stats())
            self.assertIn("profile: 8 charts, era all", stats("--level", "13", "--era", "all"))
            self.assertIn("Touch holds: 0 on C, 0 moments off center (official Master charts since "
                          "CiRCLE PLUS: 72% use them, p50 2, p90 10)", full)
            sliced = stats("--level", "13", "--measures", "2-2")
            self.assertIn("notes: 1", sliced)
            self.assertIn("8 100.0%", sliced)
            self.assertNotIn("metrics ok", sliced)
            self.assertNotIn("Level drivers", sliced)
            self.assertIn("Measures 2-2: 1.00 hit instants/measure, 0.50 hits/s, 0 slides, 1 BREAKs", sliced)
            data.pop("habits")
            profile_file.write_text(json.dumps(profile_document(data, model=model)), encoding="utf-8")
            raw = stats("--level", "13")
            self.assertIn("Habits:\n", raw)
            self.assertIn("short_lines: 1\n", raw)

    def test_stats_touch_holds_count_moments_and_respect_range(self):
        chart = parse("{4}Ch[2:1]/B4h[2:1]/B5h[2:1],B2h[2:1],,,\n{1}Ch[4:1],E")
        for range_, expected in ((None, "2 on C, 2 moments"), (range(2, 3), "1 on C, 0 moments")):
            out = io.StringIO()
            with redirect_stdout(out), patch.object(simai, "load_profiles", return_value=None):
                simai._show_stats(chart, 5, None, range_)
            self.assertIn(f"Touch holds: {expected} off center", out.getvalue())

    def test_stats_range_respects_holds_started_before_it(self):
        chart = parse("{4},,,1h[1:1],\n{8}8,7,8,7,8,7,8,7,E")
        out = io.StringIO()
        with redirect_stdout(out), patch.object(simai, "load_profiles", return_value=None):
            simai._show_stats(chart, 5, None, range(2, 3))
        self.assertIn("notes: 8", out.getvalue())
        self.assertIn("bound_gap_p5: 0.25", out.getvalue())
        self.assertIn("bound-hand", out.getvalue())

    def test_densest_window_slides_across_reporting_blocks(self):
        chart = parse("{1},\n{1}1,\n" + "{4}1/8,2/7,3/6,4/5,\n" * 8 + "E")
        out = io.StringIO()
        with redirect_stdout(out):
            simai._measure_stats(chart, range(1, 11), chart.notes, simai.detect_patterns(chart))
        self.assertIn("Measures 1-8:", out.getvalue())
        self.assertIn("Measures 9-10:", out.getvalue())
        self.assertIn("Densest 8-measure window: 3-10 (4.00 hits/s)", out.getvalue())

    def test_cli_profiles_and_findings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            file = root / "maidata.txt"
            file.write_text("&first=1.5\n&inote_5=(180){4}1-2[8:1],1/3/5,1w4[4:1],E\n", encoding="utf-8")
            output = io.StringIO()
            errors = io.StringIO()
            with patch.object(simai, "DATA_DIR", root), redirect_stdout(output), redirect_stderr(errors):
                self.assertEqual(simai.main(["check", str(file), "--diff", "5", "--level", "13", "--json"]), 1)
            findings = json.loads(output.getvalue())
            self.assertEqual([f["code"] for f in findings if f["code"].startswith("E")], ["E02", "E05", "E02"])
            self.assertNotIn("W06", [f["code"] for f in findings])
            self.assertIn("Profile data unavailable", errors.getvalue())


class ChartClockTests(unittest.TestCase):
    def test_positions_after_a_tempo_change_stay_readable(self):
        chart = simai.parse_chart("(185){4},,,,(151.693),,,,(185){16},,,1,E")
        clock = simai._ChartClock(chart)
        self.assertEqual(clock.beat(round(chart.notes[0].sec, 7)), Fraction(35, 4))


class TimingWarningTests(unittest.TestCase):
    @staticmethod
    def reach_profile():
        sensitive = {kind: [2] * len(simai.REACH_MS) for kind in simai.REACH_KINDS}
        tolerant = {kind: [3] * len(simai.REACH_MS) for kind in simai.REACH_KINDS}
        groups = {"expert": {"pooled": tolerant, "levels": {"<11": sensitive}},
                  "master": {"pooled": tolerant}}
        return {"reach": {"warning": groups, "habit": groups}}

    def test_fast_w12_uses_transition_and_level_bands(self):
        chart = parse("{16}7,1,3/6,1/7,E")
        profiles = self.reach_profile()

        def warnings(diff, level):
            return [f for f in simai.check_chart(chart, diff=diff, habit_level=level,
                                                  profiles=profiles) if f.code == "W12"]

        expert = warnings(4, "10+")
        self.assertEqual([(f.beat, f.token) for f in expert],
                         [(Fraction(1, 2), "3/6"), (Fraction(3, 4), "1/7")])
        self.assertIn("1.1+1/4 1 → 1.1+1/2 3/6: a hand goes 2 buttons in 125 ms", expert[0].message)
        self.assertEqual(warnings(4, "11"), [])
        self.assertEqual(warnings(5, "13"), [])
        habits = simai.chart_habits(chart, reach=profiles["reach"], diff=4, level="10+")
        self.assertEqual(habits["far_moves"], 1)
        self.assertEqual(habits["instants_per_sec"], 4 / .375)

    def test_reach_reads_joins_into_pairs_only(self):
        def moves(text):
            return [(m.kind, m.distance) for m in simai.reach_transitions(parse(text))]

        self.assertEqual(moves("{8}1,4,2,E"), [])
        self.assertEqual(moves("{8}3/7,4/6,E"), [("pair-pair", 1)])
        self.assertEqual(moves("{8}1/7,4/6,E"), [("pair-pair", 3)])
        # The waiting left hand takes 7, so the right hand only steps from 2 to 3.
        self.assertEqual(moves("{8}7,2,3/7,E"), [("tap-pair", 1)])
        # The left hand taps 7 and must cross to 2, because the right holds 4.
        self.assertEqual(moves("{8}4,7,2/4,E"), [("tap-pair", 3)])
        for op in ("rotate:3", "mirror-lr"):
            chart = parse("{8}4,7,2/4,E")
            chart.notes = simai.transform(chart.notes, op)
            self.assertEqual([m.distance for m in simai.reach_transitions(chart)], [3])

    def test_w12_allows_the_same_move_with_more_time(self):
        chart = parse("{16}1/3,5/7,,,1/3,E")
        profiles = self.reach_profile()
        profiles["reach"]["warning"]["expert"]["pooled"]["pair-pair"] = [2, 2] + [5] * 6
        warnings = [f for f in simai.check_chart(chart, diff=4, profiles=profiles) if f.code == "W12"]
        self.assertEqual([f.beat for f in warnings], [Fraction(1, 4)])

    def test_habit_can_mark_a_move_that_is_not_a_warning(self):
        chart = parse("{16}1/3,5/7,E")
        profiles = self.reach_profile()
        profiles["reach"]["warning"] = profiles["reach"]["warning"] | {
            "expert": profiles["reach"]["warning"]["master"],
        }
        self.assertNotIn("W12", [f.code for f in simai.check_chart(
            chart, diff=4, habit_level="10", profiles=profiles
        )])
        self.assertEqual(simai.chart_habits(
            chart, diff=4, level="10", reach=profiles["reach"]
        )["far_moves"], 1)

    def test_hands_shows_same_w12_join_only_in_destination_range(self):
        chart = parse("{16}" + "," * 15 + "1/3,\n{16}5/7,1/3,E")
        out = io.StringIO()
        with redirect_stdout(out):
            simai._show_hands(chart, range(2, 3), profiles=self.reach_profile(), diff=4, level="10")
        result = out.getvalue()
        self.assertIn("W12 local reach:", result)
        self.assertIn("W12 1.4+3/4 1/3 → 2.1 5/7", result)
        out = io.StringIO()
        with redirect_stdout(out):
            simai._show_hands(chart, range(1, 2), profiles=self.reach_profile(), diff=4, level="10")
        self.assertIn("W12 local reach:\n  none", out.getvalue())

    def test_touch_occurrences_and_share_count_instants_and_touches_with_holds(self):
        chart = parse("{16},C,,,A1/B1,,,A2,A3,,,,,B2,B3,,\n{16},Ch[16:1],,,E")
        limits = {kind: dict(count=0, share=0) for kind in
                  ("isolated_half", "isolated_other", "run_crossing", "run_within")}
        profiles = {
            "touch_timing": {"master": {"pooled": limits}},
            "habits": {"master": {"13": {"metrics": {"touch_on_beat": {"p10": .4}}}}},
        }
        findings = [f for f in simai.check_chart(chart, profiles=profiles, habit_level="13")
                    if f.code == "W13"]
        self.assertEqual([f.beat for f in findings[:-1]],
                         [Fraction(1, 4), Fraction(13, 4), Fraction(17, 4)])
        self.assertIn("through 1.4+1/2", findings[1].message)
        self.assertIn("2/7 touch instants on the beat", findings[-1].message)
        self.assertAlmostEqual(simai.chart_habits(chart)["touch_on_beat"], 2 / 7)
        self.assertNotIn("touch_on_beat", simai.chart_habits(parse("{8}C,C,C,C,E")))

    def test_touch_warning_prefers_an_isolated_exception_to_recurring_cues(self):
        chart = parse("{16},C,,,,,,,,,,,,,,,\n{16},C,,,,,,,,C,,,,,,,E")
        profiles = {"touch_timing": {"master": {"pooled": {
            "isolated_other": {"count": 2, "share": .25},
        }}}}
        warnings = [f for f in simai.check_chart(chart, profiles=profiles) if f.code == "W13"]
        self.assertEqual([f.beat for f in warnings], [Fraction(25, 4)])

    def test_touch_timing_does_not_warn_for_an_ordinary_master_pickup(self):
        chart = parse("{8},C,C,,,,,A1,A2,,E")
        profiles = {"touch_timing": {"master": {"pooled": {
            "run_crossing": {"count": 0, "share": 0},
            "run_within": {"count": 1, "share": .25},
        }}}}
        self.assertNotIn("W13", [f.code for f in simai.check_chart(chart, profiles=profiles)])


class TempoChangeTests(unittest.TestCase):
    STEP = 0.005

    def clicks(self, *parts):
        """Flux of a drum pattern; each part is (BPM, beats, seconds of silence before it)."""
        rng = np.random.default_rng(1)
        hits, now = [], 0.0
        for bpm, beats, pause in parts:
            now += pause
            hits += [(now + i * 30 / bpm, (4, 1, 3, 1)[i % 4]) for i in range(2 * beats)]
            now += beats * 60 / bpm
        flux = rng.random((round(now / self.STEP), 3)) * 0.1
        for time, strength in hits:
            flux[min(round((time + analyze_audio.GRID_BIAS_S) / self.STEP), len(flux) - 1)] += strength
        return flux

    def tempo_map(self, flux):
        spans = analyze_audio.find_tempo_changes(flux, self.STEP)
        weight = analyze_audio.beat_weight(flux @ analyze_audio.BAND_WEIGHTS)
        return spans and analyze_audio.join_tempo_spans(spans, 0.0, weight, self.STEP)

    def test_constant_tempo_has_no_changes(self):
        self.assertEqual(self.tempo_map(self.clicks((150, 200, 0))), [])

    def test_change_lands_on_the_bar_where_both_beats_meet(self):
        grid = self.tempo_map(self.clicks((150, 96, 0), (190, 96, 0), (150, 96, 0)))
        exact = [(b, v) for b, v in zip(grid.beats, grid.bpms) if b % 4 == 0]
        self.assertEqual(exact, [(0, 150), (96, 190), (192, 150)])
        self.assertAlmostEqual(float(grid.time_at(192)), 96 * 60 / 150 + 96 * 60 / 190, delta=0.01)

    def test_pause_moves_the_grid_though_the_tempo_returns(self):
        grid = self.tempo_map(self.clicks((150, 96, 0), (150, 96, 0.5)))
        beats = grid.beat_at(38.9 + 0.4 * np.arange(10, 90))
        np.testing.assert_allclose(2 * beats, np.rint(2 * beats), atol=0.06)

    def test_map_text_uses_measure_and_beat(self):
        changes = analyze_audio.bpm_changes("150,17:225,29.3+1/2:150.5")
        self.assertEqual(changes, [(0, 150), (64, 225), (Fraction(229, 2), 150.5)])
        self.assertEqual([analyze_audio.measure_beat(b) for b, _ in changes], ["1.1", "17.1", "29.3+1/2"])
        for text in ("0", "nan", "17:150", "150,16", "150,17:225,9:100", "150,2.1+1/0:100", "150,x:3"):
            with self.subTest(text), self.assertRaises(argparse.ArgumentTypeError):
                analyze_audio.bpm_changes(text)

    def test_loud_return_compares_the_measures_after_a_stop(self):
        times = 2.0 * np.arange(25)
        loudness = np.array([8.0] * 8 + [0.0] * 2 + [8.0] * 14)
        per_bar = np.array([8] * 8 + [0] * 2 + [4] * 8 + [8] * 6)
        row, = analyze_audio.loud_returns(per_bar, loudness, times, 5)
        self.assertEqual((row["start"], row["end"], row["status"]), (11, 18, "under"))
        self.assertAlmostEqual(row["ratio"], 4 / (per_bar.sum() / 24))
        per_bar[10:18] = 10
        self.assertEqual(analyze_audio.loud_returns(per_bar, loudness, times, 5)[0]["status"], "ok")
        self.assertEqual(analyze_audio.loud_returns(per_bar, np.full(24, 8.0), times, 5), [])
        self.assertEqual(analyze_audio.loud_returns(np.zeros(24), loudness, times, 5), [])

        # Exactly eight measures after the stop are enough, seven are not.
        for bars, found in ((12, 1), (11, 0)):
            ending = np.array([8.0] * 3 + [0.0] + [8.0] * (bars - 4))
            self.assertEqual(len(analyze_audio.loud_returns(np.full(bars, 4), ending, times[:bars + 1], 5)), found)

    def test_melody_reads_a_soft_trill_under_a_held_note(self):
        rate = 24000
        time = np.arange(3 * rate) / rate
        audio = 0.4 * np.sin(2 * np.pi * 349.2 * time)
        for i in range(16):  # D#5 and F5 in turn, 65 ms each, from 1 s
            at = time - 1 - i * 0.065
            audio += np.where(at >= 0, 0.2 * np.exp(-at / 0.05), 0) * np.sin(
                2 * np.pi * (622.3 if i % 2 == 0 else 698.5) * time)
        notes = analyze_audio.melody_notes(audio.astype(np.float32), rate, 0.9, 2.1)
        self.assertEqual([n.pitch for n in notes], [75, 77] * 8)
        for i, note in enumerate(notes):
            self.assertLess(abs(note.sec - 1 - i * 0.065), 0.02)

    def test_accents_find_a_syncopated_figure_under_steady_drums(self):
        rate = 24000
        random = np.random.default_rng(1)
        audio = np.zeros(17 * rate)

        def add(sec, sound):
            at = round(sec * rate)
            audio[at:at + len(sound)] += sound

        decay = np.exp(-np.arange(2400) / 500)
        chord = sum(np.sin(2 * np.pi * f * np.arange(2400) / rate) for f in (330, 440, 554)) * decay * 0.3
        for slot in range(128):
            add(slot / 8, random.normal(0, 0.05, 2400) * decay)  # a hi-hat on every 16th
            if slot % 16 in (0, 8, 11, 14):
                add(slot / 8, chord)
        grid = analyze_audio.TempoMap.from_changes(0, [(0, 120)])
        profile = analyze_audio.accent_profile(audio.astype(np.float32), rate, grid, list(range(1, 9)))
        self.assertEqual(sorted(np.argsort(profile)[-4:]), [0, 8, 11, 14])
        # One repeat that is silent except for two stray hits must not outvote the others.
        sparse = audio.copy()
        sparse[8 * rate - 1200:10 * rate] = 0
        for slot in (2, 5):
            sparse[round((8 + slot / 8) * rate):][:2400] += chord
        for measures in (range(1, 9), range(3, 7)):
            profile = analyze_audio.accent_profile(sparse.astype(np.float32), rate, grid, list(measures))
            self.assertEqual(sorted(np.argsort(profile)[-4:]), [0, 8, 11, 14])
            self.assertLess(profile.max(), 10)
        silent = analyze_audio.accent_profile(np.zeros(17 * rate, np.float32), rate, grid, [1, 2])
        self.assertEqual(silent.max(), 0)
        for text in ("", "0,2", "a"):
            with self.subTest(text), self.assertRaises(argparse.ArgumentTypeError):
                analyze_audio.measure_list(text)
        self.assertEqual(analyze_audio.measure_list("20,18"), [18, 20])

    def test_start_line_counts_clicks_over_the_music(self):
        power = np.r_[np.zeros(100), np.ones(900)]
        features = analyze_audio.AudioFeatures(np.zeros((1000, 3)), power, 0.01, 10, np.zeros((1, 12)), 1, {})
        for first, expected in ((1.0, "4 of the 4"), (0.5, "3 of the 4"), (0.0, "2 of the 4"), (-0.5, "1 of the 4"),
                                (-1.0, "clicks ok")):
            out = io.StringIO()
            with redirect_stdout(out):
                analyze_audio.print_start(features, first, 0.5, "m001")
            self.assertIn(expected, out.getvalue())

    def test_lead_in_delays_every_sound_and_never_overwrites(self):
        import soundfile
        rate = 48000
        audio = np.zeros((rate, 2), dtype=np.float32)
        audio[4800:] = 0.5 * np.sin(np.arange(rate - 4800) * 0.2)[:, None]
        with tempfile.TemporaryDirectory() as tmp:
            for suffix in (".wav", ".mp3"):
                source, out = Path(tmp) / f"a{suffix}", Path(tmp) / f"b{suffix}"
                soundfile.write(source, audio, rate)
                analyze_audio.add_silence(source, out, 1.5)
                starts = [np.argmax(np.abs(soundfile.read(path)[0][:, 0]) > 0.1) / rate for path in (source, out)]
                self.assertAlmostEqual(starts[1] - starts[0], 1.5, delta=0.001)
                with self.assertRaises(FileExistsError):
                    analyze_audio.add_silence(source, out, 1.5)

    def test_grid_fit_tells_a_wrong_bpm_from_a_wrong_start(self):
        beats = np.arange(0, 128, 0.5)
        peaks = [(1 + beats * 60 / 150, np.ones(len(beats)))]

        def late(first, bpm):
            grid = analyze_audio.TempoMap.from_changes(first, [(0, bpm)])
            return [row["late_ms"] for row in analyze_audio.grid_fit(peaks, grid, 1 + 126 * 60 / 150)]

        self.assertEqual(late(1, 150), [0] * 8)
        self.assertEqual(late(0.96, 150), [40] * 8)
        drift = late(1, 150.2)
        self.assertEqual(drift, sorted(drift))
        self.assertGreater(drift[-1], 50)
        self.assertEqual(analyze_audio.grid_fit([(np.empty(0), np.empty(0))],
                         analyze_audio.TempoMap.from_changes(0, [(0, 150)]), 6)[0]["late_ms"], None)

    def test_moving_the_first_bar_keeps_every_change_in_place(self):
        grid = analyze_audio.TempoMap.from_changes(1.0, [(0, 120), (8, 240)])
        for shift in (-1.5, 0.5, 4, 9):
            with self.subTest(shift):
                moved = grid.moved(shift)
                times = float(grid.time_at(shift)) + np.array([0, 0.3, 2, 6])
                np.testing.assert_allclose(moved.beat_at(times), grid.beat_at(times) - shift)
                np.testing.assert_allclose(moved.time_at(moved.beat_at(times)), times)
                self.assertTrue((np.diff(moved.beats) > 0).all())
        self.assertEqual(list(grid.moved(-1.5).bpms), [120, 240])


class MinerTests(unittest.TestCase):
    def test_reach_limits_follow_the_tail_and_borrow_sparse_buckets(self):
        tally = {("tap-pair", 0, 0): 196, ("tap-pair", 0, 2): 3, ("tap-pair", 0, 3): 1}
        pooled = mine_corpus.reach_limits([tally], .02)
        self.assertEqual(pooled["tap-pair"][:2], [3, 5])
        sparse = mine_corpus.reach_limits([{("tap-pair", 0, 0): 50}], .02, pooled)
        self.assertEqual(sparse["tap-pair"][:2], [3, 5])
        self.assertEqual(mine_corpus.reach_limits([tally], .03)["tap-pair"][:2], [2, 5])

    def test_version_comes_from_top_level_and_gates_touch_hold_examples(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for version, index, name, touch_example in (
                    ("27. CiRCLE PLUS", 27, "CiRCLE PLUS", True),
                    ("25A. Playlists", 25, "Playlists", False),
                    ("Unknown", 0, None, False)):
                with self.subTest(version=version):
                    file = root / version / "28. Not a version" / "maidata.txt"
                    file.parent.mkdir(parents=True)
                    file.write_text("&title=Example\n&lv_5=13\n"
                                    "&inote_5=(120){8}B2h[2:1],8,7,8,7,,,,E", encoding="utf-8")
                    row, = mine_corpus.analyze_file((str(file), str(root), ()))
                    self.assertEqual((row["meta"]["version_index"], row["meta"]["version"]), (index, name))
                    self.assertEqual(row["tags"]["touch-hold"], 1)
                    self.assertEqual(any("touch-hold" in c["tags"] for c in row["candidates"]), touch_example)

    def test_snippet_caps_are_per_era_and_dedupe_in_favor_of_modern(self):
        def candidate(index, index_in_chart, version):
            return {"id": f"{version}-{index}", "song_id": str(index), "tags": ["jack"], "band": "13",
                    "version_index": version, "start": "1", "shapes": "none", "rhythm": "1/4",
                    "designer": "", "bpm_bucket": 8, "level": "13", "notes": 4, "max_divisor": 16,
                    "simai": f"{{16}}1,1,1,2h[96:{index_in_chart}],", "cover": {"jack": .75},
                    "touch_features": {}}

        modern = [candidate(i, i, 20) for i in range(1, 31)]
        old = [candidate(30 + i, i, 19) for i in range(1, 46)]
        picked = mine_corpus.select_snippets(old + modern)
        self.assertEqual([p["version_index"] for p in picked], [20] * 30 + [19] * 10)
        self.assertTrue(all(p not in picked for p in old[:30]))


class MajdataTests(unittest.TestCase):
    def test_holds_and_slides_count_at_their_end(self):
        body = "{4}1,2b,3h[4:1],4-8[4:1],B1,,E"
        events = majdata.score_events(parse(body))
        self.assertEqual(events, [(0, "tap"), (.5, "break"), (1.5, "hold"), (1.5, "tap"), (2, "touch"),
                                  (2.5, "slide")])
        # Weights 1 + 5 of 13, plus the bonus for the only BREAK.
        self.assertAlmostEqual(majdata.score_at(events, 2)[0], 600 / 13 + 1)
        self.assertAlmostEqual(majdata.score_at(events, len(events))[0], 101)
        plain = majdata.score_events(parse(body.replace("b", "")))
        self.assertAlmostEqual(majdata.score_at(plain, len(plain))[0], 100)

    def test_counter_changes_between_two_frames(self):
        frame = majdata.counter_frame(64.999)
        self.assertEqual(frame, 3901)
        self.assertEqual(majdata.ass_time(frame), "0:01:05.01")
        for frame in range(1, 1300):
            hours, minutes, seconds = majdata.ass_time(frame).split(":")
            time = int(hours) * 3600 + int(minutes) * 60 + float(seconds)
            self.assertTrue((frame - 1) / 60 < time < frame / 60, frame)

    def test_live_counters_start_with_the_notes_before_a_clip(self):
        events = [(0, "tap"), (1, "tap"), (4, "tap")]
        combo = [line for line in majdata.live_lines(events, -2) if "\\pos(704," in line]
        self.assertEqual([line.rsplit("}", 1)[1] for line in combo], ["2", "3"])
        self.assertIn(",0:00:00.00,0:00:02.01,", combo[0])

    def test_titles_cannot_inject_ass_and_fit_the_width(self):
        text = majdata.ass_text(r"a{b}\N" + "\n c")
        self.assertNotRegex(text, r"(?<!\\)[{}]")
        self.assertNotIn(r"\N", text)
        self.assertNotIn("\n", text)
        for title in ("とても長いタイトル" * 7, "W" * 60, "Short", ""):
            for bold in (False, True):
                with self.subTest(title=title, bold=bold):
                    value, size = majdata.fit(title, 88, 750, bold)
                    self.assertGreaterEqual(size, 28)
                    self.assertLessEqual(majdata.text_width(value, size, bold), 750)
        self.assertEqual(majdata.fit("Short", 88, 750), ("Short", 88))

    def test_packets(self):
        self.assertEqual(majdata.play_packet(1.5, 1.0, True, True),
                         bytes.fromhex("03 000000000000f83f 0000803f 01 01"))
        self.assertEqual(
            majdata.simai_packet(.5, "花", "a", "", "13+", 4, "(120)1,"),
            b"\2" + struct.pack("<d", .5) + b"\3\0\0\0\xe8\x8a\xb1" + b"\1\0\0\0a" + b"\0\0\0\0"
            + b"\3\0\0\x0013+" + b"\4\0\0\0" + b"\7\0\0\0(120)1,")

    def test_output_names_are_valid_and_never_overwrite(self):
        self.assertEqual(majdata.safe_name("A/B: C?"), "A_B_ C_")
        self.assertEqual(majdata.safe_name("..."), "chart")
        with tempfile.TemporaryDirectory() as temp:
            first = majdata.unused_path(Path(temp), "A")
            self.assertEqual(first.name, "A.mp4")
            first.touch()
            self.assertEqual(majdata.unused_path(Path(temp), "A").name, "A (2).mp4")


if __name__ == "__main__":
    unittest.main()
