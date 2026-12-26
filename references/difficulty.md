# Difficulty

What official charts look like at each level, which numbers decide the level, and how Expert writing differs from Master writing.

All numbers come from 359 official charts of the current style (FESTiVAL and later): 164 Expert, 183 Master, 12 Re:Master. Levels marked † have too few of them, so their numbers come from all versions. Pattern names are explained in [patterns.md](patterns.md), hand rules in [playability.md](playability.md).

## Contents

1. [How to use the tables](#1-how-to-use-the-tables)
2. [What decides the level](#2-what-decides-the-level)
3. [Expert writing against Master writing](#3-expert-writing-against-master-writing)
4. [Rhythm and slides by level](#4-rhythm-and-slides-by-level)
5. [Expert profiles](#5-expert-profiles)
6. [Master and Re:Master profiles](#6-master-and-remaster-profiles)
7. [Habits](#7-habits)
8. [What is added at each step](#8-what-is-added-at-each-step)
9. [When a chart misses its level](#9-when-a-chart-misses-its-level)

## 1. How to use the tables

- **Start with density: hit instants per second** (section 4). An instant is a moment when something is hit; a pair is one instant, and a slide launch is none. Aim at the middle number for the average of the chart. **Then decide where the hard part is** ([intensity.md](intensity.md)): a chart that has the middle density everywhere is flat and plays far easier than its level.
- Find your column. A cell with three numbers is p10/p50/p90: 10% of charts are below the first number, half are below the second, 10% are above the third.
- Aim near the middle number for the other metrics too, and choose one or two (not density) to push toward an edge. A chart with every metric exactly in the middle has no character. `distinct_tags` has two limits: below p10 the chart is monotonous, and **above p90 it has too many ideas**, none of which lasts long enough to be heard.
- `python scripts/simai.py stats FILE --diff N --level L` prints these numbers for your chart. `ok` means between p10 and p90. The goals are at least 16 of 23 metrics `ok` and 9 of 13 habits (section 7); more than 4 in 5 official charts reach each of them. The tables leave out six metrics that `stats` also prints: `peak15`, `longest_run` and `run_share` ([intensity.md](intensity.md#2-how-hard-at-which-level)), `duration` (the song decides), `bound_rate`, and `slide_beats_median` (1 beat up to Expert 11+, half a beat from Expert 12 and on Master).
- Small groups are rough guides: Master 11† has 5 charts, 11+ has 6, 14+ has 12, 12† has 13; Expert 8+†, 9 and 11+ have 11 each. **Re:Master rests on only 12 charts, levels 13, 13+ and 15, in one column.** For a Re:Master chart, use the Master column of the same level and treat the Re:Master column as a hint about flavor (against Master 13+: more runs faster than 16ths, 15% of gaps instead of 5%). There is no profile below Expert 8+, above Expert 12+, or below Master 11.

| Metric | Meaning |
|---|---|
| `nps` | Notes per second. A star counts once as a tap and once more as a slide |
| `peak2`, `peak8` | Most hits per second in any 2 s and any 8 s (slides not counted) |
| `each_ratio` | Share of instants with two or more hits |
| `*_share` | Share of all notes. `touch_share` includes touch holds |
| `slides_per_sec`, `chains` | Slides per second; number of slides with several segments |
| `min_gap_p5`, `jack_gap` | A fast gap between instants (only 5% are shorter); shortest gap between two hits on one button. In seconds |
| `bound_gap_p5` | Fast gap for one hand while the other is bound (1.00 = never happens) |
| `repeat_ratio` | Share of measures with 4 or more notes that copy an earlier measure exactly |
| `distinct_tags` | Number of different pattern tags |

## 2. What decides the level

Rank correlation between each metric and the level. 1 means it rises perfectly with the level, 0 means no relation, and minus means it falls.

| Metric | Expert | Master | | Metric | Expert | Master |
|---|---|---|---|---|---|---|
| `peak8` | .80 | .80 | | `breaks` | .39 | .48 |
| `nps` | .77 | .76 | | `each_ratio` | -.35 | -.44 |
| `peak2` | .74 | .75 | | `bound_gap_p5` | -.13 | -.47 |
| `notes` | .72 | .69 | | `slide_share` | .11 | -.56 |
| `min_gap_p5` | -.74 | -.68 | | `slides_per_sec` | .42 | -.12 |
| `distinct_tags` | .65 | .58 | | `chains` | .32 | .15 |
| `jack_gap` | -.59 | -.58 | | `repeat_ratio` | -.37 | -.33 |

- **Density decides most**, and the hardest 8 seconds say more than the average. That does not make "denser" better: a chart above its level's middle is a harder chart, not a fuller one. **Speed comes next**: how short the fast gaps are, and how fast one button repeats. **Variety rises too**: harder charts use more kinds of patterns and copy fewer measures.
- `hold_share`, `touch_share`, `ex_share`, `duration` and `bound_rate` say almost nothing about the level (at most .23). Choose them for the music.
- On Master, more slides do not mean harder. The share falls as levels rise, because taps are added while the number of slides per second stays about the same. Chains belong to every level.

**The estimated level.** `stats` estimates a level from all metrics together (`13` counts as 13.3, `13+` as 13.8). The model was fitted on 630 charts of all versions. On unseen songs it was off by 0.42 on average (Expert 0.47, Master 0.37) and within 1.0 for 95% of charts. It squeezes toward the middle: easy Expert charts get estimates that are too high, and hard ones get estimates that are too low. Average error on current charts:

| Expert | 9 | 9+ | 10 | 10+ | 11 | 11+ | 12 | 12+ | Master | 11+ | 12+ | 13 | 13+ to 14+ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| | +0.3 | +0.4 | +0.3 | +0.1 | -0.1 | -0.2 | -0.4 | -0.2 | | +0.3 | -0.1 | -0.2 | 0 |

With `--level`, `stats` subtracts this error (the nearest level if yours is missing) and prints the corrected estimate, the raw one and the distance to the target. `check` does the same for W08. **Final target: within 0.5.** If density, speed and tags are at the middle of the profile, stop there: a small remaining gap is the estimate's own error, not a reason to thin good phrases. The estimate counts notes and does not feel movement: an awkward chart is harder than it says, and **a flat chart is much easier**. A generated 14+ got 15.0 and the player found it too easy.

## 3. Expert writing against Master writing

| | Expert | Master | What to do |
|---|---|---|---|
| Hit instants per measure (median) | 3.5 | 5.6 | Expert is built on quarters, Master on 8ths |
| Consecutive single 8ths on the same button | 52% | 31% | Expert: `a a b b`. Master: move on every note |
| Something sounds at the slide launch | 17% | 78% | Expert: leave the launch empty. Master: put a tap or the next star there |
| Hit at launch is on the slide's start button | 1% | 41% | A Master habit. Avoid it on Expert |
| Another star within a measure (Expert 9-10, Master 13-14) | 58% | 91% | Write slides in groups that answer each other |
| Slides that travel half a beat (all) | 46% | 69% | Expert has more slides of 1 beat (26%) and of 2 beats and longer |
| Slide share, slides per second (at 12+) | .10, .46 | .16, .87 | Same level number, but far fewer slides on Expert |
| `each_ratio` (middle levels: Expert 10, Master 13) | .45 | .29 | On Expert, pairs make the accents. On Master, speed does |
| Pairs: neighbors `1/2 3/4 5/6 7/8`, mirrors `1/8 2/7 3/6 4/5`, opposites `1/5 2/6 3/7 4/8` | 34%, 15%, 7% | 21%, 14%, 18% | Mix them. Mirrors alone are the mark of a generated chart |
| A long slide with taps during it | 2% | 35% | Expert: rest or watch. Master: the other hand plays |
| 16th offbeats, share of taps | 3.6% | 13.2% | On Expert below 12, almost none |

The same level number therefore means different things. Expert 12 is a dense tap chart with about one slide every two measures. Master 12+ has more than one slide per measure, usually in groups, and a sound on most launches.

## 4. Rhythm and slides by level

**Hit instants per second is the main density target.** `stats` prints it as the habit `instants_per_sec`. Convert it for your song: `instants per measure = instants per second x 240 / BPM`. Master 13 aims at 3.49, which is 6.0 per measure at 140 BPM, 4.7 at 180 and 4.1 at 205. That is the average over the chart; quiet sections get far less ([by loudness](music-mapping.md#9-density-rests-and-breaks)).

**Reach the note count with pairs, slides and holds, not with more moments.** 140 s x 3.49 = 490 instants, times 1.53 notes per instant = 750 notes, the usual count for Master 13. Generated charts tend to add single taps until `notes` fits. One had 5.0 instants per measure where the official chart of the same song has 4.0, although its `notes` were normal. That is **overcharted**.

In the table, notes per instant is the middle value; the later columns are percentages over all charts of the level. **4ths to faster**: share of gaps between consecutive instants ("faster" is anything shorter than a 16th; the rest are 12ths, dotted gaps and rests). **Same**: consecutive single 8ths that repeat the button. **Launch**: slide launches with a hit at that instant. **Short / long**: slides that travel half a beat or less / more than one beat.

| Level | Instants per second | Notes per instant | 4ths | 8ths | 16ths | Faster | Same | Launch | Short | Long |
|---|---|---|---|---|---|---|---|---|---|---|
| Expert 8+† | 1.75/2.03/2.46 | 1.52 | 67 | 15 | 0 | 0 | 63 | 4 | 15 | 32 |
| Expert 9 | 1.81/2.01/2.24 | 1.49 | 59 | 20 | 0 | 0 | 63 | 4 | 10 | 40 |
| Expert 9+ | 1.89/2.12/2.63 | 1.56 | 56 | 22 | 0 | 0 | 58 | 3 | 34 | 22 |
| Expert 10 | 2.05/2.35/2.63 | 1.58 | 55 | 24 | 0 | 0 | 60 | 4 | 41 | 27 |
| Expert 10+ | 2.35/2.57/2.84 | 1.57 | 53 | 25 | 1 | 0 | 59 | 10 | 41 | 29 |
| Expert 11 | 2.35/2.75/3.00 | 1.55 | 47 | 24 | 1 | 0 | 55 | 11 | 42 | 31 |
| Expert 11+ | 2.51/2.90/3.17 | 1.50 | 54 | 26 | 3 | 0 | 60 | 24 | 53 | 27 |
| Expert 12 | 2.75/2.95/3.44 | 1.48 | 44 | 25 | 7 | 0 | 47 | 31 | 54 | 30 |
| Expert 12+ | 3.00/3.41/3.87 | 1.46 | 38 | 33 | 11 | 0 | 37 | 46 | 67 | 18 |
| Master 11† | 2.59/2.67/2.90 | 1.71 | 60 | 26 | 2 | 0 | 54 | 67 | 69 | 13 |
| Master 11+ | 2.43/2.75/3.37 | 1.58 | 44 | 35 | 3 | 0 | 49 | 64 | 70 | 13 |
| Master 12† | 2.49/3.06/3.63 | 1.66 | 40 | 39 | 7 | 3 | 37 | 65 | 66 | 11 |
| Master 12+ | 2.52/3.48/3.77 | 1.61 | 36 | 41 | 5 | 1 | 33 | 72 | 70 | 15 |
| Master 13 | 2.96/3.49/4.15 | 1.53 | 31 | 38 | 13 | 3 | 31 | 80 | 70 | 12 |
| Master 13+ | 3.77/4.20/4.96 | 1.47 | 25 | 38 | 19 | 5 | 30 | 79 | 71 | 13 |
| Master 14 | 4.38/4.99/6.09 | 1.37 | 21 | 31 | 27 | 8 | 28 | 80 | 71 | 16 |
| Master 14+ | 5.40/5.94/6.45 | 1.32 | 12 | 25 | 31 | 21 | 28 | 76 | 73 | 13 |
| Re:Master | 3.52/4.09/5.68 | 1.53 | 21 | 37 | 17 | 15 | 27 | 83 | 78 | 9 |

**Special techniques.** At nearly every level most charts have a BREAK on a slide path (65 to 92% of Expert charts, 85 to 98% of Master charts) and a BREAK hold (49 to 78%, 58 to 86%). A touch on `A` or `D` is in 28 to 43% of Expert charts up to 11+, 78% from 12 up, and 69 to 91% on Master. Chains and touch holds: [patterns.md](patterns.md#2-which-tag-at-which-level).

## 5. Expert profiles

| Metric | 8+† (n=11) | 9 (n=11) | 9+ (n=23) | 10 (n=29) | 10+ (n=24) | 11 (n=23) | 11+ (n=11) | 12 (n=17) | 12+ (n=18) |
|---|---|---|---|---|---|---|---|---|---|
| `nps` | 2.8/3.0/3.7 | 2.6/2.8/3.4 | 2.8/3.3/4.0 | 3.3/3.7/4.2 | 3.5/4.0/4.4 | 3.7/4.3/4.5 | 3.6/4.4/4.8 | 4.0/4.6/5.0 | 4.5/5.1/5.6 |
| `peak2` | 6.0/6.0/7.0 | 5.5/6.0/9.0 | 6.0/7.0/8.5 | 6.5/8.0/9.0 | 7.0/8.0/9.8 | 7.1/8.5/10.0 | 8.5/10.0/12.5 | 8.8/10.0/13.0 | 9.0/11.8/14.2 |
| `peak8` | 4.0/4.9/5.0 | 4.1/4.5/5.2 | 4.3/5.2/5.8 | 4.8/5.4/6.0 | 5.0/5.9/6.5 | 5.5/6.5/7.1 | 6.4/6.8/8.5 | 6.5/7.6/9.0 | 7.0/8.3/10.4 |
| `notes` | 339/361/417 | 312/377/431 | 345/473/550 | 445/524/586 | 448/534/613 | 493/554/643 | 488/586/652 | 535/632/683 | 602/655/722 |
| `each_ratio` | .32/.41/.50 | .31/.39/.56 | .32/.42/.55 | .32/.45/.53 | .33/.43/.49 | .33/.43/.53 | .31/.38/.44 | .21/.33/.45 | .24/.33/.43 |
| `hold_share` | .09/.12/.17 | .11/.13/.17 | .07/.11/.18 | .06/.09/.15 | .07/.11/.16 | .07/.12/.15 | .08/.12/.16 | .07/.10/.13 | .08/.11/.20 |
| `slide_share` | .05/.06/.10 | .04/.07/.11 | .03/.07/.15 | .05/.09/.10 | .05/.08/.11 | .07/.09/.11 | .06/.07/.10 | .05/.08/.11 | .05/.10/.11 |
| `touch_share` | .04/.09/.14 | .02/.05/.07 | .02/.05/.08 | .02/.04/.07 | .01/.05/.06 | .01/.04/.08 | .01/.06/.08 | .02/.05/.11 | .02/.06/.11 |
| `ex_share` | .02/.11/.16 | .03/.04/.16 | .03/.10/.16 | .04/.09/.17 | .05/.08/.19 | .03/.06/.16 | .03/.09/.17 | .03/.06/.12 | .02/.09/.18 |
| `breaks` | 6/12/18 | 11/20/38 | 10/20/48 | 16/28/54 | 19/31/51 | 19/28/71 | 24/40/62 | 14/34/66 | 27/58/92 |
| `slides_per_sec` | .16/.19/.36 | .12/.19/.30 | .12/.23/.43 | .19/.32/.40 | .22/.32/.44 | .27/.36/.46 | .25/.32/.47 | .18/.37/.52 | .25/.46/.57 |
| `chains` | 0/0/0 | 0/0/8 | 0/0/3.8 | 0/1/5.2 | 0/1/3.7 | 0/2/4.8 | 0/1/5 | 0/2/4.8 | 0.7/3/5.9 |
| `min_gap_p5` | .171/.200/.226 | .175/.201/.250 | .159/.200/.231 | .160/.176/.204 | .146/.167/.222 | .095/.162/.205 | .097/.146/.167 | .081/.107/.172 | .073/.082/.108 |
| `jack_gap` | .171/.200/.221 | .175/.201/.270 | .159/.200/.231 | .159/.170/.204 | .146/.165/.219 | .131/.160/.205 | .122/.155/.194 | .108/.160/.193 | .093/.145/.162 |
| `bound_gap_p5` | .200/.429/.451 | .216/.403/1.00 | .294/.408/1.00 | .175/.333/1.00 | .167/.300/.820 | .226/.333/1.00 | .150/.291/1.00 | .151/.271/1.00 | .161/.672/1.00 |
| `repeat_ratio` | .00/.07/.12 | .00/.03/.16 | .01/.03/.15 | .00/.05/.17 | .00/.01/.07 | .00/.02/.11 | .00/.02/.05 | .00/.00/.04 | .00/.01/.07 |
| `distinct_tags` | 2/3/5 | 3/5/7 | 4/6/7.8 | 4/6/8 | 5/7/10 | 6/8/10 | 6/7/10 | 6.6/8/12 | 8.7/11.5/13.3 |

## 6. Master and Re:Master profiles

| Metric | 11† (n=5) | 11+ (n=6) | 12† (n=13) | 12+ (n=15) | 13 (n=59) | 13+ (n=54) | 14 (n=32) | 14+ (n=12) | Re:Master (n=12) |
|---|---|---|---|---|---|---|---|---|---|
| `nps` | 4.1/4.6/4.9 | 4.3/4.5/4.8 | 4.2/5.2/5.5 | 4.0/5.6/6.3 | 4.4/5.5/6.3 | 5.5/6.2/7.1 | 6.2/7.1/8.2 | 7.3/8.1/8.6 | 5.5/6.5/7.6 |
| `peak2` | 6.1/9.0/10.9 | 6.8/7.5/9.0 | 9.0/10.0/12.4 | 8.0/9.0/11.8 | 8.9/10.5/14.0 | 11.0/14.0/16.9 | 13.0/17.0/21.0 | 16.6/19.5/28.4 | 9.7/13.2/28.6 |
| `peak8` | 5.2/6.2/7.3 | 5.4/6.1/6.2 | 5.7/6.5/8.8 | 5.3/7.0/8.3 | 6.2/7.5/8.9 | 7.8/9.1/10.5 | 9.2/11.8/14.1 | 11.4/13.4/15.8 | 8.0/8.6/17.8 |
| `notes` | 469/622/719 | 486/650/692 | 452/558/735 | 479/640/847 | 574/752/889 | 734/853/1043 | 818/954/1099 | 983/1060/1257 | 759/874/1161 |
| `each_ratio` | .27/.36/.49 | .24/.31/.51 | .26/.33/.44 | .26/.34/.44 | .18/.29/.40 | .20/.26/.38 | .16/.23/.31 | .15/.21/.26 | .20/.30/.35 |
| `hold_share` | .07/.09/.11 | .10/.12/.16 | .03/.08/.12 | .03/.07/.10 | .03/.07/.10 | .03/.07/.12 | .04/.07/.10 | .05/.08/.09 | .03/.06/.10 |
| `slide_share` | .11/.14/.18 | .11/.15/.18 | .11/.16/.20 | .10/.16/.22 | .11/.16/.19 | .09/.13/.16 | .07/.10/.14 | .06/.09/.10 | .07/.12/.16 |
| `touch_share` | .03/.07/.11 | .02/.03/.08 | .04/.08/.15 | .02/.05/.17 | .02/.04/.10 | .03/.07/.13 | .02/.07/.11 | .04/.08/.12 | .04/.06/.13 |
| `ex_share` | .10/.14/.16 | .04/.09/.12 | .03/.10/.13 | .02/.08/.15 | .02/.07/.14 | .03/.08/.15 | .02/.07/.13 | .02/.05/.08 | .00/.06/.09 |
| `breaks` | 13/33/44 | 14/28/42 | 7/15/33 | 14/30/65 | 22/36/72 | 32/62/105 | 32/72/106 | 72/106/149 | 36/58/110 |
| `slides_per_sec` | .50/.67/.82 | .54/.67/.78 | .57/.75/1.01 | .51/.87/1.28 | .59/.79/1.08 | .55/.79/1.04 | .50/.71/1.02 | .46/.68/.81 | .54/.75/.96 |
| `chains` | 0/0/1.2 | 0.5/1.5/5 | 0/0/0.8 | 1/8/17 | 1/5/15.4 | 1/6/12.7 | 3/7/12.7 | 2.1/5.5/10.9 | 2/3.5/12.9 |
| `min_gap_p5` | .138/.171/.176 | .115/.153/.216 | .060/.100/.188 | .085/.121/.183 | .057/.093/.134 | .040/.073/.098 | .039/.058/.093 | .032/.041/.053 | .031/.077/.102 |
| `jack_gap` | .162/.171/.176 | .138/.157/.200 | .163/.176/.199 | .101/.160/.186 | .083/.109/.172 | .080/.100/.162 | .073/.083/.131 | .063/.076/.094 | .063/.100/.169 |
| `bound_gap_p5` | .341/.353/.741 | .348/.727/1.31 | .164/.196/1.00 | .175/.270/1.00 | .120/.188/1.00 | .065/.165/.429 | .047/.144/.365 | .043/.077/.180 | .056/.179/.352 |
| `repeat_ratio` | .02/.07/.22 | .00/.04/.08 | .00/.04/.14 | .00/.02/.05 | .00/.02/.07 | .00/.01/.06 | .00/.00/.02 | .00/.00/.01 | .00/.00/.01 |
| `distinct_tags` | 4.6/10/11.8 | 8.5/10/11 | 6/8/10 | 7/11/13.6 | 9/12/15 | 11/13.5/16.7 | 12/16/19 | 14/16.5/18 | 12.1/14/18.7 |

## 7. Habits

Thirteen numbers that show whether a chart is arranged like an official one. Generated charts that passed every other check have failed here. **Goal: at least 9 of 13 `ok`**; 78% of official charts reach it. A pass does not excuse a miss in the last three: they are the faults a player reported on charts that passed. The two lower tables give p10/p50/p90, as printed by `stats`; Re is Re:Master. `instants_per_sec` is in section 4.

| Habit | Meaning | Advice |
|---|---|---|
| `mirror_pairs` | Share of pairs that are `1/8 2/7 3/6 4/5` | Stay under a quarter |
| `neighbor_pairs` | Share that are `1/2 3/4 5/6 7/8` | Use some in every section, most on Expert |
| `mirror_run` | Longest run of mirror pairs | Break it after 5 or so |
| `short_lines` | Share of slides like `1-3` or `1-7` | A tenth on Master, almost none on Expert |
| `ring_slides` | Share of `<` and `>` | About a quarter |
| `rests` | Gaps of 2 beats or more | Plan them: breaks, and the end of phrases. On Expert, slides with empty launches add many, so a high value is harmless |
| `sparse_measures` | Share of measures with at most 2 hit instants | Nearly a third on Expert, one in seven on Master |
| `rhythm_reuse` | Share of measures (3+ instants) whose rhythm came before | Build from rhythm cells ([music-mapping.md](music-mapping.md#8-repeated-music)) |
| `grouped_stars` | Share of star beats with another within a measure | Slides come in groups, above all on Master |
| `lone_breaks` | Share of BREAKs that are alone in their measure | Put 2 to 5 together, then none for a while |
| `instants_per_sec` | Hit instants per second | The main density target. Aim at the middle (section 4) |
| `touch_on_beat` | Share of touch moments on a beat. Skipped below 5 touches | Put touches on the beat; offbeats only inside a run or on a clear accent ([when](music-mapping.md#7-which-note-type-for-which-sound)) |
| `far_moves` | Share of joins into a pair where a hand goes farther than in 93% of official joins of the same time | Plan both hands before each pair ([limits](playability.md#moves-into-a-pair)) |

| Expert | 9 | 9+ | 10 | 10+ | 11 | 11+ | 12 | 12+ |
|---|---|---|---|---|---|---|---|---|
| `mirror_pairs` | .05/.17/.29 | .04/.11/.23 | .05/.14/.25 | .07/.13/.28 | .10/.16/.26 | .06/.10/.22 | .08/.15/.19 | .05/.12/.23 |
| `neighbor_pairs` | .15/.35/.62 | .22/.34/.49 | .28/.35/.51 | .21/.39/.49 | .24/.35/.44 | .22/.34/.47 | .18/.28/.41 | .20/.28/.38 |
| `mirror_run` | 3/4/7 | 2/4/6 | 2/4/6 | 2/4/7 | 2/4/6 | 1/3/7 | 2/3/5 | 2/4/7 |
| `short_lines` | .00/.00/.18 | .00/.00/.13 | .00/.04/.22 | .00/.05/.20 | .04/.07/.13 | .00/.06/.13 | .00/.05/.12 | .03/.13/.25 |
| `ring_slides` | .26/.31/.51 | .06/.23/.43 | .12/.26/.46 | .19/.31/.46 | .13/.28/.33 | .09/.23/.38 | .06/.24/.42 | .07/.20/.26 |
| `rests` | 23/39/49 | 24/45/61 | 42/52/71 | 34/48/68 | 41/53/83 | 27/42/76 | 30/47/83 | 27/41/72 |
| `sparse_measures` | .21/.32/.44 | .14/.29/.45 | .24/.33/.44 | .19/.29/.41 | .25/.31/.41 | .15/.28/.42 | .17/.28/.42 | .18/.25/.46 |
| `rhythm_reuse` | .57/.78/.86 | .59/.75/.84 | .62/.76/.83 | .49/.72/.87 | .57/.69/.87 | .60/.64/.73 | .55/.69/.75 | .44/.59/.76 |
| `grouped_stars` | .28/.65/.83 | .34/.57/.81 | .38/.58/.82 | .24/.57/.73 | .38/.61/.76 | .45/.69/.74 | .36/.75/.89 | .48/.76/.88 |
| `lone_breaks` | .00/.07/.16 | .00/.14/.36 | .00/.08/.20 | .03/.10/.14 | .04/.09/.20 | .02/.06/.13 | .05/.14/.25 | .06/.10/.19 |
| `touch_on_beat` | .28/.97/1.0 | .44/1.0/1.0 | .73/1.0/1.0 | .88/1.0/1.0 | .79/1.0/1.0 | .78/1.0/1.0 | .46/.89/1.0 | .31/.94/1.0 |
| `far_moves` | .00/.00/.08 | .00/.00/.03 | .00/.00/.02 | .00/.01/.03 | .00/.00/.01 | .00/.01/.04 | .00/.01/.06 | .00/.02/.05 |

| Master | 11† | 11+ | 12† | 12+ | 13 | 13+ | 14 | 14+ | Re |
|---|---|---|---|---|---|---|---|---|---|
| `mirror_pairs` | .16/.21/.37 | .05/.14/.17 | .16/.29/.40 | .10/.15/.26 | .08/.14/.23 | .08/.13/.20 | .06/.13/.20 | .07/.10/.23 | .12/.15/.20 |
| `neighbor_pairs` | .14/.16/.23 | .22/.29/.41 | .08/.19/.40 | .11/.18/.29 | .13/.22/.41 | .10/.20/.32 | .07/.14/.25 | .09/.16/.25 | .06/.17/.24 |
| `mirror_run` | 5/8/12 | 2/4/7 | 5/6/11 | 2/6/8 | 2/4/6 | 2/4/7 | 1/3/7 | 2/4/8 | 3/4/7 |
| `short_lines` | .01/.07/.16 | .02/.12/.16 | .01/.06/.19 | .02/.08/.15 | .02/.09/.16 | .03/.10/.18 | .02/.08/.15 | .05/.12/.18 | .02/.11/.23 |
| `ring_slides` | .23/.31/.37 | .18/.23/.35 | .14/.27/.41 | .13/.27/.38 | .06/.24/.34 | .09/.21/.33 | .13/.23/.36 | .11/.24/.36 | .15/.26/.33 |
| `rests` | 18/32/35 | 18/34/46 | 8/20/56 | 14/26/38 | 12/24/45 | 10/22/39 | 13/26/39 | 10/20/34 | 7/16/31 |
| `sparse_measures` | .11/.14/.22 | .11/.16/.29 | .06/.10/.31 | .03/.12/.23 | .04/.13/.26 | .06/.12/.21 | .07/.16/.27 | .07/.15/.26 | .01/.08/.22 |
| `rhythm_reuse` | .59/.76/.80 | .47/.69/.77 | .51/.63/.76 | .52/.63/.77 | .46/.59/.68 | .37/.51/.74 | .29/.51/.61 | .18/.33/.54 | .29/.58/.66 |
| `grouped_stars` | .80/.82/.88 | .74/.85/.94 | .81/.92/.97 | .79/.91/.96 | .82/.92/.97 | .81/.91/.96 | .64/.87/.93 | .81/.86/.93 | .86/.91/.94 |
| `lone_breaks` | .03/.10/.44 | .13/.20/.35 | .01/.09/.34 | .05/.11/.33 | .06/.17/.26 | .05/.13/.25 | .06/.18/.30 | .07/.12/.16 | .06/.14/.21 |
| `touch_on_beat` | .85/.98/1.0 | .13/.73/1.0 | .42/.69/.88 | .31/.64/.97 | .29/.62/.94 | .29/.54/.90 | .32/.53/.85 | .23/.29/.69 | .37/.43/.96 |
| `far_moves` | .00/.00/.00 | .00/.00/.02 | .00/.00/.04 | .00/.01/.06 | .00/.01/.03 | .00/.01/.04 | .00/.01/.02 | .00/.01/.03 | .00/.00/.01 |

## 8. What is added at each step

Percentages are the share of charts at that level that contain the tag.

**Expert**
- 8+† to 9+: quarters, some 8ths in pairs, no 16ths. Most slides travel 1 beat or longer with nothing on top. 3 to 8 kinds of pattern. `twin-slide` in every chart, `slow-slide` in two thirds, `chain` in under half.
- 10 and 10+: `doubles` in over half of the charts, `same-head`, `wifi` and `chain` (64%) spread, more slides per second. Still at most 1% 16ths.
- 11 and 11+: first real `trill` (35%), slides shorten to half a beat, and a tenth to a quarter of launches get a hit.
- 12: 16ths arrive (7% of gaps), `trill` in 71%, `each-run` in 53%, first `sweep` (24%). Pairs drop from about .43 to .33.
- 12+: `trill` 83%, `star-stream` 61%, `axis-trill` 50%, `touch-run` 39%, `chain` 89%. Nearly half of the launches have a hit. Median 58 BREAKs. This is close to Master habits with fewer slides.

**Master**
- 11† and 11+: about one slide per measure, most launches with a hit, `star-stream` and `one-stroke` as the frame, hardly any 16ths.
- 12† and 12+: `chain` becomes standard (median 8 at 12+), `wifi` in 71%, `umiyuri` in 24%, `trill` in 53%, 5-7% 16ths.
- 13: 13% 16ths. `trill` 68%, `sweep` 59%, `jack` 54%. One button repeats at 109 ms instead of 160.
- 13+: 19% 16ths and 5% faster. `sweep` 87%, `stream` 28%, `touch-run` 76%. Peaks rise from 10.5 to 14 hits per second.
- 14: `trill` in every chart, `axis-trill` 81%, `stream` 66%. Pairs fall to .23, and a bound hand plays at 144 ms.
- 14+: a fifth of all gaps is faster than a 16th. `sweep` and `jack` in every chart, `stream` 92%, `fast-slide` 58%. Almost no measure is copied (median 0). Median 106 BREAKs.

## 9. When a chart misses its level

| Result | First thing to change |
|---|---|
| `instants_per_sec` well above the middle | Overcharted. Do this first. Delete the weakest single taps, quiet sections before loud ones, but **never an accent of the figure**: check with `--accents` ([how](music-mapping.md#5-choosing-which-onsets-become-notes)), and do not turn a syncopated rhythm into even 8ths. If `notes` then falls short, turn singles that sit on an accent into pairs, stars or holds |
| `instants_per_sec` low | Undercharted. Find loud sections marked `under` by `analyze_audio.py --check` and fill them from the followed part |
| `over` or `under` in the density table | `over` in the climax is right. In a quiet block: cut to about a third of the chart's average. `under` in a loud one: close the long gaps. A block may stay if the music explains it ([section 12](music-mapping.md#12-checking-the-result)) |
| W13 or `touch_on_beat` low | Shift the touch or the whole run to the beat, or make it a tap. Many at once: test the beat grid for a half-beat error first ([section 3](music-mapping.md#3-check-the-downbeat)) |
| W12 or `far_moves` high | Swap the pair for one where one hand stays or both move one button, or give the join a whole beat |
| Corrected estimate too high | Read the "Level drivers" line of `stats`: it names the three metrics that push most. For `nps` or `peak8`, thin the densest section. For `slides_per_sec` or `slide_share`, remove a whole slide phrase, not single slides. Remove single hits, not pairs: pairs lower the estimate |
| W14, or a player finds it too easy | Flat chart. Put fast runs into the climax ([intensity.md](intensity.md#7-when-a-player-says-it-is-too-easy)) |
| Estimate too low, `nps` ok | Raise the peak: make the last chorus denser and leave the verses alone |
| Too low, `nps` low | If `instants_per_sec` is `ok`, add pairs, stars and holds. If not, fill 8ths in the busiest sections, and 16ths only where the level has them (section 4) |
| `min_gap_p5` or `jack_gap` low in a fast song | Compare with one 8th, `30 / bpm` seconds (0.146 at 205 BPM). If your value is an 8th, the tempo causes it and it can stay |
| `min_gap_p5` low otherwise, or `peak2` high with `peak8` ok | Short bursts are too fast or too many. Thin them out, spread them or cut their tails before touching anything else |
| `each_ratio` high on Master | Split pairs into two single notes, or turn one note into a star |
| `slide_share` low on Master | Turn quarter taps into stars: `star-stream`, `umiyuri` |
| `distinct_tags` above p90 | Too many ideas. Find tags that occur once and rewrite those spots with the main tag of their section |
| `distinct_tags` low | Give one whole section a new main tag. Do not sprinkle single tags |
| `repeat_ratio` high, or `rhythm_reuse` low | The same cure: keep the rhythm, move the positions. A `repeat_ratio` of 0 is marked `low` at some levels but is no fault |
