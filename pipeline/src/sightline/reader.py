"""Streaming reader for zstd-compressed GRID JSON Lines feeds."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import zstandard


def stream_envelopes(path: Path) -> Iterator[dict[str, Any]]:
    """Stream JSON envelopes line by line from a .jsonl.zst file without full decompression."""
    with zstandard.open(path, mode="rt", encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if not stripped:
                continue
            envelope = json.loads(stripped)
            if isinstance(envelope, dict):
                yield envelope
