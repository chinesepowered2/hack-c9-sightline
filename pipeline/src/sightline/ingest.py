"""Parallel, incremental, and resumable ingest runner for GRID VALORANT feeds."""

from __future__ import annotations

import logging
import multiprocessing
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

from sightline import CODE_VERSION
from sightline.db import get_processed_series, open_db, write_series_transaction
from sightline.meta import (
    GameMeta,
    RosterEntry,
    Scope,
    SeriesMeta,
    load_val_games,
    load_val_rosters,
    load_val_series,
    select_series,
)
from sightline.reader import stream_envelopes
from sightline.replay import (
    PlayerRoundRecord,
    RoundRecord,
    TeamEconomyRecord,
    replay_envelopes,
)

LOGGER = logging.getLogger("sightline.ingest")


@dataclass(frozen=True)
class SeriesIngestOutput:
    """Compact per-series worker output returned to the main DB writer process."""

    series_meta: SeriesMeta
    games_meta: list[GameMeta]
    rounds: list[RoundRecord]
    team_economy: list[TeamEconomyRecord]
    player_rounds: list[PlayerRoundRecord]


@dataclass(frozen=True)
class IngestSummary:
    """Summary counts from an ingest run."""

    selected_series: int
    skipped_series: int
    ingested_series: int
    ingested_rounds: int


def _process_series_worker(
    series_meta: SeriesMeta,
    games_meta: list[GameMeta],
    series_rosters: dict[tuple[str, str], dict[str, RosterEntry]],
) -> SeriesIngestOutput:
    envelopes = stream_envelopes(series_meta.feed_path)
    result = replay_envelopes(
        series_id=series_meta.series_id,
        envelopes=envelopes,
        rosters=series_rosters,
    )
    return SeriesIngestOutput(
        series_meta=series_meta,
        games_meta=games_meta,
        rounds=result.rounds,
        team_economy=result.team_economy,
        player_rounds=result.player_rounds,
    )


def run_ingest(
    data_dir: Path,
    db_path: Path,
    scope: Scope = "seed",
    limit: int | None = None,
    workers: int = 4,
    code_version: str = CODE_VERSION,
) -> IngestSummary:
    """Stream selected VALORANT series in parallel and write derived tables to DuckDB."""
    series_index = load_val_series(data_dir)
    games = load_val_games(data_dir)
    rosters = load_val_rosters(data_dir)
    selected, games_by_series = select_series(series_index, games, scope=scope)

    if limit is not None:
        selected = selected[:limit]

    conn = open_db(db_path)
    try:
        already_done = get_processed_series(conn, code_version)
        pending = [s for s in selected if s.series_id not in already_done]
        skipped = len(selected) - len(pending)

        for s in selected:
            if s.series_id in already_done:
                LOGGER.info("series=%s status=skipped reason=already_processed", s.series_id)

        ingested_series = 0
        ingested_rounds = 0

        if not pending:
            LOGGER.info(
                "Ingest complete: ingested=0 rounds=0 skipped=%d selected=%d",
                skipped,
                len(selected),
            )
            return IngestSummary(
                selected_series=len(selected),
                skipped_series=skipped,
                ingested_series=0,
                ingested_rounds=0,
            )

        max_workers = max(1, min(workers, len(pending)))
        if max_workers == 1:
            for s in pending:
                s_rosters = {k: v for k, v in rosters.items() if k[0] == s.series_id}
                output = _process_series_worker(s, games_by_series.get(s.series_id, []), s_rosters)
                write_series_transaction(
                    conn=conn,
                    series_meta=output.series_meta,
                    games_meta=output.games_meta,
                    rounds=output.rounds,
                    team_economy=output.team_economy,
                    player_rounds=output.player_rounds,
                    code_version=code_version,
                )
                ingested_series += 1
                ingested_rounds += len(output.rounds)
                LOGGER.info(
                    "series=%s games=%d rounds=%d status=ingested",
                    output.series_meta.series_id,
                    len(output.games_meta),
                    len(output.rounds),
                )
        else:
            mp_ctx = multiprocessing.get_context("spawn")
            with ProcessPoolExecutor(max_workers=max_workers, mp_context=mp_ctx) as executor:
                future_to_sid = {}
                for s in pending:
                    s_rosters = {k: v for k, v in rosters.items() if k[0] == s.series_id}
                    fut = executor.submit(
                        _process_series_worker,
                        s,
                        games_by_series.get(s.series_id, []),
                        s_rosters,
                    )
                    future_to_sid[fut] = s.series_id

                for fut in as_completed(future_to_sid):
                    output = fut.result()
                    write_series_transaction(
                        conn=conn,
                        series_meta=output.series_meta,
                        games_meta=output.games_meta,
                        rounds=output.rounds,
                        team_economy=output.team_economy,
                        player_rounds=output.player_rounds,
                        code_version=code_version,
                    )
                    ingested_series += 1
                    ingested_rounds += len(output.rounds)
                    LOGGER.info(
                        "series=%s games=%d rounds=%d status=ingested",
                        output.series_meta.series_id,
                        len(output.games_meta),
                        len(output.rounds),
                    )

        LOGGER.info(
            "Ingest complete: ingested=%d rounds=%d skipped=%d selected=%d",
            ingested_series,
            ingested_rounds,
            skipped,
            len(selected),
        )
        return IngestSummary(
            selected_series=len(selected),
            skipped_series=skipped,
            ingested_series=ingested_series,
            ingested_rounds=ingested_rounds,
        )
    finally:
        conn.close()
