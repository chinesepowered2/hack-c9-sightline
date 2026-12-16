#!/usr/bin/env python3
"""Assemble demo/video.mp4 from captured scene footage and narration.

Inputs (all local, no network):
  demo/footage/scene-{1..6}.webm   page-only Playwright captures
  demo/footage/ide-pycharm.mp4     optional IDE insert (cropped, toolbar removed)
  demo/audio/scene-{1..7}.mp3      Jessica narration
  demo/audio/durations.json        measured narration lengths
  demo/audio/timings.json          word timings from scripts/transcribe.py
  demo/script.md                   shot table (slots) and narration text

Outputs: demo/video.mp4 (H.264+AAC, faststart, -16 LUFS, burned captions),
demo/captions.ass, demo/thumbnail.png, scratch under demo/footage/build/.

Caption wording comes from demo/script.md; timing comes from the scribe word
alignment. Alignment quality is printed and enforced (fail below 0.8 ratio).
"""

from __future__ import annotations

import difflib
import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "demo"
BUILD = DEMO / "footage" / "build"
W, H, FPS = 1920, 1080, 30

SLOTS: dict[str, float] = {
    "1": 17.0,
    "2": 32.0,
    "3": 31.0,
    "4": 25.0,
    "5": 23.0,
    "6": 24.0,
    "ide": 6.0,
    "7": 7.0,
}
LEAD = {"7": 1.6}
DEFAULT_LEAD = 0.6
IDE_SRC_START, IDE_SRC_END = 29.5, 34.9
IDE_CROP = "crop=1398:923:262:95"

UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
    "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
JOIN_PAIRS = {
    ("cloud", "nine"): "cloud9",
    ("sight", "line"): "sightline",
    ("fly", "quest"): "flyquest",
    ("game", "changers"): "gamechangers",
}


@dataclass
class Token:
    text: str
    display: list[str]
    idx: list[int]


def words_of(text: str) -> list[str]:
    text = text.replace("%", " percent ").replace("-", " ")
    parts = re.findall(r"[A-Za-z0-9]+(?:\.[0-9]+)?", text)
    return [p.lower() for p in parts]


def canon_number(raw: list[str]) -> str | None:
    vals: list[int] = []
    acc = 0
    seen = False
    i = 0
    frac_digits: list[str] | None = None
    while i < len(raw):
        w = raw[i]
        if w == "point" and seen and all(x in UNITS and UNITS[x] < 10 for x in raw[i + 1 :]) and i + 1 < len(raw):
            frac_digits = [str(UNITS[x]) for x in raw[i + 1 :]]
            break
        if w in UNITS:
            acc += UNITS[w]
            seen = True
        elif w in TENS:
            acc += TENS[w]
            seen = True
        elif w == "hundred" and seen:
            acc = (acc or 1) * 100
        elif w == "thousand" and seen:
            vals.append((acc or 1) * 1000)
            acc = 0
        elif re.fullmatch(r"\d+", w):
            acc += int(w)
            seen = True
        else:
            return None
        i += 1
    if not seen:
        return None
    vals.append(acc)
    if len(vals) == 2 and vals[0] in TENS.values() and 0 <= vals[1] < 100:
        whole = vals[0] * 100 + vals[1]
    else:
        whole = sum(vals)
    if frac_digits is not None:
        return f"{whole}." + "".join(frac_digits)
    return str(whole)


def normalize(raw: list[str]) -> list[Token]:
    out: list[Token] = []
    i = 0
    while i < len(raw):
        w = raw[i]
        pair = JOIN_PAIRS.get((w, raw[i + 1] if i + 1 < len(raw) else ""))
        if pair is not None:
            out.append(Token(pair, raw[i : i + 2], [i, i + 1]))
            i += 2
            continue
        if re.fullmatch(r"\d+(?:\.\d+)?", w):
            if "." in w:
                whole, frac = w.split(".", 1)
                canon = f"{int(whole)}." + frac
            else:
                canon = str(int(w))
            out.append(Token(canon, [raw[i]], [i]))
            i += 1
            continue
        if w in UNITS or w in TENS:
            j = i
            while j < len(raw) and (
                raw[j] in UNITS or raw[j] in TENS or raw[j] in ("hundred", "thousand", "point") or re.fullmatch(r"\d+", raw[j])
            ):
                j += 1
            while j > i + 1 and raw[j - 1] == "point":
                j -= 1
            canon = canon_number(raw[i:j])
            if canon is not None:
                out.append(Token(canon, raw[i:j], list(range(i, j))))
                i = j
                continue
        out.append(Token(w, [raw[i]], [i]))
        i += 1
    return out


def run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"command failed: {cmd[:4]}\n{proc.stderr[-3000:]}")


def probe_duration(path: Path) -> float:
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(proc.stdout.strip())


def script_rows() -> dict[str, str]:
    rows: dict[str, str] = {}
    for line in (DEMO / "script.md").read_text().splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.split("|")]
        if len(cells) >= 6 and cells[1].isdigit():
            rows[cells[1]] = cells[4]
    return rows


def scene_captions(
    scene: str, text: str, words: list[dict[str, object]], offset: float
) -> tuple[list[tuple[float, float, str]], float]:
    script_raw = words_of(text)
    scribe_raw = [str(w["word"]) for w in words]
    st = normalize(script_raw)
    flat: list[str] = []
    flat_entry: list[int] = []
    for ei, sw in enumerate(scribe_raw):
        for tok in words_of(sw):
            flat.append(tok)
            flat_entry.append(ei)
    wt = normalize(flat)

    def span_time(toks: list[int]) -> tuple[float, float]:
        entries = [flat_entry[x] for x in toks]
        return float(words[entries[0]]["start"]), float(words[entries[-1]]["end"])

    sm = difflib.SequenceMatcher(a=[t.text for t in st], b=[t.text for t in wt], autojunk=False)
    ratio = sm.ratio()
    starts: dict[int, float] = {}
    ends: dict[int, float] = {}
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                t0, t1 = span_time(wt[j1 + k].idx)
                for si in st[i1 + k].idx:
                    starts[si] = t0
                    ends[si] = t1
        elif tag == "replace" and j2 > j1 and i2 > i1:
            t0, _ = span_time(wt[j1].idx)
            _, t1 = span_time(wt[j2 - 1].idx)
            n = i2 - i1
            for k, si in enumerate(range(i1, i2)):
                starts[si] = t0 + (t1 - t0) * k / n
                ends[si] = t0 + (t1 - t0) * (k + 1) / n
    missing = [i for i in range(len(script_raw)) if i not in starts]
    for i in missing:
        prev = max((j for j in starts if j < i), default=None)
        nxt = min((j for j in starts if j > i), default=None)
        starts[i] = starts[prev] if prev is not None else (starts[nxt] if nxt is not None else 0.0)
        ends[i] = ends[nxt] if nxt is not None else (ends[prev] if prev is not None else starts[i])
    groups: list[list[int]] = []
    cur: list[int] = []
    cur_len = 0
    for i, w in enumerate(script_raw):
        add = len(w) + 1
        boundary = cur and (
            cur_len + add > 46
            or script_raw[i - 1].endswith((".", ",", ":", ";"))
        )
        if boundary:
            groups.append(cur)
            cur = []
            cur_len = 0
        cur.append(i)
        cur_len += add
    if cur:
        groups.append(cur)
    display_words = re.findall(r"\S+", text.replace("%", " percent").replace("-", " "))
    captions: list[tuple[float, float, str]] = []
    wi = 0
    for g in groups:
        n = len(g)
        chunk = display_words[wi : wi + n]
        wi += n
        cap_text = " ".join(chunk)
        cap_text = re.sub(r"\s+([.,:;!?])", r"\1", cap_text)
        t0 = offset + starts[g[0]] - 0.04
        t1 = offset + ends[g[-1]] + 0.22
        if captions and t0 < captions[-1][1] + 0.02:
            t0 = captions[-1][1] + 0.02
        captions.append((max(t0, offset), max(t1, t0 + 0.5), cap_text))
    print(f"  scene {scene}: alignment ratio {ratio:.3f}, {len(captions)} caption lines, gaps filled {len(missing)}")
    if ratio < 0.8:
        raise RuntimeError(f"scene {scene} scribe alignment too low ({ratio:.3f}); inspect timings")
    return captions, ratio


def ass_time(t: float) -> str:
    h = int(t // 3600)
    m = int(t % 3600 // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def build() -> None:
    BUILD.mkdir(parents=True, exist_ok=True)
    durations: dict[str, float] = json.loads((DEMO / "audio" / "durations.json").read_text())
    timings = json.loads((DEMO / "audio" / "timings.json").read_text())
    rows = script_rows()
    order = ["1", "2", "3", "4", "5", "6", "ide", "7"]
    captions: list[tuple[float, float, str]] = []
    offsets: dict[str, float] = {}
    t = 0.0
    for key in order:
        offsets[key] = t
        if key in rows:
            entry = timings[f"scene-{key}.mp3"]
            words = entry["words"]
            caps, _ = scene_captions(key, rows[key], words, t + LEAD.get(key, DEFAULT_LEAD))
            captions.extend(caps)
        t += SLOTS[key]
    total = t
    print(f"timeline: {total:.1f}s")

    seg_files: list[Path] = []
    audio_parts: list[Path] = []
    for key in order:
        slot = SLOTS[key]
        seg = BUILD / f"seg-{key}.mp4"
        seg_files.append(seg)
        if key in ("1", "2", "3", "4", "5", "6"):
            src = DEMO / "footage" / f"scene-{key}.webm"
            dur = probe_duration(src)
            factor = slot / dur
            vf = f"setpts=PTS*{factor:.6f},fps={FPS},scale={W}:{H},format=yuv420p"
            print(f"scene {key}: {dur:.2f}s -> {slot:.1f}s (x{factor:.3f})")
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf", vf, "-t", f"{slot}", "-an",
                 "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-g", "60", str(seg)])
        elif key == "ide":
            src = DEMO / "footage" / "ide-pycharm.mp4"
            factor = slot / (IDE_SRC_END - IDE_SRC_START)
            label = BUILD / "ide-label.txt"
            label.write_text("PyCharm inspection: no problems found")
            vf = (
                f"{IDE_CROP},setpts=PTS*{factor:.6f},fps={FPS},"
                f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=0x141418,"
                f"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:textfile={label}:"
                "fontsize=40:fontcolor=white:box=1:boxcolor=black@0.55:boxborderw=18:x=(w-text_w)/2:y=44,"
                "format=yuv420p"
            )
            run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{IDE_SRC_START}", "-to", f"{IDE_SRC_END}",
                 "-i", str(src), "-vf", vf, "-t", f"{slot}", "-an",
                 "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-g", "60", str(seg)])
        else:
            card = BUILD / "endcard.png"
            make_endcard(card)
            run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", str(card), "-t", f"{slot}",
                 "-vf", f"fps={FPS},format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                 "-g", "60", str(seg)])
        apart = BUILD / f"audio-{key}.wav"
        audio_parts.append(apart)
        if key in rows:
            lead = LEAD.get(key, DEFAULT_LEAD)
            audio_dur = durations[key] if key in durations else durations.get(f"scene-{key}", 0.0)
            if audio_dur + lead > slot:
                raise RuntimeError(f"scene {key} audio {audio_dur:.1f}s + lead exceeds slot {slot}s")
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(DEMO / "audio" / f"scene-{key}.mp3"),
                 "-af", f"adelay={int(lead * 1000)}:all=1,apad", "-t", f"{slot}",
                 "-ar", "48000", "-ac", "2", str(apart)])
        else:
            run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                 "anullsrc=r=48000:cl=stereo", "-t", f"{slot}", str(apart)])

    concat_list = BUILD / "segments.txt"
    concat_list.write_text("".join(f"file '{p.name}'\n" for p in seg_files))
    video_only = BUILD / "video-only.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_list),
         "-c", "copy", str(video_only)])

    audio_concat = BUILD / "audio.txt"
    audio_concat.write_text("".join(f"file '{p.name}'\n" for p in audio_parts))
    audio_full = BUILD / "audio-full.wav"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(audio_concat),
         "-c", "copy", str(audio_full)])

    ass = DEMO / "captions.ass"
    header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1920\nPlayResY: 1080\nWrapStyle: 2\n\n"
        "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, "
        "Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: Cap,DejaVu Sans,52,&H00FFFFFF,&H00FFFFFF,&H00101010,&H90000000,-1,0,0,0,100,100,0,0,1,3,0,2,60,60,46,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    lines = [header]
    for t0, t1, text in captions:
        safe = text.replace("{", "(").replace("}", ")")
        lines.append(f"Dialogue: 0,{ass_time(t0)},{ass_time(t1)},Cap,,0,0,0,,{safe}\n")
    ass.write_text("".join(lines))

    measure = subprocess.run(
        ["ffmpeg", "-loglevel", "info", "-i", str(audio_full), "-af",
         "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", measure.stderr, re.S)
    if m is None:
        raise RuntimeError("loudnorm measurement not found")
    stats = json.loads(m.group(0))
    print("loudnorm input:", {k: stats[k] for k in ("input_i", "input_tp", "input_lra")})
    norm = (
        f"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:offset={stats['target_offset']}:linear=true"
    )
    out = DEMO / "video.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video_only), "-i", str(audio_full),
         "-vf", f"ass={ass}", "-af", norm, "-c:v", "libx264", "-preset", "medium", "-crf", "19",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
         "-movflags", "+faststart", "-t", f"{total}", str(out)])
    print(f"wrote {out} ({probe_duration(out):.2f}s)")
    make_thumbnail()


def make_endcard(card: Path) -> None:
    title = BUILD / "card-title.txt"
    line1 = BUILD / "card-line1.txt"
    line2 = BUILD / "card-line2.txt"
    line3 = BUILD / "card-line3.txt"
    title.write_text("SIGHTLINE")
    line1.write_text("Built with JetBrains Junie, Air, PyCharm, WebStorm and Qodana")
    line2.write_text("Match data is provided by GRID. This project is not endorsed by Riot Games.")
    line3.write_text("Cloud9 x JetBrains hackathon, Category 1")
    font = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    reg = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    vf = (
        f"drawtext=fontfile={font}:textfile={title}:fontsize=150:fontcolor=0x7FE7D2:x=(w-text_w)/2:y=330,"
        f"drawtext=fontfile={reg}:textfile={line1}:fontsize=44:fontcolor=white:x=(w-text_w)/2:y=560,"
        f"drawtext=fontfile={reg}:textfile={line2}:fontsize=34:fontcolor=0xB8C4CC:x=(w-text_w)/2:y=650,"
        f"drawtext=fontfile={reg}:textfile={line3}:fontsize=34:fontcolor=0xB8C4CC:x=(w-text_w)/2:y=740"
    )
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c=0x101B22:s={W}x{H}:d=1",
         "-vf", vf, "-frames:v", "1", str(card)])


def make_thumbnail() -> None:
    frame = BUILD / "thumb-src.png"
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "7.5", "-i", str(DEMO / "footage" / "scene-2.webm"),
         "-frames:v", "1", str(frame)])
    title = BUILD / "thumb-title.txt"
    sub = BUILD / "thumb-sub.txt"
    title.write_text("SIGHTLINE")
    sub.write_text("GRID data to tactical scouting, in seconds")
    font = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    vf = (
        "scale=1280:720,"
        f"drawtext=fontfile={font}:textfile={title}:fontsize=110:fontcolor=white:box=1:boxcolor=0x0B141A@0.72:boxborderw=26:x=64:y=88,"
        f"drawtext=fontfile={font}:textfile={sub}:fontsize=40:fontcolor=0x7FE7D2:box=1:boxcolor=0x0B141A@0.72:boxborderw=16:x=64:y=246"
    )
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(frame), "-vf", vf, "-frames:v", "1",
         str(DEMO / "thumbnail.png")])
    print("wrote demo/thumbnail.png")


if __name__ == "__main__":
    if shutil.which("ffmpeg") is None:
        raise SystemExit("ffmpeg missing")
    build()