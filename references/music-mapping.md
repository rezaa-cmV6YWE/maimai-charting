# From music to notes

How to read the analyzer output, check it, and turn the song into rhythms and notes.

Numbers come from 359 official charts of the current style (FESTiVAL and later): 164 Expert, 183 Master, 12 Re:Master. "Expert 9-10" means levels 9, 9+ and 10; "Master 13-14" means 13, 13+ and 14. Comparisons of chart and audio use the 31 of those songs that have audio and one tempo. How often the analyzer is right was measured on 62 songs of all versions. "Opinion" marks advice that was not measured.

## Contents

1. [Reading the analyzer](#1-reading-the-analyzer)
2. [Check the BPM](#2-check-the-bpm)
3. [Check the downbeat](#3-check-the-downbeat): half beats first. **Do it before writing a note**
4. [From sections to a plan](#4-from-sections-to-a-plan)
5. [Choosing which onsets become notes](#5-choosing-which-onsets-become-notes)
6. [Example: slot strings to simai](#6-example-slot-strings-to-simai)
7. [Which note type for which sound](#7-which-note-type-for-which-sound)
8. [Repeated music](#8-repeated-music): the rhythm cell. **The most important section**
9. [Density, rests and BREAKs](#9-density-rests-and-breaks)
10. [Endings](#10-endings)
11. [What each note is worth](#11-what-each-note-is-worth)
12. [Checking the result](#12-checking-the-result)
13. [Sources](#13-sources)

## 1. Reading the analyzer

`python scripts/analyze_audio.py TRACK` prints this (METEOR, shortened):

```
bpm: 170.000  first: 0.0118  confidence: high  duration: 113.08s
tempo candidates (BPM:score): 170.000:1.950, 85.000:1.432 (half of 170.000), 113.349:0.829
downbeat confidence: high (beat phase: high)
sections: m001-001 low (break), m002-010 high, m011-018 mid, ... m034-066 high, ... m079-081 low (break)
repeats: m051-066 ~ m035-050 (0.95); m069-076 ~ m003-010 (0.96); m034-049 ~ m014-029 (0.87)
m037 50.84s 9 | xx..xX..xx..x.x. | x...X...x...X... | Xxx.XxxxXxx.X.xx |
```

| Part | Meaning |
|---|---|
| `confidence` | About the tempo only: `high` if the best one clearly beats every unrelated one. Half and double are not covered |
| `first`, `downbeat confidence` | Start of the first measure in seconds, and how clear that was. `beat phase` is the confidence about the half beat alone. Copy `first` into `&first=`; chart measure N is then `mN` |
| `runner-up: --shift K` | Printed with a `low` downbeat: the second-best grid, K beats away. K can be a half, such as `-0.5`. Only a hint: it was the cure for 2 of 10 wrong grids |
| `sections` | Where harmony, sound or loudness changes. A section can start on any measure. `(break)` is near-silence, including the empty edges of the file |
| `repeats` | Up to three passages that sound like an earlier one, with similarity. There can be more; look for them |
| `m037 50.84s 9` | Measure, start time, loudness 0 to 9 |
| Three strings | Below 200 Hz (kick, bass), 200-2000 Hz (snare, voice, melody), above 2000 Hz (hi-hat, cymbal) |

A string has 16 slots, one per 16th: `X` strong onset, `x` weak, `.` none. Slots 1, 5, 9, 13 are the beats and 3, 7, 11, 15 the half beats. A steady hi-hat fills the high string with `x`; it says nothing about the melody. The tool assumes 4 beats per measure. If it prints `tempo changes`, read [gimmicks.md](gimmicks.md#2-finding-tempo-changes) first.

## 2. Check the BPM

On 62 songs with one tempo (all versions), the best tempo was exact in 57. In the other 5 it was half or double (252 for 126, 150 for 300), and `confidence: high` says nothing about that. So check every time:
1. If the score of the related candidate is close to the best one, both are possible.
2. 90% of official charts use 128 to 224 BPM. Above 230 the tool already prefers the half when both fit, so for a very fast song try the double as well. Below 100 the double is more likely.
3. A snare on slots 5 and 13 is the usual beat at the right tempo. A snare on slot 9 only suggests that the tempo is doubled (opinion).
4. Run again with `--bpm` for your choice.

It matters even though the notes fall at the same times: the slide wait is one beat, so a doubled BPM halves it. If `confidence` is `low` and the user gave no BPM, put it in your one round of questions ([SKILL.md, step 1](../SKILL.md#1-settle-the-inputs)).

## 3. Check the downbeat

The grid can be off by whole beats or by **half a beat**. A wrong half beat makes every note in the chart feel off, and the onset match will not warn you: such a chart still had 95% of its hits on an onset. So test it before you write.

**First the half beat.** Look at the low and mid strings of a loud section with steady drums:
- The kick sits on slots 1, 5, 9, 13 (or some of them), the snare on 5 and 13.
- The first sound of the song and the start of each section fall on slot 1, or at least on a beat.
- If kick and snare sit on slots 3, 7, 11, 15 and sections start there, the grid is half a beat off. Try `--shift 0.5` and `--shift -0.5`; the whole-beat test below decides between them.
- A strong high band on 3, 7, 11, 15 proves nothing. Offbeat hi-hats are normal, and they are what misled the tool.

METEOR, low and mid string of measure 37. The snare moves from slots 5 and 13 to 3 and 11:
```
right grid      | xx..xX..xx..x.x. | x...X...x...X... |
half a beat off | ..xX..xx..x.x.x. | ..X...x...X...x. |
```

**Then the whole beats:**
- **Section changes.** Where the music starts, stops or turns loud, it should do so on slot 1. If it keeps happening on slot 9, the grid is 2 beats off.
- **Crash.** A strong `X` in the high band on slot 1 of a loud section, often with the kick.
- **Snare.** Mid `X` on slots 5 and 13. This finds an error of 1 or 3 beats but not of 2. Fills sit in slots 9 to 16 and lead into slot 1.

`--shift K` moves the grid by K beats in half steps (-3.5 to 3.5) and prints the whole map again. `--first S` sets the start by hand. Use the `first` of the run you accept.

**How often it is right** (62 songs, all versions, known tempo): 51 right, 2 off by half a beat, 9 by whole beats. Of the 33 `high` results none was off by a half beat and 2 by whole beats; of the 29 `low` ones 20 were right.

## 4. From sections to a plan

Write the plan table from [SKILL.md](../SKILL.md) before any notes.

- **Start sections where the music changes**, on whatever measure that is. A plan with a new section every 8 measures from measure 1 was not taken from the song.
- **Follow one part at a time**: voice in a verse, drums in a break, lead in a chorus. Switch at a section change, not inside a phrase. **In the climax follow the part that drives (drums, the fastest synth), not a long melody above it** ([intensity.md](intensity.md#4-which-sounds-to-follow-in-a-climax)). The MMFC handbook describes an official chart that goes from voice sample to trumpet to guitar to voice this way [MMFC]. For pop songs, Expert usually follows the voice and melody [G-PLAY].
- **Contrast.** Give neighboring sections different main tags unless the music repeats ([patterns.md](patterns.md#2-which-tag-at-which-level)).

## 5. Choosing which onsets become notes

A typical measure has marks in 11 of 16 slots. Expert charts use 3.6 of them, Master charts 5.7. How often official charts put a hit on a slot:

| Slot | Marks | Expert | Master |
|---|---|---|---|
| Beat (1, 5, 9, 13) | `X` in 2 or 3 bands | 80% | 82% |
| | `X` in one band | 75% | 82% |
| | only `x` / none | 59% / 19% | 69% / 23% |
| Half beat (3, 7, 11, 15) | `X` in 2 or 3 bands | 41% | 71% |
| | `X` in one band | 28% | 56% |
| | only `x` | 16% | 40% |
| 16th offbeats | `X` in 2 or 3 bands | 19% | 56% |
| | `X` in one band | 8% | 34% |
| | only `x` | 3% | 16% |

1. **Target.** Convert the level's middle hit instants per second to instants per measure ([difficulty.md](difficulty.md#4-rhythm-and-slides-by-level)), then multiply by the loudness factor of the section (section 9).
2. **Frame.** Take the marked beats, strongest first.
3. **The followed part.** Add its half beats and 16ths. They sit mostly in one band.
4. **Stop at the target**, even if clear onsets are left over. Too many: drop weak 16ths, then weak half beats. Too few notes: make pairs, stars or holds before you add moments. **A climax works the other way**: from Master 13 up, fill the gaps between onsets until the run is complete.
5. **Find the accents of a repeated figure and hit all of them.** In loud measures the drums mark every slot and the figure disappears. `--accents 18,20,22` averages the measures that play the same figure: `3.0 on 1, 1.4 on 9, 1.6 on 12, 1.5 on 15`, the rest about 1. **Such a syncopated figure must not be rounded to even 8ths.** Hits on 9, 11, 13, 15 miss the accent on 12, and a player hears them as off the beat. Extra taps between the accents blur them as well: leave those slots empty, or fill all of them as a fast run. A player noticed this in a chart that passed every check, because each wrong hit still sat on some drum. Then fix the rhythm for the phrase and reuse it (section 8). Do not follow every small difference between measures, and skip a weak mark next to a strong one: it is often the tail of the same sound.
6. **Quiet passages: read the melody, not the slots.** The map measures against the loud parts, so a soft piano leaves almost no marks: a trill of 16 notes over a whole measure showed as two. `--melody A-B` lists the notes with beat and pitch: `m007 | 1.01 D#5-  1.31 F5  1.52 D#5-  1.85 F5 ...`. Read it for every section of loudness 0 to 4 and chart the figures a listener would hum or notice: the tune, turns, pickups, trills (two buttons in turn, one per note). Follow the pitch with the position. A trill may push a quiet block to `over`; that is right. In quiet passages of 66 official songs, 57% of the hits without a mark sit on a note it lists (35% by chance), so it is a hint with errors: trust even spacing and repeated figures, not a lone soft note. `~` marks two neighboring semitones held together, whose sound flickers without being played again.

**Off-grid figures.** Uneven marks before a section change or an ending can be triplets or 48ths that the 16 slots have smeared. A straight version may still score well while it loses the fill. Look at the exact beats with `--onsets 57-60` (keep `--bpm` and `--shift` as chosen). It prints every onset as a beat number: `2.33` and `2.67` are triplets, so use `{12}`; `2.17` and `2.83` are 24ths, so use `{24}`; `2.12` and `2.38` are 32nds. Allow about 0.04 either way, and trust strong marks and even spacing over a single odd one. If the figure returns in the song, keep it each time. 74% of Master 13-14 charts use such figures somewhere, but only 18% of Expert 9-10 charts do.

## 6. Example: slot strings to simai

**Constructed for this guide, not from the official chart.** METEOR, 170 BPM, inside the loud section that begins at measure 35. Goal: Master 12. Its middle value of 3.06 hit instants per second (all versions) is 3.06 x 240 / 170 = 4.3 per measure. The section has loudness 8 to 9, so a little more: 4.6. The two measures below have 4 and 6.

```
slot   1234567890123456   1234567890123456   1234567890123456
m037 | xx..xX..xx..x.x. | x...X...x...X... | Xxx.XxxxXxx.X.xx |
m038 | x.x.x...x.x.x..x | x.x.Xxx.x..xx... | Xxx.X.X.X..xX.x. |
```

- **Followed part:** the mid band. Mid `X` on slots 5 and 13 is the snare. The extra marks in the high band are hi-hat.
- **m037:** only the four beats are marked in the mid band. Used: 1, 5, 9, 13.
- **m038:** the mid band adds a pickup on 3 and 7. Used: 1, 3, 5, 7, 9, 13. Slots 6 and 12 are weak offbeats and stay empty.

```
{4}3-5[8:1],3/6-8[8:1],3-1[8:1]/6,3,
{8}2/7,1,8,1,2h[8:1],,3/6b,,
```

- The beats become stars that launch on the next beat, where another note sounds. The snare on slot 5 gets a pair, the hold on slot 9 lets the phrase breathe, and the snare on slot 13 closes it.
- The right hand has the slides from 3, the left hand the one from 6. The last slide ends at 1, next to the following 2. These 2 measures are now a rhythm cell. The next 6 should use it again.

## 7. Which note type for which sound

| Note | Use for | Numbers |
|---|---|---|
| Tap | Any clear onset | On the beat: Expert 70%, Master 48%. Half beats 24%, 31% |
| Pair (EACH) | Two sounds at once, snare, chord | `each_ratio` near .45 on Expert 10, .29 on Master 13 |
| Hold | A note that keeps sounding: voice, pad, bass | Usual length 1 beat on Expert (46%), half a beat or 1 beat on Master (31%, 30%) |
| Slide | A phrase with a direction: rising line, sweep, reversed cymbal. Launch on an accent | 87% of stars on Expert and 78% on Master are on the beat |
| Chain | One line that turns, or a held note that moves | Launch and end meet a sound; corners need not ([timing](patterns.md#3-slide-patterns)) |
| Touch | A sound heard as an accent: a melody note, a clap, a crash, a sung word. On the beat by default, see below | In the median chart 100% of touch moments are on the beat on Expert, 57% on Master |
| Touch hold | One sound that rings on while little else happens: a sustained pad or voice, a cymbal tail, a stop, the breath before a drop | Mostly away from `C` (88% since CiRCLE PLUS), on the beat in 85%, 1 or 2 beats, nothing else hit in 80%. 1 or 2 per chart |
| BREAK | Accent, last hit of a phrase, landing after a run | On taps 76% (Expert), 63% (Master); stars 8%, 14%; slide paths 8%, 15%; holds 8%, 8% |
| EX | Softens a hard reach, a sweep, or a sound that is not exactly on the grid | 8 to 9% of notes. See [playability.md](playability.md#10-ex-notes) |

**Where touches go.** Put a touch on a sound that the player notices, **and on the beat unless you can name the reason**. A steady offbeat hi-hat is not such a sound. Touches that follow it make the whole chart feel off the beat, and this was the first thing a player noticed.

In official charts, single touches (no other within half a beat) sit on a beat in 94% on Expert 9 to 10+, 91% on Expert 11 to 12+, 84% on Master 11+ to 13 and about 80% on Master 13+ and up. An offbeat touch is right in two places:
- **Inside a run that starts or ends on a beat**, as 92% of runs do on Expert and 82% on Master. The notes in between fall where they must, which is why the Master share is lower.
- **On a clear syncopated melody note**, mostly on a half beat. Look for a mark in the mid or low band there. Official offbeat singles have one in 79% on Master and rest on a weak hi-hat alone in 8% (48 touches in the songs with audio).

**The typical mistake is a two-touch pickup on slots 6 and 7 after a tap**: `{16}1,,,,6,E7,E8,,1/8,,,,,,,,` It starts and ends between the beats. None of the 186 two-touch runs in official charts sits there; 97% start or end on a beat. Let it end on one: `{16}1,,,,6,,,E7,E8,,,,1/8,,,,`

`check` reports W13 for single touches and runs off the beat as soon as there are more than in 95% of official charts (on Expert, the first such run counts), and once more if `touch_on_beat` is below the level's p10. Many W13 at once can also mean that the grid is half a beat off (section 3).

**Choosing a touch hold.** Look for a mark followed by empty slots, or a measure quieter than its neighbors: 11 of the 17 long ones (1 beat or more) in the five songs with audio start in a measure quieter than the median of the song. The rest is opinion: a single sensor for one voice, a cluster for a chord, a staggered chord for a pad that builds up, one step per note for a slow line. A button hold suits a sustained note inside a running rhythm better, because the other hand goes on playing. Design: [`touch-hold`](patterns.md#touch-hold).
- Match pitch with position if it is easy: a rising line goes up the ring, a falling one goes down (opinion).
- A slide has two moments. The star is on one sound and the launch one beat later is on another. Place the star so that both fall on something.
- The same sound should get the same kind of note within a section. That is how a player hears the chart.

## 8. Repeated music

**When the music returns, the rhythm returns.** This is what makes a chart readable, and it separates official charts from generated ones more than anything else measured here. In measures that sound nearly the same as an earlier one, official charts keep the exact rhythm in 59% (Master) and 65% (Expert) of cases, against 11% and 25% for measures that sound different.

- `rhythm_reuse` in `stats` is the share of measures whose rhythm already appeared. Median: .76 on Expert 9-10, .53 on Master 13-14.
- The rhythm repeats, **the positions do not**: only 3% of the reused measures also have the same positions. The star beats stay the same in 88% on Expert and 58% on Master.
- A rhythm comes back most often after 1, 2 or 4 measures (33 to 38% on Expert, 15 to 19% on Master), rarely after 3 (22%, 8%).

**The rhythm cell.** Give each section one rhythm of 2 or 4 measures with one recognizable moment: a pickup, a stop, a slide launch on a certain beat. Then:
1. **State** it plainly.
2. **Vary**: same rhythm, other side or other hands.
3. **Mirror or develop**: same rhythm, longer or crossing slides, singles become pairs.
4. **Answer**: a new rhythm that lands. Here go the run and the BREAKs.

**How literal?** The number behind a `repeats` entry tells you. Share of measures with exactly the same rhythm as their partner in official charts: at .95 and higher 47% Expert, 62% Master; at .90 to .94 53% and 32%; at .85 to .89 24% and 9%. So copy most of the rhythm at .95. At .85, keep the recognizable moment and about half of the hits, and develop the rest.

**Master 13, 8 measures, 175 BPM.** Constructed. The cell is 2 measures long:
```
{8}2/6,,1-5[8:1],7,8,,5/6,,
{8}6-1[8:1],,3-6[8:1],,8,7,4/7,,
{8}3/8,,8<5[8:1],2,1,,3/4,,
{8}3-8[8:1],,6-3[8:1],,1,2,2/5,,
{8}1/8,,2-5[8:1]/8,7,2/7,,5/6,,
{8}6-2-8[4:1],,3,,4,3,3/7,,
{8}2/7,,1>4[8:1]/7,8,1/7,,4/6,,
{16}4,3,2,1,5,6,7,8,1b/8b,,,,4b/5b,,,,
```

Measures 1-2 state the two rhythms. 3-4 vary them: the left hand has the star, on a ring path, and measure 4 mirrors measure 2. 5-6 develop: the star gets a partner, and two short slides become one chain. 7 restates measure 1 with a new path, and 8 answers with a run for each hand and 4 BREAKs. So seven of eight measures use two rhythms, but none repeats another's positions, and the launches differ.

**Expert 10, 4 measures, 175 BPM.** Constructed. Two rhythms with empty launches and rests. Measure 3 varies measure 1: the left hand leads and the slide is a ring. Measure 4 turns measure 2 into the landing:
```
{8}2,2,3,,3/4,,6-2[4:1],,
{8},,,,1/8,,7,,
{8}7,7,6,,5/6,,3<7[4:1],,
{8},,,,1b/8b,,2b/7b,,
```

When a phrase returns much later, for example in the second chorus, keep its rhythm and its moment. Change one or two of: side (`transform --op mirror-lr`), slide paths, launch content, last measure. A mirrored phrase needs a new join at both ends.

## 9. Density, rests and BREAKs

**Density follows loudness.** Hit instants in a block of 4 measures, divided by the average of the chart (median of official charts, by the loudness digit of the analyzer):

| Loudness | 0-2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|
| Expert | .38 | .58 | .58 | .83 | .81 | .97 | 1.08 | 1.16 |
| Master | .34 | .52 | .68 | .76 | .84 | .99 | 1.05 | 1.08 |

Multiply your target by it. Master 13 at 180 BPM averages 4.7 instants per measure: about 1.6 in a passage of loudness 2, about 5.1 at loudness 9. The spread is wide (0-2: .1 to .8, loudness 8: .7 to 1.5), so the music may still decide otherwise. **These are middle values; do not give every loud section the same 1.05.** On Master 14 and up a quarter of the loud blocks have 1.4 or more, and that is the climax ([budget](intensity.md#5-setting-a-budget)). Two faults to avoid:
- **Overcharted:** every onset gets a note, and quiet parts are as busy as the verse. Generated charts had .39 to .79 of their average in quiet measures (0 to 3), official ones .26 to .29. The chart then has no breath and no climax.
- **Undercharted:** a loud section with long gaps, below .6 of the average at loudness 8, or a climax no denser than the verse. The music pushes and the hands wait.

Place in the song matters too: the first tenth has about .65 of the hits of the densest one, the last two tenths are the densest. BREAKs rise from 4% of the total in the first tenth to 13, 16 and 19% in the last three.

- **Rests are part of the chart.** Gaps of 2 beats or more between hits: median 46 on Expert 9-10, 24 on Master 13-14. The longest one lasts about 8 beats on both. In a break, write one long slide, hold or touch hold per measure and few or no hits, even if weak onsets are there.
- **Group the BREAKs.** Only 9% (Expert 9-10) and 15% (Master 13-14) of BREAKs are the only one in their measure. BREAKs appear in about 1 of 8 measures on Expert and 1 of 4 on Master, and the strongest measure has 4 on Expert and 6 on Master. The longest stretch without any is 23 measures on Expert and 17 on Master.

## 10. Endings

1. **Find the last structural accent**: the final hit that the whole song leads to, usually on slot 1 or with `X` in all bands. What follows is decay.
2. **Resolve there.** If the music is loud to the end, make that accent the biggest gesture of the chart: a run, a group of BREAKs, one landing. Put the strongest accent on the landing, not in the middle of a sweep.
3. If you also chart the tail, give it a small role, such as one long slide, a few touches or a touch hold. No second climax. Fade out only if the audio fades.

The last note is a BREAK tap in 42% (Expert) and 33% (Master), a touch in 20% and 32%, a plain tap in 16% and 23%, a touch hold in 5% of both. Then write `E`.

## 11. What each note is worth

Tap and touch 1, hold 2, slide 3, BREAK 5. The star is a separate tap. All BREAKs together carry a bonus of up to 1% on top of 100% [SCORE]. A missed BREAK therefore costs as much as five taps, so put it where the player can hit it with confidence.

## 12. Checking the result

`python scripts/analyze_audio.py TRACK --bpm B --check FILE --diff N` compares the chart with the sound. Add `--map` for the map as well.

**Density table.** Read it first. Each row is a block of 4 measures: loudness, hit instants per measure, their ratio to the chart's average, the official range for that loudness, and `over`, `under` or `ok`. In `m017-020 | 2 | 5.25 | 1.06 | 0.04–0.61 | over`, from a generated chart, a quiet passage is as busy as the rest. Official charts have a flag too, in 1 of 8 blocks in the median chart, and 3 of 4 charts stay at about a fifth or less. Fix or explain every `over` below loudness 5 and every `under` from 7 up. The table compares a chart with itself, so check `instants_per_sec` as well, and `ok` is a wide range that a flat chart passes. A line `music returns loud at` marked `under` means that the chart rests where the song hits hardest: rewrite those measures.

**Onset match.** Share of hits within 40 ms of a detected onset, the same for touches and slide launches, then a list of the hits without one. In official charts the p10/p50/p90 are .93/.97/1.0 for all hits on Expert and .85/.91/.97 on Master; for touches the medians are 1.0 and .88, for launches .96.
- **Higher than official is not better.** Never add or move a note to raise the number. The generated chart above matches 99% of its hits and is overcharted.
- Below .85, suspect `&first` or the BPM, then read the list. Listed hits that complete a rhythm cell or fill a fast run are normal: keep them.
- Random times already score about .62. A good result proves neither the downbeat nor the half beat (section 3).

## 13. Sources

[MMFC] https://mmfc.top/api/v1/system/resources/maimai-charting-tutorial-basics.pdf (community handbook, chapter 5), [G-PLAY] https://gamerch.com/maimai/534658 (community guide), [SCORE] https://gamerch.com/maimai/533719 (community scoring page)
