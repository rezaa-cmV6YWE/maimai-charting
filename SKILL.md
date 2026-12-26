---
name: maimai-charting
description: Write, extend or fix maimai DX charts in simai notation (maidata.txt) for Expert, Master and Re:Master. Use for charting a song from audio, designing slide, tap, hold or touch patterns, choosing note density for a level, or checking whether a chart is playable. Export a chart video from MajdataEdit in 16:9 or 9:16, take pictures of measures, or play a chart in the Majdata viewer.
---

# maimai charting

You write a maimai chart as text in `maidata.txt`. You cannot hear the song or play the chart, so two scripts do that for you: `analyze_audio.py` turns the song into a map of beats and onsets, and `simai.py` checks the chart against rules measured on official charts.

## Modern style is the default

Write like charts from FESTiVAL and later. All profiles, habits, snippets and reference numbers describe those 359 charts, unless a page says "all versions". What that means in practice:

- **Connected slides are standard, and there are two kinds.** One slide with corners, such as `1-5-8[4:3]` (chain, festival slide): nearly every modern Master chart and most Expert charts from level 11 up. See [`chain`](references/patterns.md#chain-連結スライド). And separate slides that each start where the last one ended, such as `8<4[4:1],4>8[4:1],8-5[4:1],` (linked slides): two thirds of Master 13 to 14 charts, usually next to chains. See [`one-stroke`](references/patterns.md#one-stroke-一筆書き). Use both in the same Master chart.
- **BREAKs go on slide paths and holds too**, not only on taps and stars.
- **Touch notes use the whole screen**, including the outer `A` and `D` sensors.
- **Touch holds sit anywhere on the screen.** Since CiRCLE PLUS about 7 of 10 charts have some away from the center, usually one or two moments: a breath, a long note or tension before a drop. See [`touch-hold`](references/patterns.md#touch-hold).

Use these where the music asks for them. A technique that appears only to be present is as wrong as one that is missing.

If the user asks for an older style or for all versions, add `--era all` to `check`, `stats` and `patterns`. For charts in the style of DX to UNiVERSE PLUS, also leave out off-center touch holds, and use connected slides and BREAK slides rarely.

Paths below are relative to this skill's folder. Run the scripts with their full path and keep the chart in the user's folder.

## Setup

Do this yourself before the first script call. Do not ask the user to install anything that these steps cover.

The scripts run in a virtual environment, `.venv` in this skill's folder, so the user's own Python stays untouched. In every command on these pages, `python` means that environment's interpreter: `.venv/bin/python`, or `.venv\Scripts\python.exe` on Windows. Outside this skill's folder, write its full path, just like the script's.

1. From this skill's folder, test it. If this prints `ready`, skip the rest:

   ```
   .venv/bin/python -c "import sys, numpy, soundfile; assert sys.version_info >= (3, 10), 'Python is too old'; print('ready')"
   ```

2. Otherwise create it with Python 3.10 or newer. Check `python3 --version` first (`python` or `py -3` on Windows), and look for a newer one such as `python3.12` if it is too old:

   ```
   python3 -m venv --clear .venv
   .venv/bin/python -m pip install numpy soundfile
   ```

   If there is no such Python, or `venv` fails, but `uv` is installed:

   ```
   uv venv --clear --python 3.12 .venv
   uv pip install --python .venv numpy soundfile
   ```

3. Run the test from step 1 again.

If neither way works, show the user the error and ask before you install Python or any system package. `simai.py` needs no packages, so any Python 3.10 or newer can run it when only the package install fails.

## References

| File | Read it |
|---|---|
| [references/simai-syntax.md](references/simai-syntax.md) | Always, before writing any note |
| [references/playability.md](references/playability.md) | Always, before writing any note |
| [references/difficulty.md](references/difficulty.md) | Always, the column for your level |
| [references/music-mapping.md](references/music-mapping.md) | When charting from audio |
| [references/patterns.md](references/patterns.md) | When planning sections and joining patterns |
| [references/intensity.md](references/intensity.md) | Before the plan, for Master 13 and up and Expert 12 and up, and whenever a player calls a chart too easy |
| [references/gimmicks.md](references/gimmicks.md) | When the tempo changes, and before you place fireworks or an odd slide launch |
| [references/styles.md](references/styles.md) | When the user names a designer or wants a certain character |
| [references/majdata.md](references/majdata.md) | When the user wants a video, or Majdata is installed and you want to see or play the chart |

## Commands

```
python scripts/analyze_audio.py TRACK [--bpm B] [--shift K | --first S] [--json OUT]
python scripts/analyze_audio.py TRACK --bpm B [--shift K] --onsets 57-60
python scripts/analyze_audio.py TRACK --bpm B --melody 1-16
python scripts/analyze_audio.py TRACK --bpm B --accents 18,20,22
python scripts/analyze_audio.py TRACK --bpm B --lead-in track-lead.mp3
python scripts/analyze_audio.py TRACK --bpm B --check maidata.txt --diff N
python scripts/analyze_audio.py TRACK --first S --bpm 150,17:225,29.3:150   # tempo map
python scripts/analyze_audio.py TRACK --fit
python scripts/simai.py check maidata.txt --diff N --strict-lines [--level L] [--measures 9-16] [--era all]
python scripts/simai.py stats maidata.txt --diff N [--level L] [--measures 9-16] [--era all]
python scripts/simai.py show maidata.txt --diff N --measures 9-16
python scripts/simai.py hands maidata.txt --diff N --measures 9-16
python scripts/simai.py patterns --tag umiyuri --level 13 --bpm 180 --diff 5 --limit 8 --seed 0
python scripts/simai.py transform --op mirror-lr "{8}1-4[8:1],1,2,3,"
python scripts/majdata.py export maidata.txt --diff N --format vertical|wide|both [--measures 9-16] [--out DIR]
python scripts/majdata.py shot maidata.txt --diff N --measures 9-12 [--step 1/2]
python scripts/majdata.py play maidata.txt --diff N [--from 9] [--speed 0.5]
python scripts/majdata.py play --stop
```

- `--diff`: 4 = Expert, 5 = Master, 6 = Re:Master. `--level`: `13` or `13+`.
- `--strict-lines` reports every line that does not fill whole measures. Always use it on charts you write. Leave it out for charts with another layout.
- `check` finds errors, `stats` compares the chart with official ones, `show` lists every instant, `hands` suggests which hand plays what and lists the hardest moves.
- `patterns` without `--tag` lists the tags. Change `--seed` to see other snippets. It searches modern charts only, unless you add `--era all`.
- `transform` ops: `mirror-lr`, `mirror-ud`, `rot180`, `rotate:K` (K buttons clockwise).
- `majdata.py` needs Windows and MajdataEdit-NeoX: `export` writes a video, `shot` a picture of every beat, `play` starts the user's viewer. Read [majdata.md](references/majdata.md) before the first call.
- When `&first` is the analyzer's `first` and both use the same BPMs, chart measure N is analyzer measure `mN`.

## Workflow for a new chart

### 1. Settle the inputs

The only thing you cannot do without is the song file. Run `analyze_audio.py` on it first: it prints the title and artist tags and the BPM, so you know what is really missing. Then **ask the user once** for what is still missing from this table. If only the style is missing, do not ask at all:

| Ask for | If they skip it |
|---|---|
| Charter name (notes designer), for `&des` and `&des_N` | The name of your model or assistant, such as Claude |
| Difficulty: Expert, Master or Re:Master | Master. With only a level given: Expert up to 11+, Master from 12 |
| Level, such as `13` or `13+` | Expert 10, Master 13, Re:Master 13+ |
| Title and artist, only if the tags lack them | Title: the file name. Leave `&artist=` empty |
| Style: a designer from [styles.md](references/styles.md), or a wish such as "many slides" | No special style |
| BPM, only if the `confidence` on the `bpm:` line is `low`. If the tool printed `tempo changes`, ask whether they know the tempos | Your best reading of the analyzer |

- **One message, all optional.** Put all questions in one form or message, show what you will use for each if they skip it, and say that they can skip any or all of them. Use your question tool if you have one.
- **Do not ask** for what the user or the tags already gave.
- **Never ask for these a second time.** The only later question allowed is about a beat grid or tempo map that you cannot settle yourself. An empty answer, "you choose" or "just do it" means the defaults. If nobody can answer, for example when you run as a subagent, use the defaults and go on.
- Never invent a title or artist. A tag like `music001034` is an internal number, not a title.
- For a job on an existing chart, take all of this from the file. Do not ask, and keep `&des` as it is.

### 2. Analyze the song

Settle these things from the analyzer's output before going on:

- **Tempo changes.** If the tool prints `tempo changes`, or the user says the song changes tempo, follow [gimmicks.md](references/gimmicks.md#2-finding-tempo-changes): correct the map until the `grid fit` table stays within about 10 ms, check the bars after each change, then use that `--first` and `--bpm` map in every later call and the same BPMs in the chart. If no change was printed, run once with `--fit`: values that jump or keep growing, or a row of `?` in a loud part, mean that the tool missed one.
- **Start.** Players click on the first 4 beats of the chart, so the first measure must be silent. If the `start:` line says that clicks play over the music, write a copy of the track with `--lead-in track-lead.mp3`, keep the original under another name, and use the copy as `track.mp3` for everything that follows. The chart then starts with an empty measure, `first` stays the same, and even the first note of the song can be charted. Tell the user that you changed the file.
- **Quiet passages.** Run `--melody A-B` on every section of loudness 0 to 4: the map hardly shows soft notes such as a piano trill ([how](references/music-mapping.md#5-choosing-which-onsets-become-notes)).
- **BPM.** If the user gave one, use it. If `confidence` is `high`, the value can still be half or double the real tempo: compare it with the half/double candidate.
- **Beat grid.** This decides whether the whole chart feels on time, so settle it before writing a note. `first` can be off by whole beats and by **half a beat**. Check that kicks sit on slots 1, 5, 9, 13, and that the first sound, section changes and stops fall on slot 1. Kicks on slots 3, 7, 11, 15 mean the grid is half a beat off: run again with `--shift 0.5` or `--shift -0.5`. With `low` downbeat confidence, print the runner-up grid too and compare both. Write one line in the plan saying why you chose this `first`. If you still cannot tell, ask the user.
- **Form.** Mark intro, verse, build, chorus, break and ending. Use the `sections` and `repeats` lines and the loudness column. Write down which measures come back later.
- **Climax.** Name the one or two places the song builds toward, above all where it comes back loud after a stop ([how](references/intensity.md#3-finding-the-climax)). The chart must be hardest there.

### 3. Plan every section before writing notes

Write a table like this and keep to it:

| Measures | Energy | Followed part | Rhythm cell | Pattern tags | Instants per measure | Returns as |
|---|---|---|---|---|---|---|
| 1 | none | | | | 0 | |
| 2-13 | low | melody (mid) | long, long, short-short | slow-slide, bound-hand | 3 | 60-65 |
| 14-29 | mid | snare and voice | 2 measures, pickup into beat 1 | twin-slide, trill | 5 | |
| 30-43 | high | lead | 4 measures, stop on the last beat | umiyuri, same-head | 5.5 | 70-83, same rhythm, new paths |
| 84-95 | **climax** | drums, melody as accents inside | 16th runs, two of 16 hits | trill, sweep, break-run | 8 | |

- **Start sections where the music changes**, even if that is measure 14 or 36. A plan with a new section every 8 measures counted from measure 1 means you did not look.
- **Give each section one rhythm cell** of 2 to 4 measures and build the section from it. This is what makes a chart readable. When the music returns, the rhythm returns.
- Give each section 2 or 3 pattern tags. Neighboring sections need different main tags unless the music repeats.
- Over the whole chart, stay between p10 and p90 of `distinct_tags` for the level. More tags is not more variety: it means no idea lasts long enough to be heard.
- **Set density in hit instants, not in notes.** Take the middle of `instants_per_sec` for the level ([difficulty.md](references/difficulty.md)), convert it to instants per measure with the BPM, and vary it by section: about a third of the average in quiet parts, about average in loud ones, and **about 1.5 times in the climax** ([by level](references/intensity.md#5-setting-a-budget)). Reach the note count with pairs, slides and holds, not with more moments. A chart average above the level's middle is the usual cause of an overcharted song; the same density everywhere is the usual cause of one that is too easy.
- **Plan the fast runs** from Master 13 up: how many of 8+, 16+ and 32+ hits, and in which measures ([numbers](references/intensity.md#2-how-hard-at-which-level)). A 14+ needs about 15, 8 and 2.
- **Plan slides in groups** of two to four that answer each other, inside the rhythm cell. On Master nearly every star has another within a measure, on Expert more than half.
- **Plan rests too.** Breaks and quiet passages get a long slide or hold and very few hits.
- Decide where the BREAKs go: in groups at accents and landings, more near the end, and whole phrases without any.

### 4. Write 8 measures at a time

For each block:

1. Look at the slot strings of those measures and choose the onsets to follow. Use one part, not all of them. In the climax that is the driving part, and runs may fill the gaps between its sounds. Settle the rhythm first, positions second. For a riff, stab or groove that repeats, run `--accents` on its measures: every accent gets a hit, and a slot between them stays empty unless it belongs to a fast run.
2. Fetch a few snippets for the planned tags. Take the idea, then change the start button, direction, shape or rhythm so that it fits this music. Do not copy two official measures in a row.
3. Write one measure per line, each line starting with its `{div}`, and count the commas.
4. Decide which hand plays each note. Begin each measure where the hands ended in the last one. Before every pair, ask where both hands are and how many milliseconds they have (`30000 / BPM` for an 8th). After a tap, the other hand should already wait at its half of the pair. From pair to pair, move each hand by one button or not at all unless there is a full beat.
5. Put touches on the beat, on a sound the player hears as an accent. An offbeat touch needs a clear syncopated melody note, or a run that starts or ends on the beat. Do not hang touches on offbeat hi-hats.
6. Mix the pairs and the slides. Two habits give away a generated chart: pairs that are nearly all `1/8`, `2/7`, `3/6`, `4/5`, and slides that are nearly all short lines such as `1-3`.
7. Run `check --strict-lines --level L --measures A-B` on the block. Fix every E code, W11, W12 (a hand moves too far in too little time), W13 (touch off the beat) and W15 (a fast run touches a pair). Keep a W12, W13 or W15 only for a reason you can name. `hands` shows a possible route.
8. Every second block, run `stats --level` on the whole file so far and read only the habits. `check` stays silent about a chart full of mirror pairs, and late repairs cost more than early ones.

When a phrase returns, keep its rhythm and its recognizable moment. Then mirror it (`transform`), move it, or change the slide paths or the last measure. A mirrored phrase needs a new join at both ends.

### 5. Revise the whole chart

1. `check --strict-lines --level`: no E codes. Fix each W code, or be able to say why it stays. W14 (too flat) never stays.
2. `stats --level`, metrics: at least 16 of 23 `ok` (85% of modern official charts manage that). From Master 13 up look at `peak15`, `longest_run` and `run_share` first: the estimated level cannot see a flat chart. If `notes`, `nps`, `slide_share` or `distinct_tags` is out of range, you need a reason in the music. The "Estimated level" line should say `within 0.5`, but the estimate itself is only that precise, so a miss of a few hundredths is no reason to rewrite. The "Level drivers" line shows what to change.
3. `stats --level`, habits: at least 9 of 13 `ok` (80% of modern official charts manage that). Three of them come from what players disliked in generated charts: `far_moves` and `instants_per_sec` must not be `high`, `touch_on_beat` must not be `low`. Then look at `rhythm_reuse`, `mirror_pairs` and `short_lines`. A high `rhythm_reuse` is fine if the song itself repeats that closely.
4. `stats`, modern techniques: compare `chains`, the "Linked slides" line, the "Slide shapes" line and the "Touch holds" line with the official numbers. If your chart has none of a technique that most charts of the level use, look for a place where the music suits it.
5. Change the music plan to fix a number, for example by adding a slide section or repeating a cell. Do not scatter notes just to move it.
6. `analyze_audio.py --check`: compare with official charts, median 97% on Expert and 91% on Master. Below 85%, look for a wrong `&first` or BPM first, then at the listed hits without a sound. Higher than official is not better, and a good result does not prove the beat grid. Then read the density table: rewrite sections marked `over` or `under`, unless the music explains them or it is the climax. Quiet sections marked `over` lose notes first, unless `--melody` shows that the notes are played. A line `music returns loud at` marked `under` must be fixed, and the climax you named must be the densest section.
7. Read these passages with `show` and `hands`, hand by hand: the densest 8 measures, the first chorus and its return, the biggest drop, and the ending. The tools count hands, but they do not know if a movement feels natural. If Majdata is installed, also look at these passages with `majdata.py shot`.
8. After every change of density, compare the repeated figures with `--accents` again. Onset match cannot see a wrong rhythm in a loud part, because some drum sounds on every slot.
9. Read the plan again next to the chart. If three sections in a row do the same thing, rewrite one. If a returning phrase cannot be recognized, restore its rhythm.

### 6. Report

Tell the user the BPM and `&first`, the level, which defaults you used because they gave no answer (charter name, level and so on), the results of the three commands, any warnings left in and why, and that nobody has played the chart yet, so it needs a test in a simai player. If Majdata is installed, offer to export a video.

## Extending or fixing an existing chart

1. Run `check`, `stats` and `show` on the measures around the change first, so you know the style, density and hand positions you must match.
2. Change only what was asked. Keep `&first`, the BPM and the measure count.
3. Check that the measure before and the measure after still join.
4. Run `check` again and compare: no code may appear that was not there before.

## Export a video

Read [majdata.md](references/majdata.md) first.

1. Run `check` on the chart. An E code means that the video would show a broken chart, so tell the user before you go on.
2. If the user did not name a format, ask once: 9:16 for phones, 16:9, or both. If nobody can answer, use 16:9. Ask nothing else.
3. Run `majdata.py export` in the background and tell the user not to minimize or close the viewer window.
4. Open the contact sheet it prints and look at it.
5. Report the path, the format and the length. Say that no frames were dropped only if the script printed `0 dropped`. If it warned that dropped frames are unknown, say that instead. The video shows autoplay, so it does not prove that the chart is playable.

## The ten rules that matter most

1. Two hands: at most two buttons at once, and a hold or a moving slide uses one of them. [Hand load](references/playability.md#2-hand-load)
2. Settle the beat grid before writing: kicks on slots 1, 5, 9, 13. Half a beat off ruins every note. [Beat grid](references/music-mapping.md#3-check-the-downbeat)
3. A slide launches one beat after its star. Write the star one beat before the sound the slide moves on. [Slide timeline](references/simai-syntax.md#5-slides-the-timeline)
4. Each shape reaches only certain end buttons. [Legal ends](references/simai-syntax.md#7-legal-slide-ends)
5. `<` and `>` turn the other way when the start is 3, 4, 5 or 6. [Shapes](references/simai-syntax.md#6-slide-shapes)
6. No tap on a slide's end button within 100 ms of its end, and none on a held button until after it is released. [Slides](references/playability.md#4-slides)
7. The faster the notes, the closer together. This holds for pairs too: from a tap to a pair, or from pair to pair, each hand moves one button at most when there is only an 8th at a fast tempo. [Speed and distance](references/playability.md#7-speed-and-distance)
8. Expert and Master are written differently, not just at different density. [Difficulty](references/difficulty.md)
9. Every note answers a sound the player hears as an accent, touches above all on the beat; only the inside of a fast run may fill the gaps. Quiet parts are nearly empty, and the climax is clearly the hardest part. [Music mapping](references/music-mapping.md), [intensity](references/intensity.md)
10. Keep the rhythm, change the positions. A phrase that returns in the music returns in the chart. [Repeated music](references/music-mapping.md#8-repeated-music)
