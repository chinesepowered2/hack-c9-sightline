"""DuckDB schema management and transactional per-series storage."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import duckdb

from sightline.meta import GameMeta, SeriesMeta
from sightline.replay import PlayerRoundRecord, RoundRecord, TeamEconomyRecord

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
) -> None:
    """Atomically replace and record all derived rows for a single series."""
    sid = series_meta.series_id
    now = datetime.now(tz=UTC)
    conn.execute("BEGIN TRANSACTION")
    try:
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
                    team1_id, team1_side, team2_id, team2_side, bomb_planted_at, round_type
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
