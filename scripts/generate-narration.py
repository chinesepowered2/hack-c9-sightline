#!/usr/bin/env python3
"""Generate demo narration with ElevenLabs (voice Jessica) from demo/script.md.

Reads ELEVENLABS_API_KEY from the environment (or .env at the repo root), writes
demo/audio/scene-N.mp3 plus demo/audio/durations.json. Never prints the key.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VOICE_ID = "cgSgspJ2msm6clMCkdW9"
MODEL_ID = "eleven_multilingual_v2"
API_URL = f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}"


def load_key() -> str:
    key = os.environ.get("ELEVENLABS_API_KEY", "")
    if not key:
        env_file = ROOT / ".env"
        if env_file.exists():
            for line in env_file.read_text().splitlines():
                if line.startswith("ELEVENLABS_API_KEY="):
                    key = line.split("=", 1)[1].strip().strip('"').strip("'")
    if not key:
        sys.exit("ELEVENLABS_API_KEY missing")
    return key


def scene_lines(script: Path) -> list[tuple[str, str]]:
    scenes: list[tuple[str, str]] = []
    for line in script.read_text().splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.split("|")]
        if len(cells) >= 6 and cells[1].isdigit():
            scenes.append((cells[1], cells[4]))
    return scenes


def synth(key: str, text: str, out: Path) -> None:
    payload = json.dumps(
        {
            "text": text,
            "model_id": MODEL_ID,
            "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
        }
    ).encode()
    req = urllib.request.Request(
        f"{API_URL}?output_format=mp3_44100_128",
        data=payload,
        headers={"xi-api-key": key, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        out.write_bytes(resp.read())


def duration_s(path: Path) -> float:
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return round(float(out.stdout.strip()), 3)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--script", type=Path, default=ROOT / "demo" / "script.md")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "demo" / "audio")
    parser.add_argument("--prefix", default="scene")
    args = parser.parse_args()
    key = load_key()
    audio_dir: Path = args.out_dir
    audio_dir.mkdir(parents=True, exist_ok=True)
    durations: dict[str, float] = {}
    for num, text in scene_lines(args.script):
        out = audio_dir / f"{args.prefix}-{num}.mp3"
        synth(key, text, out)
        durations[str(num)] = duration_s(out)
        print(f"{args.prefix} {num}: {durations[str(num)]:.1f}s, {len(text.split())} words")
    (audio_dir / "durations.json").write_text(json.dumps(durations, indent=2) + "\n")
    print(f"total narration: {sum(durations.values()):.1f}s")


if __name__ == "__main__":
    main()
