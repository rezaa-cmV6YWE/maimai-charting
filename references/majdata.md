# Majdata: videos, pictures and playback

`scripts/majdata.py` uses the user's MajdataEdit-NeoX to turn a chart into a video, to show you what single measures look like, and to play the chart for the user.

## Contents

1. [Setup](#1-setup)
2. [Export a video](#2-export-a-video)
3. [See the chart](#3-see-the-chart)
4. [Play in the viewer](#4-play-in-the-viewer)
5. [Troubleshooting](#5-troubleshooting)

## 1. Setup

It needs Windows and MajdataEdit-NeoX 6.3 or newer. The older MajdataEdit and MajdataView do not work. If the user has no NeoX, say so and give them the link: https://github.com/re-poem/MajdataViewX/releases. Do not install it yourself.

`export` and `shot` need one more package in this skill's `.venv`. Install it yourself when the script asks for it:

```
.venv/Scripts/python.exe -m pip install imageio-ffmpeg
```

If the environment was made with `uv`: `uv pip install --python .venv imageio-ffmpeg`.

The first `export` or `shot` builds a private copy of the viewer in `.viewer` inside this skill's folder (about 400 MB, half a minute, needs the internet once). It is rebuilt when Majdata is updated.

The script finds Majdata by itself if it is running or lies near the chart. Otherwise pass its folder with `--majdata DIR`.

## 2. Export a video

```
python scripts/majdata.py export maidata.txt --diff 5 --format vertical
python scripts/majdata.py export maidata.txt --diff 5 --format both --measures 30-45 --out DIR
```

| `--format` | Size | What it shows |
|---|---|---|
| `vertical` | 1080x1920 (9:16) | Jacket, title, level and live score above the circle, note counts below it. The bottom edge stays free for the captions of phone apps |
| `wide` | 1920x1080 (16:9) | The normal Majdata screen, with the information on the sides |
| `both` | both files | Recorded only once, so it is faster than two exports |

- **The whole song** starts with the intro card and ends with ALL PERFECT. With `--measures A-B` you get a clip that starts 2 seconds before measure A, without the intro card. Its counters go on from the start of the chart.
- **Where it goes:** next to the chart, or into `--out`. An existing video is never replaced, the new one gets ` (2)`.
- **Run it in the background.** A song of 2:46 took about 4 minutes on one PC. Only one export or `shot` can run at a time.
- **Tell the user before you start** that a viewer window opens in the corner of the screen, and that they must not minimize or close it.
- The video uses the note speed, volume and background dimming from the user's editor. It always runs at 60 fps with autoplay.
- The files next to the chart decide the look: `bg.jpg` or `bg.png` is the jacket, `bg.mp4`, `pv.mp4` or `mv.mp4` plays in the circle. Without a jacket the vertical video has a plain background.
- **Look before you report.** The script prints a contact sheet with four moments of every video. Open it and check the title, the jacket and the notes.

## 3. See the chart

```
python scripts/majdata.py shot maidata.txt --diff 5 --measures 41-44
python scripts/majdata.py shot maidata.txt --diff 5 --measures 41-42 --step 1/2
```

It prints the path of a picture with one tile per beat, 16 tiles on each sheet. The label is `measure.beat`, as in `simai.py show`. Each tile is taken just before the hit, so the notes of that beat sit on the ring. `--step 1/2` gives a tile for every half beat. At most 16 measures at a time.

Use it after `check` is clean, for the passages where text is hard to judge: the densest 4 measures, slides that cross or cover other notes, and touch passages. Look for notes hidden under a slide, for slides that overlap so that you cannot tell which star belongs to which path, and for touches that land where a hand is already busy.

A picture shows where things are. It does not show whether the chart is fun or fits the music.

## 4. Play in the viewer

```
python scripts/majdata.py play maidata.txt --diff 5 --from 30
python scripts/majdata.py play maidata.txt --diff 5 --from 30 --speed 0.5
python scripts/majdata.py play --stop
```

This plays in the user's own Majdata viewer and opens it if needed. It starts 1 second before the measure.

- It interrupts what the viewer is playing, so use it only when the user wants to watch or listen.
- It plays the saved file. Changes that the user has not saved in the editor are not in it.
- Afterwards the editor does not know that the viewer has another chart. Tell the user to reopen the chart in the editor before they press Play there.

## 5. Troubleshooting

| Message or problem | What to do |
|---|---|
| `MajdataEdit-NeoX 6.3 or newer not found` | Ask the user where it is and pass `--majdata DIR` |
| `frames were dropped` | Run it again with other heavy programs closed. No video is written, because its notes would drift from the music |
| `dropped frames are unknown` | The video was written, but the viewer did not report a frame count. Tell the user, and ask them to check near the end that the notes still match the music |
| `another export is running` | Wait for it. Do not end it |
| `could not be set to 1920x1080` | The screen must be at least 1920x1080 |
| `the chart has notes that cannot be read` | Fix the E codes of `simai.py check` first |
| `cannot separate the preferences` or `patching the viewer copy failed` | This Majdata version is too different. Tell the user, and mention that they can record in the editor itself |

**Why a private copy?** In version 6.3.0 the record mode crashes without a message, loses the jacket when there is a background video, and drops frames. The script fixes this in its copy. It never changes the user's Majdata folder or its settings.

To free the space, delete the `.viewer` folder. The next export builds it again.
