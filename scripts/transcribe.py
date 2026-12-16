#!/usr/bin/env python3
"""Transcribe narration audio with ElevenLabs Scribe for caption timing and verification.

Reads ELEVENLABS_API_KEY from the environment (or .env at the repo root). Never
prints the key. Usage:

    python3 scripts/transcribe.py demo/audio/scene-1.mp3 [more.mp3 ...] -o timings.json

Writes word-level timings ({word, start, end}) per input file to the output JSON.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API_URL = "https://api.elevenlabs.io/v1/speech-to-text"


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


def transcribe(key: str, audio: Path) -> dict[str, object]:
    boundary = uuid.uuid4().hex
    ctype = mimetypes.guess_type(audio.name)[0] or "application/octet-stream"
    parts: list[bytes] = []

    def field(name: str, value: str) -> None:
        parts.append(
            (
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n"
            ).encode()
        )

    field("model_id", "scribe_v1")
    field("timestamps_granularity", "word")
    parts.append(
        (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
            f"filename=\"{audio.name}\"\r\nContent-Type: {ctype}\r\n\r\n"
        ).encode()
    )
    parts.append(audio.read_bytes())
    parts.append(f"\r\n--{boundary}--\r\n".encode())
    body = b"".join(parts)
    req = urllib.request.Request(
        API_URL,
        data=body,
        headers={
            "xi-api-key": key,
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        result: dict[str, object] = json.loads(resp.read().decode())
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("-o", "--out", type=Path, required=True)
    args = parser.parse_args()
    key = load_key()
    out: dict[str, object] = {}
    existing: dict[str, object] = {}
    if args.out.exists():
        parsed = json.loads(args.out.read_text())
        existing = parsed
    out.update(existing)
    for audio in args.files:
        result = transcribe(key, audio)
        words_raw = result.get("words", [])
        words: list[dict[str, object]] = []
        if isinstance(words_raw, list):
            for w in words_raw:
                if isinstance(w, dict) and w.get("type") == "word":
                    words.append(
                        {
                            "word": str(w.get("text", "")),
                            "start": float(str(w.get("start", 0))),
                            "end": float(str(w.get("end", 0))),
                        }
                    )
        out[audio.name] = {"text": result.get("text", ""), "words": words}
        print(f"{audio.name}: {len(words)} words")
    args.out.write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    main()