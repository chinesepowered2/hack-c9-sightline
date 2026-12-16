"""Tests for the streaming zstd JSONL envelope reader."""

from __future__ import annotations

import json
from pathlib import Path

import zstandard

from sightline.reader import stream_envelopes


def test_stream_envelopes_preserves_order(tmp_path: Path) -> None:
    feed_path = tmp_path / "synthetic.jsonl.zst"
    expected = [
        {"id": "env-1", "sequenceNumber": 1, "occurredAt": "2026-01-01T00:00:01Z", "events": []},
        {"id": "env-2", "sequenceNumber": 2, "occurredAt": "2026-01-01T00:00:02Z", "events": []},
        {"id": "env-3", "sequenceNumber": 3, "occurredAt": "2026-01-01T00:00:03Z", "events": []},
    ]
    with zstandard.open(feed_path, mode="wt", encoding="utf-8") as handle:
        for env in expected:
            handle.write(json.dumps(env) + "\n")

    actual = list(stream_envelopes(feed_path))
    assert [e["sequenceNumber"] for e in actual] == [1, 2, 3]
    assert actual == expected
