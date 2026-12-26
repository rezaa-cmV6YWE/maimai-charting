"""Export chart videos, take pictures of measures or play a chart with MajdataViewX (Windows).

Record mode of MajdataEdit-NeoX 6.3.0 crashes, loses the jacket and drops frames,
so videos and pictures come from a private, patched copy of the viewer in .viewer.
The installed editor is only read. `play` uses the user's own viewer.
"""

from __future__ import annotations

import argparse
import base64
import ctypes
import hashlib
import io
import json
import math
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.request
import zipfile
from collections import Counter
from contextlib import contextmanager, suppress
from ctypes import wintypes
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import simai

SKILL_DIR = Path(__file__).resolve().parent.parent
VIEWER_DIR = SKILL_DIR / ".viewer"
PATCH_SCRIPT = Path(__file__).resolve().with_name("patch_viewer.ps1")
PICTURE_DIR = Path(tempfile.gettempdir()) / "maimai-charting"
CECIL_URL = "https://api.nuget.org/v3-flatcontainer/mono.cecil/0.11.6/mono.cecil.0.11.6.nupkg"
CECIL_SHA256 = "d2a23832aaa948ba9a01acc42b5726e34c5f995958f1b30d45c0e7c70b3a72d5"
USER_PORT = 8083
COPY_PORT = 8093
COPY_COMPANY = b"charting"
FPS = 60
INTRO = 5.0  # Seconds a recording starts before the requested position.
MAX_SHOT_MEASURES = 16
SHEET_TILES = 16

DIFFICULTIES = {
    1: ("EASY", "#5B8DEF"), 2: ("BASIC", "#45C124"), 3: ("ADVANCED", "#F8B709"),
    4: ("EXPERT", "#FF5A66"), 5: ("MASTER", "#B070FF"), 6: ("Re:MASTER", "#E0C0FF"),
    7: ("ORIGINAL", "#FF6FD8"),
}
IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp"}
MOVIE_TYPES = {".mp4", ".avi", ".mkv", ".mov", ".webm"}
VIEW_DEFAULTS = {
    "tapSpeed": 7.5, "touchSpeed": 7.5, "smoothSlideAnime": False, "backgroundDim": 0.7,
    "backgroundOutsideDim": 0.3, "comboStatusType": 1, "autoMode": 0, "showHand": False,
    "uiType": 0, "globalAudioOffset": 0, "legacySlideLayer": False, "mineAutoSlide": True,
    "outputFps": FPS, "exportQuality": 2, "resizeBg": False,
}
VOLUMES = ("track", "answer", "tap", "slide", "break", "breakSlide", "ex", "touch", "hanabi")
SCORE_KINDS = ("tap", "hold", "slide", "touch", "break")
SCORE_WEIGHTS = {"tap": 1, "hold": 2, "slide": 3, "touch": 1, "break": 5}
X264 = ("-r", FPS, "-c:v", "libx264", "-preset", "fast", "-crf", 19, "-maxrate", "14M", "-bufsize", "28M",
        "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-movflags", "+faststart")


class RenderError(RuntimeError):
    """The viewer or ffmpeg failed although the input was fine."""


# --- the chart and its files

@dataclass(frozen=True)
class Song:
    file: Path
    diff: int
    title: str
    artist: str
    designer: str
    level: str
    first: float
    body: str
    chart: simai.Chart
    clock: simai._ChartClock
    track: str
    jacket: str
    movie: str

    def seconds(self, measure: int) -> float:
        """Chart second at which a 1-based measure starts."""
        return self.clock.seconds(Fraction(4 * (measure - 1)))

    def require_measures(self, measures: range):
        count = max(1, math.ceil(self.chart.length_beats / 4))
        if measures[-1] > count:
            raise ValueError(f"the chart has only {count} measures")


def load_song(file: Path, diff: int, *, strict: bool) -> Song:
    file = file.resolve()  # The viewer runs in another folder.
    fields = simai.read_maidata(file)
    body = fields.get(f"inote_{diff}")
    if not body:
        raise ValueError(f"{file}: missing &inote_{diff}")
    chart = simai.parse_chart(body)
    if strict and chart.errors:
        shown = "; ".join(f"line {line}: {token} {message}" for line, token, message in chart.errors[:3])
        raise ValueError(f"the chart has notes that cannot be read ({shown}); run simai.py check first")

    def media(stems, types):
        return next((str(p) for p in sorted(file.parent.iterdir())
                     if p.stem.lower() in stems and p.suffix.lower() in types and p.is_file()), "")

    track = next((p for p in (file.with_name("track.mp3"), file.with_name("track.ogg")) if p.is_file()), None)
    if track is None:
        raise ValueError(f"no track.mp3 or track.ogg next to {file}")
    return Song(
        file, diff, fields.get("title") or file.parent.name, fields.get("artist", ""),
        fields.get(f"des_{diff}") or fields.get("des", ""), fields.get(f"lv_{diff}", ""),
        float(fields.get(f"first_{diff}") or fields.get("first") or 0), body, chart,
        simai._ChartClock(chart), str(track), media({"bg"}, IMAGE_TYPES), media({"bg", "pv", "mv"}, MOVIE_TYPES))


def score_events(chart: simai.Chart) -> list[tuple[float, str]]:
    """When each note counts and as what. Holds and slides count at their end, like in the viewer."""
    events = []
    for note in chart.notes:
        kind = "break" if note.brk else "hold" if note.kind == "touchhold" else note.kind
        timed = note.kind in ("hold", "touchhold", "slide")
        events.append((simai._note_end(note) if timed else note.sec, kind))
    return sorted(events)


def score_at(events: list[tuple[float, str]], count: int) -> tuple[float, Counter]:
    """Achievement in percent and notes per kind after the first `count` events."""
    total = Counter(kind for _, kind in events)
    done = Counter(kind for _, kind in events[:count])

    def weight(notes):
        return sum(SCORE_WEIGHTS[kind] * n for kind, n in notes.items())

    achievement = 100 * weight(done) / weight(total) if total else 0.0
    if total["break"]:
        achievement += done["break"] / total["break"]
    return achievement, done


# --- finding Majdata and its settings

def _majdata_root(path: Path) -> Path | None:
    for root in (path, path.parent):
        current = root / "current"
        if (root == path or path.name.lower() == "current") and (current / "MajdataViewX.exe").is_file() \
                and (current / "Managed" / "Assembly-CSharp.dll").is_file():
            return root.resolve()
    return None


def _majdata_candidates(file: Path):
    if home := os.environ.get("MAJDATA_HOME"):
        yield Path(home)
    script = ("[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
              "(Get-Process MajdataViewX,MajdataEdit-NeoX -ErrorAction SilentlyContinue).Path")
    result = subprocess.run(["powershell.exe", "-NoProfile", "-Command", script], capture_output=True)
    for line in result.stdout.decode("utf-8", "replace").splitlines():
        if line.strip() and VIEWER_DIR not in Path(line.strip()).parents:
            yield Path(line.strip()).parent
    if local := os.environ.get("LOCALAPPDATA"):
        yield Path(local) / "MajdataEdit-NeoX"
    for folder in file.resolve().parents:
        yield folder
        with suppress(OSError):
            yield from sorted(p for p in folder.iterdir() if p.is_dir())


def find_majdata(option: Path | None, file: Path) -> Path:
    if option is not None:
        root = _majdata_root(option)
        if root is None:
            raise ValueError(f"{option} is not a MajdataEdit-NeoX folder")
        return root
    for candidate in _majdata_candidates(file):
        with suppress(OSError):
            if root := _majdata_root(candidate):
                return root
    raise ValueError("MajdataEdit-NeoX 6.3 or newer not found; pass its folder with --majdata")


def load_settings(root: Path) -> tuple[dict, dict]:
    """The user's view and volume settings from the editor."""
    try:
        data = json.loads((root / "Settings.json").read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        data = {}
    view = VIEW_DEFAULTS | data.get("ViewSetting", {})
    volume = dict.fromkeys(VOLUMES, 0.9) | data.get("VolumeSetting", {})
    return view, volume


# --- the private viewer copy

def _empty(folder: Path) -> Path:
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    return folder


def _vsync_count() -> int:
    """V-blanks per frame that keep rendering near 90 fps, slow enough for the encoder."""
    user, gdi = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
    user.GetDC.restype = wintypes.HDC
    user.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    gdi.GetDeviceCaps.argtypes = [wintypes.HDC, ctypes.c_int]
    screen = user.GetDC(None)
    hertz = gdi.GetDeviceCaps(screen, 116)
    user.ReleaseDC(None, screen)
    return min(4, max(1, round(hertz / 90)))


def _download_cecil() -> bytes:
    with urllib.request.urlopen(CECIL_URL, timeout=60) as response:
        package = response.read()
    if hashlib.sha256(package).hexdigest() != CECIL_SHA256:
        raise ValueError("the Mono.Cecil download does not have the expected checksum")
    return zipfile.ZipFile(io.BytesIO(package)).read("lib/net40/Mono.Cecil.dll")


def _separate_preferences(data: Path):
    """Unity names the registry key for preferences after the company, so give the copy another one.

    With the same key an export would change the window size and position of the user's viewer.
    """
    info, settings = data / "app.info", data / "globalgamemanagers"
    company, _, product = info.read_bytes().partition(b"\n")
    renamed = (COPY_COMPANY * len(company))[:len(company)]
    before, after = (struct.pack("<I", len(company)) + name for name in (company, renamed))
    content = settings.read_bytes()
    if content.count(before) != 1:
        raise RenderError("cannot separate the preferences of the viewer copy from those of your viewer")
    settings.write_bytes(content.replace(before, after))
    info.write_bytes(renamed + b"\n" + product)


def prepare_viewer(root: Path) -> Path:
    """Build or reuse the patched copy for this Majdata version."""
    files = []
    for top in sorted((root / "current").iterdir()):
        if not top.name.startswith(("MajdataEdit", "MajdataViewX_BackUp")):
            files += [top] if top.is_file() else sorted(p for p in top.rglob("*") if p.is_file())
    for name in ("Skin", "SFX"):
        files += sorted(p for p in (root / name).rglob("*") if p.is_file())
    vsync = _vsync_count()
    digest = hashlib.sha256(PATCH_SCRIPT.read_bytes() + COPY_COMPANY + f"{COPY_PORT} {vsync}".encode())
    for path in files:
        info = path.stat()
        digest.update(f"{path.relative_to(root)}|{info.st_size}|{info.st_mtime_ns}\n".encode())
    stamp = digest.hexdigest()
    stamp_file = VIEWER_DIR / "stamp"
    if stamp_file.is_file() and stamp_file.read_text() == stamp:
        return VIEWER_DIR

    print("building a private copy of MajdataViewX (about 400 MB, once per Majdata version)", flush=True)
    if VIEWER_DIR.exists():
        shutil.rmtree(VIEWER_DIR)
    build = _empty(VIEWER_DIR.with_name(".viewer.tmp"))
    for path in files:
        target = build / path.relative_to(root)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    for name in ("packages", "Record", "cecil"):  # An existing packages folder marks the data root.
        (build / name).mkdir()
    _separate_preferences(build / "current" / "MajdataViewX_Data")
    cecil = build / "cecil" / "Mono.Cecil.dll"
    cecil.write_bytes(_download_cecil())
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(PATCH_SCRIPT),
         "-Managed", str(build / "current" / "Managed"), "-Cecil", str(cecil),
         "-Port", str(COPY_PORT), "-VSync", str(vsync)], capture_output=True)
    if result.returncode:
        raise RenderError("patching the viewer copy failed: " + result.stderr.decode("utf-8", "replace").strip())
    print("viewer patches: " + result.stdout.decode("utf-8", "replace").strip(), flush=True)
    (build / "stamp").write_text(stamp)
    build.rename(VIEWER_DIR)
    return VIEWER_DIR


# --- MajProtocol 2.0 over a WebSocket

def _text(value: str) -> bytes:
    data = value.encode()
    return struct.pack("<i", len(data)) + data


HANDSHAKE = b"\0" + struct.pack("<i", 100)  # Not answered when the version matches.
PAUSE = b"\4"
STATE = b"\6"


def files_packet(track: str, jacket: str, movie: str) -> bytes:
    return b"\1" + _text(track) + _text(jacket) + _text(movie)


def simai_packet(first: float, title: str, artist: str, designer: str, level: str, index: int, body: str) -> bytes:
    return (b"\2" + struct.pack("<d", first) + _text(title) + _text(artist) + _text(designer) + _text(level)
            + struct.pack("<i", index) + _text(body))


def play_packet(position: float, speed: float, intro: bool, record: bool) -> bytes:
    return b"\3" + struct.pack("<df??", position, speed, intro, record)


def options_packet(view: dict, volume: dict) -> bytes:
    return (b"\5" + struct.pack("<11f", view["tapSpeed"], view["touchSpeed"], *(volume[k] for k in VOLUMES))
            + _text(json.dumps(view)))


REQUEST_NAMES = {1: "files", 2: "chart", 3: "play request", 4: "pause request", 5: "settings"}


class Viewer:
    """Synchronous client for one MajdataViewX process."""

    def __init__(self, port: int, *, process: subprocess.Popen | None = None, log: Path | None = None):
        self.process = process
        self.log = log
        self._buffer = b""
        self._socket = socket.create_connection(("127.0.0.1", port), timeout=10)
        key = base64.b64encode(os.urandom(16)).decode()
        self._socket.sendall(
            f"GET /majdata HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        while b"\r\n\r\n" not in self._buffer:
            self._receive()
        header, self._buffer = self._buffer.split(b"\r\n\r\n", 1)
        if b" 101 " not in header.split(b"\r\n")[0]:
            self._socket.close()
            raise ConnectionError(f"port {port} is not a MajdataViewX server")
        self._send(HANDSHAKE)

    def _receive(self):
        data = self._socket.recv(65536)
        if not data:
            raise ConnectionError("the viewer closed the connection")
        self._buffer += data

    def _take(self, size: int) -> bytes:
        while len(self._buffer) < size:
            self._receive()
        data, self._buffer = self._buffer[:size], self._buffer[size:]
        return data

    def _send(self, data: bytes, opcode: int = 2):
        size = len(data)
        if size < 126:
            header = struct.pack(">BB", 0x80 | opcode, 0x80 | size)
        elif size < 65536:
            header = struct.pack(">BBH", 0x80 | opcode, 0xFE, size)
        else:
            header = struct.pack(">BBQ", 0x80 | opcode, 0xFF, size)
        mask = os.urandom(4)
        self._socket.sendall(header + mask + bytes(byte ^ mask[i & 3] for i, byte in enumerate(data)))

    def request(self, packet: bytes, timeout: float = 20) -> bytes:
        """Send a packet and return its reply; a refusal is an error."""
        try:
            self._socket.settimeout(timeout)
            self._send(packet)
            while True:
                kind, size = self._take(2)
                if size == 126:
                    size, = struct.unpack(">H", self._take(2))
                elif size == 127:
                    size, = struct.unpack(">Q", self._take(8))
                data = self._take(size)
                if kind & 15 == 8:
                    raise ConnectionError("the viewer closed the connection")
                if kind & 15 == 9:
                    self._send(data, 10)
                elif data[:1] == packet[:1]:
                    break
        except OSError as exc:
            self.fail(f"lost the connection to the viewer ({exc or type(exc).__name__})")
        if packet[0] in REQUEST_NAMES and not data[1]:
            self.fail(f"the viewer refused the {REQUEST_NAMES[packet[0]]}")
        return data

    def load(self, song: Song):
        self.request(files_packet(song.track, song.jacket, song.movie), 60)
        self.request(simai_packet(song.first, song.title, song.artist, song.designer, song.level,
                                  song.diff - 1, song.body), 60)

    def state(self) -> tuple[float, bool]:
        """Position in audio seconds and whether it is playing."""
        return struct.unpack("<d?", self.request(STATE)[1:10])

    def fail(self, message: str):
        tail = ""
        if self.log is not None and self.log.is_file():
            lines = self.log.read_text(encoding="utf-8", errors="replace").splitlines()[-20:]
            tail = "\n--- end of the viewer log\n" + "\n".join(lines)
        raise RenderError(message + tail)

    def close(self):
        with suppress(OSError):
            self._send(struct.pack(">H", 1000), 8)
        self._socket.close()


def connect(port: int, process: subprocess.Popen, log: Path | None = None) -> Viewer:
    """Wait until a viewer that was just started accepts a connection."""
    for _ in range(40):
        time.sleep(1)
        with suppress(OSError):
            return Viewer(port, process=process, log=log)
        if process.poll() is not None:
            break
    raise RenderError("MajdataViewX did not start"
                      + (f"; its log is {log}" if log is not None and log.is_file() else ""))


# --- running the copy

@contextmanager
def single_export():
    """One export at a time: a second one would empty the folders of the first."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    mutex = kernel.CreateMutexW(None, False, "maimai-charting-majdata")
    exists = ctypes.get_last_error() == 183
    try:
        if exists:
            raise RenderError("another export is running; wait for it to finish")
        yield
    finally:
        kernel.CloseHandle(mutex)


def _kill_with_parent(process: subprocess.Popen):
    """Put the process in a job. Its handle stays open, so Windows ends the job when this process ends."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    job = kernel.CreateJobObjectW(None, None)
    limits = ctypes.create_string_buffer(144)  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION on x64
    struct.pack_into("<I", limits, 16, 0x2000)  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not kernel.SetInformationJobObject(job, 9, limits, len(limits)) \
            or not kernel.AssignProcessToJobObject(job, int(process._handle)):
        raise ctypes.WinError(ctypes.get_last_error())


def _set_window_size(pid: int, width: int, height: int):
    user = ctypes.WinDLL("user32")
    user.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
    user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user.EnumWindows.argtypes = [callback, wintypes.LPARAM]
    user.IsWindowVisible.argtypes = [wintypes.HWND]
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.GetWindowRect.argtypes = user.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, *[ctypes.c_int] * 4, wintypes.UINT]
    windows = []

    @callback
    def collect(window, _):
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(window, ctypes.byref(owner))
        if owner.value == pid and user.IsWindowVisible(window):
            windows.append(window)
        return True

    user.EnumWindows(collect, 0)
    if not windows:
        raise RenderError("the viewer has no window")

    def size(measure):
        rect = wintypes.RECT()
        measure(windows[0], ctypes.byref(rect))
        return rect.right - rect.left, rect.bottom - rect.top

    outer, inner = size(user.GetWindowRect), size(user.GetClientRect)
    user.SetWindowPos(windows[0], None, 0, 0, width + outer[0] - inner[0], height + outer[1] - inner[1], 0x0014)
    time.sleep(1.5)
    actual = size(user.GetClientRect)
    if actual != (width, height):
        raise RenderError(f"the viewer window could not be set to {width}x{height} (got {actual[0]}x{actual[1]}); "
                          "the screen must be at least that large")


@contextmanager
def running_viewer(copy: Path, settings: tuple[dict, dict], quality: int):
    with suppress(OSError):
        socket.create_connection(("127.0.0.1", COPY_PORT), timeout=1).close()
        raise RenderError(f"port {COPY_PORT} is in use by another program")
    view, volume = settings
    log = copy / "player.log"
    log.unlink(missing_ok=True)
    process = subprocess.Popen(
        [str(copy / "current" / "MajdataViewX.exe"), "-screen-fullscreen", "0", "-screen-width", "1920",
         "-screen-height", "1080", "-popupwindow", "-logFile", str(log)], cwd=copy / "current")
    viewer = None
    try:
        _kill_with_parent(process)
        viewer = connect(COPY_PORT, process, log)
        viewer.request(options_packet(
            view | {"outputFps": FPS, "autoMode": 0, "exportQuality": quality}, volume))
        _set_window_size(process.pid, 1920, 1080)
        yield viewer
    finally:
        if viewer is not None:
            viewer.close()
        process.terminate()
        process.wait(15)


def record(viewer: Viewer, song: Song, copy: Path, start: float, stop: float | None) -> Path:
    """Record from `start` to `stop` audio seconds, or to the end. Video second 0 is `start - INTRO`."""
    folder = _empty(copy / "Record")
    viewer.load(song)
    time.sleep(4 if song.movie else 1)
    print("recording; do not minimize or close the viewer window", flush=True)
    viewer.request(play_packet(start, 1.0, True, True), 60)
    started = paused = False
    progress, changed = None, time.monotonic()
    while True:
        time.sleep(0.5 if stop is None or paused else 0.05)
        if viewer.process.poll() is not None:
            viewer.fail("the viewer closed during the recording")
        position, playing = viewer.state()
        if stop is not None and playing and not paused:
            # The first position can still be that of the previous playback.
            started = started or position < stop
            if started and position >= stop:
                viewer.request(PAUSE, 120)
                paused = True
        sizes = {p.name: p.stat().st_size for p in folder.glob("*.mp4")}
        if not playing and len(sizes) == 1 and not next(iter(sizes)).endswith(".video.mp4"):
            break
        if (position, sizes) != progress:
            progress, changed = (position, sizes), time.monotonic()
        elif time.monotonic() - changed > 60:
            viewer.fail("the recording stopped moving")
    report = re.search(rf"Recorded (\d+) frames at {FPS} fps; (\d+) frame periods .*? and (\d+) renders",
                       viewer.log.read_text(encoding="utf-8", errors="replace"))
    if report is None:
        print("majdata: the viewer log has no frame count, so dropped frames are unknown", file=sys.stderr)
    else:
        frames, gaps, busy = map(int, report.groups())
        if gaps or busy:
            raise RenderError(f"{gaps + busy} frames were dropped, so the notes would drift from the music; "
                              "close other programs and run it again")
        print(f"recorded {frames} frames, 0 dropped", flush=True)
    return folder / next(iter(sizes))


# --- ffmpeg

def ffmpeg_path() -> str:
    try:
        import imageio_ffmpeg
    except ModuleNotFoundError:
        raise ValueError("imageio-ffmpeg is required: follow Setup in references/majdata.md") from None
    return imageio_ffmpeg.get_ffmpeg_exe()


def run_ffmpeg(work: Path, *args):
    """Run in the work folder, so that filters can name files without escaping a Windows path."""
    result = subprocess.run([ffmpeg_path(), "-hide_banner", "-nostdin", "-v", "error", "-y", *map(str, args)],
                            cwd=work, capture_output=True)
    if result.returncode:
        raise RenderError("ffmpeg failed: " + result.stderr.decode("utf-8", "replace").strip()[-2000:])


def probe(file: Path) -> tuple[int, int, float]:
    """Decode the whole file, then return width, height and seconds."""
    check = subprocess.run([ffmpeg_path(), "-nostdin", "-v", "error", "-i", str(file), "-f", "null", "-"],
                           capture_output=True)
    if check.returncode or check.stderr.strip():
        raise RenderError("the video has errors: " + check.stderr.decode("utf-8", "replace").strip()[-1000:])
    info = subprocess.run([ffmpeg_path(), "-nostdin", "-hide_banner", "-i", str(file)],
                          capture_output=True).stderr.decode("utf-8", "replace")
    size = re.search(r"Video: .*?\b(\d{2,5})x(\d{2,5})\b", info)
    duration = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info)
    if size is None or duration is None or "Audio:" not in info:
        raise RenderError("the video has no picture or no sound")
    hours, minutes, seconds = duration.groups()
    return int(size[1]), int(size[2]), int(hours) * 3600 + int(minutes) * 60 + float(seconds)


# --- text and panels as ASS subtitles

def ass_time(frame: int) -> str:
    """Half a frame before `frame`, so that rounding to centiseconds cannot reach another frame."""
    cs = max(0, round((frame - 0.5) * 100 / FPS))
    return f"{cs // 360000}:{cs // 6000 % 60:02}:{cs // 100 % 60:02}.{cs % 100:02}"


def counter_frame(second: float) -> int:
    """First output frame that shows a note counted at this output time (the picture is a frame late)."""
    return math.ceil(second * FPS - 1e-6) + 1


def ass_text(value: str) -> str:
    value = " ".join(value.split()).replace("\\", "\\\u2060")
    return value.replace("{", "\\{").replace("}", "\\}")


def text_width(value: str, size: int, bold: bool = False) -> float:
    """Cautious estimate of the width in the fonts used here."""
    large, small = (0.78, 0.64) if bold else (0.68, 0.52)
    units = sum(1.0 if unicodedata.east_asian_width(c) in "WF" else large if c.isupper() or c.isdigit() else small
                for c in value)
    return units * size * 0.76


def fit(value: str, size: int, width: int, bold: bool = False) -> tuple[str, int]:
    """Shrink the text to the width; below size 28 cut it instead."""
    value = " ".join(value.split())
    if value:
        size = max(28, min(size, int(width / text_width(value, 1, bold))))
    if text_width(value, size, bold) > width:
        while text_width(value + "…", size, bold) > width:
            value = value[:-1]
        value = value.rstrip() + "…"
    return value, size


def ass_color(color: str) -> str:
    return f"&H{color[5:7]}{color[3:5]}{color[1:3]}&"


def ass_line(x: float, y: float, size: int, text: str, *, align: int = 7, color: str = "#FFFFFF",
             bold: bool = False, start: str = "0:00:00.00", end: str = "9:59:59.99") -> str:
    """One positioned text. `text` is ASS, so pass outside text through ass_text."""
    return (f"Dialogue: 1,{start},{end},{'Bold' if bold else 'Text'},,0,0,0,,"
            f"{{\\an{align}\\pos({x:g},{y:g})\\fs{size}\\1c{ass_color(color)}}}{text}")


def ass_panel(x0: int, y0: int, x1: int, y1: int, radius: int, color: str, *,
              alpha: int = 0, border: str | None = None) -> str:
    near, far = radius * (1 - 0.5523), radius
    path = (f"m {x0 + far} {y0} l {x1 - far} {y0} b {x1 - near:.1f} {y0} {x1} {y0 + near:.1f} {x1} {y0 + far} "
            f"l {x1} {y1 - far} b {x1} {y1 - near:.1f} {x1 - near:.1f} {y1} {x1 - far} {y1} "
            f"l {x0 + far} {y1} b {x0 + near:.1f} {y1} {x0} {y1 - near:.1f} {x0} {y1 - far} "
            f"l {x0} {y0 + far} b {x0} {y0 + near:.1f} {x0 + near:.1f} {y0} {x0 + far} {y0}")
    edge = f"\\bord3\\3c{ass_color(border)}" if border else ""
    return (f"Dialogue: 0,0:00:00.00,9:59:59.99,Text,,0,0,0,,"
            f"{{\\an7\\pos(0,0)\\1c{ass_color(color)}\\1a&H{alpha:02X}&{edge}\\p1}}{path}")


def write_ass(file: Path, lines: list[str], width: int, height: int, *, outline: int = 0):
    style = f"&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,{outline},0,7,0,0,0,1"
    file.write_text("\n".join([
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {width}", f"PlayResY: {height}", "WrapStyle: 2",
        "ScaledBorderAndShadow: yes", "YCbCr Matrix: None",  # Without it white turns grey.
        "", "[V4+ Styles]",
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,"
        "StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding",
        f"Style: Text,Segoe UI Semibold,40,{style}", f"Style: Bold,Segoe UI Black,40,{style}", "", "[Events]",
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text", *lines, ""]), encoding="utf-8")


# --- the 9:16 video

def rounded_mask(size: int, radius: int, inset: int = 0) -> bytes:
    """Anti-aliased rounded square as a PGM image; it is a circle when the radius is half its side."""
    import numpy as np

    offset = np.maximum(np.abs(np.arange(size) + 0.5 - size / 2) - (size / 2 - inset - radius), 0)
    distance = np.hypot(offset[:, None], offset[None, :]) - radius
    pixels = np.clip((0.5 - distance) * 255, 0, 255).round().astype(np.uint8)
    return f"P5 {size} {size} 255\n".encode() + pixels.tobytes()


COLUMNS = [40 + 1000 * (2 * i + 1) / 12 for i in range(6)]


def static_lines(song: Song, events: list[tuple[float, str]]) -> list[str]:
    name, accent = DIFFICULTIES[song.diff]
    left, room = (290, 750) if song.jacket else (40, 1000)
    side = left + 380  # Right of the difficulty pill.
    lines = [ass_panel(36, 92, 264, 320, 24, accent)] if song.jacket else []

    def fitted(x, y, base, width, value, *, bold=False, **options):
        value, size = fit(value, base, width, bold)
        lines.append(ass_line(x, y, size, ass_text(value), bold=bold, **options))

    fitted(left, 90, 88, room, song.title, bold=True)
    fitted(left, 182, 44, room, song.artist, color="#D6E8DE")
    ink = "#4A2070" if song.diff == 6 else "#FFFFFF"
    lines.append(ass_panel(left, 240, left + 360, 300, 16, accent))
    fitted(left + 20, 270, 46, 210, name, align=4, color=ink, bold=True)
    fitted(left + 340, 270, 52, 110, song.level, align=6, color=ink, bold=True)
    tempos = [float(bpm) for _, bpm in song.chart.tempo_changes]
    low, high = (f"{f(tempos):g}" for f in (min, max))
    fitted(side, 255, 34, 1040 - side, f"BPM {low}" if low == high else f"BPM {low}-{high}", align=4)
    if song.designer:
        fitted(side, 288, 34, 1040 - side, f"Chart: {song.designer}", align=4)

    for box in ((40, 336, 660, 476), (680, 336, 1040, 476), (40, 1600, 1040, 1740)):
        lines.append(ass_panel(*box, 24, "#000000", alpha=0x59, border=accent))
    lines.append(ass_line(64, 344, 36, "ACHIEVEMENT", color="#FFC020", bold=True))
    lines.append(ass_line(704, 344, 36, "COMBO", color="#FF5050", bold=True))
    total = Counter(kind for _, kind in events)
    for x, kind in zip(COLUMNS, (*SCORE_KINDS, "total")):
        lines.append(ass_line(x, 1610, 30, kind.upper(), align=8))
        lines.append(ass_line(x, 1734, 30, f"/ {len(events) if kind == 'total' else total[kind]}",
                              align=2, color="#B8B8C4"))
    lines.append(ass_line(540, 1752, 26, "Rendered with MajdataViewX · AUTOPLAY", align=8, color="#B9C3BE"))
    return lines


def live_lines(events: list[tuple[float, str]], shift: float) -> list[str]:
    """The counters. `shift` turns chart seconds into output seconds."""
    steps = {0: 0}  # Output frame -> notes counted from then on.
    for count, (second, _) in enumerate(events, 1):
        steps[max(0, counter_frame(second + shift))] = count
    texts = []
    for frame, count in sorted(steps.items()):
        achievement, done = score_at(events, count)
        whole, decimals = f"{achievement:.4f}".split(".")
        texts.append((ass_time(frame), [f"{whole}{{\\fs66}}.{decimals}{{\\fs52}} %", str(count),
                                        *(str(done[kind]) for kind in SCORE_KINDS), str(count)]))
    places = [(64, 474, 100, 1), (704, 474, 100, 1), *((x, 1672, 52, 5) for x in COLUMNS)]
    lines = []
    for i, (x, y, size, align) in enumerate(places):
        spans = [(start, values[i]) for start, values in texts]
        spans = [span for j, span in enumerate(spans) if j == 0 or span[1] != spans[j - 1][1]]
        ends = [start for start, _ in spans[1:]] + ["9:59:59.99"]
        lines += [ass_line(x, y, size, value, align=align, bold=True, start=start, end=end)
                  for (start, value), end in zip(spans, ends)]
    return lines


def compose_vertical(song: Song, master: Path, work: Path, out: Path, start: float, cut: tuple | None):
    events = score_events(song.chart)
    (work / "circle.pgm").write_bytes(rounded_mask(1080, 538, inset=2))
    write_ass(work / "static.ass", static_lines(song, events), 1080, 1920)
    trim = cut[0] if cut else 0.0
    write_ass(work / "live.ass", live_lines(events, INTRO - trim + song.first - start), 1080, 1920)
    if song.jacket:
        (work / "corner.pgm").write_bytes(rounded_mask(220, 20))
        run_ffmpeg(
            work, "-i", song.jacket, "-i", "corner.pgm", "-filter_complex",
            "[0:v]format=rgb24,split[a][b];"
            "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,gblur=sigma=45,"
            "eq=saturation=1.8,format=gbrp,colorchannelmixer=rr=0.34:gg=0.34:bb=0.34,ass=static.ass[page];"
            "[b]scale=220:220:force_original_aspect_ratio=increase:flags=lanczos,crop=220:220,format=rgba[jacket];"
            "[1:v]format=gray[corner];[jacket][corner]alphamerge[card];"
            "[page][card]overlay=40:96:format=gbrp,format=rgb24[o]",
            "-map", "[o]", "-frames:v", 1, "base.png")
    else:
        run_ffmpeg(work, "-f", "lavfi", "-i", "color=0x141020:s=1080x1920,format=gbrp",
                   "-vf", "ass=static.ass,format=rgb24", "-frames:v", 1, "base.png")
    # The mask is a single frame: a looped one would outlive the recording and never end.
    run_ffmpeg(
        work, *_cut(cut), "-i", master, "-framerate", FPS, "-loop", 1, "-i", "base.png",
        "-i", "circle.pgm", "-filter_complex",
        "[0:v]crop=1080:1080:420:0,format=yuva420p[c];[2:v]format=gray[m];[c][m]alphamerge[p];"
        "[1:v]scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[b];"
        "[b][p]overlay=0:500:shortest=1,ass=live.ass,format=yuv420p[o]",
        "-map", "[o]", "-map", "0:a", *X264, *_audio(cut), out)


def _cut(cut: tuple | None) -> tuple:
    return ("-ss", f"{cut[0]:.6f}", "-t", f"{cut[1]:.6f}") if cut else ()


def _audio(cut: tuple | None) -> tuple:
    # The sound of a whole recording is up to a second longer than its picture.
    return ("-c:a", "aac", "-b:a", "192k") if cut else ("-c:a", "copy", "-shortest")


# --- commands

def safe_name(title: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", title)[:100].strip().rstrip(". ") or "chart"


def unused_path(folder: Path, stem: str) -> Path:
    path, number = folder / f"{stem}.mp4", 2
    while path.exists():
        path, number = folder / f"{stem} ({number}).mp4", number + 1
    return path


def contact_sheet(video: Path, seconds: float, columns: int) -> Path:
    PICTURE_DIR.mkdir(exist_ok=True)
    sheet = PICTURE_DIR / f"{video.stem}.png"
    moments = (min(2.5, seconds / 10), seconds / 3, seconds * 2 / 3, max(0, seconds - 1))
    inputs = [arg for moment in moments for arg in ("-ss", f"{moment:.3f}", "-i", video)]
    first = "".join(f"[{i}:v]trim=end_frame=1[f{i}];" for i in range(4))
    run_ffmpeg(PICTURE_DIR, *inputs, "-filter_complex",
               f"{first}[f0][f1][f2][f3]concat=n=4,scale=-2:720,tile={columns}x{4 // columns}[o]",
               "-map", "[o]", "-frames:v", 1, sheet)
    return sheet


def _render(args, song: Song, start: float, stop: float | None, best: bool):
    """Record with the private copy. Returns the recording and an empty work folder."""
    root = find_majdata(args.majdata, song.file)
    view, volume = load_settings(root)
    copy = prepare_viewer(root)
    with running_viewer(copy, (view, volume), 3 if best else view["exportQuality"]) as viewer:
        master = record(viewer, song, copy, start, stop)
    return master, _empty(copy / "work")


def _clip_start(song: Song, measures: range) -> float:
    return max(0.0, song.first + song.seconds(measures[0]) - 2)


def export(args) -> int:
    song = load_song(args.file, args.diff, strict=True)
    ffmpeg_path()
    start, stop, cut, suffix = 0.0, None, None, ""
    if args.measures is not None:
        song.require_measures(args.measures)
        start = _clip_start(song, args.measures)
        stop = song.first + song.seconds(args.measures[-1] + 1) + 1
        cut = (INTRO, stop - start)
        suffix = "_m" + "-".join(str(m) for m in dict.fromkeys((args.measures[0], args.measures[-1])))
    folder = (args.out or song.file.parent).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    formats = ("wide", "vertical") if args.format == "both" else (args.format,)
    with single_export():
        master, work = _render(args, song, start, stop, "vertical" in formats)
        for shape in formats:
            print(f"encoding the {shape} video", flush=True)
            draft = work / f"{shape}.mp4"
            if shape == "vertical":
                compose_vertical(song, master, work, draft, start, cut)
            else:
                video = X264 if cut else ("-c:v", "copy", "-movflags", "+faststart")
                run_ffmpeg(work, *_cut(cut), "-i", master, *video, *_audio(cut), draft)
            width, height, seconds = probe(draft)
            target = unused_path(folder, safe_name(song.title) + suffix + ("_vertical" if shape == "vertical" else ""))
            shutil.move(draft, target)
            print(f"video: {target} ({width} x {height}, {int(seconds // 60)}:{int(seconds % 60):02}, "
                  f"{target.stat().st_size / 1e6:.0f} MB)")
            print(f"look at this before you report: {contact_sheet(target, seconds, 4 if shape == 'vertical' else 2)}",
                  flush=True)
        _empty(work)
        master.unlink()
    return 0


def shot(args) -> int:
    song = load_song(args.file, args.diff, strict=True)
    ffmpeg_path()
    if len(args.measures) > MAX_SHOT_MEASURES:
        raise ValueError(f"shot takes at most {MAX_SHOT_MEASURES} measures at a time")
    song.require_measures(args.measures)
    start = _clip_start(song, args.measures)
    beats = [Fraction(4 * (args.measures[0] - 1)) + i * args.step for i in range(int(4 * len(args.measures) / args.step))]
    # One frame early, so that the notes sit on the ring just before they are hit.
    frames = [round((INTRO + song.clock.seconds(beat) + song.first - start) * FPS) - 1 for beat in beats]
    folder = (args.out or PICTURE_DIR).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    with single_export():
        master, work = _render(args, song, start, song.first + song.seconds(args.measures[-1] + 1) + 0.2, True)
        for i in range(0, len(frames), SHEET_TILES):
            tiles = list(zip(beats[i:i + SHEET_TILES], frames[i:i + SHEET_TILES]))
            write_ass(work / "labels.ass", [
                ass_line(8, 2, 34, simai._measure_beat(beat), bold=True, start=ass_time(frame), end=ass_time(frame + 1))
                for beat, frame in tiles], 480, 480, outline=3)
            first, last = (int(beat // 4) + 1 for beat in (tiles[0][0], tiles[-1][0]))
            sheet = folder / f"{safe_name(song.title)}-m{first:03}-{last:03}.png"
            chosen = "+".join(f"eq(n,{frame})" for _, frame in tiles)
            run_ffmpeg(work, "-i", master, "-an", "-vf",
                       f"select='{chosen}',crop=1080:1080:420:0,scale=480:480:flags=lanczos,ass=labels.ass,"
                       f"tile=4x{math.ceil(len(tiles) / 4)}", "-fps_mode", "passthrough", "-frames:v", 1, sheet)
            print(f"picture: {sheet}")
        _empty(work)
        master.unlink()
    return 0


def play(args) -> int:
    if args.stop:
        try:
            viewer = Viewer(USER_PORT)
        except OSError:
            raise ValueError("no Majdata viewer is open") from None
        viewer.request(PAUSE, 120)
        viewer.close()
        print("stopped")
        return 0
    song = load_song(args.file, args.diff, strict=False)
    song.require_measures(range(args.start, args.start + 1))
    try:
        viewer = Viewer(USER_PORT)
    except ConnectionRefusedError:
        root = find_majdata(args.majdata, song.file)
        process = subprocess.Popen(
            [str(root / "current" / "MajdataViewX.exe")], cwd=root / "current", close_fds=True,
            creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
        viewer = connect(USER_PORT, process)
        viewer.request(options_packet(*load_settings(root)))
    try:
        viewer.load(song)
        viewer.request(play_packet(max(0.0, song.first + song.seconds(args.start) - 1), args.speed, False, False), 60)
    finally:
        viewer.close()
    print(f"playing measure {args.start} in MajdataViewX")
    print("The editor still thinks its own chart is loaded: reopen the chart there before you press Play.")
    return 0


def _positive(kind):
    def parse(text: str):
        value = kind(text)
        if not (value > 0 and math.isfinite(value)):
            raise argparse.ArgumentTypeError("must be greater than 0")
        return value
    parse.__name__ = kind.__name__
    return parse


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("export", "shot", "play"):
        p = commands.add_parser(command)
        optional = {"nargs": "?"} if command == "play" else {}
        p.add_argument("file", type=Path, **optional)
        p.add_argument("--diff", type=int, choices=range(1, 8), required=command != "play")
        p.add_argument("--majdata", type=Path, metavar="DIR", help="MajdataEdit-NeoX folder, if it is not found")
        if command == "play":
            p.add_argument("--from", dest="start", type=_positive(int), default=1, metavar="MEASURE")
            p.add_argument("--speed", type=_positive(float), default=1.0)
            p.add_argument("--stop", action="store_true", help="stop the viewer that is open")
        else:
            p.add_argument("--measures", type=simai._measure_range, required=command == "shot", metavar="A-B")
            p.add_argument("--out", type=Path, metavar="DIR")
        if command == "export":
            p.add_argument("--format", choices=("vertical", "wide", "both"), required=True)
        if command == "shot":
            p.add_argument("--step", type=Fraction, choices=(Fraction(1), Fraction(1, 2)), default=Fraction(1),
                           help="beats between pictures: 1 or 1/2")
    args = parser.parse_args(argv)
    if args.command == "play" and not args.stop and (args.file is None or args.diff is None):
        parser.error("play needs FILE and --diff, or --stop")
    try:
        if sys.platform != "win32":
            raise ValueError("majdata.py needs Windows")
        return {"export": export, "shot": shot, "play": play}[args.command](args)
    except RenderError as exc:
        print(f"majdata: {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"majdata: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
