"""Evidence-based validation of landing spot estimates against ability damage events."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import duckdb
import numpy as np

from sightline.ability_params import (
    ABILITY_PARAMS,
    TRAP_LIKE_ABILITIES,
    AbilityFamily,
    get_ability_param,
)
from sightline.db import open_db
from sightline.estimator import Vec3, estimate_landing

ARC_FIT_MIN_PAIRS = 30
ARC_FIT_V0_GRID: tuple[float, ...] = tuple(float(v) for v in range(1000, 4100, 100))
PAIR_MAX_DELAY_S = 15.0


def _parse_ts(value: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed


@dataclass(frozen=True)
class ValidationStat:
    """Per-ability landing validation metrics persisted to DuckDB validation_stats."""

    ability: str
    family: AbilityFamily
    n_pairs: int
    median_error: float | None
    p25_error: float | None
    p75_error: float | None
    fitted_v0: float | None
    holdout_median_error: float | None


@dataclass(frozen=True)
class _CastPair:
    series_id: str
    game_id: str
    round_number: int
    occurred_at: str
    est_x: float
    est_y: float
    cast_pos: Vec3 | None
    cast_view: Vec3 | None
    cast_vel: Vec3 | None
    quality: str
    low_rate: bool
    victim_x: float
    victim_y: float
    error_cm: float


def _pair_casts_with_damage(
    conn: duckdb.DuckDBPyConnection,
    ability: str,
) -> list[_CastPair]:
    casts = conn.execute(
        """
        SELECT
            series_id, game_id, round_number, occurred_at, player_id,
            est_x, est_y,
            cast_x, cast_y, cast_z,
            view_x, view_y, view_z,
            vel_x, vel_y, vel_z,
            quality, low_rate
        FROM utility_casts
        WHERE ability = ?
          AND est_x IS NOT NULL
          AND est_y IS NOT NULL
          AND round_number IS NOT NULL
          AND occurred_at IS NOT NULL
        ORDER BY series_id, game_id, round_number, occurred_at
        """,
        [ability],
    ).fetchall()

    damages = conn.execute(
        """
        SELECT
            series_id, game_id, round_number, source_player_id,
            occurred_at, victim_x, victim_y
        FROM damage_events
        WHERE ability = ?
          AND victim_x IS NOT NULL
          AND victim_y IS NOT NULL
          AND round_number IS NOT NULL
          AND occurred_at IS NOT NULL
        ORDER BY series_id, game_id, round_number, occurred_at
        """,
        [ability],
    ).fetchall()

    dmg_by_key: dict[tuple[str, str, int, str], list[tuple[datetime | None, float, float]]] = {}
    for row in damages:
        key = (str(row[0]), str(row[1]), int(row[2]), str(row[3]))
        dmg_by_key.setdefault(key, []).append(
            (_parse_ts(str(row[4])), float(row[5]), float(row[6]))
        )

    casts_by_key: dict[tuple[str, str, int, str], list[tuple[Any, ...]]] = {}
    for row in casts:
        key = (str(row[0]), str(row[1]), int(row[2]), str(row[4]))
        casts_by_key.setdefault(key, []).append(row)

    pairs: list[_CastPair] = []
    for (series_id, game_id, round_num, player_id), rows in casts_by_key.items():
        candidates = dmg_by_key.get((series_id, game_id, round_num, player_id))
        if not candidates:
            continue
        used: set[int] = set()
        for idx, row in enumerate(rows):
            cast_time = str(row[3])
            cast_dt = _parse_ts(cast_time)
            if cast_dt is None:
                continue
            est_x = float(row[5])
            est_y = float(row[6])

            upper = cast_dt + timedelta(seconds=PAIR_MAX_DELAY_S)
            if idx + 1 < len(rows):
                next_dt = _parse_ts(str(rows[idx + 1][3]))
                if next_dt is not None and next_dt < upper:
                    upper = next_dt

            matched: tuple[float, float] | None = None
            for j, (dmg_dt, vx, vy) in enumerate(candidates):
                if j in used or dmg_dt is None:
                    continue
                if cast_dt <= dmg_dt < upper:
                    used.add(j)
                    matched = (vx, vy)
                    break
            if matched is None:
                continue

            victim_x, victim_y = matched
            cast_pos = (
                Vec3(float(row[7]), float(row[8]), float(row[9]))
                if row[7] is not None and row[8] is not None and row[9] is not None
                else None
            )
            cast_view = (
                Vec3(float(row[10]), float(row[11]), float(row[12]))
                if row[10] is not None and row[11] is not None and row[12] is not None
                else None
            )
            cast_vel = (
                Vec3(float(row[13]), float(row[14]), float(row[15]))
                if row[13] is not None and row[14] is not None and row[15] is not None
                else None
            )
            pairs.append(
                _CastPair(
                    series_id=series_id,
                    game_id=game_id,
                    round_number=round_num,
                    occurred_at=cast_time,
                    est_x=est_x,
                    est_y=est_y,
                    cast_pos=cast_pos,
                    cast_view=cast_view,
                    cast_vel=cast_vel,
                    quality=str(row[16] or ""),
                    low_rate=bool(row[17]),
                    victim_x=victim_x,
                    victim_y=victim_y,
                    error_cm=math.hypot(est_x - victim_x, est_y - victim_y),
                )
            )
    return pairs


def _fit_arc_v0(ability: str, pairs: list[_CastPair]) -> tuple[float | None, float | None]:
    if len(pairs) < ARC_FIT_MIN_PAIRS:
        return None, None

    split_idx = int(0.7 * len(pairs))
    if split_idx <= 0 or split_idx >= len(pairs):
        return None, None
    train_pairs = pairs[:split_idx]
    holdout_pairs = pairs[split_idx:]

    best_v0: float | None = None
    best_train_median = float("inf")

    for candidate_v0 in ARC_FIT_V0_GRID:
        train_errors: list[float] = []
        for pair in train_pairs:
            est = estimate_landing(
                ability=ability,
                position=pair.cast_pos,
                view=pair.cast_view,
                velocity=pair.cast_vel,
                quality=pair.quality,
                low_rate=pair.low_rate,
                v0_override=candidate_v0,
            )
            if est.est_x is not None and est.est_y is not None:
                train_errors.append(
                    math.hypot(est.est_x - pair.victim_x, est.est_y - pair.victim_y)
                )
        if not train_errors:
            continue
        med = float(np.median(train_errors))
        if med < best_train_median:
            best_train_median = med
            best_v0 = candidate_v0

    if best_v0 is None:
        return None, None

    holdout_errors: list[float] = []
    for pair in holdout_pairs:
        est = estimate_landing(
            ability=ability,
            position=pair.cast_pos,
            view=pair.cast_view,
            velocity=pair.cast_vel,
            quality=pair.quality,
            low_rate=pair.low_rate,
            v0_override=best_v0,
        )
        if est.est_x is not None and est.est_y is not None:
            holdout_errors.append(math.hypot(est.est_x - pair.victim_x, est.est_y - pair.victim_y))

    holdout_median = float(np.median(holdout_errors)) if holdout_errors else None
    return best_v0, holdout_median


def _resolve_target_abilities(
    conn: duckdb.DuckDBPyConnection,
    ability: str | None,
) -> list[str]:
    if ability is not None:
        return [ability]

    ordered: list[str] = list(TRAP_LIKE_ABILITIES)
    seen = set(ordered)
    arc_rows = conn.execute(
        """
        SELECT DISTINCT ability
        FROM damage_events
        WHERE ability IS NOT NULL
        ORDER BY ability
        """
    ).fetchall()
    for (ab,) in arc_rows:
        ab_str = str(ab)
        param = ABILITY_PARAMS.get(ab_str)
        if param is not None and param.family == "arc" and ab_str not in seen:
            seen.add(ab_str)
            ordered.append(ab_str)
    return ordered


def run_validation(
    db_path: Path,
    ability: str | None = None,
) -> list[ValidationStat]:
    """Validate landing estimates against damage_events and persist validation_stats."""
    conn = open_db(db_path)
    try:
        targets = _resolve_target_abilities(conn, ability)
        results: list[ValidationStat] = []
        now = datetime.now(tz=UTC)

        for target in targets:
            param = get_ability_param(target)
            pairs = _pair_casts_with_damage(conn, target)
            n_pairs = len(pairs)
            if n_pairs > 0:
                errors = np.array([p.error_cm for p in pairs], dtype=np.float64)
                p25, median, p75 = np.percentile(errors, [25.0, 50.0, 75.0])
                p25_val: float | None = float(p25)
                median_val: float | None = float(median)
                p75_val: float | None = float(p75)
            else:
                p25_val = None
                median_val = None
                p75_val = None

            fitted_v0: float | None = None
            holdout_median: float | None = None
            if param.family == "arc" and n_pairs >= ARC_FIT_MIN_PAIRS:
                fitted_v0, holdout_median = _fit_arc_v0(target, pairs)

            stat = ValidationStat(
                ability=target,
                family=param.family,
                n_pairs=n_pairs,
                median_error=median_val,
                p25_error=p25_val,
                p75_error=p75_val,
                fitted_v0=fitted_v0,
                holdout_median_error=holdout_median,
            )
            results.append(stat)

            conn.execute("DELETE FROM validation_stats WHERE ability = ?", [target])
            conn.execute(
                """
                INSERT INTO validation_stats (
                    ability, family, n_pairs, median_error, p25_error, p75_error,
                    fitted_v0, holdout_median_error, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    stat.ability,
                    stat.family,
                    stat.n_pairs,
                    stat.median_error,
                    stat.p25_error,
                    stat.p75_error,
                    stat.fitted_v0,
                    stat.holdout_median_error,
                    now,
                ],
            )

        return results
    finally:
        conn.close()


def format_validation_table(stats: list[ValidationStat]) -> str:
    """Format validation results as a readable ASCII table."""
    header = (
        f"{'ability':<16} {'family':<6} {'n':>5} "
        f"{'median_cm':>10} {'p25_cm':>10} {'p75_cm':>10} "
        f"{'fitted_v0':>10} {'holdout_cm':>11}"
    )
    sep = "-" * len(header)
    lines = [header, sep]

    def _fmt(val: float | None, width: int) -> str:
        if val is None:
            return f"{'n/a':>{width}}"
        return f"{val:>{width}.1f}"

    for s in stats:
        lines.append(
            f"{s.ability:<16} {s.family:<6} {s.n_pairs:>5d} "
            f"{_fmt(s.median_error, 10)} {_fmt(s.p25_error, 10)} {_fmt(s.p75_error, 10)} "
            f"{_fmt(s.fitted_v0, 10)} {_fmt(s.holdout_median_error, 11)}"
        )
    return "\n".join(lines)
