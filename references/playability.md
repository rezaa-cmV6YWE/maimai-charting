# Playability

Rules that decide whether two hands can play a passage, and how to check one by hand.

"Corpus" means 359 recent official charts (FESTiVAL and later): 164 Expert, 183 Master, 12 Re:Master. Percentages without a link were measured there. Touch holds away from the center exist only since CiRCLE PLUS, so their numbers come from the 61 newest of these charts. "Opinion" marks advice from one author or from this guide. Codes like E07 are reported by `python scripts/simai.py check FILE --diff N` (run from the skill folder); its `E` codes are errors and `W` codes are warnings.

## Contents

1. [The two-hand model](#1-the-two-hand-model)
2. [Hand load](#2-hand-load)
3. [Checking a passage by hand](#3-checking-a-passage-by-hand)
4. [Slides](#4-slides)
5. [Holds and bound hands](#5-holds-and-bound-hands)
6. [Notes at the same time](#6-notes-at-the-same-time)
7. [Speed and distance](#7-speed-and-distance), with [moves into a pair](#moves-into-a-pair): **read it before you write pairs**
8. [Crossing over](#8-crossing-over)
9. [Touch notes](#9-touch-notes)
10. [EX notes](#10-ex-notes)
11. [Rule table](#11-rule-table)
12. [Sources](#12-sources)

## 1. The two-hand model

The player stands in front of a round screen with eight buttons around it: 1 2 3 4 on the right from top to bottom, 5 6 7 8 on the left from bottom to top. The right hand normally covers 1 to 4, the left hand 5 to 8. Every chart outside the special Utage category is made to be playable with two arms [G-GLOSS]. What a hand does, and for how long:

| Note | The hand is busy |
|---|---|
| Tap | For an instant |
| Hold | From press to release |
| Star | For an instant (it is a tap). The hand is then free until launch, one beat later |
| Slide | From launch to end |
| Fan slide `w` | Both hands, from launch to end |
| Touch | For an instant. One hand can cover several neighboring sensors |
| Touch hold | From press to release. One hand covers a whole group of neighboring sensors, until the last one is released |

## 2. Hand load

Hand load is a number for one instant. Add up:

- 1 for each tap, star or hold that starts now
- 1 for each button hold that began earlier and ends later
- 1 for each group of neighboring sensors with a touch hold that starts now or is still held, whatever their start times
- 1 if any touch starts now that is not next to such a group, however many
- 1 for each start button that has a slide moving now (launched earlier, ends later)

Neighboring sensors touch each other on the screen: `E4` is next to `E3`, `E5`, `D4`, `A3`, `A4`, `B3`, `B4`. Every `B` is next to `C`; two `A`s are never neighbors. So `B4h/B5h/E5h` is one hand, `B3h/B6h` is two.

| Load | Meaning | Corpus | Code |
|---|---|---|---|
| 1 or 2 | Normal | Nearly every instant | |
| 3 | Needs a trick, such as one hand covering a touch and a tap | No Expert chart, 12% of Master charts, 0.2 per 1,000 notes | W02 |
| 4 or more | Treat as not playable | Never | E08 |

The count is strict: a slide adds nothing at the exact instant it launches or ends, a hold nothing at the instant it ends. Those instants still need care, because a hand is there. When you decide who taps, treat the hand that launches a slide as busy. `w` counts as 1 in the formula but needs two hands. It has its own rule, W10; see section 4.

## 3. Checking a passage by hand

1. List every instant: each note, each slide launch (star + 1 beat), each slide end (launch + travel), each hold end.
2. Give each note to a hand. Start from the side it is on, then swap only if that hand is busy.
3. Work out the hand load at each instant.
4. For every hold and slide end, check that nothing hits that button too soon.
5. For each hand, check the time and distance from one job to the next.

### Worked example

初音ミクの消失 [DX], Master 14, 240 BPM: `{4}1b>5[2:1],5,6,7,`

One beat is 60 / 240 = 0.25 s. `>` from button 1 is clockwise, so the path is 1, 2, 3, 4, 5. `[2:1]` is 2 beats. The star is on beat 0, launch on beat 1, end on beat 3.

| Beat | Time | Event | Right hand | Left hand | Load |
|---|---|---|---|---|---|
| 0 | 0.00 s | Star on 1 | Taps 1, stays there | Free, moves to 5 | 1 (star) |
| 1 | 0.25 s | Tap 5. Slide launches from 1 | Starts tracing | Taps 5 | 1 (tap). Both hands are in use |
| 2 | 0.50 s | Tap 6 | Tracing, at button 3 | Taps 6 | 2 (tap + slide) |
| 3 | 0.75 s | Tap 7. Slide ends on 5 | Arrives at 5 and lifts | Taps 7 | 1 (tap). Both hands are in use |

It works because the left hand moves one button per beat, away from the arriving slide, and leaves button 5 two beats before the slide gets there. The next official measure is the left-right mirror, `{4}8b<4[2:1],4,3,2,`: the left hand is already at 7, next to 8, and the right hand is at 5, next to 4.

Small changes that break it:

| Change | What goes wrong | Code |
|---|---|---|
| `{4}1b>5[2:1],5,6/7,8,` | Beat 2: two taps + slide = load 3 | W02 |
| `{4}1b>5[2:1],6,7,5,` | Beat 3: tap on 5 exactly when the slide arrives there | E07 |
| `{4}1b>5[2:1],5,4,7,` | Beat 2: the left hand is on 4, in the path of the moving right hand | none; see section 4 |

**Tools.** Both count beats from 1: `5.3` is measure 5, third beat, which is beat 2 in the tables above.
- `python scripts/simai.py show FILE --diff 5 --measures 1-4` lists every instant with its load.
- `python scripts/simai.py hands FILE --diff 5 --measures 1-4` suggests `L:` and `R:` for every instant, then lists the hardest moves in button gaps per second and the W12 findings. For a whole chart it adds the fastest move that cannot be avoided: median 12 on Expert, 21 on Master. It is a rough estimate and cannot fully route 12% of official Master charts. Treat "unassigned" and the top moves as places to look at, not as proof of an error.

## 4. Slides

**Star to launch.** The hand is free for one beat. Tapping the star's own button again during that beat is normal: 55% of charts do it (see [`umiyuri`](patterns.md#3-slide-patterns)).

**Launch.** What else sounds at the launch depends strongly on the difficulty:

| | Nothing | Tap | Another star | Button hit on the slide's own start button |
|---|---|---|---|---|
| Expert | 83% | 8% | 8% | 1% of those hits |
| Master | 22% | 47% | 27% | 41% |
| Re:Master | 17% | 44% | 34% | 42% |

So on Expert, leave most launches empty. On Master, most launches have a hit, and the start button is the most common place for it. Keep the one-beat wait. Only 1.4% of charts change it (W03).

**While it moves** (a chain is one slide from launch to its last end).
- No button is hit during 99% of slides on Expert and 91% on Master. If you add one, use the other hand. Two buttons at once on top of a moving slide never occur.
- Keep taps off the path. Of 7,200 ring slides (`>` `<` `^`), 0.2% have a hit on a button between start and end while the star moves. `check` does not test this.
- Leave the start button alone just after launch: only 0.3% of slides have a hit there within 250 ms.
- Travel time, Expert / Master: 0.5 beat 46% / 69%, 1 beat 26% / 15%, 2 beats 10% / 5%. In milliseconds the median is 280 / 190, and only 1% travel in under 132 / 109.

**End.** Do not put a tap or hold on the end button within 100 ms of the slide end (E07). One action could then trigger both notes [G-GLOSS]. Corpus: one chart does it. When the end button is hit within a second after the end, the gap is over 160 ms in 99% of cases. Slides from two buttons that end together on one button are fine: 56% of charts have them.

A hand that is finishing a slide cannot tap another button at that instant. A note there belongs to the other hand, which must be free and near, not waiting on a star about to launch. `check` does not look at this, so use `hands`. Constructed example:
- Bad: `{8},2/7,3-1[8:1],,3/6-8[8:1],2,4-2[8:1]/6,,` When the tap on 2 sounds, the right hand is just arriving on 1. The left hand is on 6 and must hit 6 again half a beat later. Whoever takes 2 has to leap.
- Fixed: `{8},2/7,3-1[8:1],,3/6-8[8:1],7,2-4[8:1]/6,,` The left hand taps 7, next to 6. The right hand arrives on 1 and finds its next star on 2.

**Two slides at once.** 15% of launches start two slides from two buttons. Both hands are then busy until the first one ends, so add nothing. Three start buttons at one launch never occur.

**Fan slide `w`.** It takes both hands. While it moves, hit no button, keep no hold or touch hold active, and move no slide from another button (W10). None of the 405 corpus fans has a button hit or a hold, not even exactly at the end; one chart runs two fans at once. Touches during the travel are rare (2%). One button at the launch is fine, two never occur. Leave at least 130 ms before the next button hit. See [`wifi`](patterns.md#3-slide-patterns).

## 5. Holds and bound hands

- Never tap a button while a hold on it is active; the corpus never does. Do not start a note on it at the instant the hold ends either (E06): 1 chart does. The finger must lift and press again. When a held button is hit again within a second, the gap is at least 74 ms in 99% of cases and 96 ms in 95%.
- To repeat a held button, end the hold early: `{4}1h[8:1],1h[8:1],` leaves half a beat free. `{4}1h[4:1],1h[4:1],` is an error.

**Bound hand.** During a hold or slide, one hand must play everything else alone. That sets the limits:
- One note at a time. Two together makes load 3.
- Use single notes that one hand can follow: neighbors and small jumps, slower than two hands could play.
- While one button is held, single hits land 1 button away from it 40% of the time, 2 away 34%, 3 away 19%, opposite 7%.
- The tightest gaps must fit the level. W04 compares `bound_gap_p5` with recent official charts of that level; `stats FILE --diff N --level L` shows the range. `--era all` on either command compares with charts of all versions.

Example: ジレンマ, Master 12+: `{8}7h[2:1],8,1,2,3h[2:1],4,5,6,` The left hand holds 7 while the right plays 8, 1, 2. Then the right holds 3 while the left plays 4, 5, 6. Each hand crosses the center line, but only by one button.

## 6. Notes at the same time

- At most two buttons at one instant (E05). A hold still active counts too: with one hand on it, only one new button fits.
- Never write one button twice at one instant (E04), including two stars on one button. Use `*` for two slides from one star.

**Mix the kinds of pairs (EACH).** Share of all pairs:

| Kind | Pairs | Expert | Master |
|---|---|---|---|
| Neighbor | `1/2` `3/4` `5/6` `7/8` | 34% | 21% |
| Mirror | `1/8` `2/7` `3/6` `4/5` | 15% | 15% |
| Opposite | `1/5` `2/6` `3/7` `4/8` | 8% | 18% |
| Same side, one button between | `2/4` `5/7` | 10% | 9% |
| Rare | `1/3` `6/8` `2/3` `6/7` `1/4` `5/8` | 4% | 6% |
| All others | `3/5` `4/6` `1/7` `2/8` `2/5` `4/7` `1/6` `3/8` | 29% | 31% |

In the median chart, mirror pairs are 13% of pairs on both Expert 9-10+ and Master 13-14; neighbor pairs are 36% and 20%. The longest run of mirror pairs is typically 4. Generated charts tend to use mirror pairs for everything, and then both arms repeat one motion all song. Keep mirror pairs below a quarter (90% of charts do) and never leave out neighbor pairs. `stats` shows both as habits.

**Neighbor pair.** Either one hand covers both buttons and the other stays free, or two hands hit side by side (opinion). One hand per pair works well when pairs alternate sides. "411Ψ892", Expert 12+: `{4}1x/2x,7/8,5/6,3/4,` goes right, left, left, right. The tools still count two hands, so do not put a neighbor pair on top of a hold or moving slide.

**Same-side pair such as `2/4` or `5/7`.** The buttons are too far apart for one hand, so the other arm crosses the center line.
- Before, bring the crossing hand close: in 29% of cases the note before is a single hit right next to the pair on the same side. After, give it a way home. The usual next notes are a single hit on the same side (26%), a pair with one button on each side (22%), the same pair again (15%) or a single hit on the other side (15%). The median gap is a beat.
- 踊, Expert 8: `{4}8,7/5,1,2/4,` The left hand taps 8 and steps to 7 while the right reaches over to 5. The left then taps 1 and steps to 2, and the right returns to 4.

## 7. Speed and distance

The faster the notes, the closer together they are. Distance between consecutive single hits, in percent (0 is the same button, 1 a neighbor, 4 opposite):

| Spacing | Expert: 0 / 1 / 2 / 3 / 4 | Master: 0 / 1 / 2 / 3 / 4 |
|---|---|---|
| 32nds | too few | 0 / 91 / 4 / 4 / 1 |
| 24ths | too few | 2 / 75 / 12 / 6 / 5 |
| 16ths | 9 / 69 / 12 / 8 / 3 | 9 / 50 / 24 / 12 / 6 |
| 12ths | 16 / 62 / 18 / 4 / 1 | 23 / 41 / 22 / 9 / 5 |
| 8ths | 52 / 26 / 14 / 5 / 2 | 31 / 37 / 17 / 10 / 5 |
| Quarters | 16 / 42 / 30 / 8 / 4 | 17 / 31 / 22 / 17 / 13 |

Slow notes also form a line: stay, step or turn back. Do not jump across the ring just because there is time. On Expert only 12% of quarters move 3 or 4 buttons. What matters to the hand is milliseconds: `60000 / bpm * beats`. A 16th is 125 ms at 120 BPM, 83 ms at 180 and 65 ms at 230. The limits of each fast pattern are in [patterns.md](patterns.md#4-tap-patterns).
- Below about 65 ms per note, use only sweeps. A sweep needs a free hand from first note to last, and steps of exactly one button.
- With both hands free, alternate them. If one hand must play two notes in a row, put them close together or give it more time.

### Moves into a pair

For a pair, both hands must arrive at once, so less distance is possible than for a single note. Give the buttons to the hands in the easiest way and take the hand that goes farther: from `1/7` to `4/6` the right hand goes from 1 to 4, which is 3 buttons. After a tap, count the hand that has just tapped; the other one comes from its own last button. Share of official joins in which a hand goes 2 or more / 3 or more buttons (Expert 9 to 10+, Master 13 and 13+):

| Time | Tap to pair, Expert | Master | Pair to pair, Expert | Master | Plan with |
|---|---|---|---|---|---|
| under 110 ms | not used | 1% / 0% | not used | 0% / 0% | Master only, 1 button |
| 110-160 ms | 0% / 0% | 6% / 0.2% | 0% / 0% | 6% / 1% | 1 button |
| 160-220 ms | 0.6% / 0.3% | 15% / 2% | 0.1% / 0.1% | 25% / 6% | Expert 1, Master up to 2 |
| 220-450 ms | 14% / 3% | 24% / 5% | 52% / 18% | 46% / 16% | 2, now and then 3 |

An 8th lasts `30000 / BPM` ms and a 16th half of that. At 205 BPM an 8th is 146 ms, so pairs in 8ths may move one button at most; at 170 BPM it is 176 ms, at 130 BPM 231. The same text gets harder as the song gets faster. How to plan it:
- **Keep one hand still, or let each hand move one button:** `3/6` to `4/6`, `1/7` to `2/6`.
- **After a tap, the hand that did not tap should already wait at its half of the pair**, and the tap should be on or next to the other half. So choose the pair first, then the tap before it.
- For a bigger change, leave a whole beat or let a slide carry the hand. Neighbor pairs that one palm takes (`7/8`, then `5/6`) are the only exception: from pair to pair, official charts jump into them from about 160 ms up. W12 counts them like any pair, and 61% of W12 in official charts are such joins. Keep one only if the palm that takes the pair is free and already near it.
- Tap to pair, constructed, Master 13, 205 BPM. Bad, W12: `{8}3,6,4,7,2/4,,,,` The left hand taps 7 and has 146 ms to get to 2, 3 buttons away. Fixed: `{8}3,6,4,7,4/8,,,,` The right hand waits on 4 and the left steps from 7 to 8.
- Pair to pair, constructed, Expert 10, 170 BPM. Bad, W12: `{8}2/8,,1/7,4/6,,,,,` The right hand goes from 1 to 4 in 176 ms. Fixed: `{8}2/8,,1/7,2/6,,,,,` or, with a beat in between, `{8}2/8,,1/7,,4/6,,,,`

**No W12 does not mean a good join.** W12 looks at each join alone and names only what fewer than 3% of official joins do. On Expert up to 10+ that is 2 buttons from 135 to 220 ms, and 3 from 260 to 330 ms after a tap. On Master it is 2 buttons under 110 ms (135 after a tap), then 3 up to about 190 ms, then mostly 4. Holds and slides are not part of the count. Smaller moves show up in `far_moves` and in your own count with the table. `hands` searches for the easiest route through the whole chart, so it shows the best case and can hide a bad join by sending a hand ahead.

## 8. Crossing over

Crossing means that a hand plays buttons on the other side. It is needed when the other hand is bound: while a button is held, 58% of single hits are on the same half of the screen as the held button. Advice (opinion, drawn from the two-hand model):
- Cross only while the other hand is busy or has just finished. Prefer 8 to 1 and 4 to 5: they are neighbors across the center line, so the reach is short.
- Before both hands are needed again, leave time to return. Do not follow a crossed hand with an EACH that forces both arms to untangle.
- A ring slide that ends on the far side leaves the hand there: `1>6[4:1]` leaves the right hand at 6. Let the next note suit that, or let the other hand take the slide.

## 9. Touch notes

- **On the beat by default** ([when offbeats are right](music-mapping.md#7-which-note-type-for-which-sound), W13). W12 does not count touches, so check the way from the last touch to the next button yourself.
- Touches at one instant: one 76%, two 11%, three 7%, four or more 6%. For three or more, use sensors that lie next to each other so that one or two palms cover them. 夢現妄想世界, Expert 10+: `{4}B6/B7/E7,B8/B1/E1,B3/B2/E3,B5/B4/E5,`
- With touches, add at most one button. 7% of touch instants have one, and only 6 in 9,800 have two.

### Touch holds

Most touch holds lie away from the center (88%). 72% of the newest charts have them: usually 1 moment in an Expert chart and 2 in a Master chart, up to 10. The corpus has 164 such moments.

- **One palm per group.** One sensor in 76%, otherwise 2 to 6. All sensors for one hand must be neighbors. Two groups far apart take both hands, and then nothing else may happen: no button, slide or hold in any of the 14 moments that lie on both sides. That includes rows such as `B3h/Ch/B7h`, which `check` counts as one group.
- **Staggered groups.** Add a neighboring sensor while the first is held and the same palm rolls onto it; the load stays 1. Let them all end together (9 of 11 cases). A new touch hold far from the held one needs the other hand.
- **The other hand** often rests: in 74% of the moments there is no button hit, button hold or slide. Only 6% have button hits. If it plays, it plays alone: one button at a time and one slide at a time, never two. In 11% of the moments a slide moves, and it always ends by the release.
- **Which buttons.** Hits during a touch hold are 1 to 4 buttons from the sensor, mostly 1½ to 2½. Never the button in front of it: with `B4h` held leave 4 alone, with `E7h` leave 6 and 7. `check` does not test this.
- **Start.** One button may sound together with the start, usually 3 or more away (17 of 25). Give the arriving hand about a quarter of a second after its last button (so in 95%).
- **Release.** A button exactly at the release (18%) belongs to the other hand and is at least 1½ buttons away. Otherwise the next button comes after 250 ms or more in 96%, 667 ms in the median. Within 400 ms, it is mostly (76%) no more than 2 buttons from the sensor. A neighboring touch may follow at once; the same sensor again only after 740 ms.

A bound hand can still carry a phrase. RE Aoharu, Master 13+, 180 BPM: `{4}A2f/E3fh[4:7],{8}4v1[8:1],4,{2}4-8[8:1],` then `{8}5b,5,4,8b,1,4,{4}5b,` One palm rests on `E3` while the other hand plays two slides and nine taps (stars included), one at a time.

## 10. EX notes

EX notes (`x`) are judged leniently: a hit within the GOOD window counts as the best result [W1003]. About 10% of taps have it. Use EX for sweeps, awkward reaches and notes right after a slide or hold. It can make a hard reach playable but does not excuse a bad placement [RH, opinion], and it removes no rule on this page. In the corpus 12% of notes in sweeps are EX, and long jumps have it no more often than short ones. Keep at least one BREAK without EX in the chart (W07); official charts do [G-RULES].

## 11. Rule table

| Code | Rule | How often official charts break it |
|---|---|---|
| E02 | Slide end or turn must be legal, no `w` in a chain | Never |
| E04 | One button once per instant | 0.8% of charts |
| E05 | At most two tap/hold buttons per instant | Never |
| E06 | No note on a button during its hold, or exactly at its end | Never during; 1 chart at the end |
| E07 | No tap/hold on a slide's end button within 100 ms of its end | 1 chart, exactly at the end |
| E08 | Hand load below 4 | Never |
| W02 | Hand load below 3 | 7.5% of charts, none on Expert |
| W03 | Slide wait of one beat | 1.4% of charts |
| W04, W05 | One bound hand is not asked to play too fast; one button is not repeated too fast | By level, needs `--level` |
| W10 | No button hit, active hold or slide from another button while a `w` moves | Hits and holds: never. Two fans at once: 1 chart |
| W11 | Each chart line fills whole measures. Limits: [syntax, section 10](simai-syntax.md#10-common-mistakes) | Never |
| W12 | No far move into a pair in a short time ([limits](#moves-into-a-pair)) | 16% of Expert and 36% of Master charts have one, 5% and 10% have three or more |
| W13 | Not more touches off the beat than in 95% of official charts, `touch_on_beat` not below p10 | 13% of Expert, 17% of Master charts |
| W14 | Not flat for the level: at most one of `peak15`, `longest_run`, `run_share` below p10 ([intensity.md](intensity.md)) | 8% of Master 13 to 14+ charts |
| W15 | No pair straight before or after an alternating run with less than 90 ms per note ([ways out](intensity.md#6-building-runs)) | 3% of Expert and 26% of Master charts have one, 4% of Master charts three or more |
| by hand | No tap on a ring slide's path while it moves (0.2%), none on the button in front of a held touch sensor | Never |

The checker counts hands, not directions. A passage with no findings can still be awkward, so walk the dense measures through section 3.

## 12. Sources

[G-GLOSS] https://gamerch.com/maimai/533406 (community glossary), [G-RULES] https://gamerch.com/maimai/533359 (community rules), [RH] https://rabbithouse.ink/maimai (one author's guide), [W1003] https://w.atwiki.jp/simai/pages/1003.html (simai notation)
