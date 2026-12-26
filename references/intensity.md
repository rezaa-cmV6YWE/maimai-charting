# Intensity

How to make a chart as hard as its level and put the hard part where the music explodes. Read this for Master 13 and up and for Expert 12 and up, before you write the plan.

Numbers come from 359 official charts of the current style and, where audio is needed, from the 147 official charts with a local audio file. "Opinion" marks advice that was not measured.

## Contents

1. [The flat chart](#1-the-flat-chart)
2. [How hard, at which level](#2-how-hard-at-which-level)
3. [Finding the climax](#3-finding-the-climax)
4. [Which sounds to follow in a climax](#4-which-sounds-to-follow-in-a-climax)
5. [Setting a budget](#5-setting-a-budget)
6. [Building runs](#6-building-runs)
7. [When a player says it is too easy](#7-when-a-player-says-it-is-too-easy)

## 1. The flat chart

A generated Master 14+ (231 BPM) had a normal average, 6.45 hit instants per second, and an estimated level of 15.0. The player found it much too easy, above all at the climax. Two numbers showed why: its longest fast run had 21 hits (official 14+: 33 to 77), and 21% of its hits were in such runs (official: 29 to 50%). It was 8ths from start to end, and the climax after the stop had 0.8 of the chart's average.

- **The average does not make a chart hard. Long fast runs and one hard stretch do.** The estimated level cannot see this, because it mostly counts notes.
- Aim at the middle of `instants_per_sec` for the whole chart, but never write every section at that density. Save hits in quiet parts and spend them in the climax.

## 2. How hard, at which level

p10/p50/p90 of official charts, as printed by `stats`. Hits means hit instants. A **fast run** is a row of hits at most 120 ms apart: 16ths from 125 BPM up, 8ths only from 250 BPM up.

| Metric | Expert 12 | Expert 12+ | Master 12+ | Master 13 | Master 13+ | Master 14 | Master 14+ |
|---|---|---|---|---|---|---|---|
| `peak15`: hits per second in the hardest 15 s | 3.9/4.7/5.4 | 4.7/5.7/6.9 | 3.6/4.5/5.2 | 4.1/4.9/6.8 | 5.5/6.4/7.7 | 7.2/8.6/10.4 | 8.0/9.8/11.0 |
| `longest_run`: hits in the longest fast run | 0/10/20 | 8/15/39 | 2/5/13 | 5/12/33 | 10/18/33 | 17/33/86 | 33/56/77 |
| `run_share`: share of hits in runs of 8 or more | .00/.03/.13 | .01/.06/.15 | .00/.00/.05 | .00/.04/.16 | .02/.10/.24 | .14/.22/.40 | .29/.39/.50 |
| Runs of 8+ / 16+ / 32+ hits, middle chart | | | | 2 / 0 / 0 | 4 / 1 / 0 | 10 / 4 / 1 | 15 / 8 / 2 |

- From Master 14 up, long runs are what the level means. Below 13 they are rare, and a chart without any is normal.
- `check --level` reports **W14** when two of the three metrics are below p10. That happens to 3% of official Master 13 charts, 9% of 13+ and 14, and 2 of the 12 at 14+. Fix it. One low value is fine if the other two are near the middle.
- The "Fast runs" line of `stats` counts the runs and says where the longest ones start.

## 3. Finding the climax

A song has one or two. In official charts the hardest 15 seconds start at about 65% of the chart on Master 13 and 13+, and at 71 to 76% on 14 and 14+.

- **Where the music comes back loud after a stop.** This is the moment a player waits for. In official charts the next 8 measures have 1.1 times the chart's average on Master and 1.16 on Expert; the strongest tenth reaches 1.6 and 1.5. `analyze_audio.py --check` prints a line `music returns loud at` where a quiet measure is followed by 8 loud ones, and `under` there is a serious fault. It misses returns after a stop shorter than a measure.
- The last chorus, or a loud section that returns with more parts.
- A roll: `X` or `x` in nearly all 16 slots of the mid or high band.

**The loudness digit does not find it.** Loud songs show 8 or 9 for half their length. Ask what the song has been building toward: a stop, a riser, a thinned-out verse. If you cannot decide, ask yourself where a listener would raise their hands (opinion).

## 4. Which sounds to follow in a climax

**Follow the part that drives, not the part that sings.** A climax often has a long melody over fast drums. If you give the melody holds and slow slides and add a few 8ths, the player's hands rest exactly where the music is wildest.

Official Master charts, hardest 15 seconds against the whole chart:

| Share | 13: hardest / whole | 13+ | 14 | 14+ |
|---|---|---|---|---|
| Pairs, of hits | .21 / .30 | .18 / .27 | .13 / .23 | .16 / .21 |
| Holds, of notes | .05 / .07 | .03 / .07 | .03 / .07 | .04 / .08 |
| Slides, of notes | .10 / .15 | .07 / .13 | .05 / .10 | .05 / .09 |

So a climax has **half the holds and slides** of the rest and fewer pairs, and more single hits in fast runs. Its usual tags on 14 and 14+ are `trill` and `sweep` (about 3 of 4 charts), then `stream`, `break-run`, `axis-trill`, `jack`.

1. The run takes the drums or the fastest part.
2. The melody lives **inside** the run: a pair, BREAK or a jump to a new place on the ring where a melody note or a kick falls.
3. Slides connect two runs, or launch on a stab. They do not replace the run.

**Fill between the sounds.** "Every note answers a sound" is a rule for accents, not for the inside of a run. When kicks sound on 8ths, official charts of high levels still run in 16ths over them: of the hits in fast runs, 24% on Master 13, 22% on 13+, 18% on 14 and 13% on 14+ have no detected sound. Start the run on a strong sound, end it on one, and let its beats fall on sounds. Do not delete such hits because `--check` lists them. Outside runs, and in quiet parts, a hit without a sound is still a mistake.

**Fast songs need this most.** At 231 BPM steady 8ths are 7.7 hits per second and look busy in the numbers, but each hand moves only every 260 ms. In songs of 190 BPM and more, gaps in the hardest 15 seconds of official charts are:

| Gap | 13+ | 14 | 14+ |
|---|---|---|---|
| 16ths | 24% | 39% | 44% |
| 32nds and 24ths | 10% | 12% | 19% |
| 8ths | 35% | 26% | 23% |
| 4ths | 22% | 12% | 7% |

## 5. Setting a budget

Do this in the plan table, before any notes. Factor = density of the section divided by the chart's average.

| Section | Factor |
|---|---|
| Intro, break, stop | 0.1 to 0.4 |
| Verse, calm build | 0.6 to 0.9 |
| Normal loud section | 0.9 to 1.2 |
| Climax | see below |

These parts are a guide built from the [loudness table](music-mapping.md#9-density-rests-and-breaks). The climax is measured, p10/p50/p90:

| Hardest | Expert 12 | Expert 12+ | Master 12+ | Master 13 | Master 13+ | Master 14 | Master 14+ |
|---|---|---|---|---|---|---|---|
| 24 s in all | 1.4/1.6/1.9 | 1.5/1.7/1.8 | 1.2/1.4/1.6 | 1.3/1.5/1.8 | 1.4/1.6/1.8 | 1.5/1.7/1.9 | 1.5/1.6/1.9 |
| 4 s | 1.5/2.0/2.4 | 1.6/2.2/3.0 | 1.4/1.6/1.8 | 1.5/1.8/2.6 | 1.5/1.9/2.4 | 1.6/2.1/2.5 | 1.8/2.0/2.6 |

The density table of `--check` marks blocks above about 1.6 as `over`. In the climax you named that is right; leave it.

1. Take the middle of `instants_per_sec` for the level and multiply by the factor. Per measure: `x 240 / BPM`.
2. Check that the sections, weighted by length, still give the average. If not, thin the loud sections that are not the climax.
3. **List the runs**: how many of 8+, 16+ and 32+ hits, and in which measures. Most belong to the climax, the build into it and the last chorus.
4. Compare `peak15` with section 2.

Master 14+ at 231 BPM: average 5.94 x 240 / 231 = 6.2 hits per measure. Climax: 1.6 x 6.2 = 10 per measure, so more than half of the 16 slots. That is only possible with 16th runs, so the plan must contain them.

## 6. Building runs

In official fast runs on Master 13 to 14+:
- 71 to 82% start on a beat and 72 to 81% end on one. A run that starts and ends in the air feels random.
- The next button is one step away in 50 to 58%, two in 15 to 22%, three or four in 19 to 31% (mostly a trill between two hands far apart), and the same in 2 to 8%.
- 2 to 6% of the hits are pairs, most of them on a beat. About 5% have a BREAK.
- 16ths are enough in a fast song. Do not add 24ths or 32nds that the music does not have; a `min_gap_p5` marked `high` or a `peak2` marked `low` is then harmless.

**A run must not touch a pair.** In an alternating run the hand that played the last note needs time for its half of the pair. Below 90 ms per note that is very hard, and `check` reports **W15**. Official charts end an alternating run on a pair 0.3 times per chart on Master 13 and 13+, 0.9 on 14 and 1.3 on 14+; a pair straight before a run occurs once in 158 charts. Generated charts had 6 to 27. Keep one at most, as a deliberate accent. Four ways out:
- Leave the 16th before the pair and the one after it empty. The gap also makes the pair stand out.
- Land on a single BREAK, played by the hand whose turn it is.
- End with a sweep that glides into its half of the pair while the other hand waits at the other half. This is what official charts do most.
- Take a neighbor pair with the other palm.

**Example**, constructed, Master 14+, 231 BPM. The kick is on the beats and the hi-hat on 8ths. Too easy for a climax: `{8}3/7h[8:3],2,1,2,3h[8:3]/6,7,6,,` Seven hits in the measure, and one hand always holds.

The same measure as a run that keeps the beats as accents:
```
{16}1/8,,2,7,3,6,4,,4/5,,3,6,2,7,1,8,
{16}1b,8,2,7,3,6,4,5,4b,6,3,7,2,8,1,,
{16}2b/7b,,1,8,1,8,2,7,3,6,4,5,4,5,4b,,
```
- The hands alternate and walk toward each other, then apart, one button at a time. Neither hand ever jumps.
- Measure 1 leaves a 16th free on both sides of each pair. Its last 8 hits run on into measure 2, where the accents are single BREAKs in the right hand, so the run lasts 21 hits.
- Use the [patterns](patterns.md#4-tap-patterns) `trill`, `stream`, `sweep` and `axis-trill` for variety, and change the pattern every 1 or 2 measures. One trill for eight measures is hard but dull (opinion).

Then run `check` and `hands` on it. Being hard means speed and stamina, not a hand that must be in two places: no E code and no new W12.

## 7. When a player says it is too easy

1. Believe it, whatever the estimated level says. Convert the time they name to a measure: `(time - first) x BPM / 240 + 1`.
2. Run `stats --level` and `analyze_audio.py --check`. Look at the three metrics of section 2, the "Fast runs" line and the `music returns loud` lines.
3. Rewrite whole sections, not single notes: the climax first, then the build into it, then the last chorus. Change the followed part (section 4) before you add notes to the old idea.
4. If `instants_per_sec` ends up above p90, take hits away from sections that are loud but not the climax. Do not thin the climax.
5. If they say it feels like the wrong instrument, play the passage in your head from the slot strings: name the part each note follows. If half the notes follow a sustained sound while the drums run, that is the fault.
