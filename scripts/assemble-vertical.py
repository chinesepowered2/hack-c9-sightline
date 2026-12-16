#!/usr/bin/env python3
"""Assemble demo/ai-workflow.mp4 (9:16, 45-60 s) from terminal takes and app footage.

Inputs: demo/footage/ai/term-{1..4}.mp4 (recorded terminal), demo/footage/ide-pycharm.mp4,
demo/footage/scene-{1,4,5}.webm, demo/audio/vertical/{v-N.mp3,durations.json,timings.json},
demo/ai-workflow-script.md. Reuses caption alignment from scripts/assemble-demo.py.
Output: demo/ai-workflow.mp4, demo/ai-workflow-captions.ass.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "demo"
BUILD = DEMO / "footage" / "vbuild"
W, H, FPS = 1080, 1920, 30
BG = "0x0B141A"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
TERM_CROP = "crop=1532:986:162:34"
IDE_CROP = "crop=1398:923:262:95"
LEAD = 0.5

_spec = importlib.util.spec_from_file_location("assemble_demo", Path(__file__).parent / "assemble-demo.py")
asm = importlib.util.module_from_spec(_spec)
sys.modules["assemble_demo"] = asm
_spec.loader.exec_module(asm)

run = asm.run
probe_duration = asm.probe_duration

SLOTS = {"1": 9.0, "2": 8.0, "3": 10.0, "4": 11.0, "5": 10.0}
TITLES = {
    "1": "Six Junie tasks, six commits",
    "2": "One commit per task, tests green",
    "3": "Quota wall, pinned fallback",
    "4": "IDE MCP and Qodana in the loop",
    "5": "The finished board",
}


def title_filter(key: str) -> str:
    p = BUILD / f"title-{key}.txt"
    p.write_text(TITLES[key])
    return (
        f"drawtext=fontfile={FONT}:textfile={p}:fontsize=52:fontcolor=0x7FE7D2:"
        "x=(w-text_w)/2:y=380"
    )


def term_segment(src: Path, ss: float, dur: float, out: Path, key: str, label: str | None = None) -> None:
    avail = probe_duration(src) - ss
    factor = dur / avail if avail < dur else 1.0
    chain = f"{TERM_CROP},setpts=PTS*{factor:.6f},scale=1080:-2"
    inner = BUILD / f"{out.stem}-inner.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ss}", "-t", f"{dur}", "-i", str(src),
         "-vf", f"{chain},fps={FPS},format=yuv420p", "-an", "-c:v", "libx264", "-preset", "medium",
         "-crf", "18", "-g", "60", str(inner)])
    ih = int(subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=height",
         "-of", "csv=p=0", str(inner)], capture_output=True, text=True, check=True).stdout.strip())
    y = 520
    vf = f"pad={W}:{H}:0:{y}:color={BG},{title_filter(key)}"
    if label is not None:
        lp = BUILD / f"label-{out.stem}.txt"
        lp.write_text(label)
        vf += (f",drawtext=fontfile={FONT}:textfile={lp}:fontsize=36:fontcolor=white:box=1:"
               "boxcolor=black@0.55:boxborderw=14:x=(w-text_w)/2:y=470")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(inner), "-vf", vf + ",format=yuv420p",
         "-t", f"{dur}", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-g", "60",
         str(out)])
    print(f"{out.name}: {dur:.1f}s term at y={y} h={ih}")


def ide_segment(out: Path, dur: float) -> None:
    inner = BUILD / "ide-inner.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "29.5", "-to", "34.9", "-i",
         str(DEMO / "footage" / "ide-pycharm.mp4"), "-vf",
         f"{IDE_CROP},scale=1080:-2,fps={FPS},format=yuv420p", "-an", "-c:v", "libx264",
         "-preset", "medium", "-crf", "18", "-g", "60", str(inner)])
    lp = BUILD / "ide-vlabel.txt"
    lp.write_text("PyCharm: no problems found")
    factor = dur / 5.4
    vf = (
        f"setpts=PTS*{factor:.6f},pad={W}:{H}:0:560:color={BG},{title_filter('4')},"
        f"drawtext=fontfile={FONT}:textfile={lp}:fontsize=36:fontcolor=white:box=1:"
        "boxcolor=black@0.55:boxborderw=14:x=(w-text_w)/2:y=505,format=yuv420p"
    )
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(inner), "-vf", vf, "-t", f"{dur}", "-an",
         "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-g", "60", str(out)])


def app_cut(scene: str, ss: float, dur: float, out: Path) -> None:
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ss}", "-t", f"{dur}", "-i",
         str(DEMO / "footage" / f"scene-{scene}.webm"), "-vf",
         f"crop=608:1080:656:0,scale={W}:1908,pad={W}:{H}:0:6:color={BG},fps={FPS},format=yuv420p",
         "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-g", "60", str(out)])


def script_rows(path: Path) -> dict[str, str]:
    rows: dict[str, str] = {}
    for line in path.read_text().splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.split("|")]
        if len(cells) >= 6 and cells[1].isdigit():
            rows[cells[1]] = cells[4]
    return rows


def build() -> None:
    BUILD.mkdir(parents=True, exist_ok=True)
    rows = script_rows(DEMO / "ai-workflow-script.md")
    timings = json.loads((DEMO / "audio" / "vertical" / "timings.json").read_text())
    durations = json.loads((DEMO / "audio" / "vertical" / "durations.json").read_text())
    for k in rows:
        if durations[k] + LEAD > SLOTS[k]:
            raise RuntimeError(f"v{k} audio exceeds slot")
    total = sum(SLOTS.values())
    print(f"vertical timeline: {total:.1f}s")

    segs: list[Path] = []
    parts: list[Path] = []
    captions: list[tuple[float, float, str]] = []
    t = 0.0
    for key in ("1", "2", "3", "4", "5"):
        slot = SLOTS[key]
        caps, _ = asm.scene_captions(key, rows[key], timings[f"v-{key}.mp3"]["words"], t + LEAD)
        captions.extend(caps)
        if key == "1":
            seg = BUILD / "v1.mp4"
            term_segment(DEMO / "footage" / "ai" / "term-1.mp4", 0.4, slot, seg, key)
            segs.append(seg)
        elif key == "2":
            a, b = BUILD / "v2a.mp4", BUILD / "v2b.mp4"
            term_segment(DEMO / "footage" / "ai" / "term-2.mp4", 0.6, 4.0, a, key)
            term_segment(DEMO / "footage" / "ai" / "term-2.mp4", 80.5, 4.0, b, key)
            lst = BUILD / "v2.txt"
            lst.write_text(f"file '{a.name}'\nfile '{b.name}'\n")
            seg = BUILD / "v2.mp4"
            run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                 "-c", "copy", str(seg)])
            segs.append(seg)
        elif key == "3":
            seg = BUILD / "v3.mp4"
            term_segment(DEMO / "footage" / "ai" / "term-3.mp4", 0.2, slot, seg, key)
            segs.append(seg)
        elif key == "4":
            a, b = BUILD / "v4a.mp4", BUILD / "v4b.mp4"
            term_segment(DEMO / "footage" / "ai" / "term-4.mp4", 0.2, 5.0, a, key)
            ide_segment(b, 6.0)
            lst = BUILD / "v4.txt"
            lst.write_text(f"file '{a.name}'\nfile '{b.name}'\n")
            seg = BUILD / "v4.mp4"
            run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                 "-c", "copy", str(seg)])
            segs.append(seg)
        else:
            cuts = []
            for i, (scene, ss) in enumerate((("1", 6.0), ("5", 9.5), ("4", 12.0))):
                c = BUILD / f"v5-{i}.mp4"
                app_cut(scene, ss, slot / 3, c)
                cuts.append(c)
            lst = BUILD / "v5.txt"
            lst.write_text("".join(f"file '{c.name}'\n" for c in cuts))
            seg = BUILD / "v5.mp4"
            run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                 "-c", "copy", str(seg)])
            segs.append(seg)
        apart = BUILD / f"audio-{key}.wav"
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(DEMO / "audio" / "vertical" / f"v-{key}.mp3"),
             "-af", f"adelay={int(LEAD * 1000)}:all=1,apad", "-t", f"{slot}", "-ar", "48000",
             "-ac", "2", str(apart)])
        parts.append(apart)
        t += slot

    vlist = BUILD / "segments.txt"
    vlist.write_text("".join(f"file '{p.name}'\n" for p in segs))
    video_only = BUILD / "video-only.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(vlist),
         "-c", "copy", str(video_only)])
    alist = BUILD / "audio.txt"
    alist.write_text("".join(f"file '{p.name}'\n" for p in parts))
    audio_full = BUILD / "audio-full.wav"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(alist),
         "-c", "copy", str(audio_full)])

    ass = DEMO / "ai-workflow-captions.ass"
    header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n\n"
        "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, "
        "Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: Cap,DejaVu Sans,54,&H00FFFFFF,&H00FFFFFF,&H00101010,&H90000000,-1,0,0,0,100,100,0,0,1,4,0,2,60,60,330,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    lines = [header]
    for t0, t1, text in captions:
        safe = text.replace("{", "(").replace("}", ")")
        lines.append(f"Dialogue: 0,{asm.ass_time(t0)},{asm.ass_time(t1)},Cap,,0,0,0,,{safe}\n")
    ass.write_text("".join(lines))

    import re
    measure = subprocess.run(
        ["ffmpeg", "-loglevel", "info", "-i", str(audio_full), "-af",
         "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", measure.stderr, re.S)
    if m is None:
        raise RuntimeError("loudnorm measurement missing")
    stats = json.loads(m.group(0))
    norm = (
        f"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:offset={stats['target_offset']}:linear=true"
    )
    out = DEMO / "ai-workflow.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video_only), "-i", str(audio_full),
         "-vf", f"ass={ass}", "-af", norm, "-c:v", "libx264", "-preset", "medium", "-crf", "20",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
         "-movflags", "+faststart", "-t", f"{total}", str(out)])
    print(f"wrote {out} ({probe_duration(out):.2f}s)")


if __name__ == "__main__":
    build()