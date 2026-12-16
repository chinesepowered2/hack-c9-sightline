"""DuckDB schema management and transactional per-series storage."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import duckdb

from sightline.meta import GameMeta, SeriesMeta
from sightline.movement import MoveTickRecord, OpStretchRecord
from sightline.replay import (
    DamageEventRecord,
    KillRecord,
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
    map_name VARCHAR,
    map_min_x DOUBLE,
    map_max_x DOUBLE,
    map_min_y DOUBLE,
    map_max_y DOUBLE,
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
    bomb_plant_x DOUBLE,
    bomb_plant_y DOUBLE,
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
    has_operator BOOLEAN DEFAULT FALSE,
    has_odin BOOLEAN DEFAULT FALSE,
    player_name VARCHAR,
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

CREATE TABLE IF NOT EXISTS kills (
    series_id VARCHAR,
    game_id VARCHAR,
    round_number INTEGER,
    occurred_at VARCHAR,
    t_round_seconds DOUBLE,
    killer_id VARCHAR,
    killer_team_id VARCHAR,
    victim_id VARCHAR,
    victim_team_id VARCHAR,
    weapon VARCHAR,
    killer_x DOUBLE,
    killer_y DOUBLE,
    victim_x DOUBLE,
    victim_y DOUBLE,
    phase VARCHAR
);

CREATE TABLE IF NOT EXISTS move_ticks (
    series_id VARCHAR,
    game_id VARCHAR,
    round_number INTEGER,
    t_round_seconds INTEGER,
    phase VARCHAR,
    player_id VARCHAR,
    team_id VARCHAR,
    side VARCHAR,
    character_id VARCHAR,
    x DOUBLE,
    y DOUBLE,
    z DOUBLE,
    view_x DOUBLE,
    view_y DOUBLE,
    speed_cm_s DOUBLE,
    low_rate BOOLEAN,
    has_operator BOOLEAN,
    PRIMARY KEY (series_id, game_id, round_number, player_id, t_round_seconds)
);

CREATE TABLE IF NOT EXISTS op_stretches (
    series_id VARCHAR,
    game_id VARCHAR,
    round_number INTEGER,
    player_id VARCHAR,
    team_id VARCHAR,
    side VARCHAR,
    character_id VARCHAR,
    t_start INTEGER,
    t_end INTEGER,
    mean_x DOUBLE,
    mean_y DOUBLE,
    path_length_cm DOUBLE,
    net_displacement_cm DOUBLE,
    n_op_kills INTEGER,
    died_holding BOOLEAN,
    low_rate BOOLEAN,
    PRIMARY KEY (series_id, game_id, round_number, player_id, t_start)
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
    conn.execute("ALTER TABLE rounds ADD COLUMN IF NOT EXISTS bomb_plant_x DOUBLE")
    conn.execute("ALTER TABLE rounds ADD COLUMN IF NOT EXISTS bomb_plant_y DOUBLE")
    conn.execute(
        "ALTER TABLE player_rounds ADD COLUMN IF NOT EXISTS has_operator BOOLEAN DEFAULT FALSE"
    )
    conn.execute(
        "ALTER TABLE player_rounds ADD COLUMN IF NOT EXISTS has_odin BOOLEAN DEFAULT FALSE"
    )
    conn.execute("ALTER TABLE player_rounds ADD COLUMN IF NOT EXISTS player_name VARCHAR")
    conn.execute("ALTER TABLE games_meta ADD COLUMN IF NOT EXISTS map_name VARCHAR")
    conn.execute("ALTER TABLE games_meta ADD COLUMN IF NOT EXISTS map_min_x DOUBLE")
    conn.execute("ALTER TABLE games_meta ADD COLUMN IF NOT EXISTS map_max_x DOUBLE")
    conn.execute("ALTER TABLE games_meta ADD COLUMN IF NOT EXISTS map_min_y DOUBLE")
    conn.execute("ALTER TABLE games_meta ADD COLUMN IF NOT EXISTS map_max_y DOUBLE")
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
    kills: list[KillRecord] | None = None,
    move_ticks: list[MoveTickRecord] | None = None,
    op_stretches: list[OpStretchRecord] | None = None,
) -> None:
    """Atomically replace and record all derived rows for a single series."""
    sid = series_meta.series_id
    now = datetime.now(tz=UTC)
    casts_list = utility_casts or []
    damage_list = damage_events or []
    kills_list = kills or []
    ticks_list = move_ticks or []
    stretches_list = op_stretches or []
    conn.execute("BEGIN TRANSACTION")
    try:
        conn.execute("DELETE FROM op_stretches WHERE series_id = ?", [sid])
        conn.execute("DELETE FROM move_ticks WHERE series_id = ?", [sid])
        conn.execute("DELETE FROM kills WHERE series_id = ?", [sid])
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
                    team2_id, team2_name, team2_side, team2_score, session,
                    map_name, map_min_x, map_max_x, map_min_y, map_max_y
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                        g.grid_map_name or g.map_name,
                        g.map_min_x,
                        g.map_max_x,
                        g.map_min_y,
                        g.map_max_y,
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
                    round_type, freezetime_ended_at, bomb_plant_x, bomb_plant_y
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                        r.bomb_plant_x,
                        r.bomb_plant_y,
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
                    character_id, alive, kills, deaths,
                    has_operator, has_odin, player_name
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                        p.has_operator,
                        p.has_odin,
                        p.player_name,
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

        if kills_list:
            conn.executemany(
                """
                INSERT INTO kills (
                    series_id, game_id, round_number, occurred_at, t_round_seconds,
                    killer_id, killer_team_id, victim_id, victim_team_id, weapon,
                    killer_x, killer_y, victim_x, victim_y, phase
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        k.series_id,
                        k.game_id,
                        k.round_number,
                        k.occurred_at,
                        k.t_round_seconds,
                        k.killer_id,
                        k.killer_team_id,
                        k.victim_id,
                        k.victim_team_id,
                        k.weapon,
                        k.killer_x,
                        k.killer_y,
                        k.victim_x,
                        k.victim_y,
                        k.phase,
                    )
                    for k in kills_list
                ],
            )

        if ticks_list:
            conn.executemany(
                """
                INSERT INTO move_ticks (
                    series_id, game_id, round_number, t_round_seconds, phase,
                    player_id, team_id, side, character_id,
                    x, y, z, view_x, view_y, speed_cm_s, low_rate, has_operator
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        tk.series_id,
                        tk.game_id,
                        tk.round_number,
                        tk.t_round_seconds,
                        tk.phase,
                        tk.player_id,
                        tk.team_id,
                        tk.side,
                        tk.character_id,
                        tk.x,
                        tk.y,
                        tk.z,
                        tk.view_x,
                        tk.view_y,
                        tk.speed_cm_s,
                        tk.low_rate,
                        tk.has_operator,
                    )
                    for tk in ticks_list
                ],
            )

        if stretches_list:
            conn.executemany(
                """
                INSERT INTO op_stretches (
                    series_id, game_id, round_number, player_id, team_id, side, character_id,
                    t_start, t_end, mean_x, mean_y, path_length_cm, net_displacement_cm,
                    n_op_kills, died_holding, low_rate
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        st.series_id,
                        st.game_id,
                        st.round_number,
                        st.player_id,
                        st.team_id,
                        st.side,
                        st.character_id,
                        st.t_start,
                        st.t_end,
                        st.mean_x,
                        st.mean_y,
                        st.path_length_cm,
                        st.net_displacement_cm,
                        st.n_op_kills,
                        st.died_holding,
                        st.low_rate,
                    )
                    for st in stretches_list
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
