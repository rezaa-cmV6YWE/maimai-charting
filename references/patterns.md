# Patterns

Building blocks for inventing passages: what the hands do, what you may change, and how to join one block to the next.

All numbers come from 359 official charts of the current style (FESTiVAL and later): 164 Expert, 183 Master, 12 Re:Master. "Master" leaves out Re:Master unless stated. "Opinion" marks advice that was not measured. A few snippets come from older charts, where the technique is still the same. Notation is in [simai-syntax.md](simai-syntax.md). Tags are the names that `python scripts/simai.py patterns --tag TAG --level L --bpm B` and `stats` use.

## Contents

1. [How to use this page](#1-how-to-use-this-page)
2. [Which tag at which level](#2-which-tag-at-which-level)
3. [Slide patterns](#3-slide-patterns)
4. [Tap patterns](#4-tap-patterns)
5. [Hold, touch and BREAK patterns](#5-hold-touch-and-break-patterns)
6. [Joining patterns](#6-joining-patterns)
7. [Worked example: from an official snippet to a new passage](#7-worked-example-from-an-official-snippet-to-a-new-passage)
8. [Sources](#8-sources)

## 1. How to use this page

1. Pick a tag that suits the music ([music-mapping.md](music-mapping.md)) and is common at your level (section 2).
2. Read its entry. The snippets show the idea; they are not material to paste.
3. Change at least three of these: start button, direction, slide shape, spacing, which hand leads, single or EACH, where the BREAK or EX sits, how it ends.
4. Write down where each hand is at the end, then choose the next start (section 6).
5. Run `check` and `hands`. Moving only the start button is a rotation, and players notice that. `transform` is for music that repeats, not for new material.

## 2. Which tag at which level

Percent of charts that contain the tag at least once. E = Expert, M = Master, Re = Re:Master. Small groups: M 11-11+ has 9 charts, M 14+ and Re have 12 each, M 12-12+ has 17.

| Tag | E 8-9+ | E 10-10+ | E 11-11+ | E 12-12+ | M 11-11+ | M 12-12+ | M 13 | M 13+ | M 14 | M 14+ | Re |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `umiyuri` | 0 | 0 | 0 | 6 | 11 | 24 | 24 | 39 | 34 | 50 | 75 |
| `one-stroke` | 0 | 0 | 0 | 0 | 67 | 41 | 32 | 39 | 44 | 33 | 42 |
| `star-stream` | 5 | 6 | 12 | 40 | 89 | 53 | 61 | 63 | 81 | 25 | 67 |
| `twin-slide` | 100 | 98 | 100 | 94 | 100 | 100 | 95 | 96 | 97 | 100 | 100 |
| `same-head` | 41 | 55 | 41 | 60 | 89 | 88 | 81 | 91 | 88 | 75 | 92 |
| `chain` | 43 | 64 | 71 | 80 | 67 | 94 | 93 | 91 | 97 | 92 | 92 |
| `wifi` | 19 | 49 | 41 | 57 | 33 | 71 | 81 | 78 | 69 | 75 | 92 |
| `fast-slide` | 0 | 0 | 3 | 9 | 0 | 6 | 2 | 11 | 9 | 58 | 25 |
| `slow-slide` | 59 | 87 | 94 | 97 | 67 | 82 | 86 | 93 | 97 | 100 | 58 |
| `trill` | 3 | 13 | 35 | 77 | 33 | 53 | 68 | 80 | 100 | 100 | 83 |
| `axis-trill` | 3 | 0 | 9 | 37 | 11 | 12 | 27 | 48 | 81 | 83 | 50 |
| `sweep` | 3 | 0 | 0 | 29 | 0 | 12 | 59 | 87 | 91 | 100 | 67 |
| `jack` | 35 | 25 | 38 | 49 | 33 | 12 | 54 | 52 | 78 | 100 | 58 |
| `doubles` | 32 | 57 | 65 | 69 | 78 | 12 | 24 | 30 | 41 | 50 | 58 |
| `stream` | 0 | 0 | 0 | 0 | 0 | 0 | 17 | 28 | 66 | 92 | 42 |
| `each-run` | 19 | 15 | 26 | 57 | 67 | 71 | 78 | 74 | 91 | 92 | 83 |
| `bound-hand` | 32 | 58 | 32 | 26 | 22 | 41 | 54 | 46 | 56 | 58 | 67 |
| `touch-run` | 11 | 4 | 3 | 34 | 11 | 41 | 51 | 76 | 81 | 83 | 67 |
| `touch-hold` ‡ | – | 86 | 71 | 50 | – | – | 78 | 76 | 60 | – | – |
| `tap-touch` | 0 | 0 | 0 | 0 | 0 | 6 | 2 | 2 | 3 | 0 | 0 |
| `break-run` | 32 | 45 | 53 | 80 | 67 | 59 | 59 | 81 | 75 | 92 | 100 |

- ‡ Only the 61 charts since CiRCLE PLUS, the first version that has them. – means fewer than 5 charts.
- **Standard equipment on Master:** `twin-slide`, `chain`, `same-head`, `slow-slide`, `wifi`. Plan at least one chain in every Master chart.
- Below 10% means rare: leave it out unless the music asks for it. On Expert up to 12+, `one-stroke`, `stream` and `tap-touch` never occur, and `umiyuri` and `fast-slide` are rare.
- `twin-mirror` and `twin-rot180` are special cases of `twin-slide`: 63% and 72% of Master charts have them, 68% and 41% of Expert charts.

## 3. Slide patterns

**Slides come in groups.** Another star follows or precedes within a measure for 58% of star beats on Expert 9-10 and 91% on Master 13-14. Write them in twos to fours that answer each other: right then left, down then up, short then long. A lone slide here and there sounds like an accident. When stars are one beat apart, each is tapped as the previous slide launches.

**Change three things separately**, so that not every slide feels like the same reset (Expert 9-10 and Master 13-14):
- **Launch.** In a typical Master chart 41% of the slides have a tap on their own start button at the launch, 19% nothing, 20% a tap elsewhere, 11% another star. Few charts go above 65% own-button. After two or three of those, leave the launch empty or give it to the other hand or a touch. On Expert leave most empty.
- **Wait** between star and launch. Empty in 70% on Master and 98% on Expert. On Master 10% have a tap on the star's button and 21% something else.
- **Travel and end.** A typical Master chart uses 7 travel times (the most common one for 70% of slides), an Expert chart 5. Straight or not, ends are 3 buttons away in 44% (Expert 60%), opposite in 31% (27%) and only 2 away in 18% (8%).

Constructed, Master: `{8}2-6[8:1],,7-4[8:1]/2,,,,3-8[4:1],,` then `{8}6,7,,,1b/7b,,,,` Three slides, right, left, right: the first launches with its own button, the second with nothing, the third under a tap of the other hand and twice as slow.
### `umiyuri` ウミユリ
A star on every beat and a tap on every half beat. While one hand traces, the other taps the next star. Rare on Expert.
- Official: `{8}7-2[8:1],7,4-1[8:1],4,5-8[8:1],5,1>8[8:3],1,` (メルティランドナイトメア, Master 11+, 140 BPM). With EACH: `{8}2x/8x-6[8:1],,4/8-2[8:1],4,5/8<5[8:1],5,4/8-4[8:1],4,` (Elusive Enforcer, Master 13+, 185 BPM).
- Vary: put the half-beat tap on the star's own button (55% of Master runs) or give it to the other hand (41%), but do not mix the two in one run (4%). The next star may be 0 to 4 buttons away, 2 a little more often than the rest. Run length 4 to 7 stars. End with a longer slide, a sweep or a pair.
- Breaks: a half-beat slide arrives exactly on the next half-beat tap, so that tap must be on another button (E07).
### `one-stroke` 一筆書き
**Linked slides**: each slide starts where the last one ended, so one hand draws one long line and the other taps the stars. Not on Expert. 87% of Master 12+, 66 to 69% of 13 to 14 and half of 14+ charts have a phrase of 3 or more, and nearly all of those have a [`chain`](#chain-連結スライド) too: the two are variations of one idea. A chain can open the phrase or close it: `{4}3b>1-4[4:3],,,4-8[4:1],8>3[4:1],3-7[4:1],7<4[4:1],4-8-5[2:1],,,,` (constructed). Good over a steady pulse on the beat, also in a quiet break. `stats` counts these phrases.
- Official: `{4}8<4[4:1],4>8[4:1],8<4[4:1],4-8[4:1],8>4[4:1],4<8[4:1],8,2b,` (METEOR, Master 12, 170 BPM). Faster and pointed: `{4}7-2[8:1],2-5[8:1],5-8[8:1],8-4[8:1],4-1[8:1],1-6[8:1],6-3[8:1],3,` (アンビバレンス, Re:Master 13+, 187 BPM).
- Vary: end 4 buttons away (50%), 3 (44%) or 2 (6%). Shapes `>` 29%, `<` 28%, `-` 15%, `V` 12%. One beat of travel in 90%, which makes the line continuous; half a beat gives a stop at each corner. 4 to 7 stars.
- Breaks: two slides that go there and back forever. Change shape or offset at least once in four.
### `star-stream`
Stars on every beat with no steady half-beat taps and no end-to-start link. The slides are the rhythm. On Expert it becomes usual only at 12+ (61%).
- Official: `{4}7-4[8:1],2-5[8:1],6-1[8:1],3>6[2:1],` (Round Round Spinning Around, Expert 10, 175 BPM). With EACH: `{4}2/5-1[8:1],3-6[8:1]/5,3/8-4[8:1],2>1[2:1]/8,` (管弦楽組曲 第3番 ニ長調「第2曲（G線上のアリア）」BWV.1068-2, Master 13+, 180 BPM).
- Vary: single stars (96% on Expert), or a second note beside the star (49% on Master), usually on the button that launches at that moment. Swap sides on two of three stars. Travel half a beat (92%).
- Breaks: a star right on the previous slide's end button (3%). That reads as `one-stroke`; choose one idea.
### `twin-slide`
Two slides from two buttons, together. Both hands trace, so nothing else may move.
- Official: `{8}5b,3b/6b,2b/7b,1b/8b,1,2,3/4,3v1[16:3]/4V68[16:3],` (Princess♂, Expert 10, 92.5 BPM). `{4}3-1[8:1]b/4-8[8:1]b,4b/3b,3>1[8:1]/4q8[8:1],4/3,` (Colorful Starting Line, Master 13, 162 BPM).
- Vary: starts `1/2`, `7/8`, `2/6`, `1/8`, `3/7`, `4/5`. Same shape or two shapes. Both ends on one button in 20% on Master. Launch: on Master 63% have a pair at the launch, mostly the two start buttons again; on Expert practically none do.
- Breaks: two fans at once, or a third note while they move (W02).
### `twin-mirror` and `twin-rot180`
Twin slides with symmetry. Mirrored (left to right, or top to bottom), both hands do the same and it feels calm even at speed. Turned by 180 degrees, one hand goes up while the other goes down.
- Official, mirror: `{1}3V14[2:1]/6V85[2:1],` (Agitation！, Expert 10, 163 BPM). `{8}5/4,6/3,7/2,8^5[8:1]/1^4[8:1],,8b/1b,,,` (エイプリルスター, Master 13, 185 BPM).
- Official, rot180: `{2}2v8[8:1]/6v4[8:1],3v5[8:1]/7v1[8:1],` (電脳眠眠猫, Master 13, 160 BPM). `{4}8,3-6[8:1]/7-2[8:1],3x/7x,,` (MORNINGLOOM, Master 13+, 204 BPM).
- Vary: write one path, then get the other from `transform --op mirror-lr` or `rot180`. Lead in with pairs of the same symmetry, or turn the start pair by one button for a second twin.
- Breaks: overuse of the mirror, the first idea everyone has. Follow it with an unsymmetric twin. After a rot180 twin, long crossed paths leave no time for a pair on the start side.
### `same-head` 同始点
One star, two slides. Both hands trace away from one button.
- Official: `{8}5,5,3,3,2,2,8pp4[4:3]*qq4[4:3],,` (WE'RE BACK!!, Expert 12, 185 BPM). `{16}1x,2,3,4,5x,6,7,8,1x<6[8:1]*>4[8:1],,2x/8x,,1x,,,,` (Round Round Spinning Around, Master 13, 175 BPM).
- Vary: mirrored ends (43% on Master), one shared end (23%), or uneven (34%). Shapes `-` with `-` 39%, `<` with `>` 11%, `pp` with `qq` 9%, two chains 5%. Keep both travel times equal.
- Breaks: another note while it moves. The load formula counts one start button, but both hands are busy, so `check` stays silent. Next, use one button on each end's side.
### `chain` 連結スライド
One slide through several corners: one hand, one long breath. It is the usual way to give a phrase one long gesture. Median 5 to 8 per chart from Master 12+ up, 1 to 3 on Expert 10 to 12+.
- Official, Expert: `{8}6h[1:4],,,4,4,,5-7-3-1[4:3],,` (2代目閻魔, Expert 10, 135 BPM). Master, a phrase of short slides that a chain closes: `{8}6-8[8:1],6,1-5[8:1],1,7-4[8:1],7,2-8-6-1-3[4:3],2,` (RE Aoharu, Master 13+, 180 BPM). With a BREAK on the path: `{8}3x,,1/2,1/2,1/8>5[24:7]b,7,6-4-2-8-6[4:3]b,,` (RED, Master 13, 168 BPM).
- **Segments.** 2 (70%), 3 (21%) or more. Only 31% are all straight (Expert 43%): the rest mix lines (54% of all legs) with ring legs (24%), `v` and `V` (11%) and loops (10%). Official mixes: `5>2-6`, `7>8-2`, `5-1<7`, `7-5v4-2`, `5V71-3`, `5<1qq4`. With three or more, all straight is the most common choice (46% on Master, 70% on Expert), such as `1-3-7-5`.
- **Corners.** Two straight legs usually double back sharply and end 1 or 2 buttons from where they began (71%), such as `1-5-7`, `1-4-6` or `1-4-8`. Right back to the start is rare (4%).
- **Corner timing.** With one duration the star keeps one speed, so a leg takes time by its length: about 1.4, 1.8 and 2.0 for a line 2, 3 or 4 buttons across, 0.8 per button on the ring. Corners therefore mostly miss the grid, and that is normal: launches (90%) and ends (84%) meet a sound in the audio, corners (69%) hardly more often than chance (62%). If a corner must hit a sound, make both legs equal (`1-4-7[4:1]` turns exactly halfway) or time every leg (`1-5[4:1]-7[8:1]`; 39% of chains on Expert, 5% on Master).
- **Speed.** Allow about 1 beat per leg on Expert and 0.75 on Master. Only 10% are faster than 230 ms per leg on Expert or 130 ms on Master.
- **Launch and travel.** On Master the launch is empty more often than for other slides (47%), and nothing is hit during 60% of chains; the rest get single hits by the other hand, never pairs. On Expert leave both empty (95%, 99%).
- **End.** Choose the end button for the next pattern first, then the middle. Ends lie anywhere from 1 to 4 buttons from the start. The next hit comes within a beat in 84% on Master and is a pair in 36% (Expert 51%).
- Let it close a phrase or carry a held note (opinion). Two chains at once, one per hand, make 11%. A BREAK on the path is twice as common as on other slides (15% against 8%).
- Breaks: corners faster than the eye can follow, and a hit under the hand that is still tracing.
### `wifi`
The fan slide `w`. Both hands sweep across the screen.
- Official: `{4}3h[8:1]/7h[8:1],2h[8:1]/8h[8:1],1w5[4:1]b,,` (つるぺったん, Expert 10, 180 BPM). `{16}2h[16:3],,,3h[16:3],,,4,,5w1[8:1],,,,5,,,,` (Dive into The Sky ～initialized～, Master 13, 165 BPM).
- Vary: start 1 or 8 (57%), 5 or 4 (32%). At the launch hit the start button (53% on Master) or nothing (36%; always on Expert). Half a beat of travel in 83% on Master; half a beat to two beats on Expert.
- Breaks: any button or hold while it moves (W10). After it, the next hit is a pair in 76% of cases, mostly 2 buttons to one side of the end button.
### `fast-slide`
Travel of a quarter beat or less: a flick. Rare on Expert, and uncommon on Master until 14+.
- Official: `{2}5/6-8[16:1],5/6-1[16:1],` (Supersonic Generation, Expert 11+, 155 BPM). `{16}2b/5b,,7,8,6,,4,5,3-7[16:1],,,7<3[8:1],,,1,,` (Dive into The Sky ～initialized～, Master 13, 165 BPM).
- Vary: mostly `-` (86% on Master). Use it twice or three times in a row: another one follows within a measure in 57% of cases.
- Breaks: long shapes. The median travel is 100 ms on Master, enough for a straight line and not for a loop.
### `slow-slide`
Travel of 3 beats or more, for a held note or a rise.
- Official: `{8}6,6,4,4,5,5,3>5[4:3],,` (ouroboros -twin stroke of the end-, Expert 12, 188 BPM). `{8}8V26-4[4:3]b,,3,3,3,3,3,3,` then `{4}3,3-7[8:1]/4,3/4-8[8:1],4,` (ハオ, Master 13, 176 BPM).
- Vary: chain first (45% on Master, 29% on Expert), then ring or loop (`pp`, `qq`). On Expert leave the other hand empty (98%). On Master 65% are empty, 25% have 1 to 3 hits meanwhile, 10% have more.
- Breaks: two notes at once on top of it (W02), and taps on its path.

## 4. Tap patterns
### `trill` トリル
Two buttons in turn, one hand each.
- Official: `{16}1,8,1,8,1,8,1,8,2,7,2,7,3,6,3,6,` (Last Kingdom, Expert 12, 150 BPM). `{16}1,8,1,8,2,7,2,7,3,6,3,6,4,5,4,5,` (まっすぐ→→→ストリーム！, Master 13, 184 BPM).
- Vary: 4 notes (63% on Master) to 9. Move the pair every 4 notes; in 79% of back-to-back trills both buttons change. Neighbors `3/4`, `1/2`, `5/6`, `1/8` are the most common pairs. Start with the left or right hand. End on a single note, a BREAK or a star.
- Breaks: 16ths above about 240 BPM (61 ms per note is the fast 5% on Master). Rare on Expert below 10+.
### `axis-trill` 軸トリル
A trill where one hand stays and the other walks. Rare on Expert below 11+ and Master below 12+.
- Official: `{8}1x,5,2,5,3,5,4,5,` (ウマイネームイズうまみちゃん, Master 12, 184 BPM). `{16}3,4,3,5,3,4,3,2,3,1,3,8,3,7,3,6,` (OTOGEMA, Master 13+, 145 BPM).
- Vary: fixed hand on or off the beat; walk by neighbors, bounce between two, or jump. 6 to 9 notes. Change the axis halfway.
- Breaks: a walk that passes over the fixed hand. Turn back or stop before it.
### `sweep` 流し
Neighbors in one direction, brushed with one arm. The only pattern for notes under about 65 ms. Rare on Expert below 12.
- Official: `{16}5x,6x,7x,8x,4x,3x,2x,1x,5x,6x,7x,8x,4x,3x,2x,1x,` (アマツキツネ, Master 11+, 190 BPM). `{16}1,2,3,4,8,7,6,5,2x-8[8:1],,2,,6x-4[8:1],,6,,` (無間嫉妬劇場『666』, Master 13, 170 BPM).
- Vary: 4 notes (55%) or 8 (11%). 16ths 57%, 32nds 21%, 24ths 15%. Both directions are equally common. A second sweep often follows, and it mostly starts 3 or 4 buttons from the last note, so the other hand takes it. EX in 13% of sweep notes on Master, 21% on Expert.
- Breaks: one odd step in the middle, or the sweeping hand being needed on the other side right after.
### `jack` 縦連
One button three or more times.
- Official: `{8}8,,8,,7x,7x,7x,,` (アンドロイドガール, Expert 10, 192 BPM). `{8}1-7[8:1],,5q2[4:1],,4,4,4,,` (三日月ステップ 2023, Master 13, 167 BPM).
- Vary: 3 notes (76%) or 4 (13%). 8ths 52%, 16ths 27%, 12ths 21%. Leave to a neighbor (56% of single notes) or an EACH (42% of all continuations). Buttons 1, 4, 5 and 8 are the most usual.
- Breaks: too fast for the level (W05). The fast 5% is 114 ms on Expert, 70 ms on Master.
### `doubles`
Pairs `a a b b c c`. Typical for Expert, where half of all consecutive 8ths repeat the button. On Master only 31% do, so use it less.
- Official: `{8}7,7,5,5,6,6,3,3,` (Luminaria, Expert 12, 227 BPM). `{8}3,3,1,1,2,2,3/8,,` (過去を喰らう, Master 13, 187 BPM).
- Vary: 6 or 8 notes in 8ths. Steps of 1 or 2 buttons between pairs (76% on Expert, 79% on Master). Zigzag instead of one direction. Give each pair to one hand, in turn. Replace the last pair with an EACH or a slide.
- Breaks: starting off the beat. 91% on Expert start on it.
### `stream` 乱打
Eight or more fast single notes with no simple shape. Hands alternate throughout. Not below Master 13, and not on Expert up to 12+.
- Official: `{16}1/8,,2/7,,3/6,,4/5,,5x,4x,6x,3x,7x,2x,8x,1x,` (Catch the Wave, Master 12, 153 BPM). `{16}1/8,,2,4,3,5,4,6,5,7,4,6,3,5,2,4,` (アンクローズ・ヒューマン, Master 13, 178 BPM).
- Vary: decide each hand's path separately, then interleave them. Hands may open, close, climb together or trade sides. 8 to 17 notes. End on an EACH or a star (27% each).
- Breaks: two notes in a row for one hand by accident. Write R and L over every note before you accept it.
### `each-run`
Four or more pairs in a row, both hands in step.
- Official: `{8}5/6,5/6,4/7,4/7,3/8,3/8,1b/2b,,` (管弦楽組曲 第3番 ニ長調「第2曲（G線上のアリア）」BWV.1068-2, Expert 10, 180 BPM). `{8}5/8,4/7,3/6,2/5V71[4:1]b,,1x,2x-6[8:1]b,,` (RED, Master 13, 168 BPM).
- Vary the step from pair to pair. Master: both turn the same way 42%, move apart or together 28%, same pair 27%. Expert: same pair 60%, apart or together 26%, same way 12%. 4 or 5 pairs in 8ths.
- **Step size** depends on milliseconds. With less than 220 ms between pairs (8ths above 136 BPM) no hand moves more than one button in 93% of steps on Expert. On Master that is 93% under 160 ms and 74% from 160 to 220 ms, and the rest is mostly 2 ([table](playability.md#moves-into-a-pair)).
- Breaks: pairs chosen for variety and not for the hands, such as `1/7,4/6` in 8ths. No pause after it. In 66% on Master the next note waits longer than the run's own spacing.

## 5. Hold, touch and BREAK patterns
### `bound-hand` 拘束
One hand holds or traces while the other plays 4 or more hits alone. Limits are in [playability.md](playability.md#5-holds-and-bound-hands).
- Official: `{4}7h[2:3],,5,5,` then `{4}6,6,4,,` (過去を喰らう, Expert 10, 187 BPM). `{4}2h[1:2],8,8,1,` then `{4}3,4,5,6,` (Make Up Your World feat. キョンシーのCiちゃん & らっぷびと, Master 13, 180 BPM).
- Vary: bind with a hold (all on Expert, 61% on Master) or a slide (36% on Master). The free hand stays (about half) or steps to a neighbor (30% Expert, 41% Master). Quarters on Expert, 8ths too on Master. Then swap hands.
- Breaks: an EACH during the hold (W02), or 16ths for one hand (W04).
### `touch-run`
Four or more touch notes in a row. Hands leave the ring. Rare on Expert below 12.
- Official: `{8}E2,E3,E4,E5,E6,E7,E8,,` (WE'RE BACK!!, Expert 12, 185 BPM). `{16}A7,D7,A6,D6,A2,D3,A3,D4,6,,6-2[8:1],,,,4,,` (Drivessover, Master 13+, 182 BPM).
- Vary: a ring of `E`, a zigzag `A`-`D`, a line through `B` and `C`, or groups of neighbors. 4 to 7 notes, 8ths down to 32nds.
- **Beat:** let it start or end on a beat, on a note the player hears. Runs of 4 or more start on one in 81% (Expert) and 66% (Master), and start or end on one in 90% and 79%. The notes between may be offbeat.
- Breaks: a run that touches no beat (W13), above all the two-touch pickup between two beats ([why](music-mapping.md#7-which-note-type-for-which-sound)). A button right after it: in 74% on Master there is a longer gap first.
### `touch-hold`
A touch hold away from the center: a palm rests on `E`, `B`, `A` or `D` sensors while the music breathes. It is a device for rest and tension, not for density. Which hand, which buttons and the release are in [playability.md](playability.md#touch-holds); this entry is about design. Numbers: 164 moments in the 61 charts since CiRCLE PLUS.
- Official: a run that comes to rest, `{8},E2,E3,E4,E5h[4:1],,8b,,` (Elusive Enforcer, Master 13+, 185 BPM). Three palms in turn, `{4},B5/B6/B7,C,B2h[4:1]/B3h[4:1]/B4h[4:1],` (2代目閻魔, Expert 10, 135 BPM). Staggered, `{4}B4h[4:3],B5h[2:1],B6h[4:1],B7,` (Galaxy Blaster, Master 14, 208 BPM).
- **When.** A note that rings on, a stop, a breath before the next section, an intro or outro. 71% start alone, 71% on beat 1 or 3. Length 1 beat (29%) or 2 (20%), at most 4 in 84%. During 80% nothing else is hit. Do not use it to fill a dense passage.
- **How often.** 1 moment in a typical Expert chart (1 in 10 has 3 or more), 2 in a Master chart (1 in 10 has 10 or more). 72% of charts have one, with no clear tie to the level. Keep it to one or two passages, and let it return with the music.
- **Lead in** with touches: 65% follow a touch or touch hold, mostly a beat (44%) or two (20%) later. From a single touch the hold is one sensor further in 70%, so a short run simply stays on its last sensor. The run may begin off the beat if the hold lands on one, as in the first example; the hold itself is on a beat in 85%.
- **One sensor (76%).** `E` first, then `B`, mostly in the lower half: `E3` to `E7`, `B3` to `B6`. `A` and `D` lie by the buttons, so use them where that side is free.
- **Clusters (24%)** make it a chord: 2 or 3 neighbors for one palm (`B3h/B4h/E4h`), or two groups that mirror each other (`B3h/B6h`) for both hands, which then stops everything. 4 to 6 sensors are for a great accent, sometimes as a fast series of half a beat each.
- **Steps.** When single touch holds follow each other closely, the next one is 1 sensor away in half of the 28 cases and 2 in 21%, on the same letter (93%). Walk one way at a steady pace: `{2}E8h[4:1],E7h[4:1],`, then `E6`, `E5`, `E4`, each held for half of its step.
- **Staggered chord.** Add a neighbor every 3/4 to 2 beats and make each hold shorter, so that all end together. The chord grows under one palm. Good for a rising pad or a build.
- **Free hand.** Only 6% have button hits meanwhile and 11% a slide. If it plays, write one voice, single hits and single slides: `{8}E7fh[4:7],,5v8[8:1],5,5-1[8:1],,,,` (RE Aoharu, Master 13+, 180 BPM). On Expert leave it empty.
- **Leave.** On Master the next hit comes at the release (33%) or a beat later (33%), on Expert mostly 2 beats later. At the release, give the other hand a button 2 to 4 away from the sensor (26 of 28). A beat later, 1 or 2 away suits the hand that held (18 of 28). Add `f` to the hold that closes a section (13%).
- Constructed, Master, 175 BPM: `{8}2/7,,3,,E3,E4,E5h[2:1],,` then `{8},,2b,,6,7,1/8,,` The run stays on `E5`, the right hand lands `2b` at the release, and the left has a beat to reach 6.
- Breaks: a pair or a busy line on top of it, a button right in front of the held sensor, holds in every section.
### `tap-touch`
Buttons and touches in turn, in 8ths: `{8}8,,8,E4,8,E3,8,E2,` (See The Light, Master 13+, 150 BPM). Only 4 charts have it, so keep it for a special moment, and never ask one hand for both layers in 16ths. Here the taps begin on the beat and carry the rhythm. If the touches fall on the half beats, those must be notes of the melody, not the hi-hat; otherwise swap the layers.
### `break-run`
Three or more moments with a BREAK, at most a beat apart. It marks a landing: 35% on Master and 40% on Expert lie in the last fifth of the chart.
- Official: `{4}6bx/7bx,2bx/3bx,6bx/7bx,,` (テトリス, Master 12, 170 BPM). `{8}3b,1b-4[8:1]b,7b-3[8:1]b,1b,7bv1[8:1]b*v5[8:1]b,,,,` (ネコ日和。[DX], Master 13+, 171 BPM).
- Vary: pairs or singles, stars and slide paths as well as taps. Three moments (52% on Master) or four (24%).
- **BREAK on a slide path** (`1-5[8:1]b`): 92% of Master and 79% of Expert charts, median 6 and 2 paths. For the slide that lands a phrase. In 75% the star tap stays a normal note.
- **BREAK hold** (`2bh[4:1]`): 71% and 64% of charts, median 2. For an accent that rings on. Mostly in a pair (Expert 84%, Master 65%), 1 beat long or half a beat.
- Breaks: quiet music, or BREAK runs in every section. Then nothing stands out.

## 6. Joining patterns

A join is good when each hand is already close to its next note. Decide joins by hand, not by button number. Numbers here are Master.

| After | Hands are at | Good next step | Official charts |
|---|---|---|---|
| Tap or pair, then a pair | One hand on the tap, the other on its own last button | Choose the pair first. One hand stays or each moves one button; the hand that did not tap already waits at its half. More only with time ([table](playability.md#moves-into-a-pair)) | From 110 to 160 ms a hand moves 2 or more in only 6% |
| Single slide | Tracing hand on the end button; other hand free since the star | A note at the end moment belongs to the free hand, which must already be near it ([why](playability.md#4-slides)). The tracing hand plays next, half a beat later, 1-3 buttons from the end | 43% of ends have a hit at that instant, on another button. The next single hit is 1-3 buttons from the end in 82%, half a beat later in 60% |
| Twin, `same-head` | One hand on each end | A pair near both ends, or a rest | Twin follows twin within a measure in 33% |
| `wifi` | Both near the far side | A pair around the end button | 76% continue with a pair |
| Trill, stream | On the last two buttons | The hand whose turn it is moves one button. Never straight into a pair below 90 ms (W15, [ways out](intensity.md#6-building-runs)) | After a trill, 69% of single hits are 1 button from that hand's last note. Spacing stays the same in 75% |
| Sweep | Sweeping hand at the last note; other hand rested | Other hand starts across, 3-4 buttons away, or a pair | Next note is BREAK in 25%, a pair in 37% |
| `jack` | One hand on the button; the other free | Neighbor button, or free hand plus a pair | 56% neighbor |
| `each-run`, `touch-run` | Both hands known, both tired | Half a beat to a beat of rest, then a star or pair | About 70% wait longer than the run's spacing |
| Hold | Holding hand on that button until the end | Other hand takes the note at the hold's end; holding hand comes in half a beat later | A note on that button at the end is an error (E06) |
| Touch hold | Holding palm on the sensor until the end | Same as a hold, or go on with the next touch | At the release a button 2-4 away, a beat later one 1-2 away |

**Five steps for every join**
1. Note for both hands: button, and the beat on which it is free. A slide frees its hand at launch + travel, not at the star.
2. The free hand takes the next note. If both are free, the one that did not play last.
3. Keep the distance in line with the time, in milliseconds. Single notes: mostly one button after a 16th, up to three after an 8th ([speed and distance](playability.md#7-speed-and-distance)). Into a pair: one button below 160 ms, two on Master up to 220 ms.
4. If a hand has crossed the center line, give it a way home: a slide that leads back, a rest, or a note on that side.
5. Start the next pattern on a beat. Most start there: 74% of trills, 66% of sweeps, 83% of `doubles`.

**Resets**, when the hands are tangled: a rest (half a beat uncrosses the arms, a full beat lets you start anywhere; opinion). The wait of a star. A slow slide with nothing on it, the usual resting place on Expert, or a touch hold. Or a slide as a vehicle: pick the end button for the next pattern first, then the shape that gets there.

**Join that fails.** `{16}1,2,3,4,5,6,2/8,,,,,,,,,,` gives W12 at 170 BPM: the sweeping arm is at 6 and has a single 16th to reach its half of the pair, and `hands` shows 21 gaps/s. **Fixed:** `{16}4,3,2,5,6,7,2/8,,,,,,,,,,` has the same rhythm and needs 11. The right hand runs up 4, 3, 2 and the left 5, 6, 7, so each continues straight into its half of the pair. **Another**, Master 13+, 145 BPM: `{16}7,3,7,3,1/7,,,,8b,,,,,,,,` gives W12, because the right hand has 103 ms from 3 to 1. **Fixed:** `{16}7,3,7,3,2/7,,,,8b,,,,,,,,` moves it one button while the left stays.

**Repeat, then change.** Official charts often play a pattern twice in different places before leaving it: on Master another trill follows a trill within a measure in 44% of cases, a sweep a sweep in 46%, a jack a jack in 34%. Back-to-back sweeps reverse direction in 57%. **When a phrase returns**, keep its rhythm and its recognizable moment ([music-mapping.md](music-mapping.md#8-repeated-music)) and rotate the idea around them: first the other hand leads, then the same star takes a longer path or another end, then the launch gets a pair or a touch, then the last measure lands with BREAKs. Changing singles to BREAKs in an otherwise copied phrase is not a development.

## 7. Worked example: from an official snippet to a new passage

Start: `{8}7-2[8:1],7,4-1[8:1],4,5-8[8:1],5,1>8[8:3],1,` (メルティランドナイトメア, Master 11+). Goal: Master 13 at 170 BPM, a phrase that ends on a hit in the next measure. Constructed for this guide:
```
{8}8-5[8:1],8,1-4[8:1]/8,1,6-1[8:1]/1,6,3>1[8:1]/6,3,
{16}3,,,,8,7,6,5,2b,,,,,,,,
```

1. **Where slides end.** In the original the hand that ends at 2 must play 5 half a beat later, 3 buttons away. At 170 BPM that is 176 ms, so here each slide ends one button from its hand's next star: `8-5`, then 6; `1-4`, then 3.
2. **Single to EACH.** Each launch also gets a tap on its own start button, which makes a pair with the next star: `1/8`, `1/6`, `3/6`. The hands still take turns.
3. **Ending.** Instead of a long ring slide, a short one brings the right hand from 3 to 1. The left hand crosses to 1 with `6-1`, leaves it before the right arrives and sweeps 8 to 5. The right hand then hits `2b`, one button away.

Why it plays: in every pair one hand is launching from the button it has just tapped, and the other moves at most one button. No tap is on an arriving slide's button.

## 8. Sources

- Japanese names and definitions: https://gamerch.com/maimai/533406 (トリル, 軸トリル, 縦連, 拘束), https://gamerch.com/maimai/534658 (一筆書き), https://gekkouga-kio.hatenablog.com/entry/2023/12/18/000144 (ウミユリ, 流し), https://mai-notes.com/tag (連結スライド, 乱打)
- 同始点 and the EACH form of ウミユリ: https://mmfc.top/api/v1/system/resources/maimai-charting-tutorial-basics.pdf
