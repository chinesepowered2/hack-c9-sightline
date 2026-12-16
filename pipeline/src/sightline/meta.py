"""Series selection and metadata loading from GRID meta CSV tables."""

from __future__ import annotations

import csv
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

Scope = Literal["seed", "all"]

SEED_TEAM_IDS: frozenset[str] = frozenset({"79", "3429"})
DEFAULT_DATA_DIR_NAME = "stl-hackathon-2026-grid-starter"


@dataclass(frozen=True)
class SeriesMeta:
    """Metadata row for a VALORANT series from val/series.csv."""

    series_id: str
    event: str
    stage: str
    scheduled_start: str
    teams: str
    feed_path: Path
    supplement_path: Path | None


@dataclass(frozen=True)
class GameMeta:
    """Metadata row for a VALORANT game from meta/games.csv."""

    series_id: str
    game_id: str
    game_number: int
    map_name: str
    patch: str
    started_at: str
    finished: bool
    winner_team_id: str | None
    team1_id: str
    team1_name: str
    team1_side: str
    team1_score: int
    team2_id: str
    team2_name: str
    team2_side: str
    team2_score: int
    session: int
    session_valid: bool
    grid_map_name: str | None = None
    map_min_x: float | None = None
    map_max_x: float | None = None
    map_min_y: float | None = None
    map_max_y: float | None = None


@dataclass(frozen=True)
class RosterEntry:
    """Metadata row for a player in a game from meta/rosters.csv."""

    series_id: str
    game_id: str
    team_id: str
    player_id: str
    character_id: str
    character_name: str
    side: str
    session: int


def resolve_data_dir(explicit: Path | None = None) -> Path:
    """Resolve the GRID starter data directory from argument, STL_DATA_DIR, or sibling default."""
    if explicit is not None:
        return explicit.resolve()
    env_val = os.environ.get("STL_DATA_DIR")
    if env_val:
        return Path(env_val).resolve()
    candidates = [
        Path("..") / DEFAULT_DATA_DIR_NAME,
        Path("..") / ".." / DEFAULT_DATA_DIR_NAME,
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate.resolve()
    return candidates[0].resolve()


def _parse_bool(value: str) -> bool:
    return value.strip().lower() == "true"


def _parse_int(value: str, default: int = 0) -> int:
    stripped = value.strip()
    if not stripped:
        return default
    return int(stripped)


def load_val_series(data_dir: Path) -> dict[str, SeriesMeta]:
    """Load VALORANT series index from val/series.csv keyed by series_id."""
    series_csv = data_dir / "val" / "series.csv"
    result: dict[str, SeriesMeta] = {}
    with series_csv.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            sid = row["series_id"].strip()
            supp_rel = row.get("ability_supplement", "").strip()
            result[sid] = SeriesMeta(
                series_id=sid,
                event=row.get("event", "").strip(),
                stage=row.get("stage", "").strip(),
                scheduled_start=row.get("scheduled_start", "").strip(),
                teams=row.get("teams", "").strip(),
                feed_path=data_dir / row["file"].strip(),
                supplement_path=(data_dir / supp_rel) if supp_rel else None,
            )
    return result


def load_val_games(data_dir: Path) -> list[GameMeta]:
    """Load VALORANT games from meta/games.csv."""
    games_csv = data_dir / "meta" / "games.csv"
    games: list[GameMeta] = []
    with games_csv.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("title", "").strip() != "val":
                continue
            winner_raw = row.get("winner_team_id", "").strip()
            games.append(
                GameMeta(
                    series_id=row["series_id"].strip(),
                    game_id=row["game_id"].strip(),
                    game_number=_parse_int(row.get("game_number", "")),
                    map_name=row.get("map", "").strip(),
                    patch=row.get("patch", "").strip(),
                    started_at=row.get("started_at", "").strip(),
                    finished=_parse_bool(row.get("finished", "")),
                    winner_team_id=winner_raw if winner_raw else None,
                    team1_id=row.get("team1_id", "").strip(),
                    team1_name=row.get("team1_name", "").strip(),
                    team1_side=row.get("team1_side", "").strip(),
                    team1_score=_parse_int(row.get("team1_score", "")),
                    team2_id=row.get("team2_id", "").strip(),
                    team2_name=row.get("team2_name", "").strip(),
                    team2_side=row.get("team2_side", "").strip(),
                    team2_score=_parse_int(row.get("team2_score", "")),
                    session=_parse_int(row.get("session", ""), default=1),
                    session_valid=_parse_bool(row.get("session_valid", "")),
                )
            )
    return games


def load_val_rosters(data_dir: Path) -> dict[tuple[str, str], dict[str, RosterEntry]]:
    """Load VALORANT rosters from meta/rosters.csv keyed by (series_id, game_id) -> player_id."""
    rosters_csv = data_dir / "meta" / "rosters.csv"
    rosters: dict[tuple[str, str], dict[str, RosterEntry]] = {}
    with rosters_csv.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("title", "").strip() != "val":
                continue
            sid = row["series_id"].strip()
            gid = row["game_id"].strip()
            pid = row["player_id"].strip()
            entry = RosterEntry(
                series_id=sid,
                game_id=gid,
                team_id=row.get("team_id", "").strip(),
                player_id=pid,
                character_id=row.get("character_id", "").strip(),
                character_name=row.get("character_name", "").strip(),
                side=row.get("side", "").strip(),
                session=_parse_int(row.get("session", ""), default=1),
            )
            rosters.setdefault((sid, gid), {})[pid] = entry
    return rosters


def select_series(
    series_index: dict[str, SeriesMeta],
    games: list[GameMeta],
    scope: Scope = "seed",
    seed_team_ids: frozenset[str] = SEED_TEAM_IDS,
) -> tuple[list[SeriesMeta], dict[str, list[GameMeta]]]:
    """Select valid VALORANT series and their valid games according to scope."""
    if scope == "seed":
        opponent_ids: set[str] = set()
        for game in games:
            if game.team1_id in seed_team_ids and game.team2_id:
                opponent_ids.add(game.team2_id)
            if game.team2_id in seed_team_ids and game.team1_id:
                opponent_ids.add(game.team1_id)
        target_teams = set(seed_team_ids) | opponent_ids
        candidate_series_ids = {
            game.series_id
            for game in games
            if game.team1_id in target_teams or game.team2_id in target_teams
        }
    else:
        candidate_series_ids = set(series_index.keys())

    valid_games_by_series: dict[str, list[GameMeta]] = {}
    for game in games:
        if not game.session_valid:
            continue
        if game.series_id in candidate_series_ids:
            valid_games_by_series.setdefault(game.series_id, []).append(game)

    selected: list[SeriesMeta] = []
    for sid in sorted(valid_games_by_series.keys()):
        meta = series_index.get(sid)
        if meta is not None and meta.feed_path.exists():
            selected.append(meta)

    return selected, valid_games_by_series
