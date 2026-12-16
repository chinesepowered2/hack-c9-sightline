"""Scoring correctness: rounds-based counter support, first-contact cutoff, answers."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest

from sightline.build import (
    FIRST_CONTACT_MAX_S,
    AggressionKind,
    CalloutAnchor,
    GridSpec,
    MergedOpStretch,
    aggregate_window_callouts,
    first_kills_cte,
    normalized_entropy,
)
from sightline.counterplans import (
    DEFAULT_UTILITY_ANSWER,
    UTILITY_ANSWERS,
    OpWindowClusterInput,
    SetupFingerprintInput,
    generate_counter_cards,
)


def _op_cluster(
    *,
    window: str = "0-20",
    callout: str = "A site",
    n_stretches: int,
    n_rounds: int,
    window_n_stretches: int,
    window_n_rounds: int,
    share: float,
) -> OpWindowClusterInput:
    return OpWindowClusterInput(
        window=window,
        callout=callout,
        aggression="passive_deep",
        n_stretches=n_stretches,
        n_rounds=n_rounds,
        window_n_stretches=window_n_stretches,
        window_n_rounds=window_n_rounds,
        share=share,
        n_matches=5,
        top_holder="sniper",
        top_agent="jett",
    )


def _fingerprint(
    *,
    ability: str = "trapwire",
    callout: str = "A site",
    n_rounds: int,
    denom_rounds: int,
) -> SetupFingerprintInput:
    return SetupFingerprintInput(
        map_name="haven",
        side="defender",
        player="p1",
        agent="cypher",
        ability=ability,
        callout=callout,
        n_rounds=n_rounds,
        denom_rounds=denom_rounds,
        share=n_rounds / denom_rounds,
        n_matches=5,
    )


def test_op_support_counts_rounds_not_stretches() -> None:
    bursty = _op_cluster(
        n_stretches=4,
        n_rounds=2,
        window_n_stretches=5,
        window_n_rounds=10,
        share=2 / 10,
    )
    cards = generate_counter_cards(
        op_clusters_by_map={"haven": [bursty]},
        fingerprints_by_map={},
        pistol_sides_by_map={},
        map_patches={},
    )
    assert cards == []

    steady = _op_cluster(
        n_stretches=30,
        n_rounds=12,
        window_n_stretches=40,
        window_n_rounds=18,
        share=12 / 18,
    )
    cards = generate_counter_cards(
        op_clusters_by_map={"haven": [steady]},
        fingerprints_by_map={},
        pistol_sides_by_map={},
        map_patches={},
    )
    assert len(cards) == 1
    card = cards[0]
    assert card.numerator == 12
    assert card.denominator == 18
    assert "12/18 rounds" in card.text
    assert "30/40 stretches" in card.text
    assert card.low_sample is False


def test_op_numerator_min_rounds_gate() -> None:
    cl = _op_cluster(
        n_stretches=12,
        n_rounds=6,
        window_n_stretches=20,
        window_n_rounds=10,
        share=0.60,
    )
    cards = generate_counter_cards(
        op_clusters_by_map={"haven": [cl]},
        fingerprints_by_map={},
        pistol_sides_by_map={},
        map_patches={},
    )
    assert cards == []


def test_op_rotation_clause_requires_rounds_support() -> None:
    primary = _op_cluster(
        n_stretches=14,
        n_rounds=12,
        window_n_stretches=20,
        window_n_rounds=18,
        share=12 / 18,
    )
    weak_next = _op_cluster(
        window="20-40",
        callout="Mid",
        n_stretches=9,
        n_rounds=7,
        window_n_stretches=12,
        window_n_rounds=10,
        share=0.7,
    )
    cards = generate_counter_cards(
        op_clusters_by_map={"haven": [primary, weak_next]},
        fingerprints_by_map={},
        pistol_sides_by_map={},
        map_patches={},
    )
    texts = [c.text for c in cards]
    assert len(cards) == 1
    assert all("shifts" not in t for t in texts)

    strong_next = _op_cluster(
        window="20-40",
        callout="Mid",
        n_stretches=13,
        n_rounds=10,
        window_n_stretches=18,
        window_n_rounds=15,
        share=10 / 15,
    )
    cards = generate_counter_cards(
        op_clusters_by_map={"haven": [primary, strong_next]},
        fingerprints_by_map={},
        pistol_sides_by_map={},
        map_patches={},
    )
    primary_cards = [c for c in cards if "0-20 s rounds" in c.text]
    assert len(primary_cards) == 1
    assert "then shifts to Mid (67% of 15 rounds in 20-40 s)" in primary_cards[0].text


def test_trap_numerator_min_rounds_gate() -> None:
    below = _fingerprint(n_rounds=9, denom_rounds=12)
    cards = generate_counter_cards(
        op_clusters_by_map={},
        fingerprints_by_map={"haven": [below]},
        pistol_sides_by_map={},
        map_patches={},
    )
    assert cards == []

    at_gate = _fingerprint(n_rounds=10, denom_rounds=12)
    cards = generate_counter_cards(
        op_clusters_by_map={},
        fingerprints_by_map={"haven": [at_gate]},
        pistol_sides_by_map={},
        map_patches={},
    )
    assert len(cards) == 1
    assert cards[0].numerator == 10
    assert cards[0].denominator == 12


def test_utility_answer_matches_hyphenated_abilities() -> None:
    for ability, key in (
        ("cyber-cage", "cyber_cage"),
        ("sonic-sensor", "sonic_sensor"),
        ("Arc Rose", "arc_rose"),
        ("zero-point", "zero_point"),
    ):
        fp = _fingerprint(ability=ability, n_rounds=10, denom_rounds=12)
        cards = generate_counter_cards(
            op_clusters_by_map={},
            fingerprints_by_map={"haven": [fp]},
            pistol_sides_by_map={},
            map_patches={},
        )
        assert len(cards) == 1
        assert UTILITY_ANSWERS[key] in cards[0].text
        assert DEFAULT_UTILITY_ANSWER not in cards[0].text

    fp = _fingerprint(ability="mystery-orb", n_rounds=10, denom_rounds=12)
    cards = generate_counter_cards(
        op_clusters_by_map={},
        fingerprints_by_map={"haven": [fp]},
        pistol_sides_by_map={},
        map_patches={},
    )
    assert len(cards) == 1
    assert DEFAULT_UTILITY_ANSWER in cards[0].text


def test_first_contact_cutoff_and_ordering(tmp_path: Path) -> None:
    assert FIRST_CONTACT_MAX_S == 5.0
    db_path = tmp_path / "fk.duckdb"
    conn = duckdb.connect(str(db_path))
    try:
        conn.execute(
            """
            CREATE TABLE kills (
                series_id VARCHAR, game_id VARCHAR, round_number INTEGER,
                killer_team_id VARCHAR, t_round_seconds DOUBLE, occurred_at VARCHAR
            )
            """
        )
        conn.executemany(
            "INSERT INTO kills VALUES (?, ?, ?, ?, ?, ?)",
            [
                ("s1", "g1", 1, "A", 4.9, "t1"),
                ("s1", "g1", 1, "B", 3.2, "t2"),
                ("s1", "g1", 2, "A", 5.1, "t3"),
                ("s1", "g1", 3, "A", None, "t4"),
                ("s1", "g1", 4, "B", 5.0, "t5"),
                ("s1", "g1", 5, "B", -0.2, "t6"),
            ],
        )
        rows = conn.execute(
            f"WITH {first_kills_cte()} "
            "SELECT round_number, killer_team_id FROM first_kills WHERE rn = 1 "
            "ORDER BY round_number"
        ).fetchall()
        assert rows == [(1, "B"), (4, "B"), (5, "B")]
    finally:
        conn.close()


def _merged_stretch(
    round_number: int, x: float, y: float, player: str, agent: str
) -> MergedOpStretch:
    return MergedOpStretch(
        series_id="s1",
        game_id="g1",
        round_number=round_number,
        player_id=player,
        player_name=player,
        team_id="1",
        side="defender",
        agent=agent,
        map_name="lotus",
        t_start=2,
        t_end=12,
        hold_seconds=10,
        mean_x=x,
        mean_y=y,
        path_length_cm=100.0,
        net_displacement_cm=50.0,
        n_op_kills=0,
        died_holding=False,
        raw_count=1,
    )


def test_callout_rollup_unions_rounds_across_micro_spots() -> None:
    grid = GridSpec(0.0, 9600.0, 0.0, 9600.0)
    anchors = [CalloutAnchor(label="B site", kind="site", cx=8000.0, cy=8000.0, n_support=10)]
    items = [
        _merged_stretch(1, 7000.0, 7000.0, "Zed", "jett"),
        _merged_stretch(2, 9000.0, 9000.0, "Zed", "jett"),
        _merged_stretch(3, 7000.0, 7000.0, "Amy", "chamber"),
        _merged_stretch(4, 9000.0, 9000.0, "Amy", "chamber"),
        _merged_stretch(5, 1000.0, 1000.0, "Zed", "jett"),
        _merged_stretch(6, 1000.0, 1000.0, "Zed", "jett"),
    ]
    aggs: list[AggressionKind] = [
        "aggressive_forward",
        "aggressive_forward",
        "passive_deep",
        "passive_deep",
        "passive_deep",
        "passive_deep",
    ]
    out = aggregate_window_callouts(items, aggs, 6, anchors, grid)
    assert [c.callout for c in out] == ["B site", "bottom-left"]
    b = out[0]
    assert b.n_rounds == 4
    assert b.n_stretches == 4
    assert b.share == pytest.approx(0.667)
    assert b.aggression == "passive_deep"
    assert (b.top_holder, b.top_agent) == ("Zed", "jett")
    assert b.low_sample is True
    assert out[1].n_rounds == 2
    assert aggregate_window_callouts([], [], 0, anchors, grid) == []


def test_entropy_single_setup_vs_uniform_with_residual() -> None:
    assert normalized_entropy([12]) == pytest.approx(0.0)
    assert normalized_entropy([6, 6]) == pytest.approx(1.0)
    with_residual = normalized_entropy([10, 2])
    assert with_residual is not None
    assert 0.0 < with_residual < 1.0
    assert normalized_entropy([12, 0]) == pytest.approx(0.0)