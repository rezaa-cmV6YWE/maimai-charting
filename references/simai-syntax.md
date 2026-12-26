# Simai syntax

How to write a maimai DX chart as text in `maidata.txt`. This covers Expert, Master and Re:Master. "Corpus" means 359 recent official charts (FESTiVAL and later) converted to simai: 164 Expert, 183 Master, 12 Re:Master. Counts come from there. Links in brackets such as [W1003] are listed at the end.

## Contents

1. [File template](#1-file-template)
2. [Timing](#2-timing)
3. [Buttons and sensors](#3-buttons-and-sensors)
4. [Taps, holds and touches](#4-taps-holds-and-touches)
5. [Slides: the timeline](#5-slides-the-timeline)
6. [Slide shapes](#6-slide-shapes)
7. [Legal slide ends](#7-legal-slide-ends)
8. [Durations](#8-durations)
9. [Several slides from one star, chains, BREAK slides](#9-several-slides-from-one-star-chains-break-slides)
10. [Common mistakes](#10-common-mistakes)
11. [Syntax to avoid](#11-syntax-to-avoid)
12. [Sources](#12-sources)

## 1. File template

```
&title=Song title
&artist=Artist name
&first=0.50
&des=Designer name
&lv_5=13
&des_5=Designer name
&inote_5=
(180){1},
{4}1,2,3,4,
{8}5-1[8:1],5,,6,7-3[8:1],7,,8b,
E
```

| Field | Meaning |
|---|---|
| `&title`, `&artist` | Song title and artist |
| `&first` | Seconds from the start of the audio to the start of the chart, which is where the first comma begins counting. Decimals allowed |
| `&des`, `&des_N` | Chart designer, for the whole file or for one difficulty |
| `&lv_N` | Displayed level: `13` or `13+` |
| `&inote_N` | The chart itself. It runs until the next line that starts with `&` |

- `N` is the difficulty: 4 = Expert, 5 = Master, 6 = Re:Master. [W510]
- Save as UTF-8 without BOM. Never start a chart line with `&`. Leave the first measure empty: Majdata clicks on the first 4 beats of the chart, counted from `&first`, and nothing can turn that off. The music should start after them too (95% of official songs with audio leave at least 2 beats, half leave 4). The first note comes at least 1 second into the audio (`check` code W06).
- Write one measure per line and begin each line with its `{div}`. Then `check --strict-lines` finds every wrong comma count (W11). With `--level`, `check` and `stats` compare with these recent charts; `--era all` compares with charts of all versions.

## 2. Timing

A chart is a grid. `(bpm)` sets the tempo, `{div}` sets the size of a step, and each `,` ends a step and moves time forward. Whatever is written before a comma sounds at the start of that step.

| Text | Meaning |
|---|---|
| `(180)` | 180 beats per minute. Decimals allowed. Write it before the first `{div}` |
| `{8}` | Each comma is one 8th note, so a 4/4 measure needs 8 commas |
| `{#0.35}` | Each comma is exactly 0.35 seconds. The corpus never uses it |
| `,,` | An empty step: a rest |
| `E` | End of the chart. `E` followed by 1 to 8 is a touch sensor instead |
| `\|\|` | Comment to the end of the line |

One comma lasts `240 / bpm / div` seconds [W1003], or `4 / div` beats: 1/2 beat in `{8}`, 1/3 in `{12}`, 1/4 in `{16}`, 1/6 in `{24}`, 1/8 in `{32}`. A 4/4 measure has 4 beats, so a full measure in one `{div}` has exactly `div` commas.

You may change `{div}` inside a measure if the steps still add up to 4 beats: `{8}1,2,3,4,{16}5,6,7,8,1,2,3,4,` is 2 beats of 8ths and 2 beats of 16ths.

## 3. Buttons and sensors

Eight buttons sit around the screen. Button 1 is just right of the top, and numbers go clockwise.
```
          8   1
       7         2
       6         3
          5   4
```

- Right half: 1 2 3 4. Left half: 5 6 7 8. Upper half: 7 8 1 2. Lower half: 3 4 5 6.
- Opposite button: add 4 (`1`-`5`, `2`-`6`, `3`-`7`, `4`-`8`).

Touch notes use sensors on the screen [W1003]:

| Sensors | Where |
|---|---|
| `A1`-`A8` | Outer ring, at button n |
| `B1`-`B8` | Inner ring, at button n |
| `D1`-`D8` | Outer ring, between buttons n-1 and n. `D1` is top center |
| `E1`-`E8` | Inside `D` of the same number, between buttons n-1 and n. `E1` is above the center |
| `C` | Center. `C1` and `C2` mean the same thing |

Share of touches in the corpus: `E` 39%, `B` 27%, `A` 16%, `D` 11%, `C` 6%.

## 4. Taps, holds and touches

| Note | Example | Notes |
|---|---|---|
| Tap | `1,` | |
| Hold | `5h[2:1],` | Button, `h`, length. `[2:1]` is one half note, 2 beats |
| Touch | `B3,` | |
| Touch hold | `E5h[2:1],` | Works on every sensor. Since CiRCLE PLUS 88% are away from `C` |
| Together (EACH) | `1/8,` | `/` joins any notes. `18` is short for `1/8`, plain taps only |

Modifiers go after the position, in any order [W1003], and can be combined (`7bx,`):

| Modifier | Meaning | Example |
|---|---|---|
| `b` | BREAK: worth more score, strong accent | `1b,` |
| `x` | EX: lenient timing | `1x,` `3xh[4:1],` |
| `f` | Firework effect, touch and touch hold only | `Cf,` `E3hf[2:1],` |

BREAK holds are normal (`1bh[4:1],`): 64% of Expert and 71% of Master charts have one. Never put `b` or `x` on a touch or touch hold; the corpus does not. `f` is on 9% of touches and of off-center touch holds.

**Touch holds, three ways.** Each sensor needs its own `h` and length. Off-center ones lie on `E` 45%, `B` 35%, `A` 13%, `D` 7%, and last 1 beat (29%) or 2 (20%) most often. How to play them: [playability.md](playability.md#touch-holds).
- Single: `{4}E7h[2:1],,3,,`. Cluster under one palm, neighboring sensors with the same length: `{4}B4h[4:1]/B5h[4:1]/E5h[4:1],,,,`
- Staggered: each starts on its own beat, and shorter lengths make them end together. KNØCK ØUT!!, Master 13+: `{2}E6h[8:7],E5h[8:3],` The first lasts 3 1/2 beats, the second starts 2 beats later and lasts 1 1/2.

## 5. Slides: the timeline

A slide is a star note plus a path to trace. In `1-4[8:1]`: `1` is the start button, `-` the shape, `4` the end button, `[8:1]` the travel time.

1. **Star**, beat 0: the star is tapped on button 1. It counts as one tap.
2. **Wait**, beat 0 to 1: the path is visible and nothing moves.
3. **Launch**, beat 1: the star starts moving and a finger traces it.
4. **End**, beat 1 + travel time: the star arrives at button 4.

The wait is one beat at the current BPM unless the duration says otherwise [W1003]. Only the travel time goes in the brackets. So `{4}1-4[8:1],,,,` starts on beat 0, launches on beat 1 and ends on beat 1.5. Write the slide one beat before the sound you want it to move on.

## 6. Slide shapes

The examples start from button 1. "Center circle" is a small circle around the middle of the screen.

| Shape | Path | Example |
|---|---|---|
| `-` | Straight line | `1-4[8:1]` |
| `^` | Along the outer ring, the shorter way round | `1^3[8:1]` |
| `>` | Along the outer ring, first moving right as seen on the screen | `1>4[4:1]` |
| `<` | Along the outer ring, first moving left as seen on the screen | `1<6[4:1]` |
| `v` | Straight to the center, then straight to the end | `1v4[8:1]` |
| `p` | Line to the center circle, around it counter-clockwise, line to the end | `1p5[8:1]` |
| `q` | The same, clockwise | `1q5[8:1]` |
| `pp` | Through the middle, then a counter-clockwise loop that touches the center and the ring, on the clockwise side of the start | `1pp4[4:1]` |
| `qq` | Mirror of `pp`: a clockwise loop on the other side | `8qq5[4:1]` |
| `s` | Lightning: `1s5` goes past `B7`, then `B3`, then to 5 | `1s5[4:1]` |
| `z` | Mirror lightning: `1z5` goes past `B3`, then `B7`, then to 5 | `1z5[4:1]` |
| `V` | Straight to a turn button, then straight to the end. Turn button first: `1V35` turns at 3 and ends at 5 | `1V35[4:1]` |
| `w` | Fan ("wifi"): three stars spread out to the opposite side. Takes both hands | `1w5[8:1]` |

- **`<` and `>` flip in the lower half.** `>` is clockwise from 7, 8, 1, 2 and counter-clockwise from 3, 4, 5, 6. `<` is the opposite. [W23]
- `<` or `>` back to the start button (`1>1`) is a full circle.
- `1q4` and its mirror `8p5` go once fully around the center circle [TRACKS]. The curves `pp` and `qq` are longer than they look in text: `1pp4`, `1pp5`, `8qq5` and `8qq4` go around more than once. Give them more travel time than a straight line.
- One source shows `p` and `q` the other way round. The directions here follow the Majdata documentation [TRACKS] and a second guide [G3].

## 7. Legal slide ends

Offset = `(end - start) mod 8`, that is, how many buttons clockwise from start to end. The official table [TABLE] and the MajSimai source code [SPC] agree, and the corpus uses no other ends. `check` reports a wrong end as E02.

| Shape | Legal offsets | Share of slides, Expert / Master | Usual ends, Expert / Master |
|---|---|---|---|
| `-` | 2 3 4 5 6 | 51% / 51% | 3 away 46% / 42%, opposite 38% / 37%, 2 away 16% / 20% |
| `<` `>` | all, 0 to 7 | 26% / 23% | Path of 3 buttons 67% / 57%, of 4 8% / 16%, of 2 7% / 11% |
| `p` `q` | all, 0 to 7 | 6% / 5% | `1p4` `1p5` and `1q5` `1q6`: 56% / 73% |
| `pp` `qq` | all, 0 to 7 | 5% / 4% | `1pp4` `1qq6` 30% / 22%, back to the start 17% / 16% |
| `v` | 1 2 3 5 6 7 | 2% / 3% | 3 away 81% / 76%, 2 away 16% / 18% |
| `V` | turn at +2: 4 5 6 7; turn at +6: 1 2 3 4 | 2% / 3% | Opposite 60% / 63% |
| `^` | 1 2 3 5 6 7 | 1% / 2% | 3 away 92% / 88% |
| `w`, `s`, `z` | 4 only | 1.4%, 0.7%, 0.6% / 1.5%, 0.6%, 0.5% | Opposite |

The other 5% (Expert) and 6.5% (Master) are chains. Legal is not the same as usual, so choose like official charts do:
- **Most straight lines cross the screen.** Short lines such as `1-3` and `1-7` are 0% of slides in the median Expert 9-10+ chart and 9% in the median Master 13-14 chart. Generated charts have reached 38% to 66%.
- **About a quarter of slides are `<` or `>`.** `^` is rare; for a ring path write `<` or `>`.
- **`p` `q` `pp` `qq` `V` `v` together are about 15%.** A chart with none of them does not look official.
- The start is spread out too: no button has more than 16% or less than 9% of the stars.

The legal ends as a lookup. "cw" is clockwise, "ccw" counter-clockwise. A `V` turns right (2 buttons clockwise of the start) or left.

| Start | `-` ends | `^` `v` ends | `s` `z` `w` end | `V` turn right: ends | `V` turn left: ends | `>` | `<` |
|---|---|---|---|---|---|---|---|
| 1 | 3 4 5 6 7 | 2 3 4 6 7 8 | 5 | `V3`: 5 6 7 8 | `V7`: 2 3 4 5 | cw | ccw |
| 2 | 4 5 6 7 8 | 3 4 5 7 8 1 | 6 | `V4`: 6 7 8 1 | `V8`: 3 4 5 6 | cw | ccw |
| 3 | 5 6 7 8 1 | 4 5 6 8 1 2 | 7 | `V5`: 7 8 1 2 | `V1`: 4 5 6 7 | ccw | cw |
| 4 | 6 7 8 1 2 | 5 6 7 1 2 3 | 8 | `V6`: 8 1 2 3 | `V2`: 5 6 7 8 | ccw | cw |
| 5 | 7 8 1 2 3 | 6 7 8 2 3 4 | 1 | `V7`: 1 2 3 4 | `V3`: 6 7 8 1 | ccw | cw |
| 6 | 8 1 2 3 4 | 7 8 1 3 4 5 | 2 | `V8`: 2 3 4 5 | `V4`: 7 8 1 2 | ccw | cw |
| 7 | 1 2 3 4 5 | 8 1 2 4 5 6 | 3 | `V1`: 3 4 5 6 | `V5`: 8 1 2 3 | cw | ccw |
| 8 | 2 3 4 5 6 | 1 2 3 5 6 7 | 4 | `V2`: 4 5 6 7 | `V6`: 1 2 3 4 | cw | ccw |

## 8. Durations

`[d:n]` means `n` notes of size `1/d`, which is `4 / d * n` beats. `[16:1]` is 1/4 beat, `[8:1]` 1/2, `[16:3]` 3/4, `[4:1]` 1, `[8:3]` 1 1/2, `[2:1]` 2, `[4:3]` 3, `[1:1]` 4.

Other forms [W1003]. 99.9% of official slides use plain `[d:n]`, so use these only when plain `[d:n]` cannot express what you need.

| Form | Valid on | Meaning |
|---|---|---|
| `[#1.5]` | Holds only | 1.5 seconds |
| `[160#8:3]` | Slides, holds | `8:3` counted at 160 BPM. The slide wait is one beat at 160 BPM |
| `[160#2]` | Slides | Wait one beat at 160 BPM, travel 2 seconds |
| `[0.5##1.5]` | Slides | Wait 0.5 s, travel 1.5 s |
| `[0.5##8:3]`, `[0.5##160#8:3]` | Slides | Wait 0.5 s, travel `8:3` at the current BPM, or at 160 BPM |

## 9. Several slides from one star, chains, BREAK slides

**Same star, several paths.** Join with `*` and do not repeat the start button. Each path has its own length. Help me, ERINNNNNN!!, Master 13: `2<3[2:1]*-6[4:1]`. Two separate stars are joined with `/` instead: `1-5[8:1]/8-4[8:1]`.

**Chain** (connected or festival slide). One slide made of several shapes, in 65% of Expert and 92% of Master charts. Each segment starts where the last one ended, so write only shape and end. `w` cannot be part of a chain. Never mix the two ways to give the duration:
- One at the end for the whole path, at constant speed. 少女A, Master 13: `3^4-2-5[4:1]`
- One for every segment. つるぺったん, Expert 10: `2<7[4:1]-4[4:1]`

**BREAK and EX on slides.** 79% of Expert and 92% of Master charts have a BREAK path. The place of `b` decides what becomes a BREAK [W1003]:

| Text | BREAK part |
|---|---|
| `1b-4[8:1]` | The star tap |
| `1-4[8:1]b` | The path |
| `1b-4[8:1]b` | Both |
| `1x-4[8:1]` | None. The star tap is EX |

In a chain, put one `b` after the last `]`.

## 10. Common mistakes

`check` cannot catch the rows marked †, because the text is still legal. For a wrong comma count, use `check --strict-lines`: it reports every line that does not fill whole 4/4 measures (W11). Only the line with the end mark `E` may stop early. Without the flag, W11 only reports a single line that is up to a beat off between two normal lines.

| Wrong | Why | Fix |
|---|---|---|
| `1-2[8:1]` | A straight line cannot reach a neighbor | `1^2[8:1]`, `1>2[8:1]` or `1-3[8:1]` |
| `1v5[8:1]`, `1^5[8:1]` | `v` and `^` cannot end opposite | `1-5[8:1]`, or `1v4[8:1]` |
| `1w4[4:1]` | `w`, `s`, `z` only reach the opposite button | `1w5[4:1]` |
| `1V45[4:1]`, `1V34[4:1]` | The turn must be exactly 2 buttons away; a turn at +2 needs end offset 4 to 7 | `1V35[4:1]`, `1V74[4:1]` |
| `1-5` | No duration. Some players silently drop the note | `1-5[8:1]` |
| `1-5[#0.5]` | Seconds with one `#` work on holds only | `1-5[180#0.5]` |
| † `3>6[4:1]` meant as clockwise | Legal, but from the lower half `>` is counter-clockwise: 3, 2, 1, 8, 7, 6 | `3<6[4:1]` goes 3, 4, 5, 6 |
| `1-4[8:1]-7` | The last segment has no duration | `1-4-7[4:1]` or `1-4[8:1]-7[8:1]` |
| `1-5w1[4:1]` | `w` inside a chain | Two separate slides |
| `1-4[8:1]/1-6[8:1]` | Two star taps on one button | `1-4[8:1]*-6[8:1]` |
| `h4[4:1]` | Wrong order | `4h[4:1]` |
| `{8}1,2,3,4,,,,` as a full measure | 7 commas instead of 8 (W11); everything later is early | `{8}1,2,3,4,,,,,` |
| † `1(200)2,` | A tempo change in the middle of a step can drop the note [MS] | `1,(200)2,` |

## 11. Syntax to avoid

Majdata only, or different between players [MS]:
- `m` (mines), `<HS*x>` and `<SV*x>` (speed changes), slide code such as `1A357K1[2:1]`, `1v1`.
- `$`, `@`, `?`, `!`: they change how the star looks. They are part of simai [W1003], but no corpus chart uses them.
- `[0:0]` durations, and the backtick (two notes a tiny moment apart). Players use different gaps for the backtick, and only 6 corpus charts use it. Use a finer `{div}` instead. More on tempo changes, fireworks and odd slides: [gimmicks.md](gimmicks.md).

## 12. Sources

- [W1003] Official notation: https://w.atwiki.jp/simai/pages/1003.html, [W23] Slides: https://w.atwiki.jp/simai/pages/23.html and [W510] File fields: https://w.atwiki.jp/simai/pages/510.html
- [TABLE] Official slide table (image): https://img.atwiki.jp/simai/attach/1003/54/slides_eng.png and [SPC] End rules in code: https://raw.githubusercontent.com/TeamMajdata/MajSimai/master/Runtime/Parsing/SlidePathChecker.cs
- [MS] MajSimai parser: https://github.com/TeamMajdata/MajSimai
- [TRACKS] Slide geometry: https://docs.majdata.net/en/majsimai/slidecode/tracks and [G3] 3simai guide: https://gist.github.com/beer-psi/db93f0f75a56af35ba44c20431d52748
