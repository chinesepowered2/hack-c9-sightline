"""Time-window honesty, demo opponent choice, and cast-damage pairing rules."""

from __future__ import annotations

from pathlib import Path

import duckdb

from sightline.build import op_time_window, pick_demo_opponent, time_bucket_for_cast
from sightline.validate import PAIR_MAX_DELAY_S, _pair_casts_with_damage


def test_time_bucket_last_is_open_ended() -> None:
    assert time_bucket_for_cast(-3.0, "post-plant") == "freeze"
    assert time_bucket_for_cast(12.0, "freeze") == "freeze"
    assert time_bucket_for_cast(None, "combat") == "0-10"
    assert time_bucket_for_cast(0.0, "combat") == "0-10"
    assert time_bucket_for_cast(89.9, "post-plant") == "80-90"
    assert time_bucket_for_cast(90.0, "post-plant") == "90+"
    assert time_bucket_for_cast(104.2, "post-plant") == "90+"
    assert time_bucket_for_cast(250.0, "post-plant") == "90+"


def test_op_window_freeze_is_separate() -> None:
    assert op_time_window(-20) == "freeze"
    assert op_time_window(-1) == "freeze"
    assert op_time_window(0) == "0-20"


def test_pick_demo_opponent_matches_tiebreak_and_year() -> None:
    series = [
        ("s1", "2026", "3429", "A"),
        ("s2", "2026", "A", "3429"),
        ("s3", "2026", "3429", "B"),
        ("s4", "2026", "B", "3429"),
        ("s5", "2026", "3429", "C"),
        ("s6", "2025", "3429", "C"),
        ("s7", "2025", "3429", "C"),
        ("s8", "2025", "3429", "C"),
    ]
    rounds = {"A": 50, "B": 80, "C": 500}
    assert pick_demo_opponent(series, rounds) == "B"
    assert pick_demo_opponent(series, {"A": 90, "B": 80}) == "A"
    assert pick_demo_opponent(series, {"A": 80, "B": 80}) == "A"
    with_d = [
        ("s9", "2026", "3429", "D"),
        ("s10", "2026", "D", "3429"),
        ("s11", "2026", "3429", "D"),
        *series,
    ]
    assert pick_demo_opponent(with_d, rounds) == "D"
    assert pick_demo_opponent([("s1", "2025", "3429", "A")], rounds) is None
    assert pick_demo_opponent([], rounds) is None


def _setup_pairing_db(db_path: Path) -> duckdb.DuckDBPyConnection:
    conn = duckdb.connect(str(db_path))
    conn.execute(
        """
        CREATE TABLE utility_casts (
            series_id VARCHAR, game_id VARCHAR, round_number INTEGER,
            occurred_at VARCHAR, player_id VARCHAR, ability VARCHAR,
            est_x DOUBLE, est_y DOUBLE,
            cast_x DOUBLE, cast_y DOUBLE, cast_z DOUBLE,
            view_x DOUBLE, view_y DOUBLE, view_z DOUBLE,
            vel_x DOUBLE, vel_y DOUBLE, vel_z DOUBLE,
            quality VARCHAR, low_rate BOOLEAN
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE damage_events (
            series_id VARCHAR, game_id VARCHAR, round_number INTEGER,
            source_player_id VARCHAR, ability VARCHAR,
            occurred_at VARCHAR, victim_x DOUBLE, victim_y DOUBLE
        )
        """
    )
    return conn


def _cast(conn: duckdb.DuckDBPyConnection, rnd: int, t: str, ability: str = "nanoswarm") -> None:
    conn.execute(
        "INSERT INTO utility_casts VALUES (?, ?, ?, ?, ?, ?, ?, ?, "
        "NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, '', FALSE)",
        ["s1", "g1", rnd, f"2026-01-01T00:00:{t}Z", "p1", ability, 100.0, 200.0],
    )


def _damage(conn: duckdb.DuckDBPyConnection, rnd: int, t: str, x: float) -> None:
    conn.execute(
        "INSERT INTO damage_events VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        ["s1", "g1", rnd, "p1", "nanoswarm", f"2026-01-01T00:00:{t}Z", x, 200.0],
    )


def test_pairing_respects_next_cast_and_delay_cap(tmp_path: Path) -> None:
    assert PAIR_MAX_DELAY_S == 15.0
    conn = _setup_pairing_db(tmp_path / "pair.duckdb")
    try:
        _cast(conn, 1, "00")
        _cast(conn, 1, "10")
        _damage(conn, 1, "03", 111.0)
        _damage(conn, 1, "12", 122.0)
        _damage(conn, 1, "26", 133.0)

        _cast(conn, 2, "00")
        _damage(conn, 2, "16", 216.0)

        _cast(conn, 3, "00")
        _damage(conn, 3, "01", 301.0)
        _damage(conn, 3, "02", 302.0)

        _cast(conn, 4, "00")
        _cast(conn, 4, "10")
        _damage(conn, 4, "12", 412.0)

        pairs = _pair_casts_with_damage(conn, "nanoswarm")
        got = {(p.round_number, p.occurred_at): p.victim_x for p in pairs}
        assert got == {
            (1, "2026-01-01T00:00:00Z"): 111.0,
            (1, "2026-01-01T00:00:10Z"): 122.0,
            (3, "2026-01-01T00:00:00Z"): 301.0,
            (4, "2026-01-01T00:00:10Z"): 412.0,
        }
    finally:
        conn.close()