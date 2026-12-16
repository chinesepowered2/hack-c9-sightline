"""Movement frame sampling (1.0 s round grid) and Operator stretch derivation.

Inspection notes (Task 3A, verified on series 2972883 5 Hz GC and 2748743 1 Hz VCT Americas 2025):
1. Supplement files (val-ability-supplements/{series_id}.jsonl.zst) contain ability-cast records
   only; each record provides frame_before and frame_after 3D movement samples (position, unit
   view, velocity, offset_ms) with quality flags (ok, gap_exceeded, missing_after, missing_before,
   missing_both). Player 2D positions for all 10 players are also emitted on every GRID feed event
   under seriesState.games[].teams[].players[].position.
2. Per-player inventory is exposed directly in GRID seriesState under
   games[].teams[].players[].inventory.items[] on full-state checkpoints (game-started-round,
   round-started-freezetime, round-ended-freezetime, player-completed-plantBomb, game-ended-round),
   with item id "operator". player-purchased-item does not appear in these feeds;
   player-pickedUp-item and player-dropped-item only fire for "spike". Fallback inference uses
   non-reversed purchase events (when present) plus player-killed-player events with weapon
   "operator".
3. Map metadata lives at seriesState.games[].map with shape:
   {"id": str, "name": str, "bounds": {"min": {"x": f, "y": f}, "max": {"x": f, "y": f}}}.
4. player-killed-player exposes weapon IDs as keys in actor.stateDelta.round.weaponKills
   (fallback to game/series weaponKills; empty dict for ability/bomb kills) and 2D positions at
   actor.state.game.position and target.state.game.position.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, TypeGuard

import zstandard

from sightline.utility import (
    RoundPhase,
    SupplementCast,
    parse_iso_timestamp,
    parse_supplement_record,
)

TICK_TOLERANCE_5HZ_S = 0.6
TICK_TOLERANCE_1HZ_S = 1.1
MIN_FREEZE_TICK_S = -20
_EPS = 1e-9


@dataclass(frozen=True)
class SupplementMovementFrame:
    """Single 3D movement sample extracted from a supplement frame_before/frame_after entry."""

    game_id: str
    player_id: str
    occurred_at: datetime
    x: float
    y: float
    z: float
    view_x: float | None
    view_y: float | None
    speed_cm_s: float | None
    frame_gap_ms: int | None


@dataclass(frozen=True)
class MovementSample:
    """Round-relative movement sample for one player in one round."""

    t_round_seconds: float
    x: float
    y: float
    z: float | None = None
    view_x: float | None = None
    view_y: float | None = None
    speed_cm_s: float | None = None
    from_supplement: bool = False


@dataclass(frozen=True)
class MoveTickRecord:
    """Derived 1.0 s grid movement tick row for the DuckDB move_ticks table."""

    series_id: str
    game_id: str
    round_number: int
    t_round_seconds: int
    phase: RoundPhase
    player_id: str
    team_id: str | None
    side: str | None
    character_id: str | None
    x: float
    y: float
    z: float | None
    view_x: float | None
    view_y: float | None
    speed_cm_s: float | None
    low_rate: bool
    has_operator: bool


@dataclass(frozen=True)
class OpStretchRecord:
    """Derived maximal consecutive Operator-holding run for the DuckDB op_stretches table."""

    series_id: str
    game_id: str
    round_number: int
    player_id: str
    team_id: str | None
    side: str | None
    character_id: str | None
    t_start: int
    t_end: int
    mean_x: float
    mean_y: float
    path_length_cm: float
    net_displacement_cm: float
    n_op_kills: int
    died_holding: bool
    low_rate: bool


@dataclass(frozen=True)
class KillEventSummary:
    """Minimal kill projection used by derive_op_stretches to avoid circular imports."""

    game_id: str
    round_number: int | None
    t_round_seconds: float | None
    killer_id: str
    victim_id: str
    weapon: str | None


def _is_number(value: Any) -> TypeGuard[int | float]:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _parse_frame_entry(
    frame: Any,
    game_id: str,
    player_id: str,
    cast_dt: datetime,
    frame_gap_ms: int | None,
) -> SupplementMovementFrame | None:
    if not isinstance(frame, dict):
        return None
    offset_ms = frame.get("offset_ms")
    pos = frame.get("position")
    if not _is_number(offset_ms) or not isinstance(pos, dict):
        return None
    x, y, z = pos.get("x"), pos.get("y"), pos.get("z")
    if not (_is_number(x) and _is_number(y) and _is_number(z)):
        return None

    view_x: float | None = None
    view_y: float | None = None
    view = frame.get("view")
    if isinstance(view, dict) and _is_number(view.get("x")) and _is_number(view.get("y")):
        view_x = float(view["x"])
        view_y = float(view["y"])

    speed_cm_s: float | None = None
    vel = frame.get("velocity")
    if isinstance(vel, dict) and _is_number(vel.get("x")) and _is_number(vel.get("y")):
        speed_cm_s = math.hypot(float(vel["x"]), float(vel["y"]))

    frame_dt = cast_dt + timedelta(milliseconds=float(offset_ms))
    return SupplementMovementFrame(
        game_id=game_id,
        player_id=player_id,
        occurred_at=frame_dt,
        x=float(x),
        y=float(y),
        z=float(z),
        view_x=view_x,
        view_y=view_y,
        speed_cm_s=speed_cm_s,
        frame_gap_ms=frame_gap_ms,
    )


def parse_supplement_movement_frames(record: dict[str, Any]) -> list[SupplementMovementFrame]:
    """Extract quality-filtered movement frames from one supplement JSON record.

    Respects quality flags identically to utility.py:
    - missing_both: returns no frames.
    - gap_exceeded: keeps only the closer of frame_before/frame_after (avoids cross-round frames).
    - ok / missing_before / missing_after: keeps available raw movement frames (not interpolated).
    """
    if not record.get("in_grid"):
        return []
    quality = str(record.get("quality") or "")
    if quality == "missing_both":
        return []

    game_id_raw = record.get("game_id")
    player_id_raw = record.get("player_id")
    occurred_raw = record.get("occurred_at")
    if not isinstance(game_id_raw, str) or not game_id_raw:
        return []
    if not isinstance(player_id_raw, str) or not player_id_raw:
        return []
    cast_dt = parse_iso_timestamp(str(occurred_raw) if occurred_raw is not None else None)
    if cast_dt is None:
        return []

    frame_before = record.get("frame_before")
    frame_after = record.get("frame_after")
    before_dict = frame_before if isinstance(frame_before, dict) else None
    after_dict = frame_after if isinstance(frame_after, dict) else None

    frame_gap_ms: int | None = None
    if before_dict is not None and after_dict is not None:
        b_off = before_dict.get("offset_ms")
        a_off = after_dict.get("offset_ms")
        if _is_number(b_off) and _is_number(a_off):
            frame_gap_ms = int(round(float(a_off) - float(b_off)))

    selected: list[dict[str, Any]] = []
    if quality == "gap_exceeded":
        if before_dict is not None and after_dict is not None:
            b_off_abs = abs(float(before_dict.get("offset_ms", float("inf"))))
            a_off_abs = abs(float(after_dict.get("offset_ms", float("inf"))))
            selected.append(before_dict if b_off_abs <= a_off_abs else after_dict)
        elif before_dict is not None:
            selected.append(before_dict)
        elif after_dict is not None:
            selected.append(after_dict)
    else:
        if before_dict is not None:
            selected.append(before_dict)
        if after_dict is not None:
            selected.append(after_dict)

    out: list[SupplementMovementFrame] = []
    for entry in selected:
        parsed = _parse_frame_entry(entry, game_id_raw, player_id_raw, cast_dt, frame_gap_ms)
        if parsed is not None:
            out.append(parsed)
    return out


def load_supplement_data(
    path: Path | None,
) -> tuple[dict[str, SupplementCast], list[SupplementMovementFrame]]:
    """Stream a supplement .jsonl.zst once into (casts_by_event_id, movement_frames)."""
    if path is None or not path.exists():
        return {}, []
    casts: dict[str, SupplementCast] = {}
    frames: list[SupplementMovementFrame] = []
    with zstandard.open(path, mode="rt", encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if not stripped:
                continue
            record = json.loads(stripped)
            if not isinstance(record, dict):
                continue
            cast = parse_supplement_record(record)
            if cast is not None:
                casts[cast.grid_event_id] = cast
            frames.extend(parse_supplement_movement_frames(record))
    return casts, frames


def sample_movement_ticks(
    samples: Sequence[MovementSample],
    *,
    series_id: str,
    game_id: str,
    round_number: int,
    player_id: str,
    team_id: str | None,
    side: str | None,
    character_id: str | None,
    low_rate: bool,
    plant_t_round_seconds: float | None = None,
    has_operator_fn: Callable[[int], bool] | None = None,
    min_t: int = MIN_FREEZE_TICK_S,
    max_t: int | None = None,
) -> list[MoveTickRecord]:
    """Sample a player's round movement samples onto a fixed 1.0 s integer grid.

    For each integer second t >= min_t (default -20), selects the nearest sample within
    600 ms (5 Hz) or 1100 ms (1 Hz low_rate). Exact distance ties go to the earlier sample
    (and at identical timestamps, a supplement frame with 3D kinematics is preferred).
    """
    if not samples:
        return []

    ordered = sorted(
        samples,
        key=lambda s: (s.t_round_seconds, 0 if s.from_supplement else 1),
    )
    tolerance = TICK_TOLERANCE_1HZ_S if low_rate else TICK_TOLERANCE_5HZ_S

    lo = max(min_t, math.floor(ordered[0].t_round_seconds - tolerance))
    hi_candidate = math.ceil(ordered[-1].t_round_seconds + tolerance)
    hi = min(max_t, hi_candidate) if max_t is not None else hi_candidate
    if lo > hi:
        return []

    ticks: list[MoveTickRecord] = []
    n = len(ordered)
    cursor = 0

    for t in range(lo, hi + 1):
        while cursor < n and ordered[cursor].t_round_seconds < t - tolerance - _EPS:
            cursor += 1

        best: MovementSample | None = None
        best_dist = float("inf")
        idx = cursor
        while idx < n:
            cand = ordered[idx]
            if cand.t_round_seconds > t + tolerance + _EPS:
                break
            dist = abs(cand.t_round_seconds - t)
            if dist < tolerance - _EPS and (best is None or dist < best_dist - _EPS):
                best = cand
                best_dist = dist
            idx += 1

        if best is None:
            continue

        if t < 0:
            phase: RoundPhase = "freeze"
        elif plant_t_round_seconds is not None and float(t) >= plant_t_round_seconds:
            phase = "post"
        else:
            phase = "pre"

        has_op = has_operator_fn(t) if has_operator_fn is not None else False
        ticks.append(
            MoveTickRecord(
                series_id=series_id,
                game_id=game_id,
                round_number=round_number,
                t_round_seconds=t,
                phase=phase,
                player_id=player_id,
                team_id=team_id,
                side=side,
                character_id=character_id,
                x=best.x,
                y=best.y,
                z=best.z,
                view_x=best.view_x,
                view_y=best.view_y,
                speed_cm_s=best.speed_cm_s,
                low_rate=low_rate,
                has_operator=has_op,
            )
        )

    return ticks


def derive_op_stretches(
    ticks: Sequence[MoveTickRecord],
    kills: Sequence[KillEventSummary] = (),
) -> list[OpStretchRecord]:
    """Derive maximal consecutive-second has_operator stretches per player and round."""
    grouped: dict[tuple[str, str, int, str], list[MoveTickRecord]] = {}
    for tick in ticks:
        if not tick.has_operator:
            continue
        key = (tick.series_id, tick.game_id, tick.round_number, tick.player_id)
        grouped.setdefault(key, []).append(tick)

    kills_by_round: dict[tuple[str, int], list[KillEventSummary]] = {}
    for kill in kills:
        if kill.round_number is None:
            continue
        kills_by_round.setdefault((kill.game_id, kill.round_number), []).append(kill)

    stretches: list[OpStretchRecord] = []
    for (series_id, game_id, round_number, player_id), player_ticks in sorted(grouped.items()):
        player_ticks.sort(key=lambda tk: tk.t_round_seconds)

        runs: list[list[MoveTickRecord]] = []
        current_run: list[MoveTickRecord] = []
        for tk in player_ticks:
            if not current_run or tk.t_round_seconds == current_run[-1].t_round_seconds + 1:
                current_run.append(tk)
            else:
                runs.append(current_run)
                current_run = [tk]
        if current_run:
            runs.append(current_run)

        round_kills = kills_by_round.get((game_id, round_number), [])

        for run_idx, run in enumerate(runs):
            t_start = run[0].t_round_seconds
            t_end = run[-1].t_round_seconds
            next_start = runs[run_idx + 1][0].t_round_seconds if run_idx + 1 < len(runs) else None

            win_lo = float(t_start) - 0.5
            win_hi = float(t_end) + 1.0
            if next_start is not None:
                win_hi = min(win_hi, float(next_start) - 0.5)

            n_op_kills = 0
            died_holding = False
            for k in round_kills:
                if k.t_round_seconds is None:
                    continue
                if not (win_lo <= k.t_round_seconds <= win_hi):
                    continue
                if (
                    k.killer_id == player_id
                    and k.weapon is not None
                    and k.weapon.lower() == "operator"
                ):
                    n_op_kills += 1
                if k.victim_id == player_id:
                    died_holding = True

            mean_x = sum(tk.x for tk in run) / len(run)
            mean_y = sum(tk.y for tk in run) / len(run)
            path_length_cm = sum(
                math.hypot(run[i].x - run[i - 1].x, run[i].y - run[i - 1].y)
                for i in range(1, len(run))
            )
            net_displacement_cm = math.hypot(run[-1].x - run[0].x, run[-1].y - run[0].y)

            first = run[0]
            stretches.append(
                OpStretchRecord(
                    series_id=series_id,
                    game_id=game_id,
                    round_number=round_number,
                    player_id=player_id,
                    team_id=first.team_id,
                    side=first.side,
                    character_id=first.character_id,
                    t_start=t_start,
                    t_end=t_end,
                    mean_x=mean_x,
                    mean_y=mean_y,
                    path_length_cm=path_length_cm,
                    net_displacement_cm=net_displacement_cm,
                    n_op_kills=n_op_kills,
                    died_holding=died_holding,
                    low_rate=any(tk.low_rate for tk in run),
                )
            )

    return stretches
