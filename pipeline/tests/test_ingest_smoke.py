"""Smoke tests for CLI subcommands and real-data incremental ingest."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest

from sightline.cli import main
from sightline.ingest import run_ingest
from sightline.meta import resolve_data_dir

DATA_DIR = resolve_data_dir()
HAS_DATA = (DATA_DIR / "val" / "series.csv").exists() and (DATA_DIR / "meta" / "games.csv").exists()


@pytest.mark.parametrize("subcmd", ["build", "export"])
def test_build_and_export_subcommands_registered(
    subcmd: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main([subcmd, "--help"])
    assert exc_info.value.code == 0
    captured = capsys.readouterr()
    assert "--out" in captured.out


@pytest.mark.skipif(not HAS_DATA, reason="STL_DATA_DIR not available")
def test_real_data_ingest_smoke_and_resume(tmp_path: Path) -> None:
    db_path = tmp_path / "smoke.duckdb"

    rc1 = main(
        [
            "ingest",
            "--limit",
            "2",
            "--scope",
            "seed",
            "--workers",
            "2",
            "--data-dir",
            str(DATA_DIR),
            "--db",
            str(db_path),
        ]
    )
    assert rc1 == 0

    conn = duckdb.connect(str(db_path), read_only=True)
    try:
        round_rows = conn.execute("SELECT finished, winner_team_id FROM rounds").fetchall()
        assert len(round_rows) > 0
        for finished, winner_team_id in round_rows:
            assert (winner_team_id is not None) or (finished is False)

        processed_before = conn.execute(
            "SELECT series_id, processed_at, n_rounds FROM processed_series ORDER BY series_id"
        ).fetchall()
        assert len(processed_before) == 2
        assert conn.execute("SELECT COUNT(*) FROM team_economy").fetchone() is not None
        assert conn.execute("SELECT COUNT(*) FROM player_rounds").fetchone() is not None
    finally:
        conn.close()

    summary2 = run_ingest(
        data_dir=DATA_DIR,
        db_path=db_path,
        scope="seed",
        limit=2,
        workers=2,
    )
    assert summary2.ingested_series == 0
    assert summary2.skipped_series == 2

    conn2 = duckdb.connect(str(db_path), read_only=True)
    try:
        processed_after = conn2.execute(
            "SELECT series_id, processed_at, n_rounds FROM processed_series ORDER BY series_id"
        ).fetchall()
        assert processed_after == processed_before
    finally:
        conn2.close()


@pytest.mark.skipif(not HAS_DATA, reason="STL_DATA_DIR not available")
def test_real_data_utility_casts_and_validate_smoke(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from sightline.reader import stream_envelopes

    db_path = tmp_path / "smoke_2972883.duckdb"
    rc_ingest = main(
        [
            "ingest",
            "--series-id",
            "2972883",
            "--limit",
            "1",
            "--scope",
            "seed",
            "--workers",
            "1",
            "--data-dir",
            str(DATA_DIR),
            "--db",
            str(db_path),
        ]
    )
    assert rc_ingest == 0

    bounds_by_game: dict[str, tuple[float, float, float, float]] = {}
    feed_path = DATA_DIR / "val" / "events_2972883_grid.jsonl.zst"
    for envelope in stream_envelopes(feed_path):
        for event in envelope.get("events", []):
            if not isinstance(event, dict) or not event.get("includesFullState"):
                continue
            state = event.get("seriesState")
            if not isinstance(state, dict):
                continue
            for game in state.get("games", []):
                if not isinstance(game, dict) or game.get("id") is None:
                    continue
                gid = str(game["id"])
                if gid in bounds_by_game:
                    continue
                bounds = (game.get("map") or {}).get("bounds")
                if isinstance(bounds, dict):
                    bmin = bounds.get("min") or {}
                    bmax = bounds.get("max") or {}
                    if all(k in bmin and k in bmax for k in ("x", "y")):
                        bounds_by_game[gid] = (
                            float(bmin["x"]),
                            float(bmin["y"]),
                            float(bmax["x"]),
                            float(bmax["y"]),
                        )

    conn = duckdb.connect(str(db_path), read_only=True)
    try:
        casts = conn.execute(
            "SELECT game_id, est_x, est_y, confidence FROM utility_casts"
        ).fetchall()
        assert len(casts) > 0
        for game_id, est_x, est_y, confidence in casts:
            assert 0.0 <= float(confidence) <= 1.0
            if est_x is not None and est_y is not None and str(game_id) in bounds_by_game:
                min_x, min_y, max_x, max_y = bounds_by_game[str(game_id)]
                assert min_x - 500.0 <= float(est_x) <= max_x + 500.0
                assert min_y - 500.0 <= float(est_y) <= max_y + 500.0

        freezetime_count = conn.execute(
            "SELECT COUNT(*) FROM rounds WHERE freezetime_ended_at IS NOT NULL"
        ).fetchone()
        assert freezetime_count is not None and int(freezetime_count[0]) > 0
    finally:
        conn.close()

    rc_val = main(["validate", "--all", "--db", str(db_path)])
    captured = capsys.readouterr()
    assert rc_val == 0
    assert "ability" in captured.out
    assert "trapwire" in captured.out

    conn_val = duckdb.connect(str(db_path), read_only=True)
    try:
        stat_count = conn_val.execute("SELECT COUNT(*) FROM validation_stats").fetchone()
        assert stat_count is not None and int(stat_count[0]) > 0
    finally:
        conn_val.close()
