"""DuckDB schema management and transactional per-series storage."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import duckdb

from sightline.meta import GameMeta, SeriesMeta
from sightline.replay import (
    DamageEventRecord,
    PlayerRoundRecord,
    RoundRecord,
    TeamEconomyRecord,
    UtilityCastRecord,
)

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS series_meta (
    series_id VARCHAR PRIMARY KEY,
    event VARCHAR,
    stage VARCHAR,
    scheduled_start VARCHAR,
    teams VARCHAR
);

CREATE TABLE IF NOT EXISTS games_meta (
    series_id VARCHAR,
    game_id VARCHAR,
    game_number INTEGER,
    map VARCHAR,
    patch VARCHAR,
    started_at VARCHAR,
    finished BOOLEAN,
    winner_team_id VARCHAR,
    team1_id VARCHAR,
    team1_name VARCHAR,
    team1_side VARCHAR,
    team1_score INTEGER,
    team2_id VARCHAR,
    team2_name VARCHAR,
    team2_side VARCHAR,
    team2_score INTEGER,
    session INTEGER,
    PRIMARY KEY (series_id, game_id, session)
);

CREATE TABLE IF NOT EXISTS rounds (
    series_id VARCHAR,
    game_id VARCHAR,
    round_number INTEGER,
    started_at VARCHAR,
    ended_at VARCHAR,
    start_clock_seconds INTEGER,
    end_clock_seconds INTEGER,
    finished BOOLEAN,
    winner_team_id VARCHAR,
    team1_id VARCHAR,
    team1_side VARCHAR,
    team2_id VARCHAR,
    team2_side VARCHAR,
    bomb_planted_at VARCHAR,
    round_type VARCHAR,
    freezetime_ended_at VARCHAR,
    PRIMARY KEY (series_id, game_id, round_number)
);

CREATE TABLE IF NOT EXISTS team_economy (
    series_id VARCHAR,
    game_id VARCHAR,
    round_number INTEGER,
    team_id VARCHAR,
    side VARCHAR,
    money INTEGER,
    loadout_value INTEGER,
    round_type VARCHAR,
    PRIMARY KEY (series_id, game_id, round_number, team_id)
);

CREATE TABLE IF NOT EXISTS player_rounds (
    series_id VARCHAR,
    game_id VARCHAR,
    round_number INTEGER,
    player_id VARCHAR,
    team_id VARCHAR,
    character_id VARCHAR,
    alive BOOLEAN,
    kills INTEGER,
    deaths INTEGER,
    PRIMARY KEY (series_id, game_id, round_number, player_id)
);

CREATE TABLE IF NOT EXISTS utility_casts (
    series_id VARCHAR,
    game_id VARCHAR,
    grid_event_id VARCHAR,
    occurred_at VARCHAR,
    round_number INTEGER,
    t_round_seconds DOUBLE,
    phase VARCHAR,
    player_id VARCHAR,
    team_id VARCHAR,
    side VARCHAR,
    character_id VARCHAR,
    ability VARCHAR,
    slot VARCHAR,
    quality VARCHAR,
    low_rate BOOLEAN,
    cast_x DOUBLE,
    cast_y DOUBLE,
    cast_z DOUBLE,
    view_x DOUBLE,
    view_y DOUBLE,
    view_z DOUBLE,
    vel_x DOUBLE,
    vel_y DOUBLE,
    vel_z DOUBLE,
    est_x DOUBLE,
    est_y DOUBLE,
    family VARCHAR,
    confidence DOUBLE,
    capped BOOLEAN,
    PRIMARY KEY (series_id, grid_event_id)
);

CREATE TABLE IF NOT EXISTS damage_events (
    series_id VARCHAR,
    game_id VARCHAR,
    round_number INTEGER,
    occurred_at VARCHAR,
    source_player_id VARCHAR,
    ability VARCHAR,
    victim_id VARCHAR,
    victim_x DOUBLE,
    victim_y DOUBLE
);

CREATE TABLE IF NOT EXISTS validation_stats (
    ability VARCHAR PRIMARY KEY,
    family VARCHAR,
    n_pairs INTEGER,
    median_error DOUBLE,
    p25_error DOUBLE,
    p75_error DOUBLE,
    fitted_v0 DOUBLE,
    holdout_median_error DOUBLE,
    updated_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS processed_series (
    series_id VARCHAR PRIMARY KEY,
    code_version VARCHAR,
    processed_at TIMESTAMPTZ,
    n_rounds INTEGER
);
"""


def open_db(db_path: Path) -> duckdb.DuckDBPyConnection:
    """Open or create the DuckDB database and ensure all derived tables exist."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(str(db_path))
    conn.execute(SCHEMA_SQL)
    conn.execute("ALTER TABLE rounds ADD COLUMN IF NOT EXISTS freezetime_ended_at VARCHAR")
    return conn


def get_processed_series(
    conn: duckdb.DuckDBPyConnection,
    code_version: str,
) -> set[str]:
    """Return series IDs already processed with the given code_version."""
    rows = conn.execute(
        "SELECT series_id FROM processed_series WHERE code_version = ?",
        [code_version],
    ).fetchall()
    return {str(row[0]) for row in rows}


def write_series_transaction(
    conn: duckdb.DuckDBPyConnection,
    series_meta: SeriesMeta,
    games_meta: list[GameMeta],
    rounds: list[RoundRecord],
    team_economy: list[TeamEconomyRecord],
    player_rounds: list[PlayerRoundRecord],
    code_version: str,
    utility_casts: list[UtilityCastRecord] | None = None,
    damage_events: list[DamageEventRecord] | None = None,
) -> None:
    """Atomically replace and record all derived rows for a single series."""
    sid = series_meta.series_id
    now = datetime.now(tz=UTC)
    casts_list = utility_casts or []
    damage_list = damage_events or []
    conn.execute("BEGIN TRANSACTION")
    try:
        conn.execute("DELETE FROM damage_events WHERE series_id = ?", [sid])
        conn.execute("DELETE FROM utility_casts WHERE series_id = ?", [sid])
        conn.execute("DELETE FROM player_rounds WHERE series_id = ?", [sid])
        conn.execute("DELETE FROM team_economy WHERE series_id = ?", [sid])
        conn.execute("DELETE FROM rounds WHERE series_id = ?", [sid])
        conn.execute("DELETE FROM games_meta WHERE series_id = ?", [sid])
        conn.execute("DELETE FROM series_meta WHERE series_id = ?", [sid])
        conn.execute("DELETE FROM processed_series WHERE series_id = ?", [sid])

        conn.execute(
            """
            INSERT INTO series_meta (series_id, event, stage, scheduled_start, teams)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                series_meta.series_id,
                series_meta.event,
                series_meta.stage,
                series_meta.scheduled_start,
                series_meta.teams,
            ],
        )

        if games_meta:
            conn.executemany(
                """
                INSERT INTO games_meta (
                    series_id, game_id, game_number, map, patch, started_at, finished,
                    winner_team_id, team1_id, team1_name, team1_side, team1_score,
                    team2_id, team2_name, team2_side, team2_score, session
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        g.series_id,
                        g.game_id,
                        g.game_number,
                        g.map_name,
                        g.patch,
                        g.started_at,
                        g.finished,
                        g.winner_team_id,
                        g.team1_id,
                        g.team1_name,
                        g.team1_side,
                        g.team1_score,
                        g.team2_id,
                        g.team2_name,
                        g.team2_side,
                        g.team2_score,
                        g.session,
                    )
                    for g in games_meta
                ],
            )

        if rounds:
            conn.executemany(
                """
                INSERT INTO rounds (
                    series_id, game_id, round_number, started_at, ended_at,
                    start_clock_seconds, end_clock_seconds, finished, winner_team_id,
                    team1_id, team1_side, team2_id, team2_side, bomb_planted_at,
                    round_type, freezetime_ended_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        r.series_id,
                        r.game_id,
                        r.round_number,
                        r.started_at,
                        r.ended_at,
                        r.start_clock_seconds,
                        r.end_clock_seconds,
                        r.finished,
                        r.winner_team_id,
                        r.team1_id,
                        r.team1_side,
                        r.team2_id,
                        r.team2_side,
                        r.bomb_planted_at,
                        r.round_type,
                        r.freezetime_ended_at,
                    )
                    for r in rounds
                ],
            )

        if team_economy:
            conn.executemany(
                """
                INSERT INTO team_economy (
                    series_id, game_id, round_number, team_id, side,
                    money, loadout_value, round_type
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        e.series_id,
                        e.game_id,
                        e.round_number,
                        e.team_id,
                        e.side,
                        e.money,
                        e.loadout_value,
                        e.round_type,
                    )
                    for e in team_economy
                ],
            )

        if player_rounds:
            conn.executemany(
                """
                INSERT INTO player_rounds (
                    series_id, game_id, round_number, player_id, team_id,
                    character_id, alive, kills, deaths
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        p.series_id,
                        p.game_id,
                        p.round_number,
                        p.player_id,
                        p.team_id,
                        p.character_id,
                        p.alive,
                        p.kills,
                        p.deaths,
                    )
                    for p in player_rounds
                ],
            )

        if casts_list:
            conn.executemany(
                """
                INSERT INTO utility_casts (
                    series_id, game_id, grid_event_id, occurred_at, round_number,
                    t_round_seconds, phase, player_id, team_id, side, character_id,
                    ability, slot, quality, low_rate,
                    cast_x, cast_y, cast_z, view_x, view_y, view_z, vel_x, vel_y, vel_z,
                    est_x, est_y, family, confidence, capped
                ) VALUES (
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?
                )
                """,
                [
                    (
                        u.series_id,
                        u.game_id,
                        u.grid_event_id,
                        u.occurred_at,
                        u.round_number,
                        u.t_round_seconds,
                        u.phase,
                        u.player_id,
                        u.team_id,
                        u.side,
                        u.character_id,
                        u.ability,
                        u.slot,
                        u.quality,
                        u.low_rate,
                        u.cast_x,
                        u.cast_y,
                        u.cast_z,
                        u.view_x,
                        u.view_y,
                        u.view_z,
                        u.vel_x,
                        u.vel_y,
                        u.vel_z,
                        u.est_x,
                        u.est_y,
                        u.family,
                        u.confidence,
                        u.capped,
                    )
                    for u in casts_list
                ],
            )

        if damage_list:
            conn.executemany(
                """
                INSERT INTO damage_events (
                    series_id, game_id, round_number, occurred_at,
                    source_player_id, ability, victim_id, victim_x, victim_y
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        d.series_id,
                        d.game_id,
                        d.round_number,
                        d.occurred_at,
                        d.source_player_id,
                        d.ability,
                        d.victim_id,
                        d.victim_x,
                        d.victim_y,
                    )
                    for d in damage_list
                ],
            )

        conn.execute(
            """
            INSERT INTO processed_series (series_id, code_version, processed_at, n_rounds)
            VALUES (?, ?, ?, ?)
            """,
            [sid, code_version, now, len(rounds)],
        )
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
