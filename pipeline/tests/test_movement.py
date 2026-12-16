"""Tests for kills capture/reversal, map bounds extraction, movement ticks, and Op stretches."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import duckdb
import pytest

from sightline.cli import main
from sightline.meta import resolve_data_dir
from sightline.movement import (
    KillEventSummary,
    MovementSample,
    MoveTickRecord,
    derive_op_stretches,
    sample_movement_ticks,
)
from sightline.replay import extract_game_map_meta, replay_envelopes

DATA_DIR = resolve_data_dir()
HAS_DATA = (DATA_DIR / "val" / "series.csv").exists() and (DATA_DIR / "meta" / "games.csv").exists()


def test_map_bounds_extraction_real_grid_shape() -> None:
    game_obj: dict[str, Any] = {
        "id": "1cb5da07-7577-4391-afce-e04a7392b4a8",
        "map": {
            "id": "c083e26b-4bae-3419-aad2-f921b9ce3112",
            "name": "haven",
            "bounds": {
                "min": {"x": -3700.0, "y": -14100.0},
                "max": {"x": 7450.0, "y": -1800.0},
            },
        },
    }
    meta = extract_game_map_meta(game_obj)
    assert meta is not None
    assert meta.game_id == "1cb5da07-7577-4391-afce-e04a7392b4a8"
    assert meta.map_name == "haven"
    assert meta.min_x == pytest.approx(-3700.0)
    assert meta.max_x == pytest.approx(7450.0)
    assert meta.min_y == pytest.approx(-14100.0)
    assert meta.max_y == pytest.approx(-1800.0)


def test_kill_capture_and_reversal_removal() -> None:
    base_state: dict[str, Any] = {
        "id": "series-kill-test",
        "valid": True,
        "games": [
            {
                "id": "g1",
                "clock": {"currentSeconds": 100},
                "map": {
                    "id": "m1",
                    "name": "haven",
                    "bounds": {
                        "min": {"x": -3700.0, "y": -14100.0},
                        "max": {"x": 7450.0, "y": -1800.0},
                    },
                },
                "teams": [
                    {
                        "id": "79",
                        "side": "defender",
                        "money": 4000,
                        "loadoutValue": 20000,
                        "players": [
                            {
                                "id": "p1",
                                "character": {"id": "jett"},
                                "alive": True,
                                "position": {"x": 100.0, "y": 200.0},
                            }
                        ],
                    },
                    {
                        "id": "99",
                        "side": "attacker",
                        "money": 4000,
                        "loadoutValue": 20000,
                        "players": [
                            {
                                "id": "p2",
                                "character": {"id": "omen"},
                                "alive": True,
                                "position": {"x": 500.0, "y": 600.0},
                            },
                            {
                                "id": "p3",
                                "character": {"id": "sova"},
                                "alive": True,
                                "position": {"x": 700.0, "y": 800.0},
                            },
                        ],
                    },
                ],
                "segments": [
                    {
                        "id": "g1-r1",
                        "type": "round",
                        "sequenceNumber": 1,
                        "started": True,
                        "finished": False,
                        "teams": [],
                    }
                ],
            }
        ],
    }

    envelopes: list[dict[str, Any]] = [
        {
            "occurredAt": "2026-07-20T21:00:00.000Z",
            "events": [
                {
                    "type": "game-started-round",
                    "includesFullState": True,
                    "seriesState": base_state,
                }
            ],
        },
        {
            "occurredAt": "2026-07-20T21:00:30.000Z",
            "events": [{"type": "round-ended-freezetime", "includesFullState": False}],
        },
        {
            "occurredAt": "2026-07-20T21:00:40.000Z",
            "events": [
                {
                    "type": "player-killed-player",
                    "includesFullState": False,
                    "actor": {
                        "type": "player",
                        "id": "p1",
                        "state": {
                            "teamId": "79",
                            "side": "defender",
                            "game": {"position": {"x": 110.0, "y": 220.0}},
                        },
                        "stateDelta": {"round": {"weaponKills": {"operator": 1}}},
                    },
                    "target": {
                        "type": "player",
                        "id": "p2",
                        "state": {
                            "teamId": "99",
                            "side": "attacker",
                            "game": {"position": {"x": 510.0, "y": 620.0}},
                        },
                    },
                }
            ],
        },
        {
            "occurredAt": "2026-07-20T21:00:42.000Z",
            "events": [
                {
                    "type": "player-killed-player",
                    "includesFullState": False,
                    "actor": {
                        "type": "player",
                        "id": "p1",
                        "state": {
                            "teamId": "79",
                            "side": "defender",
                            "game": {"position": {"x": 120.0, "y": 230.0}},
                        },
                        "stateDelta": {"round": {"weaponKills": {"vandal": 1}}},
                    },
                    "target": {
                        "type": "player",
                        "id": "p3",
                        "state": {
                            "teamId": "99",
                            "side": "attacker",
                            "game": {"position": {"x": 710.0, "y": 820.0}},
                        },
                    },
                }
            ],
        },
        {
            "occurredAt": "2026-07-20T21:00:43.000Z",
            "events": [
                {
                    "type": "player-!killed-player",
                    "includesFullState": False,
                    "actor": {"type": "player", "id": "p1"},
                    "target": {"type": "player", "id": "p3"},
                }
            ],
        },
        {
            "occurredAt": "2026-07-20T21:01:00.000Z",
            "events": [
                {
                    "type": "game-ended-round",
                    "includesFullState": True,
                    "seriesState": base_state,
                }
            ],
        },
    ]

    result = replay_envelopes("series-kill-test", envelopes)
    assert len(result.kills) == 1
    k = result.kills[0]
    assert k.game_id == "g1"
    assert k.round_number == 1
    assert k.killer_id == "p1"
    assert k.killer_team_id == "79"
    assert k.victim_id == "p2"
    assert k.victim_team_id == "99"
    assert k.weapon == "operator"
    assert k.t_round_seconds == pytest.approx(10.0)
    assert k.phase == "pre"
    assert k.killer_x == pytest.approx(110.0)
    assert k.killer_y == pytest.approx(220.0)
    assert k.victim_x == pytest.approx(510.0)
    assert k.victim_y == pytest.approx(620.0)


def test_tick_grid_sampling_and_tie_break() -> None:
    samples = [
        MovementSample(t_round_seconds=0.4, x=10.0, y=20.0, z=5.0, speed_cm_s=100.0),
        MovementSample(t_round_seconds=1.6, x=30.0, y=40.0, z=5.0, speed_cm_s=200.0),
        MovementSample(t_round_seconds=2.4, x=50.0, y=60.0, z=5.0, speed_cm_s=300.0),
    ]
    ticks = sample_movement_ticks(
        samples,
        series_id="s1",
        game_id="g1",
        round_number=1,
        player_id="p1",
        team_id="79",
        side="defender",
        character_id="jett",
        low_rate=False,
    )
    by_t = {tk.t_round_seconds: tk for tk in ticks}
    assert set(by_t.keys()) == {0, 2}
    assert by_t[0].x == pytest.approx(10.0)
    assert by_t[0].y == pytest.approx(20.0)
    # 1.6 and 2.4 are equidistant (0.4 s) from t=2; tie goes to the earlier frame (1.6).
    assert by_t[2].x == pytest.approx(30.0)
    assert by_t[2].y == pytest.approx(40.0)
    assert 1 not in by_t


def test_op_stretch_continuous_and_split_on_gap() -> None:
    def _mk_tick(t: int, x: float, y: float, has_op: bool) -> MoveTickRecord:
        return MoveTickRecord(
            series_id="s1",
            game_id="g1",
            round_number=1,
            t_round_seconds=t,
            phase="pre",
            player_id="p1",
            team_id="79",
            side="defender",
            character_id="jett",
            x=x,
            y=y,
            z=None,
            view_x=None,
            view_y=None,
            speed_cm_s=None,
            low_rate=False,
            has_operator=has_op,
        )

    continuous_ticks = [
        _mk_tick(5, 0.0, 0.0, True),
        _mk_tick(6, 300.0, 0.0, True),
        _mk_tick(7, 300.0, 400.0, True),
        _mk_tick(8, 300.0, 400.0, True),
        _mk_tick(9, 600.0, 400.0, True),
    ]
    kills = [
        KillEventSummary(
            game_id="g1",
            round_number=1,
            t_round_seconds=7.2,
            killer_id="p1",
            victim_id="p2",
            weapon="operator",
        ),
        KillEventSummary(
            game_id="g1",
            round_number=1,
            t_round_seconds=9.3,
            killer_id="p3",
            victim_id="p1",
            weapon="vandal",
        ),
    ]
    stretches = derive_op_stretches(continuous_ticks, kills)
    assert len(stretches) == 1
    st = stretches[0]
    assert st.t_start == 5
    assert st.t_end == 9
    assert st.path_length_cm == pytest.approx(300.0 + 400.0 + 0.0 + 300.0)
    assert st.net_displacement_cm == pytest.approx(math.hypot(600.0, 400.0))
    assert st.n_op_kills == 1
    assert st.died_holding is True

    # Gap at t=7 (has_operator=False) splits into two stretches: t=5..6 and t=8..9.
    gapped_ticks = [
        _mk_tick(5, 0.0, 0.0, True),
        _mk_tick(6, 100.0, 0.0, True),
        _mk_tick(7, 200.0, 0.0, False),
        _mk_tick(8, 300.0, 0.0, True),
        _mk_tick(9, 500.0, 0.0, True),
    ]
    split_stretches = derive_op_stretches(gapped_ticks)
    assert len(split_stretches) == 2
    assert (split_stretches[0].t_start, split_stretches[0].t_end) == (5, 6)
    assert split_stretches[0].path_length_cm == pytest.approx(100.0)
    assert (split_stretches[1].t_start, split_stretches[1].t_end) == (8, 9)
    assert split_stretches[1].path_length_cm == pytest.approx(200.0)


@pytest.mark.skipif(not HAS_DATA, reason="STL_DATA_DIR not available")
def test_real_data_movement_kills_op_stretches_smoke(tmp_path: Path) -> None:
    db_path = tmp_path / "smoke_task3_2972883.duckdb"
    rc = main(
        [
            "ingest",
            "--series-id",
            "2972883",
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
    assert rc == 0

    conn = duckdb.connect(str(db_path), read_only=True)
    try:
        games = conn.execute(
            """
            SELECT game_id, map_name, map_min_x, map_max_x, map_min_y, map_max_y
            FROM games_meta
            WHERE series_id = '2972883'
            """
        ).fetchall()
        assert len(games) == 2
        bounds_by_game: dict[str, tuple[float, float, float, float]] = {}
        for gid, map_name, min_x, max_x, min_y, max_y in games:
            assert map_name is not None and len(str(map_name)) > 0
            assert min_x is not None and max_x is not None
            assert min_y is not None and max_y is not None
            assert float(min_x) < float(max_x)
            assert float(min_y) < float(max_y)
            bounds_by_game[str(gid)] = (float(min_x), float(max_x), float(min_y), float(max_y))

        tick_rows = conn.execute(
            "SELECT game_id, round_number, x, y FROM move_ticks WHERE series_id = '2972883'"
        ).fetchall()
        assert len(tick_rows) > 0

        ticks_per_round = conn.execute(
            """
            SELECT game_id, round_number, COUNT(*)
            FROM move_ticks
            WHERE series_id = '2972883'
            GROUP BY game_id, round_number
            """
        ).fetchall()
        assert any(int(cnt) >= 20 for _, _, cnt in ticks_per_round)

        for gid, _, x, y in tick_rows:
            min_x, max_x, min_y, max_y = bounds_by_game[str(gid)]
            assert min_x - 500.0 <= float(x) <= max_x + 500.0
            assert min_y - 500.0 <= float(y) <= max_y + 500.0

        kills_count_row = conn.execute(
            "SELECT COUNT(*) FROM kills WHERE series_id = '2972883'"
        ).fetchone()
        assert kills_count_row is not None and int(kills_count_row[0]) > 0

        op_kills_row = conn.execute(
            "SELECT COUNT(*) FROM kills WHERE series_id = '2972883' AND LOWER(weapon) = 'operator'"
        ).fetchone()
        op_kills = int(op_kills_row[0]) if op_kills_row is not None else 0
        if op_kills > 0:
            stretches_row = conn.execute(
                "SELECT COUNT(*) FROM op_stretches WHERE series_id = '2972883'"
            ).fetchone()
            assert stretches_row is not None and int(stretches_row[0]) >= 1
    finally:
        conn.close()
