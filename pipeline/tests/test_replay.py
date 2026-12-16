"""Tests for GRID event replay: state merging, reversals, and multi-session resets."""

from __future__ import annotations

from typing import Any

from sightline.replay import merge_state, replay_envelopes


def _make_round_events(
    game_id: str,
    round_num: int,
    winner_team_id: str,
    valid: bool = True,
    loadout_t1: int = 26_000,
    loadout_t2: int = 12_000,
) -> list[dict[str, Any]]:
    base_teams = [
        {
            "id": "79",
            "name": "Cloud9",
            "side": "defender",
            "money": 5_000,
            "loadoutValue": loadout_t1,
            "players": [
                {
                    "id": "p1",
                    "name": "PlayerOne",
                    "character": {"id": "cypher", "name": "Cypher"},
                    "alive": True,
                    "kills": 1,
                    "deaths": 0,
                    "inventory": {"items": []},
                }
            ],
        },
        {
            "id": "99",
            "name": "Opponent",
            "side": "attacker",
            "money": 3_000,
            "loadoutValue": loadout_t2,
            "players": [
                {
                    "id": "p2",
                    "name": "PlayerTwo",
                    "character": {"id": "jett", "name": "Jett"},
                    "alive": False,
                    "kills": 0,
                    "deaths": 1,
                    "inventory": {"items": []},
                }
            ],
        },
    ]
    seg_id = f"{game_id}-r{round_num}"
    start_state = {
        "id": "series-1",
        "valid": valid,
        "games": [
            {
                "id": game_id,
                "clock": {"currentSeconds": 100},
                "teams": base_teams,
                "segments": [
                    {
                        "id": seg_id,
                        "type": "round",
                        "sequenceNumber": round_num,
                        "started": True,
                        "finished": False,
                        "teams": [],
                    }
                ],
            }
        ],
    }
    end_state = {
        "id": "series-1",
        "valid": valid,
        "games": [
            {
                "id": game_id,
                "clock": {"currentSeconds": 42},
                "teams": base_teams,
                "segments": [
                    {
                        "id": seg_id,
                        "type": "round",
                        "sequenceNumber": round_num,
                        "started": True,
                        "finished": True,
                        "teams": [
                            {
                                "id": "79",
                                "side": "defender",
                                "won": winner_team_id == "79",
                                "players": [{"id": "p1", "alive": True, "kills": 1, "deaths": 0}],
                            },
                            {
                                "id": "99",
                                "side": "attacker",
                                "won": winner_team_id == "99",
                                "players": [{"id": "p2", "alive": False, "kills": 0, "deaths": 1}],
                            },
                        ],
                    }
                ],
            }
        ],
    }
    return [
        {
            "occurredAt": f"2026-01-01T00:0{round_num}:00Z",
            "sequenceNumber": round_num * 10 + 1,
            "events": [
                {
                    "id": f"ev-start-{game_id}-{round_num}",
                    "type": "game-started-round",
                    "includesFullState": True,
                    "seriesState": start_state,
                }
            ],
        },
        {
            "occurredAt": f"2026-01-01T00:0{round_num}:30Z",
            "sequenceNumber": round_num * 10 + 2,
            "events": [
                {
                    "id": f"ev-win-{game_id}-{round_num}",
                    "type": "team-won-round",
                    "includesFullState": False,
                    "actor": {"type": "team", "id": winner_team_id},
                    "seriesState": {
                        "id": "series-1",
                        "games": [
                            {
                                "id": game_id,
                                "teams": [
                                    {"id": "79", "side": None, "money": 5_000},
                                    {"id": "99", "side": None, "money": 3_000},
                                ],
                            }
                        ],
                    },
                }
            ],
        },
        {
            "occurredAt": f"2026-01-01T00:0{round_num}:35Z",
            "sequenceNumber": round_num * 10 + 3,
            "events": [
                {
                    "id": f"ev-end-{game_id}-{round_num}",
                    "type": "game-ended-round",
                    "includesFullState": True,
                    "seriesState": end_state,
                }
            ],
        },
    ]


def test_partial_state_merge_preserves_untouched_fields() -> None:
    base = {
        "id": "s1",
        "valid": True,
        "games": [
            {
                "id": "g1",
                "map": {"name": "ascent"},
                "teams": [
                    {
                        "id": "79",
                        "name": "Cloud9",
                        "side": "defender",
                        "money": 4000,
                        "players": [{"id": "p1", "name": "A", "kills": 2, "alive": True}],
                    },
                    {
                        "id": "99",
                        "name": "Opp",
                        "side": "attacker",
                        "money": 4000,
                        "players": [{"id": "p2", "name": "B", "kills": 0, "alive": True}],
                    },
                ],
            }
        ],
    }
    partial = {
        "id": "s1",
        "games": [
            {
                "id": "g1",
                "teams": [
                    {
                        "id": "79",
                        "side": None,
                        "money": 1100,
                        "players": [{"id": "p1", "kills": 3}],
                    }
                ],
            }
        ],
    }

    merged = merge_state(base, partial)
    assert merged["valid"] is True
    game = merged["games"][0]
    assert game["map"]["name"] == "ascent"
    assert len(game["teams"]) == 2
    team79 = game["teams"][0]
    assert team79["name"] == "Cloud9"
    assert team79["side"] == "defender"
    assert team79["money"] == 1100
    assert team79["players"][0]["name"] == "A"
    assert team79["players"][0]["alive"] is True
    assert team79["players"][0]["kills"] == 3
    assert game["teams"][1]["id"] == "99"


def test_undo_purchase_reverses_earlier_purchase() -> None:
    envelopes = [
        {
            "occurredAt": "2026-01-01T00:00:01Z",
            "sequenceNumber": 1,
            "events": [
                {
                    "id": "ev-1",
                    "type": "game-started-round",
                    "includesFullState": True,
                    "seriesState": {
                        "id": "s1",
                        "valid": True,
                        "games": [
                            {
                                "id": "g1",
                                "teams": [
                                    {
                                        "id": "79",
                                        "players": [
                                            {
                                                "id": "p1",
                                                "inventory": {"items": [{"id": "operator"}]},
                                            }
                                        ],
                                    }
                                ],
                                "segments": [{"id": "r1", "sequenceNumber": 1}],
                            }
                        ],
                    },
                }
            ],
        },
        {
            "occurredAt": "2026-01-01T00:00:02Z",
            "sequenceNumber": 2,
            "events": [
                {
                    "id": "ev-2",
                    "type": "player-purchased-item",
                    "includesFullState": False,
                    "actor": {"type": "player", "id": "p1"},
                    "target": {"type": "item", "id": "operator"},
                    "seriesState": {"id": "s1"},
                }
            ],
        },
        {
            "occurredAt": "2026-01-01T00:00:03Z",
            "sequenceNumber": 3,
            "events": [
                {
                    "id": "ev-3",
                    "type": "player-!purchased-item",
                    "includesFullState": False,
                    "actor": {"type": "player", "id": "p1"},
                    "target": {"type": "item", "id": "operator"},
                    "seriesState": {"id": "s1"},
                }
            ],
        },
    ]

    result = replay_envelopes("s1", envelopes)
    assert len(result.valid_sessions) == 1
    session = result.valid_sessions[0]
    assert session.purchases == []
    inv_items = session.final_state["games"][0]["teams"][0]["players"][0]["inventory"]["items"]
    assert inv_items == []


def test_series_rollback_game_removes_rounds() -> None:
    envelopes = [
        *_make_round_events("game-bad", round_num=1, winner_team_id="79"),
        {
            "occurredAt": "2026-01-01T00:02:00Z",
            "sequenceNumber": 50,
            "events": [
                {
                    "id": "ev-rollback",
                    "type": "series-!started-game",
                    "includesFullState": True,
                    "actor": {"type": "series", "id": "series-1"},
                    "target": {"type": "game", "id": "game-bad"},
                    "seriesState": {"id": "series-1", "valid": True, "games": []},
                }
            ],
        },
        *_make_round_events("game-good", round_num=1, winner_team_id="99"),
    ]

    result = replay_envelopes("series-1", envelopes)
    assert len(result.rounds) == 1
    assert result.rounds[0].game_id == "game-good"
    assert result.rounds[0].winner_team_id == "99"
    assert all(e.game_id == "game-good" for e in result.team_economy)
    assert all(p.game_id == "game-good" for p in result.player_rounds)


def test_two_session_feed_resets_and_keeps_only_valid_session() -> None:
    envelopes = [
        {
            "occurredAt": "2026-01-01T00:00:00Z",
            "sequenceNumber": 1,
            "events": [{"id": "f1", "type": "grid-started-feed", "seriesState": {}}],
        },
        *_make_round_events("game-invalid", round_num=1, winner_team_id="79", valid=False),
        {
            "occurredAt": "2026-01-01T00:05:00Z",
            "sequenceNumber": 99,
            "events": [{"id": "e1", "type": "grid-ended-feed", "seriesState": {}}],
        },
        {
            "occurredAt": "2026-01-02T00:00:00Z",
            "sequenceNumber": 1,
            "events": [{"id": "f2", "type": "grid-started-feed", "seriesState": {}}],
        },
        *_make_round_events("game-valid", round_num=1, winner_team_id="99", valid=True),
        {
            "occurredAt": "2026-01-02T00:05:00Z",
            "sequenceNumber": 99,
            "events": [{"id": "e2", "type": "grid-ended-feed", "seriesState": {}}],
        },
    ]

    result = replay_envelopes("series-2sess", envelopes)
    assert len(result.sessions) == 2
    assert len(result.valid_sessions) == 1
    assert result.valid_sessions[0].session_number == 2
    assert len(result.rounds) == 1
    assert result.rounds[0].game_id == "game-valid"
    assert result.rounds[0].winner_team_id == "99"
