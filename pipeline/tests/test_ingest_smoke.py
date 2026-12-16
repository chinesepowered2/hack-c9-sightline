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
def test_stub_subcommands_exit_2(subcmd: str, capsys: pytest.CaptureFixture[str]) -> None:
    rc = main([subcmd])
    captured = capsys.readouterr()
    assert rc == 2
    assert "not implemented yet" in captured.err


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
