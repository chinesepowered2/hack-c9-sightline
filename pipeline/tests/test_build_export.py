"""Unit tests for build aggregates, DBSCAN, entropy, counter rules, Op merging, and inventories."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest

from sightline import CODE_VERSION
from sightline.build import (
    GridSpec,
    MergedOpStretch,
    RawOpStretch,
    build_aggregates,
    classify_op_aggression,
    dbscan,
    extract_handoffs,
    merge_op_stretches,
    normalized_entropy,
    op_time_window,
)
from sightline.counterplans import (
    OpWindowClusterInput,
    PistolSideInput,
    SetupFingerprintInput,
    generate_counter_cards,
)
from sightline.db import open_db, write_series_transaction
from sightline.export import run_export
from sightline.meta import GameMeta, SeriesMeta
from sightline.replay import replay_envelopes


def test_grid_binning_known_answer() -> None:
    grid = GridSpec(min_x=0.0, max_x=4800.0, min_y=-2400.0, max_y=2400.0, n_bins=48)
    assert grid.step_x == pytest.approx(100.0)
    assert grid.step_y == pytest.approx(100.0)
    assert grid.bin_index(0.0, -2400.0) == (0, 0)
    assert grid.bin_center(0, 0) == (50.0, -2350.0)
    assert grid.bin_index(4800.0, 2400.0) == (47, 47)
    assert grid.bin_center(47, 47) == (4750.0, 2350.0)
    assert grid.snap(123.4, -2210.0) == (150.0, -2250.0)
    assert grid.bin_index(-999.0, 9999.0) == (0, 47)


def test_dbscan_two_blobs_and_noise() -> None:
    blob_a = np.array(
        [[100.0, 100.0], [150.0, 120.0], [180.0, 90.0], [130.0, 160.0], [110.0, 140.0]]
    )
    blob_b = np.array(
        [[3000.0, 3000.0], [3050.0, 3020.0], [3080.0, 2980.0], [3010.0, 3040.0]]
    )
    noise = np.array([[1500.0, 1500.0], [-500.0, 2000.0]])
    pts = np.vstack([blob_a, blob_b, noise])

    labels = dbscan(pts, eps=350.0, min_samples=4)
    assert len(set(labels[:5].tolist())) == 1
    assert labels[0] >= 0
    assert len(set(labels[5:9].tolist())) == 1
    assert labels[5] >= 0
    assert labels[0] != labels[5]
    assert labels[9] == -1
    assert labels[10] == -1


def test_normalized_entropy_known_values() -> None:
    assert normalized_entropy([]) is None
    assert normalized_entropy([0, 0]) is None
    assert normalized_entropy([10]) == pytest.approx(0.0)
    assert normalized_entropy([5, 5]) == pytest.approx(1.0)
    assert normalized_entropy([4, 4, 4, 4]) == pytest.approx(1.0)
    skewed = normalized_entropy([9, 1])
    assert skewed is not None
    assert 0.0 < skewed < 0.6


def test_counter_rule_threshold_edges() -> None:
    fps = {
        "haven": [
            SetupFingerprintInput(
                map_name="haven",
                side="defender",
                player="p1",
                agent="cypher",
                ability="trapwire",
                callout="A site",
                n_rounds=59,
                denom_rounds=100,
                share=0.59,
                n_matches=5,
            ),
            SetupFingerprintInput(
                map_name="haven",
                side="defender",
                player="p2",
                agent="cypher",
                ability="trapwire",
                callout="B site",
                n_rounds=6,
                denom_rounds=10,
                share=0.60,
                n_matches=3,
            ),
            SetupFingerprintInput(
                map_name="haven",
                side="defender",
                player="p3",
                agent="killjoy",
                ability="alarmbot",
                callout="Mid",
                n_rounds=6,
                denom_rounds=9,
                share=6 / 9,
                n_matches=2,
            ),
            SetupFingerprintInput(
                map_name="haven",
                side="defender",
                player="p4",
                agent="viper",
                ability="razorvine",
                callout="C site",
                n_rounds=12,
                denom_rounds=18,
                share=12 / 18,
                n_matches=6,
            ),
        ]
    }
    op_clusters = {
        "haven": [
            OpWindowClusterInput(
                window="0-20",
                callout="A site",
                aggression="aggressive_forward",
                n_stretches=6,
                n_rounds=6,
                window_n_stretches=10,
                window_n_rounds=10,
                share=0.60,
                n_matches=4,
                top_holder="sniper",
                top_agent="jett",
            ),
            OpWindowClusterInput(
                window="20-40",
                callout="Mid",
                aggression="passive_deep",
                n_stretches=5,
                n_rounds=5,
                window_n_stretches=8,
                window_n_rounds=9,
                share=5 / 8,
                n_matches=3,
                top_holder="sniper",
                top_agent="jett",
            ),
            OpWindowClusterInput(
                window="0-20",
                callout="C site",
                aggression="passive_deep",
                n_stretches=14,
                n_rounds=12,
                window_n_stretches=20,
                window_n_rounds=18,
                share=12 / 18,
                n_matches=6,
                top_holder="sniper",
                top_agent="chamber",
            ),
        ]
    }
    pistol = {
        "haven": [
            PistolSideInput(
                map_name="haven",
                side="attacker",
                n_rounds=10,
                wins=6,
                win_rate=0.60,
                first_duel_wins=5,
                first_duel_total=10,
                first_duel_win_rate=0.50,
                n_matches=5,
            ),
            PistolSideInput(
                map_name="haven",
                side="defender",
                n_rounds=9,
                wins=7,
                win_rate=7 / 9,
                first_duel_wins=7,
                first_duel_total=9,
                first_duel_win_rate=7 / 9,
                n_matches=5,
            ),
        ]
    }

    cards = generate_counter_cards(
        op_clusters_by_map=op_clusters,
        fingerprints_by_map=fps,
        pistol_sides_by_map=pistol,
        map_patches={"haven": ["10.04"]},
    )
    kinds = sorted(c.kind for c in cards)
    assert kinds == ["op_setup_window", "pistol_pattern", "trap_setup"]
    trap_card = next(c for c in cards if c.kind == "trap_setup")
    assert trap_card.callout == "C site"
    assert trap_card.numerator == 12
    assert trap_card.denominator == 18
    assert "B site" not in {c.callout for c in cards if c.kind == "trap_setup"}
    op_card = next(c for c in cards if c.kind == "op_setup_window")
    assert op_card.callout == "C site"
    assert op_card.numerator == 12
    assert op_card.denominator == 18
    assert "12/18 rounds" in op_card.text
    assert "A site" not in {c.callout for c in cards if c.kind == "op_setup_window"}


def test_op_stretch_merging_window_bucketing_and_aggression() -> None:
    assert op_time_window(-5) == "freeze"
    assert op_time_window(-1) == "freeze"
    assert op_time_window(0) == "0-20"
    assert op_time_window(19) == "0-20"
    assert op_time_window(20) == "20-40"
    assert op_time_window(39) == "20-40"
    assert op_time_window(40) == "40+"
    assert op_time_window(75) == "40+"

    raw = [
        RawOpStretch(
            series_id="s1",
            game_id="g1",
            round_number=5,
            player_id="p1",
            player_name="Sniper",
            team_id="79",
            side="defender",
            agent="jett",
            map_name="haven",
            t_start=0,
            t_end=10,
            mean_x=1000.0,
            mean_y=1000.0,
            path_length_cm=200.0,
            net_displacement_cm=100.0,
            n_op_kills=1,
            died_holding=False,
        ),
        RawOpStretch(
            series_id="s1",
            game_id="g1",
            round_number=5,
            player_id="p1",
            player_name="Sniper",
            team_id="79",
            side="defender",
            agent="jett",
            map_name="haven",
            t_start=13,
            t_end=18,
            mean_x=1100.0,
            mean_y=1000.0,
            path_length_cm=150.0,
            net_displacement_cm=80.0,
            n_op_kills=0,
            died_holding=True,
        ),
        RawOpStretch(
            series_id="s1",
            game_id="g1",
            round_number=5,
            player_id="p1",
            player_name="Sniper",
            team_id="79",
            side="defender",
            agent="jett",
            map_name="haven",
            t_start=23,
            t_end=30,
            mean_x=500.0,
            mean_y=500.0,
            path_length_cm=100.0,
            net_displacement_cm=50.0,
            n_op_kills=0,
            died_holding=False,
        ),
    ]
    merged = merge_op_stretches(raw, max_gap_s=3)
    assert len(merged) == 2
    assert merged[0].t_start == 0
    assert merged[0].t_end == 18
    assert merged[0].hold_seconds == 18
    assert merged[0].n_op_kills == 1
    assert merged[0].died_holding is True
    assert merged[0].raw_count == 2
    assert merged[1].t_start == 23
    assert merged[1].t_end == 30

    assert (
        classify_op_aggression(
            mean_x=800.0,
            mean_y=800.0,
            net_displacement_cm=400.0,
            attacker_spawn=(1000.0, 1000.0),
            defender_spawn=(0.0, 0.0),
        )
        == "aggressive_forward"
    )
    assert (
        classify_op_aggression(
            mean_x=800.0,
            mean_y=800.0,
            net_displacement_cm=1600.0,
            attacker_spawn=(1000.0, 1000.0),
            defender_spawn=(0.0, 0.0),
        )
        == "passive_deep"
    )
    assert (
        classify_op_aggression(
            mean_x=200.0,
            mean_y=200.0,
            net_displacement_cm=400.0,
            attacker_spawn=(1000.0, 1000.0),
            defender_spawn=(0.0, 0.0),
        )
        == "passive_deep"
    )


def test_op_handoff_pairing() -> None:
    def _mk(pid: str, pname: str, t0: int, t1: int) -> MergedOpStretch:
        return MergedOpStretch(
            series_id="s1",
            game_id="g1",
            round_number=3,
            player_id=pid,
            player_name=pname,
            team_id="79",
            side="defender",
            agent="jett",
            map_name="haven",
            t_start=t0,
            t_end=t1,
            hold_seconds=max(1, t1 - t0),
            mean_x=0.0,
            mean_y=0.0,
            path_length_cm=0.0,
            net_displacement_cm=0.0,
            n_op_kills=0,
            died_holding=False,
            raw_count=1,
        )

    stretches = [
        _mk("p1", "Alice", 0, 10),
        _mk("p2", "Bob", 15, 25),
        _mk("p3", "Carol", 45, 55),
    ]
    handoffs = extract_handoffs(stretches, max_gap_s=15)
    assert len(handoffs) == 1
    assert handoffs[0].from_player == "Alice"
    assert handoffs[0].to_player == "Bob"
    assert handoffs[0].n == 1
    assert handoffs[0].n_rounds == 1
    assert handoffs[0].n_matches == 1


def _make_round_state(
    *,
    round_num: int,
    p1_items: list[dict[str, str]],
    p2_items: list[dict[str, str]],
    include_inv: bool = True,
) -> dict[str, Any]:
    p1: dict[str, Any] = {
        "id": "101",
        "name": "Alpha",
        "character": {"id": "jett"},
        "alive": True,
        "kills": 1,
        "deaths": 0,
        "position": {"x": 100.0, "y": 200.0},
    }
    p2: dict[str, Any] = {
        "id": "102",
        "name": "Bravo",
        "character": {"id": "sova"},
        "alive": True,
        "kills": 0,
        "deaths": 1,
        "position": {"x": 300.0, "y": 400.0},
    }
    if include_inv:
        p1["inventory"] = {"items": p1_items}
        p2["inventory"] = {"items": p2_items}
    return {
        "valid": True,
        "games": [
            {
                "id": "game-inv-1",
                "map": {
                    "name": "haven",
                    "bounds": {"min": {"x": 0.0, "y": 0.0}, "max": {"x": 4800.0, "y": 4800.0}},
                },
                "clock": {"currentSeconds": 100},
                "teams": [
                    {
                        "id": "79",
                        "side": "defender",
                        "money": 10000,
                        "loadoutValue": 20000,
                        "players": [p1, p2],
                    },
                ],
                "segments": [
                    {
                        "id": f"round-{round_num}",
                        "sequenceNumber": round_num,
                        "teams": [
                            {"id": "79", "side": "defender", "won": True, "players": [p1, p2]}
                        ],
                    }
                ],
            }
        ],
    }


def test_round_inventory_booleans_roundtrip(tmp_path: Path) -> None:
    envelopes: list[dict[str, Any]] = [
        {
            "occurredAt": "2026-03-01T10:00:00Z",
            "sequenceNumber": 1,
            "events": [
                {
                    "id": "e1",
                    "type": "game-started-round",
                    "includesFullState": True,
                    "seriesState": _make_round_state(
                        round_num=1,
                        p1_items=[{"id": "classic"}],
                        p2_items=[{"id": "classic"}],
                    ),
                }
            ],
        },
        {
            "occurredAt": "2026-03-01T10:00:30Z",
            "sequenceNumber": 2,
            "events": [
                {
                    "id": "e2",
                    "type": "round-ended-freezetime",
                    "includesFullState": True,
                    "seriesState": _make_round_state(
                        round_num=1,
                        p1_items=[{"id": "operator"}],
                        p2_items=[{"id": "odin"}],
                    ),
                }
            ],
        },
        {
            "occurredAt": "2026-03-01T10:01:10Z",
            "sequenceNumber": 3,
            "events": [
                {
                    "id": "e3",
                    "type": "game-ended-round",
                    "includesFullState": True,
                    "seriesState": _make_round_state(
                        round_num=1,
                        p1_items=[{"id": "classic"}],
                        p2_items=[{"id": "classic"}],
                    ),
                }
            ],
        },
        # Round 2 without round-ended-freezetime: falls back to earliest inventory checkpoint
        {
            "occurredAt": "2026-03-01T10:02:00Z",
            "sequenceNumber": 4,
            "events": [
                {
                    "id": "e4",
                    "type": "game-started-round",
                    "includesFullState": True,
                    "seriesState": _make_round_state(
                        round_num=2,
                        p1_items=[{"id": "operator"}],
                        p2_items=[{"id": "vandal"}],
                    ),
                }
            ],
        },
        {
            "occurredAt": "2026-03-01T10:02:45Z",
            "sequenceNumber": 5,
            "events": [
                {
                    "id": "e5",
                    "type": "game-ended-round",
                    "includesFullState": True,
                    "seriesState": _make_round_state(
                        round_num=2,
                        p1_items=[{"id": "classic"}],
                        p2_items=[{"id": "classic"}],
                    ),
                }
            ],
        },
    ]

    result = replay_envelopes("999001", envelopes)
    db_path = tmp_path / "inv.duckdb"
    conn = open_db(db_path)
    try:
        write_series_transaction(
            conn=conn,
            series_meta=SeriesMeta(
                series_id="999001",
                event="Test Cup",
                stage="Group",
                scheduled_start="2026-03-01T10:00:00Z",
                teams="Cloud9",
                feed_path=tmp_path / "dummy.zst",
                supplement_path=None,
            ),
            games_meta=[
                GameMeta(
                    series_id="999001",
                    game_id="game-inv-1",
                    game_number=1,
                    map_name="haven",
                    patch="10.04",
                    started_at="2026-03-01T10:00:00Z",
                    finished=True,
                    winner_team_id="79",
                    team1_id="79",
                    team1_name="Cloud9",
                    team1_side="defender",
                    team1_score=2,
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
            rounds=result.rounds,
            team_economy=result.team_economy,
            player_rounds=result.player_rounds,
            code_version=CODE_VERSION,
        )

        rows = conn.execute(
            """
            SELECT round_number, player_id, has_operator, has_odin, player_name
            FROM player_rounds
            ORDER BY round_number, player_id
            """
        ).fetchall()
    finally:
        conn.close()

    assert rows == [
        (1, "101", True, False, "Alpha"),
        (1, "102", False, True, "Bravo"),
        (2, "101", True, False, "Alpha"),
        (2, "102", False, False, "Bravo"),
    ]

    build_dir = tmp_path / "build"
    export_dir = tmp_path / "export"
    build_aggregates(db_path=db_path, out_dir=build_dir)
    summary = run_export(build_dir=build_dir, out_dir=export_dir, max_bytes=1)
    assert summary.pruned_dimensions == ["patch", "event"]
    assert (export_dir / "manifest.json").exists()
