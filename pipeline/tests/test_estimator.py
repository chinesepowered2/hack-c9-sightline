"""Unit tests for landing estimator, supplement quality selection, round timing, and validation."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from sightline.db import open_db
from sightline.estimator import Vec3, estimate_landing
from sightline.utility import compute_round_timing, is_low_rate_series, parse_supplement_record
from sightline.validate import run_validation


def test_place_horizontal_ray_hits_max_range_and_caps() -> None:
    est = estimate_landing(
        ability="trapwire",
        position=Vec3(100.0, 200.0, 160.0),
        view=Vec3(1.0, 0.0, 0.0),
        velocity=Vec3(0.0, 0.0, 0.0),
        quality="ok",
        low_rate=False,
    )
    assert est.family == "place"
    assert est.capped is True
    assert est.est_x == pytest.approx(1600.0, abs=1e-6)
    assert est.est_y == pytest.approx(200.0, abs=1e-6)
    assert est.confidence == pytest.approx(0.8 * 1.0 * 1.0 * 0.6, abs=1e-6)


def test_place_45_degree_down_ray_from_z100_lands_100cm_away() -> None:
    s = math.sqrt(0.5)
    est = estimate_landing(
        ability="trapwire",
        position=Vec3(0.0, 0.0, 100.0),
        view=Vec3(s, 0.0, -s),
        velocity=Vec3(0.0, 0.0, 0.0),
        quality="ok",
        low_rate=False,
    )
    assert est.family == "place"
    assert est.capped is False
    assert est.est_x == pytest.approx(100.0, abs=1e-6)
    assert est.est_y == pytest.approx(0.0, abs=1e-6)
    assert est.confidence == pytest.approx(0.8, abs=1e-6)


def test_arc_level_throw_quadratic_known_answer() -> None:
    expected_range = 1600.0 * math.sqrt(2.0 * 180.0 / 1500.0)
    est = estimate_landing(
        ability="nanoswarm",
        position=Vec3(0.0, 0.0, 180.0),
        view=Vec3(1.0, 0.0, 0.0),
        velocity=Vec3(0.0, 0.0, 0.0),
        quality="ok",
        low_rate=False,
    )
    assert est.family == "arc"
    assert est.capped is False
    assert est.est_x == pytest.approx(expected_range, rel=1e-6)
    assert est.est_y == pytest.approx(0.0, abs=1e-6)
    assert est.confidence == pytest.approx(0.6, abs=1e-6)


def test_wall_family_midpoint_along_horizontal_view() -> None:
    est = estimate_landing(
        ability="toxic-screen",
        position=Vec3(10.0, 20.0, 160.0),
        view=Vec3(0.0, 1.0, 0.2),
        velocity=Vec3(0.0, 0.0, 0.0),
        quality="ok",
        low_rate=False,
    )
    assert est.family == "wall"
    assert est.capped is False
    assert est.est_x == pytest.approx(10.0, abs=1e-6)
    assert est.est_y == pytest.approx(20.0 + 2500.0, abs=1e-6)
    assert est.confidence == pytest.approx(0.7, abs=1e-6)


def test_gap_exceeded_picks_closer_offset_frame() -> None:
    record = {
        "in_grid": True,
        "grid_event_id": "ev-gap",
        "occurred_at": "2026-07-20T21:03:00.000Z",
        "player_id": "p1",
        "ability": "alarmbot",
        "slot": "ABILITY_1",
        "quality": "gap_exceeded",
        "frame_before": {
            "offset_ms": -40,
            "position": {"x": 100.0, "y": 200.0, "z": 160.0},
            "view": {"x": 1.0, "y": 0.0, "z": -0.5},
            "velocity": {"x": 0.0, "y": 0.0, "z": 0.0},
        },
        "frame_after": {
            "offset_ms": 9500,
            "position": {"x": 9999.0, "y": 9999.0, "z": 160.0},
            "view": {"x": 0.0, "y": 1.0, "z": 0.0},
            "velocity": {"x": 0.0, "y": 0.0, "z": 0.0},
        },
        "interpolated": {
            "weight": 0.004,
            "position": {"x": 500.0, "y": 500.0, "z": 160.0},
            "view": {"x": 0.0, "y": 1.0, "z": 0.0},
            "velocity": {"x": 0.0, "y": 0.0, "z": 0.0},
        },
    }
    parsed = parse_supplement_record(record)
    assert parsed is not None
    assert parsed.position == Vec3(100.0, 200.0, 160.0)
    assert parsed.view == Vec3(1.0, 0.0, -0.5)


def test_missing_both_yields_null_estimate() -> None:
    record = {
        "in_grid": True,
        "grid_event_id": "ev-missing",
        "occurred_at": "2026-07-20T21:03:00.000Z",
        "player_id": "p1",
        "ability": "trapwire",
        "slot": "ABILITY_1",
        "quality": "missing_both",
        "frame_before": None,
        "frame_after": None,
        "interpolated": None,
    }
    parsed = parse_supplement_record(record)
    assert parsed is not None
    assert parsed.position is None
    est = estimate_landing(
        ability=parsed.ability,
        position=parsed.position,
        view=parsed.view,
        velocity=parsed.velocity,
        quality=parsed.quality,
        low_rate=False,
    )
    assert est.est_x is None
    assert est.est_y is None
    assert est.confidence == 0.0


def test_low_rate_reduces_confidence_and_wall_piercing_avoids_cap_penalty() -> None:
    s = math.sqrt(0.5)
    normal = estimate_landing(
        ability="alarmbot",
        position=Vec3(0.0, 0.0, 100.0),
        view=Vec3(s, 0.0, -s),
        velocity=Vec3(0.0, 0.0, 0.0),
        quality="ok",
        low_rate=False,
    )
    low = estimate_landing(
        ability="alarmbot",
        position=Vec3(0.0, 0.0, 100.0),
        view=Vec3(s, 0.0, -s),
        velocity=Vec3(0.0, 0.0, 0.0),
        quality="ok",
        low_rate=True,
    )
    assert low.confidence == pytest.approx(normal.confidence * 0.6, abs=1e-6)
    assert is_low_rate_series("VCT Americas - Stage 1 2025", "2025-04-01T00:00:00Z") is True
    assert is_low_rate_series("Game Changers NA - Split 2 2026", "2026-07-20T21:00:00Z") is False

    zp = estimate_landing(
        ability="zero-point",
        position=Vec3(0.0, 0.0, 180.0),
        view=Vec3(0.7, 0.0, 0.71414284),
        velocity=Vec3(0.0, 0.0, 0.0),
        quality="ok",
        low_rate=False,
        v0_override=20000.0,
    )
    assert zp.capped is True
    assert zp.confidence == pytest.approx(0.6, abs=1e-6)


def test_round_timing_freeze_pre_post() -> None:
    freezetime_end = "2026-07-20T21:03:00.000Z"
    bomb_planted = "2026-07-20T21:03:45.000Z"

    t_freeze, p_freeze = compute_round_timing(
        "2026-07-20T21:02:48.500Z", freezetime_end, bomb_planted
    )
    assert t_freeze == pytest.approx(-11.5, abs=1e-6)
    assert p_freeze == "freeze"

    t_pre, p_pre = compute_round_timing(
        "2026-07-20T21:03:15.250Z", freezetime_end, bomb_planted
    )
    assert t_pre == pytest.approx(15.25, abs=1e-6)
    assert p_pre == "pre"

    t_post, p_post = compute_round_timing(
        "2026-07-20T21:03:45.000Z", freezetime_end, bomb_planted
    )
    assert t_post == pytest.approx(45.0, abs=1e-6)
    assert p_post == "post"

    t_none, p_none = compute_round_timing("2026-07-20T21:03:10.000Z", None, None)
    assert t_none is None
    assert p_none == "pre"


def test_validation_arc_v0_grid_search_fits_true_speed(tmp_path: Path) -> None:
    db_path = tmp_path / "val_fit.duckdb"
    conn = open_db(db_path)
    try:
        true_v0 = 2100.0
        g = 1500.0
        z0 = 180.0
        t_flight = math.sqrt(2.0 * z0 / g)
        true_range = true_v0 * t_flight

        for idx in range(40):
            ts_cast = f"2026-07-20T21:03:{idx:02d}.000Z"
            ts_dmg = f"2026-07-20T21:03:{idx:02d}.500Z"
            default_est_x = 1600.0 * t_flight
            conn.execute(
                """
                INSERT INTO utility_casts (
                    series_id, game_id, grid_event_id, occurred_at, round_number,
                    t_round_seconds, phase, player_id, team_id, side, character_id,
                    ability, slot, quality, low_rate,
                    cast_x, cast_y, cast_z, view_x, view_y, view_z, vel_x, vel_y, vel_z,
                    est_x, est_y, family, confidence, capped
                ) VALUES (
                    's1', 'g1', ?, ?, ?,
                    10.0, 'pre', 'p1', '79', 'defender', 'killjoy',
                    'nanoswarm', 'ABILITY_2', 'ok', false,
                    0.0, 0.0, ?, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                    ?, 0.0, 'arc', 0.6, false
                )
                """,
                [f"ev-{idx}", ts_cast, idx + 1, z0, default_est_x],
            )
            conn.execute(
                """
                INSERT INTO damage_events (
                    series_id, game_id, round_number, occurred_at,
                    source_player_id, ability, victim_id, victim_x, victim_y
                ) VALUES ('s1', 'g1', ?, ?, 'p1', 'nanoswarm', 'v1', ?, 0.0)
                """,
                [idx + 1, ts_dmg, true_range],
            )
    finally:
        conn.close()

    stats = run_validation(db_path=db_path, ability="nanoswarm")
    assert len(stats) == 1
    stat = stats[0]
    assert stat.n_pairs == 40
    assert stat.fitted_v0 == pytest.approx(true_v0, abs=1e-6)
    assert stat.holdout_median_error is not None
    assert stat.holdout_median_error < 1.0
