"""Data policy enforcement tests for static JSON exports (docs/data-policy.md)."""

from __future__ import annotations

import gzip
import json
import re
from pathlib import Path
from typing import Any

import pytest

from sightline import CODE_VERSION
from sightline.build import UTILITY_BINS, GridSpec, build_aggregates
from sightline.cli import main
from sightline.db import open_db, write_series_transaction
from sightline.export import run_export
from sightline.meta import GameMeta, SeriesMeta, resolve_data_dir
from sightline.movement import MoveTickRecord, OpStretchRecord
from sightline.replay import (
    KillRecord,
    PlayerRoundRecord,
    RoundRecord,
    TeamEconomyRecord,
    UtilityCastRecord,
)

UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)

FORBIDDEN_KEYS: frozenset[str] = frozenset(
    {
        "series_id",
        "game_id",
        "grid_event_id",
        "eventId",
        "event_id",
        "occurredAt",
        "occurred_at",
        "sequenceNumber",
        "sequence_number",
    }
)

TOP_LEVEL_ALLOWLIST: dict[str, set[str]] = {
    "manifest": {
        "code_version",
        "generated_at",
        "compression",
        "min_sample_default",
        "width_bins",
        "density_bins",
        "pruned_dimensions",
        "demo",
        "teams",
        "maps",
        "validation",
        "counts",
        "files",
    },
    "density": {"map", "width", "height", "bounds", "total_ticks", "values"},
    "callouts": {"map", "width_bins", "bounds", "method", "callouts"},
    "team_map": {
        "team_id",
        "team_name",
        "map",
        "width_bins",
        "bounds",
        "pruned_dimensions",
        "cell_schema",
        "margins",
        "ability_margins",
        "groups",
        "cells",
        "fingerprints",
        "fingerprint_coverage",
    },
    "team_op": {
        "team_id",
        "team_name",
        "map",
        "width_bins",
        "bounds",
        "raw_stretches",
        "merged_stretches",
        "buy_rates",
        "player_buy_rates",
        "holders",
        "windows",
        "handoffs",
    },
    "team_pistol": {"team_id", "team_name", "maps"},
    "counter": {"team_id", "team_name", "min_support", "min_rounds", "cards"},
    "selfscout": {"team_id", "team_name", "seasons", "maps"},
}

DATA_DIR = resolve_data_dir()
HAS_DATA = (DATA_DIR / "val" / "series.csv").exists() and (DATA_DIR / "meta" / "games.csv").exists()


def _classify_export_file(rel_path: str) -> str:
    if rel_path.endswith(".json.gz"):
        rel_path = rel_path[: -len(".gz")]
    if rel_path == "manifest.json":
        return "manifest"
    if rel_path.startswith("maps/") and rel_path.endswith("/density.json"):
        return "density"
    if rel_path.startswith("maps/") and rel_path.endswith("/callouts.json"):
        return "callouts"
    if rel_path.startswith("teams/") and "/maps/" in rel_path:
        return "team_map"
    if rel_path.startswith("teams/") and "/op/" in rel_path:
        return "team_op"
    if rel_path.startswith("teams/") and rel_path.endswith("/pistol.json"):
        return "team_pistol"
    if rel_path.startswith("counter/"):
        return "counter"
    if rel_path.startswith("selfscout/"):
        return "selfscout"
    raise AssertionError(f"Unexpected exported file path: {rel_path}")


def _scan_no_uuid_or_forbidden_keys(obj: Any, path_ctx: str) -> int:
    """Recursively assert no UUIDs or forbidden keys; return count of numeric position pairs."""
    pos_pairs = 0
    if isinstance(obj, dict):
        if "cx" in obj and "cy" in obj:
            pos_pairs += 1
        for k, v in obj.items():
            assert isinstance(k, str)
            assert k not in FORBIDDEN_KEYS, f"Forbidden key {k!r} in {path_ctx}"
            assert UUID_RE.search(k) is None, f"UUID-like key {k!r} in {path_ctx}"
            pos_pairs += _scan_no_uuid_or_forbidden_keys(v, f"{path_ctx}.{k}")
    elif isinstance(obj, list):
        if (
            len(obj) == 5
            and isinstance(obj[0], int)
            and isinstance(obj[1], (int, float))
            and isinstance(obj[2], (int, float))
        ):
            pos_pairs += 1
        for item in obj:
            pos_pairs += _scan_no_uuid_or_forbidden_keys(item, path_ctx)
    elif isinstance(obj, str):
        assert UUID_RE.search(obj) is None, f"UUID-like string {obj!r} in {path_ctx}"
    return pos_pairs


def _lattice_sets(bounds: dict[str, Any], width_bins: int) -> tuple[set[float], set[float]]:
    grid = GridSpec(
        min_x=float(bounds["min_x"]),
        max_x=float(bounds["max_x"]),
        min_y=float(bounds["min_y"]),
        max_y=float(bounds["max_y"]),
        n_bins=width_bins,
    )
    xs = {grid.bin_center(ix, 0)[0] for ix in range(width_bins)}
    ys = {grid.bin_center(0, iy)[1] for iy in range(width_bins)}
    return xs, ys


def _read_export_json(path: Path) -> Any:
    if path.name.endswith(".json.gz"):
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            return json.load(handle)
    return json.loads(path.read_text(encoding="utf-8"))


def assert_export_dir_complies_with_policy(export_dir: Path) -> None:
    """Enforce docs/data-policy.md across every JSON file in export_dir."""
    json_files = sorted(
        [*export_dir.rglob("*.json"), *export_dir.rglob("*.json.gz")]
    )
    assert len(json_files) > 0, "No JSON files exported"

    manifest_path = export_dir / "manifest.json"
    assert manifest_path.exists()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["min_sample_default"] == 8
    assert manifest["width_bins"] == UTILITY_BINS
    assert manifest["code_version"] == CODE_VERSION
    assert manifest["compression"] == "gzip"
    for entry in manifest["files"]:
        if entry != "manifest.json":
            assert entry.endswith(".json.gz"), f"Uncompressed data file listed: {entry}"

    for jf in json_files:
        rel = jf.relative_to(export_dir).as_posix()
        kind = _classify_export_file(rel)
        if kind != "manifest":
            assert rel.endswith(".json.gz"), f"Data file not gzipped: {rel}"
        data = _read_export_json(jf)
        assert isinstance(data, dict)

        allowed = TOP_LEVEL_ALLOWLIST[kind]
        unknown = set(data.keys()) - allowed
        assert not unknown, f"Unknown top-level keys {unknown} in {rel}"

        pos_pairs = _scan_no_uuid_or_forbidden_keys(data, rel)
        assert pos_pairs <= 200_000, f"Event-row guard exceeded ({pos_pairs}) in {rel}"

        if kind == "team_map":
            xs, ys = _lattice_sets(data["bounds"], int(data["width_bins"]))
            for key, margin in data["ability_margins"].items():
                parts = key.split("|")
                assert len(parts) == 3 and parts[1] in {"attacker", "defender", "unknown"}
                assert parts[2] in {"cast", "landing"}
                assert isinstance(margin["n_rounds"], int) and margin["n_rounds"] >= 0
                assert isinstance(margin["n_matches"], int) and margin["n_matches"] >= 0
            for g in data["groups"]:
                assert isinstance(g["n_rounds"], int) and g["n_rounds"] >= 0
                assert isinstance(g["n_matches"], int) and g["n_matches"] >= 0
            for cell in data["cells"]:
                assert len(cell) == 5
                assert float(cell[1]) in xs, f"cx={cell[1]} off lattice in {rel}"
                assert float(cell[2]) in ys, f"cy={cell[2]} off lattice in {rel}"
            for fp in data["fingerprints"]:
                assert int(fp["n_casts"]) >= 4, f"Fingerprint support < 4 in {rel}"
                assert float(fp["cx"]) in xs, f"fp cx={fp['cx']} off lattice in {rel}"
                assert float(fp["cy"]) in ys, f"fp cy={fp['cy']} off lattice in {rel}"

        if kind == "team_op":
            xs, ys = _lattice_sets(data["bounds"], int(data["width_bins"]))
            for win in data["windows"]:
                for cl in [*win["clusters"], *win["callouts"]]:
                    assert int(cl["n_stretches"]) >= 4, f"Op cluster support < 4 in {rel}"
                    assert float(cl["cx"]) in xs, f"op cx={cl['cx']} off lattice in {rel}"
                    assert float(cl["cy"]) in ys, f"op cy={cl['cy']} off lattice in {rel}"
                for co in win["callouts"]:
                    assert int(co["n_rounds"]) <= int(win["n_rounds"]), (
                        f"Callout rounds exceed window rounds in {rel}"
                    )


def test_export_policy_on_synthetic_db(tmp_path: Path) -> None:
    db_path = tmp_path / "synth.duckdb"
    conn = open_db(db_path)
    try:
        gid = "e30a6206-cd5a-4d47-866c-42debcd5cffe"
        rounds = [
            RoundRecord(
                series_id="900001",
                game_id=gid,
                round_number=r,
                started_at="2026-02-01T10:00:00Z",
                ended_at="2026-02-01T10:01:30Z",
                start_clock_seconds=100,
                end_clock_seconds=10,
                finished=True,
                winner_team_id="79",
                team1_id="79",
                team1_side="defender",
                team2_id="80",
                team2_side="attacker",
                bomb_planted_at="2026-02-01T10:00:50Z",
                round_type="pistol" if r == 1 else "full",
                freezetime_ended_at="2026-02-01T10:00:30Z",
                bomb_plant_x=4000.0 if r % 2 == 0 else 800.0,
                bomb_plant_y=4000.0 if r % 2 == 0 else 800.0,
            )
            for r in range(1, 11)
        ]
        econ = [
            TeamEconomyRecord(
                series_id="900001",
                game_id=gid,
                round_number=r,
                team_id="79",
                side="defender",
                money=5000,
                loadout_value=20000,
                round_type="pistol" if r == 1 else "full",
            )
            for r in range(1, 11)
        ]
        pr = [
            PlayerRoundRecord(
                series_id="900001",
                game_id=gid,
                round_number=r,
                player_id="101",
                team_id="79",
                character_id="cypher",
                alive=True,
                kills=1,
                deaths=0,
                has_operator=(r >= 3),
                has_odin=False,
                player_name="Alpha",
            )
            for r in range(1, 11)
        ]
        casts = [
            UtilityCastRecord(
                series_id="900001",
                game_id=gid,
                grid_event_id=f"11111111-2222-3333-4444-{r:012d}",
                occurred_at="2026-02-01T10:00:35Z",
                round_number=r,
                t_round_seconds=5.0,
                phase="pre",
                player_id="101",
                team_id="79",
                side="defender",
                character_id="cypher",
                ability="trapwire",
                slot="ability1",
                quality="ok",
                low_rate=False,
                cast_x=3900.0,
                cast_y=3900.0,
                cast_z=160.0,
                view_x=0.7,
                view_y=0.7,
                view_z=-0.2,
                vel_x=0.0,
                vel_y=0.0,
                vel_z=0.0,
                est_x=4020.0 + r * 5.0,
                est_y=4010.0 + r * 5.0,
                family="place",
                confidence=0.8,
                capped=False,
            )
            for r in range(1, 11)
        ]
        ticks = [
            MoveTickRecord(
                series_id="900001",
                game_id=gid,
                round_number=1,
                t_round_seconds=-5,
                phase="freeze",
                player_id="101",
                team_id="79",
                side="defender",
                character_id="cypher",
                x=200.0,
                y=200.0,
                z=0.0,
                view_x=1.0,
                view_y=0.0,
                speed_cm_s=0.0,
                low_rate=False,
                has_operator=False,
            ),
            MoveTickRecord(
                series_id="900001",
                game_id=gid,
                round_number=1,
                t_round_seconds=-5,
                phase="freeze",
                player_id="201",
                team_id="80",
                side="attacker",
                character_id="jett",
                x=4600.0,
                y=4600.0,
                z=0.0,
                view_x=-1.0,
                view_y=0.0,
                speed_cm_s=0.0,
                low_rate=False,
                has_operator=False,
            ),
        ]
        stretches = [
            OpStretchRecord(
                series_id="900001",
                game_id=gid,
                round_number=r,
                player_id="101",
                team_id="79",
                side="defender",
                character_id="cypher",
                t_start=2,
                t_end=15,
                mean_x=3950.0,
                mean_y=3950.0,
                path_length_cm=200.0,
                net_displacement_cm=100.0,
                n_op_kills=1,
                died_holding=False,
                low_rate=False,
            )
            for r in range(3, 10)
        ]
        kills = [
            KillRecord(
                series_id="900001",
                game_id=gid,
                round_number=1,
                occurred_at="2026-02-01T10:00:40Z",
                t_round_seconds=10.0,
                killer_id="101",
                killer_team_id="79",
                victim_id="201",
                victim_team_id="80",
                weapon="ghost",
                killer_x=1000.0,
                killer_y=1000.0,
                victim_x=1200.0,
                victim_y=1200.0,
                phase="pre",
            )
        ]
        write_series_transaction(
            conn=conn,
            series_meta=SeriesMeta(
                series_id="900001",
                event="Synthetic Cup",
                stage="Playoffs",
                scheduled_start="2026-02-01T10:00:00Z",
                teams="Cloud9 vs Rival",
                feed_path=tmp_path / "f.zst",
                supplement_path=None,
            ),
            games_meta=[
                GameMeta(
                    series_id="900001",
                    game_id=gid,
                    game_number=1,
                    map_name="haven",
                    patch="10.04",
                    started_at="2026-02-01T10:00:00Z",
                    finished=True,
                    winner_team_id="79",
                    team1_id="79",
                    team1_name="Cloud9",
                    team1_side="defender",
                    team1_score=10,
                    team2_id="80",
                    team2_name="Rival",
                    team2_side="attacker",
                    team2_score=0,
                    session=1,
                    session_valid=True,
                    grid_map_name="haven",
                    map_min_x=0.0,
                    map_max_x=4800.0,
                    map_min_y=0.0,
                    map_max_y=4800.0,
                )
            ],
            rounds=rounds,
            team_economy=econ,
            player_rounds=pr,
            code_version=CODE_VERSION,
            utility_casts=casts,
            kills=kills,
            move_ticks=ticks,
            op_stretches=stretches,
        )
    finally:
        conn.close()

    build_dir = tmp_path / "build"
    export_dir = tmp_path / "export"
    build_aggregates(db_path=db_path, out_dir=build_dir)
    run_export(build_dir=build_dir, out_dir=export_dir)
    assert_export_dir_complies_with_policy(export_dir)


@pytest.mark.skipif(not HAS_DATA, reason="STL_DATA_DIR not available")
def test_export_policy_on_smoke_series(tmp_path: Path) -> None:
    db_path = tmp_path / "smoke_policy.duckdb"
    build_dir = tmp_path / "build"
    export_dir = tmp_path / "export"

    rc_ing = main(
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
    assert rc_ing == 0

    rc_bld = main(["build", "--db", str(db_path), "--out", str(build_dir)])
    assert rc_bld == 0

    rc_exp = main(
        [
            "export",
            "--db",
            str(db_path),
            "--build",
            str(build_dir),
            "--out",
            str(export_dir),
        ]
    )
    assert rc_exp == 0

    assert_export_dir_complies_with_policy(export_dir)
