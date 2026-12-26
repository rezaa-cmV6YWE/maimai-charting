# maimai-charting

An agent skill that teaches AI agents to write maimai DX charts in [simai notation](https://w.atwiki.jp/simai/pages/1003.html) (`maidata.txt`). It covers Expert, Master and Re:Master.

The agent can't hear the song or play the chart, so the skill gives it:

- **An audio analyzer** that finds the BPM, the beat grid, the sections, the sounds in each measure and the melody of quiet passages.
- **A chart checker** that finds unreadable or unplayable notes, hands that move too far, touches off the beat, density that doesn't fit the level, and climaxes that are too easy.
- **Reference pages** on syntax, playability, patterns, difficulty, mapping music to notes, building a climax, tempo changes and gimmicks, and the styles of official designers.
- **A link to MajdataEdit-NeoX** (Windows) that exports the chart as a video, takes pictures of measures so the agent can see them, and plays the chart in the viewer.

The rules and numbers are measured on official charts. By default they describe the current style, from FESTiVAL on (359 charts).

## Install

You need Python 3.10 or newer, or [uv](https://docs.astral.sh/uv/), and Node.js 22.20 or newer for the installer. Then run:

```
npx skills add rezaa-cmV6YWE/maimai-charting -g
```

It asks which agents to install to. To update the skill later, run `npx skills update maimai-charting -g`.

That's all. On first use the agent installs the packages the analyzer needs (`numpy` and `soundfile`) into a `.venv` folder inside the skill, so your own Python stays untouched. This needs an internet connection once.

## Use

Ask your agent for a chart and give it the song file:

> Chart `track.mp3` as Master 13+. The song is Gypsophila by Refresh Breeze. Charter name: Reza.

If you leave something out, such as the charter name, difficulty, level, title or style, the agent asks once before it starts. Every question is optional. If you skip them, it writes Master 13 and signs with its own name. Give the BPM if you know it.

You can also ask it to extend a chart, fix one, or check whether it is playable.

## Export a video

On Windows with [MajdataEdit-NeoX](https://github.com/re-poem/MajdataViewX/releases) 6.3 or newer, ask for a video of any chart:

> Export this chart as a 9:16 video.

- **9:16** puts the jacket, title, level and live score above the circle and the note counts below it.
- **16:9** is the normal Majdata screen.
- You can also ask for some measures only, for example as a teaser.

A viewer window opens while it records. Don't minimize or close it. The first export builds a patched copy of the viewer inside the skill (about 400 MB), because record mode is broken in version 6.3.0. Your own Majdata stays unchanged.

## Use the scripts yourself

Run these from the skill folder: `~/.agents/skills/maimai-charting`, or `~/.claude/skills/maimai-charting` if you installed only for Claude Code. If the agent hasn't created `.venv` yet, do it first.

On macOS or Linux:

```
python3 -m venv .venv
.venv/bin/python -m pip install numpy soundfile
```

On Windows:

```
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install numpy soundfile
```

In the commands below, `python` means `.venv/bin/python`, or `.venv\Scripts\python.exe` on Windows.

```
python scripts/analyze_audio.py track.mp3
python scripts/simai.py check maidata.txt --diff 5 --level 13+
python scripts/simai.py stats maidata.txt --diff 5 --level 13+
python scripts/simai.py hands maidata.txt --diff 5 --measures 9-16
python scripts/simai.py transform --op mirror-lr "{8}1-4[8:1],1,2,3,"
python scripts/majdata.py export maidata.txt --diff 5 --format vertical
```

Videos and pictures need one more package: `.venv\Scripts\python.exe -m pip install imageio-ffmpeg`.

`--diff` is 4 for Expert, 5 for Master and 6 for Re:Master. [SKILL.md](SKILL.md) lists every command, and [playability.md](references/playability.md) explains the error and warning codes.

## Official snippets are not included

`simai.py patterns` searches short examples from official charts. That file, `data/patterns.jsonl`, is not in this repository, so the command stops with an error until you build it from your own collection of `maidata.txt` files:

```
python scripts/mine_corpus.py PATH_TO_CHARTS
```

This also rebuilds `data/profiles.json`, the statistics behind the checks. Keep charts that aren't official out of the folder, or leave them out with `--exclude NAME`. Everything else works without the snippets.

## Limits

- **Play the chart before you trust it.** The checks compare it with official charts, but they can't tell whether it is fun.
- **Listen to the first measures.** On 62 official songs the analyzer found the exact BPM on 57 and the right downbeat on 51. It says so when its confidence is low.
- **Your track may get a measure of silence in front.** Players click on the first 4 beats of a chart. If the music starts right away, the agent makes a copy of the track that starts later and tells you.
- **Tell the agent if the song changes tempo.** The analyzer finds most clear tempo changes, but it often misses parts under 10 seconds and gradual changes.
- The analyzer expects four beats per measure.
- Videos show autoplay, so they don't prove that a chart is playable.

## Tests

```
python scripts/test_simai.py
```

---

This is a fan project. It is not affiliated with SEGA.
