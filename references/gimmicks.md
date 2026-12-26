# Tempo changes and gimmicks

A gimmick is a moment that breaks the normal rules of the chart: the tempo jumps, a slide launches at an odd time, the screen explodes. It works because it is rare and because the music does the same thing at that moment.

Numbers come from 359 official charts of the current style (FESTiVAL and later): 164 Expert, 183 Master, 12 Re:Master. "Opinion" marks advice that is not measured.

## Contents

1. [Which gimmicks are normal](#1-which-gimmicks-are-normal)
2. [Finding tempo changes](#2-finding-tempo-changes)
3. [Correcting the tempo map](#3-correcting-the-tempo-map)
4. [Writing tempo changes](#4-writing-tempo-changes)
5. [Charting a tempo change](#5-charting-a-tempo-change)
6. [Fireworks](#6-fireworks)
7. [Slides that launch early or late](#7-slides-that-launch-early-or-late)
8. [What to leave out](#8-what-to-leave-out)

## 1. Which gimmicks are normal

| Gimmick | Expert | Master | Use it |
|---|---|---|---|
| Firework touch (`f`) | 76% of charts | 86% | On a few big accents, in almost every chart |
| Fan slide (`w`) | 44% | 74% | See [`wifi`](patterns.md#3-slide-patterns) |
| BPM change | 15% | 16% | Only when the song changes tempo |
| Slide with an odd wait | 1% | 1% | Once at most, for one clear sound |
| Two notes a tiny moment apart (backtick) | 0% | 3% | No, see [section 8](#8-what-to-leave-out) |

## 2. Finding tempo changes

Run `analyze_audio.py` **without** `--bpm`. If the beat stops fitting somewhere, it prints two more lines:

```
bpm: 210.000  first: 1.0469  confidence: low  duration: 133.38s
tempo changes (measure.beat time BPM): 9.4 11.05s 180.526, 10.1 11.38s 210
tempo map to keep or correct: --first 1.0469 --bpm 210,9.4:180.526,10.1:210
```

- `9.4` is measure 9, beat 4. `9.4+1/2` is half a beat later.
- A single beat with an odd BPM such as `180.526` is a bridge. The grid of the new part did not start exactly on an old beat, so this beat is stretched or squeezed until it does. Keep it, or every later note is off.
- A change back to the same BPM, as here, means that the beat stopped or slipped for a moment and went on.
- `confidence` is always `low` when the tool found a map itself. Do not ask the user for a BPM because of that; check the map as in section 3.
- Measures, slots, `--onsets`, `sections` and the `grid fit` table all follow the map. `first` can lie in the silence before the first sound.

With a single `--bpm` the tool keeps that tempo, but prints a warning if the grid seems to change.

**How far to trust it.** Only 4 official songs with a tempo change have audio to test on, so most tests used 61 official songs that were sped up or slowed down at a bar line:

| Test | Songs with at least 90% of the time on the right grid |
|---|---|
| One change | 59 of 61 |
| A change and back after 12 to 30 seconds | 55 of 61 |
| A pause of 0.6 to 3.4 beats, same tempo after it | 61 of 61 |
| No change | 60 of 61; the other got a false change |

- **Bar lines** after a change are less certain: they were right to the end in 84 of 122 songs. Always check them ([section 3](#3-correcting-the-tempo-map)).
- **`first`** comes from the part before the first change. The shorter that part, the less sure it is: right in 40 of the 61 songs with one change, against 49 of 61 without.
- It mostly misses parts under about 10 seconds and tempos that rise or fall step by step. In the 4 real songs it bridged a slow measure correctly and found one big change. It missed a long climb from 120 to 230 BPM and a slowdown at the end, where it printed a small wrong change instead.
- A change to exactly half, double or a third is not reported, because the same grid still fits.

If the user knows the tempos, use theirs. If a part still does not fit after section 3, ask.

## 3. Correcting the tempo map

Pass a map with `--first S --bpm 150,17:225,29.3:150`: start at 150, change to 225 at measure 17 and back at measure 29, beat 3. With a map the tool prints a `grid fit` table. `--fit` prints it for songs with one tempo too. It says how many milliseconds the strong sounds come after the grid, for every 4 measures. The same song with four maps, shortened:

```
right map           m029-032   -1  | m033-036   +0  | m037-040   +5  | m045-048   -1  | m049-052   -1  | m053-056   -1
152, not 151.7      m029-032   +0  | m033-036  +14  | m037-040  +29* | m045-048  +48* | m049-052  +50* | m053-056  +50*
change 1 beat early m029-032   -2  | m033-036  -71* | m037-040  -65* | m045-048  -71* | m049-052  -71* | m053-056  -71*
change missing      m029-032   -2  | m033-036    ?  | m037-040    ?  | m045-048    ?  | m049-052  +18  | m053-056  +16
```

Fix the **first** wrong place, run again, then look at the next one. An error early in the song moves everything after it.

| What you see | Cause | Fix |
|---|---|---|
| Values within 10 ms | The map is right. 96% of the clear blocks in official songs look like this | Stop here |
| Values that grow from block to block | Wrong BPM in this part. Growing means too high, falling means too low | Change the BPM in small steps. Do not round it to a whole number just because that looks nicer |
| A jump that then stays the same | The change sits on the wrong beat, or the beat slipped | Move the change by a beat or half a beat. If nothing fits, change the BPM of the last beat before it to `60 / (60 / BPM + d)`, where `d` is the jump in seconds |
| A row of `?` in a loud part, often with a jump after it | A tempo change that the map does not have | Look at it with `--onsets A-B` and add the change |
| A single `?` | Normal: silence, triplets or a soft passage. 21% of blocks in official songs | Nothing |

**Then the bar lines.** The table only knows half beats, so a map can fit perfectly and still start its measures on beat 2.
- Kick and snare must sit on their usual slots again after the change ([check the downbeat](music-mapping.md#3-check-the-downbeat)), and loud and quiet sections must start on beat 1.
- If a passage from before the change returns after it, both must start on the same beat of the measure. This is the strongest proof.
- If the new bars really start on another beat, add `--shift K` so that the longest part has right bars. The changes keep their time, and the tool prints the map with new positions. Write the odd beats before the change on a line of their own. `check --strict-lines` reports W11 for that one line, and you can keep it.

**In the chart,** use exactly this `first`, these BPMs and these positions. Only then is chart measure N the same as `mN`. To check the finished chart: `python scripts/analyze_audio.py TRACK --first S --bpm MAP --check maidata.txt --diff N`.

**Slowing down step by step.** Take strong onsets that are one beat apart, read their times from the map, and use `60 / gap` as the BPM of each beat or half measure. Official charts write such passages as 2 to 12 short steps, not as one average.

## 4. Writing tempo changes

- `(225)` holds from that place until the next one. Write it right after a comma, at the start of a step: `1,(200)2,`.
- The count goes on. A change in the middle of a measure does not start a new one, so the line still needs its full 4 beats: `{4}1,2,(150)3,4,`.
- **A slide takes everything from the BPM at its star:** the wait of one beat and the travel time. `(120){4}1-5[4:1],(240)2,` still launches after 0.5 s, now two beats of the new tempo. If the slide should launch or land on a sound after the change, work out the seconds.
- Holds work the same way. The length counts in the BPM at the start.
- **Same music, double BPM.** Slides then wait half as long, and the numbers in `{}` halve. 21 of the 57 charts with BPM changes switch to half, double or a third somewhere. Do this only if the song really feels twice as fast there.
- Put the first BPM and every change into the plan table.

## 5. Charting a tempo change

**At the change,** give the player something to hold on to. In the average chart, 68% of the BPM changes have a hit exactly on them, so mark the first beat of the new tempo with a pair, a BREAK or a star.

**Before a sudden change,** stop early or let one long note carry the hands over. A slide whose star and end both lie before the change, or that ends exactly on it, needs no special length. One that crosses it does ([section 4](#4-writing-tempo-changes)). Bring it on, Master 13, starts one long chain half a beat before it goes from 143 to 169 BPM, and nothing else for a measure:

`(143){8}4/8,,2/6p4q6[14:19],(169){1},`

**While the song slows down,** play less. Hits per second fall to 43% of the chart's average (middle half of the cases: 16% to 81%), and 61 of 68 step-by-step passages have a hold or slide in them. Nobody can predict each beat, so use holds, touch holds and single notes on sounds that are easy to hear. Dear Player 2, Master 14, falls from 185 to 155 BPM with nothing faster than beats:

`(185){2}8xh[4:1],7h[4:1]/8h[4:1],(175){4}6h[2:1]/7,,5,5/6,(165){4}4/5,3/4,(155){4}2/3,`

**In a longer part at a new tempo,** density follows the tempo. When a part of 8 seconds or more gets slower, hits per second fall to 78% (median); when it gets faster, they rise to 170%.

**For a short dip,** thin the pattern out to the beat. Alice's Suitcase, Master 13+, drops from 190 to 172 BPM and plays only pairs and short holds, one on every beat:

`(172){12}7/8,,,5/6,,,3h[4:1]/4,,,4h[4:1],,,`

**While the song speeds up,** keep the pattern simple and repeat it, so that the tempo is the difficulty. Hits per second stay at 76% of the average.

- Levels, gaps and hand travel depend on seconds. After a jump from 150 to 225 BPM, an 8th is as fast as a 12th was before, so check [speed and distance](playability.md#7-speed-and-distance) again for the new tempo.
- No trills, sweeps or 16ths across the change itself (opinion). The hands cannot adjust in the middle of a run.

## 6. Fireworks

`f` makes a touch or touch hold explode over the screen: `Cf,` `E3f,` `Chf[2:1],`. It adds no difficulty, only weight.

| | Expert | Master |
|---|---|---|
| Moments per chart that has them (p10 / median / p90) | 1 / 2 / 6 | 1 / 4 / 15 |
| Share of the chart's touches (median) | 9% | 9% |
| On the center `C` | 47% | 31% |
| On an `E` sensor | 32% | 30% |
| On beat 1 or 3 | 63% | 42% |
| No tap or hold at the same instant | 94% | 84% |
| Time to the next hit (median) | 2 beats | 1 beat |

- **One at a time.** When several touches sound together, only one of them gets the `f`: `A1/A5/B1/B5/Cf,` (The Happycore Idol, Master 13+). Two at once almost never happen.
- **For the biggest accents:** a crash, the last hit of a phrase, the start or end of a chorus. Not for every touch, or none of them stands out.
- **Leave room after it,** so that the player sees it.
- **Save some for the end.** The last fifth of the chart has 27% of them on Expert and 33% on Master, the first fifth 7% and 9%. 13% of Expert and 24% of Master charts with fireworks end on one.
- The usual touch rules hold: on the beat, near the hand that takes it ([touch notes](playability.md#9-touch-notes)).

At the end of a run, Elusive Enforcer, Master 13+, 185 BPM: `{32}D8,D7,D6,D5,D4,D3,D2,D1,{4}A8f/B8/E8,`

## 7. Slides that launch early or late

A star normally waits one beat. Only 4 of 359 charts break this, with one or two slides each, and `check` reports it as W03. The four, written for their own tempo:

| Slide | BPM | Wait | Chart |
|---|---|---|---|
| `5pp8[44.5#32:7]` | 178 | 4 beats | 果ての空、僕らが見た光。, Master 13+ |
| `8-4b[1.3514##0.1689]` | 88.8 | 2 beats | 系ぎて, Re:Master 15 |
| `1w5[180#8:1]` | 240 | 1 1/3 beats | Xaleid◆scopiX Phase 1, Master 14+ |
| `1-7-5[0.27##0.36]` | 185 | 0.83 beats | きゅびびびびずむ, Expert 12 |

- **A long wait** suits a held breath: the star sounds, the music stops, and the slide leaves on the next big hit. `[BPM#d:n]` waits one beat of that BPM, so half the song's BPM waits two beats.
- **A short wait** is hard to read, because the hand has to leave almost at once. Avoid it below Master 14 (opinion).
- The launch must fall on a sound that nobody can miss. Keep the other hand free, and use the trick once.
- Usually there is a better way: let the star start a beat before the sound, and the normal wait does the job.

## 8. What to leave out

- **Backtick** (`1`2`), two notes a tiny moment apart. Only 6 of the Master charts use it, and players time it differently. Write `{32}` or `{64}` steps instead.
- **`$`, `@`, `?`, `!`** (odd stars, or slides without a star): no official Expert, Master or Re:Master chart uses them.
- **`<HS*x>`, `<SV*x>`** (scroll speed) and `m` (mines): Majdata only.
- **BPM changes without a change in the music.** They move the stars' timing for no reason that the player can hear.
