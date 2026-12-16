"""Supplement loading, quality-aware frame selection, and round timing helpers."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

import zstandard

from sightline.estimator import Vec3

RoundPhase = Literal["freeze", "pre", "post"]

LOW_RATE_FRAME_GAP_MS = 800


@dataclass(frozen=True)
class SupplementCast:
    """Normalized in-grid ability cast parsed from val-ability-supplements."""

    grid_event_id: str
    occurred_at: str | None
    player_id: str
    ability: str | None
    slot: str | None
    quality: str
    position: Vec3 | None
    view: Vec3 | None
    velocity: Vec3 | None
    frame_gap_ms: int | None


def is_low_rate_series(event_name: str, scheduled_start: str = "") -> bool:
    """Return True for VCT Americas 2025 series (1 Hz movement sampling)."""
    lowered = event_name.lower()
    if "vct americas" not in lowered:
        return False
    return "2025" in event_name or scheduled_start.startswith("2025")


def _parse_vec3(raw: Any) -> Vec3 | None:
    if not isinstance(raw, dict):
        return None
    x = raw.get("x")
    y = raw.get("y")
    z = raw.get("z")
    if isinstance(x, bool) or isinstance(y, bool) or isinstance(z, bool):
        return None
    if isinstance(x, (int, float)) and isinstance(y, (int, float)) and isinstance(z, (int, float)):
        return Vec3(float(x), float(y), float(z))
    return None


def _select_kinematics(record: dict[str, Any]) -> tuple[Vec3 | None, Vec3 | None, Vec3 | None]:
    quality = str(record.get("quality") or "")
    if quality == "missing_both":
        return None, None, None

    frame_before = record.get("frame_before")
    frame_after = record.get("frame_after")
    chosen: dict[str, Any] | None = None

    if quality == "gap_exceeded":
        before_dict = frame_before if isinstance(frame_before, dict) else None
        after_dict = frame_after if isinstance(frame_after, dict) else None
        if before_dict is not None and after_dict is not None:
            b_off = abs(float(before_dict.get("offset_ms", float("inf"))))
            a_off = abs(float(after_dict.get("offset_ms", float("inf"))))
            chosen = before_dict if b_off <= a_off else after_dict
        else:
            chosen = before_dict if before_dict is not None else after_dict
    else:
        interp = record.get("interpolated")
        if isinstance(interp, dict):
            chosen = interp
        elif isinstance(frame_before, dict):
            chosen = frame_before
        elif isinstance(frame_after, dict):
            chosen = frame_after

    if chosen is None:
        return None, None, None
    return (
        _parse_vec3(chosen.get("position")),
        _parse_vec3(chosen.get("view")),
        _parse_vec3(chosen.get("velocity")),
    )


def parse_supplement_record(record: dict[str, Any]) -> SupplementCast | None:
    """Parse one supplement JSON object into a SupplementCast if it is in_grid."""
    if not record.get("in_grid"):
        return None
    grid_event_id = record.get("grid_event_id")
    if not isinstance(grid_event_id, str) or not grid_event_id:
        return None

    frame_before = record.get("frame_before")
    frame_after = record.get("frame_after")
    frame_gap_ms: int | None = None
    if isinstance(frame_before, dict) and isinstance(frame_after, dict):
        b_off = frame_before.get("offset_ms")
        a_off = frame_after.get("offset_ms")
        if isinstance(b_off, (int, float)) and isinstance(a_off, (int, float)):
            frame_gap_ms = int(round(float(a_off) - float(b_off)))

    position, view, velocity = _select_kinematics(record)
    occurred_raw = record.get("occurred_at")
    ability_raw = record.get("ability")
    slot_raw = record.get("slot")

    return SupplementCast(
        grid_event_id=grid_event_id,
        occurred_at=str(occurred_raw) if occurred_raw is not None else None,
        player_id=str(record.get("player_id") or ""),
        ability=str(ability_raw) if ability_raw is not None else None,
        slot=str(slot_raw) if slot_raw is not None else None,
        quality=str(record.get("quality") or ""),
        position=position,
        view=view,
        velocity=velocity,
        frame_gap_ms=frame_gap_ms,
    )


def load_supplement_casts(path: Path | None) -> dict[str, SupplementCast]:
    """Stream a series supplement .jsonl.zst once into {grid_event_id: SupplementCast}."""
    if path is None or not path.exists():
        return {}
    casts: dict[str, SupplementCast] = {}
    with zstandard.open(path, mode="rt", encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if not stripped:
                continue
            record = json.loads(stripped)
            if not isinstance(record, dict):
                continue
            parsed = parse_supplement_record(record)
            if parsed is not None:
                casts[parsed.grid_event_id] = parsed
    return casts


def parse_iso_timestamp(value: str | None) -> datetime | None:
    """Parse an ISO-8601 UTC timestamp string (with optional trailing Z)."""
    if not value:
        return None
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        return datetime.fromisoformat(normalized)
    except ValueError:
        return None


def compute_round_timing(
    occurred_at: str | None,
    freezetime_ended_at: str | None,
    bomb_planted_at: str | None,
) -> tuple[float | None, RoundPhase]:
    """Compute round-relative seconds (negative during freeze) and phase ('freeze'|'pre'|'post')."""
    t_cast = parse_iso_timestamp(occurred_at)
    t_freeze = parse_iso_timestamp(freezetime_ended_at)
    t_plant = parse_iso_timestamp(bomb_planted_at)

    t_round_seconds: float | None = None
    if t_cast is not None and t_freeze is not None:
        t_round_seconds = (t_cast - t_freeze).total_seconds()

    if t_round_seconds is not None and t_round_seconds < 0.0:
        return t_round_seconds, "freeze"
    if t_cast is not None and t_plant is not None and t_cast >= t_plant:
        return t_round_seconds, "post"
    return t_round_seconds, "pre"
