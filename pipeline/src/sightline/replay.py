"""GRID event replay core with partial state merging, reversals, and session handling."""

from __future__ import annotations

import copy
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from sightline.ability_params import ABILITY_PARAMS, AbilityFamily
from sightline.economy import RoundType, classify_round_type
from sightline.estimator import MapBounds, estimate_landing
from sightline.meta import RosterEntry
from sightline.utility import (
    LOW_RATE_FRAME_GAP_MS,
    RoundPhase,
    SupplementCast,
    compute_round_timing,
)


@dataclass(frozen=True)
class RoundRecord:
    """Derived round row for the DuckDB rounds table."""

    series_id: str
    game_id: str
    round_number: int
    started_at: str | None
    ended_at: str | None
    start_clock_seconds: int | None
    end_clock_seconds: int | None
    finished: bool
    winner_team_id: str | None
    team1_id: str | None
    team1_side: str | None
    team2_id: str | None
    team2_side: str | None
    bomb_planted_at: str | None
    round_type: RoundType
    freezetime_ended_at: str | None = None


@dataclass(frozen=True)
class UtilityCastRecord:
    """Derived utility cast row for the DuckDB utility_casts table."""

    series_id: str
    game_id: str
    grid_event_id: str
    occurred_at: str | None
    round_number: int | None
    t_round_seconds: float | None
    phase: RoundPhase
    player_id: str
    team_id: str | None
    side: str | None
    character_id: str | None
    ability: str | None
    slot: str | None
    quality: str
    low_rate: bool
    cast_x: float | None
    cast_y: float | None
    cast_z: float | None
    view_x: float | None
    view_y: float | None
    view_z: float | None
    vel_x: float | None
    vel_y: float | None
    vel_z: float | None
    est_x: float | None
    est_y: float | None
    family: AbilityFamily
    confidence: float
    capped: bool


@dataclass(frozen=True)
class DamageEventRecord:
    """Derived ability-attributed damage event row for the local DuckDB damage_events table."""

    series_id: str
    game_id: str
    round_number: int | None
    occurred_at: str | None
    source_player_id: str
    ability: str
    victim_id: str
    victim_x: float | None
    victim_y: float | None


@dataclass(frozen=True)
class TeamEconomyRecord:
    """Derived per-round per-team economy row for the DuckDB team_economy table."""

    series_id: str
    game_id: str
    round_number: int
    team_id: str
    side: str | None
    money: int
    loadout_value: int
    round_type: RoundType


@dataclass(frozen=True)
class PlayerRoundRecord:
    """Derived per-round per-player row for the DuckDB player_rounds table."""

    series_id: str
    game_id: str
    round_number: int
    player_id: str
    team_id: str
    character_id: str | None
    alive: bool
    kills: int
    deaths: int


@dataclass(frozen=True)
class PurchaseEvent:
    """Active (non-reversed) item purchase tracked during replay."""

    game_id: str | None
    round_number: int | None
    player_id: str
    item_id: str


@dataclass
class SessionReplay:
    """Finalized state and derived records from one GRID feed session."""

    session_number: int
    valid: bool
    final_state: dict[str, Any]
    rounds: list[RoundRecord]
    team_economy: list[TeamEconomyRecord]
    player_rounds: list[PlayerRoundRecord]
    purchases: list[PurchaseEvent]
    rolled_back_games: set[str]
    utility_casts: list[UtilityCastRecord] = field(default_factory=list)
    damage_events: list[DamageEventRecord] = field(default_factory=list)


@dataclass
class ReplayResult:
    """Aggregated replay output across valid feed sessions of a series."""

    series_id: str
    sessions: list[SessionReplay]
    valid_sessions: list[SessionReplay]
    rounds: list[RoundRecord]
    team_economy: list[TeamEconomyRecord]
    player_rounds: list[PlayerRoundRecord]
    utility_casts: list[UtilityCastRecord] = field(default_factory=list)
    damage_events: list[DamageEventRecord] = field(default_factory=list)


def _is_id_dict_list(items: list[Any]) -> bool:
    return bool(items) and all(isinstance(item, dict) and "id" in item for item in items)


def _merge_id_lists_in_place(base_list: list[Any], partial_list: list[Any]) -> None:
    index_by_id: dict[str, int] = {str(item["id"]): idx for idx, item in enumerate(base_list)}
    for item in partial_list:
        item_id = str(item["id"])
        if item_id in index_by_id:
            _merge_state_in_place(base_list[index_by_id[item_id]], item)
        else:
            index_by_id[item_id] = len(base_list)
            base_list.append(copy.deepcopy(item))


def _merge_state_in_place(base: dict[str, Any], partial: dict[str, Any]) -> None:
    for key, val in partial.items():
        if val is None and key in base and base[key] is not None:
            continue
        existing = base.get(key)
        if isinstance(val, dict) and isinstance(existing, dict):
            _merge_state_in_place(existing, val)
        elif isinstance(val, list) and isinstance(existing, list):
            if not val and _is_id_dict_list(existing):
                continue
            if _is_id_dict_list(existing) and _is_id_dict_list(val):
                _merge_id_lists_in_place(existing, val)
            else:
                base[key] = copy.deepcopy(val)
        else:
            base[key] = copy.deepcopy(val)


def merge_state(base: dict[str, Any], partial: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge a partial GRID state into a base state by ID without dropping fields."""
    merged: dict[str, Any] = copy.deepcopy(base)
    _merge_state_in_place(merged, partial)
    return merged


@dataclass
class _RoundDraft:
    series_id: str
    game_id: str
    round_number: int
    started_at: str | None = None
    ended_at: str | None = None
    start_clock_seconds: int | None = None
    end_clock_seconds: int | None = None
    finished: bool = False
    winner_team_id: str | None = None
    team_order: list[str] = field(default_factory=list)
    team_sides: dict[str, str | None] = field(default_factory=dict)
    team_money: dict[str, int] = field(default_factory=dict)
    team_loadout: dict[str, int] = field(default_factory=dict)
    bomb_planted_at: str | None = None
    freezetime_ended_at: str | None = None
    player_rounds: dict[str, PlayerRoundRecord] = field(default_factory=dict)


@dataclass(frozen=True)
class _PendingUtilityCast:
    game_id: str
    round_number: int | None
    occurred_at: str | None
    supp: SupplementCast
    team_id: str | None
    side: str | None
    character_id: str | None
    map_bounds: MapBounds | None


def _as_int(value: Any, default: int = 0) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    return default


def _as_optional_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    return None


def _extract_clock_seconds(game: dict[str, Any]) -> int | None:
    clock = game.get("clock")
    if isinstance(clock, dict):
        return _as_optional_int(clock.get("currentSeconds"))
    return None


def _extract_map_bounds(game: dict[str, Any]) -> MapBounds | None:
    map_obj = game.get("map")
    if not isinstance(map_obj, dict):
        return None
    bounds = map_obj.get("bounds")
    if not isinstance(bounds, dict):
        return None
    bmin = bounds.get("min")
    bmax = bounds.get("max")
    if not isinstance(bmin, dict) or not isinstance(bmax, dict):
        return None
    min_x, min_y = bmin.get("x"), bmin.get("y")
    max_x, max_y = bmax.get("x"), bmax.get("y")
    if (
        isinstance(min_x, (int, float))
        and isinstance(min_y, (int, float))
        and isinstance(max_x, (int, float))
        and isinstance(max_y, (int, float))
    ):
        return MapBounds(
            min_x=float(min_x),
            min_y=float(min_y),
            max_x=float(max_x),
            max_y=float(max_y),
        )
    return None


def _extract_player_position_2d(target: dict[str, Any]) -> tuple[float | None, float | None]:
    state = target.get("state")
    if not isinstance(state, dict):
        return None, None
    pos: Any = None
    game_state = state.get("game")
    if isinstance(game_state, dict):
        pos = game_state.get("position")
    if not isinstance(pos, dict):
        pos = state.get("position")
    if not isinstance(pos, dict):
        return None, None
    x = pos.get("x")
    y = pos.get("y")
    if (
        isinstance(x, (int, float))
        and isinstance(y, (int, float))
        and not isinstance(x, bool)
        and not isinstance(y, bool)
    ):
        return float(x), float(y)
    return None, None


def _extract_ability_damage_sources(actor: dict[str, Any]) -> list[str]:
    candidates: list[Any] = []
    state_delta = actor.get("stateDelta")
    if isinstance(state_delta, dict):
        delta_game = state_delta.get("game")
        if isinstance(delta_game, dict) and isinstance(delta_game.get("damageDealtSources"), list):
            candidates = delta_game["damageDealtSources"]
        elif isinstance(state_delta.get("round"), dict):
            delta_round = state_delta["round"]
            if isinstance(delta_round.get("damageDealtSources"), list):
                candidates = delta_round["damageDealtSources"]

    abilities: list[str] = []
    seen: set[str] = set()
    for entry in candidates:
        if not isinstance(entry, dict):
            continue
        source_obj = entry.get("source")
        name = source_obj.get("name") if isinstance(source_obj, dict) else None
        if isinstance(name, str) and name in ABILITY_PARAMS and name not in seen:
            seen.add(name)
            abilities.append(name)
    return abilities


def _current_game(state: dict[str, Any], event: dict[str, Any]) -> dict[str, Any] | None:
    event_state = event.get("seriesState")
    preferred_id: str | None = None
    if isinstance(event_state, dict):
        ev_games = event_state.get("games")
        if isinstance(ev_games, list) and ev_games:
            last_ev_game = ev_games[-1]
            if isinstance(last_ev_game, dict) and last_ev_game.get("id") is not None:
                preferred_id = str(last_ev_game["id"])

    games = state.get("games")
    if not isinstance(games, list) or not games:
        return None
    if preferred_id is not None:
        for game in reversed(games):
            if isinstance(game, dict) and str(game.get("id")) == preferred_id:
                return game
    last_game = games[-1]
    return last_game if isinstance(last_game, dict) else None


def _current_segment(game: dict[str, Any], event: dict[str, Any]) -> dict[str, Any] | None:
    preferred_id: str | None = None
    event_state = event.get("seriesState")
    if isinstance(event_state, dict):
        ev_games = event_state.get("games")
        if isinstance(ev_games, list) and ev_games:
            last_ev_game = ev_games[-1]
            if isinstance(last_ev_game, dict):
                ev_segs = last_ev_game.get("segments")
                if isinstance(ev_segs, list) and ev_segs:
                    last_seg = ev_segs[-1]
                    if isinstance(last_seg, dict) and last_seg.get("id") is not None:
                        preferred_id = str(last_seg["id"])

    segments = game.get("segments")
    if not isinstance(segments, list) or not segments:
        return None
    if preferred_id is not None:
        for seg in reversed(segments):
            if isinstance(seg, dict) and str(seg.get("id")) == preferred_id:
                return seg
    last_seg = segments[-1]
    return last_seg if isinstance(last_seg, dict) else None


def _extract_item_id(target: dict[str, Any]) -> str | None:
    if target.get("id") is not None:
        return str(target["id"])
    t_state = target.get("state")
    if isinstance(t_state, dict):
        if t_state.get("id") is not None:
            return str(t_state["id"])
        if t_state.get("name") is not None:
            return str(t_state["name"])
    return None


def _remove_item_from_player_inventory(
    state: dict[str, Any],
    player_id: str,
    item_id: str,
) -> None:
    games = state.get("games")
    if not isinstance(games, list) or not games:
        return
    game = games[-1]
    if not isinstance(game, dict):
        return
    teams = game.get("teams")
    if not isinstance(teams, list):
        return
    for team in teams:
        if not isinstance(team, dict):
            continue
        players = team.get("players")
        if not isinstance(players, list):
            continue
        for player in players:
            if not isinstance(player, dict) or str(player.get("id")) != player_id:
                continue
            inventory = player.get("inventory")
            if isinstance(inventory, dict):
                items = inventory.get("items")
                if isinstance(items, list):
                    for idx in range(len(items) - 1, -1, -1):
                        item = items[idx]
                        if isinstance(item, dict) and str(item.get("id")) == item_id:
                            items.pop(idx)
                            return
            elif isinstance(inventory, list):
                for idx in range(len(inventory) - 1, -1, -1):
                    item = inventory[idx]
                    if isinstance(item, dict) and str(item.get("id")) == item_id:
                        inventory.pop(idx)
                        return


def _capture_team_economy(draft: _RoundDraft, game: dict[str, Any]) -> None:
    teams = game.get("teams")
    if not isinstance(teams, list):
        return
    for team in teams:
        if not isinstance(team, dict) or team.get("id") is None:
            continue
        tid = str(team["id"])
        if tid not in draft.team_order:
            draft.team_order.append(tid)
        side = team.get("side")
        if isinstance(side, str) and side:
            draft.team_sides[tid] = side
        elif tid not in draft.team_sides:
            draft.team_sides[tid] = None
        draft.team_money[tid] = _as_int(team.get("money"), default=0)
        draft.team_loadout[tid] = _as_int(team.get("loadoutValue"), default=0)


def _capture_player_rounds(
    draft: _RoundDraft,
    game: dict[str, Any],
    segment: dict[str, Any] | None,
    roster_map: dict[str, RosterEntry] | None,
) -> None:
    game_players_by_id: dict[str, tuple[str, dict[str, Any]]] = {}
    game_teams = game.get("teams")
    if isinstance(game_teams, list):
        for team in game_teams:
            if not isinstance(team, dict) or team.get("id") is None:
                continue
            tid = str(team["id"])
            players = team.get("players")
            if not isinstance(players, list):
                continue
            for player in players:
                if isinstance(player, dict) and player.get("id") is not None:
                    game_players_by_id[str(player["id"])] = (tid, player)

    seg_teams = segment.get("teams") if isinstance(segment, dict) else None
    source_teams = seg_teams if isinstance(seg_teams, list) and seg_teams else game_teams
    if not isinstance(source_teams, list):
        return

    for team in source_teams:
        if not isinstance(team, dict) or team.get("id") is None:
            continue
        tid = str(team["id"])
        players = team.get("players")
        if not isinstance(players, list):
            continue
        for player in players:
            if not isinstance(player, dict) or player.get("id") is None:
                continue
            pid = str(player["id"])
            game_entry = game_players_by_id.get(pid)
            game_player = game_entry[1] if game_entry is not None else {}

            char_id: str | None = None
            char_obj = game_player.get("character") or player.get("character")
            if isinstance(char_obj, dict) and char_obj.get("id") is not None:
                char_id = str(char_obj["id"])
            elif roster_map is not None and pid in roster_map:
                char_id = roster_map[pid].character_id or None

            alive_raw = player.get("alive")
            if alive_raw is None:
                alive_raw = game_player.get("alive", False)

            draft.player_rounds[pid] = PlayerRoundRecord(
                series_id=draft.series_id,
                game_id=draft.game_id,
                round_number=draft.round_number,
                player_id=pid,
                team_id=tid,
                character_id=char_id,
                alive=bool(alive_raw),
                kills=_as_int(player.get("kills"), default=0),
                deaths=_as_int(player.get("deaths"), default=0),
            )


class _SessionAccumulator:
    def __init__(
        self,
        series_id: str,
        session_number: int,
        rosters: dict[tuple[str, str], dict[str, RosterEntry]] | None,
        supplement_casts: dict[str, SupplementCast] | None = None,
        series_low_rate: bool = False,
    ) -> None:
        self.series_id = series_id
        self.session_number = session_number
        self.rosters = rosters or {}
        self.supplement_casts = supplement_casts or {}
        self.series_low_rate = series_low_rate
        self.state: dict[str, Any] = {}
        self.rounds: dict[tuple[str, int], _RoundDraft] = {}
        self.current_round_by_game: dict[str, int] = {}
        self.rolled_back_games: set[str] = set()
        self.purchases: list[PurchaseEvent] = []
        self.pending_utility_casts: list[_PendingUtilityCast] = []
        self.damage_events: list[DamageEventRecord] = []
        self.seen_events: int = 0

    def apply_event(self, occurred_at: str | None, event: dict[str, Any]) -> None:
        self.seen_events += 1
        event_type = str(event.get("type", ""))
        includes_full = bool(event.get("includesFullState", False))
        incoming_state = event.get("seriesState")

        if isinstance(incoming_state, dict) and incoming_state:
            if includes_full or not self.state:
                self.state = copy.deepcopy(incoming_state)
            else:
                _merge_state_in_place(self.state, incoming_state)

        if event_type == "series-!started-game":
            self._handle_rollback_game(event)
            return

        if event_type == "player-purchased-item":
            self._handle_purchase(event)
            return

        if event_type == "player-!purchased-item":
            self._handle_undo_purchase(event)
            return

        game = _current_game(self.state, event)
        if game is None or game.get("id") is None:
            return
        game_id = str(game["id"])
        if game_id in self.rolled_back_games:
            return

        if event_type == "game-started-round":
            self._handle_round_start(game, event, occurred_at)
        elif event_type == "round-ended-freezetime":
            self._handle_freezetime_end(game, event, occurred_at)
        elif event_type == "player-completed-plantBomb":
            self._handle_bomb_plant(game_id, occurred_at)
        elif event_type == "team-won-round":
            self._handle_team_won_round(game_id, event)
        elif event_type == "game-ended-round":
            self._handle_round_end(game, event, occurred_at)
        elif event_type == "player-used-ability":
            self._handle_player_used_ability(game, event, occurred_at)
        elif event_type == "player-damaged-player":
            self._handle_player_damaged_player(game_id, event, occurred_at)

    def _handle_rollback_game(self, event: dict[str, Any]) -> None:
        target = event.get("target")
        game_id: str | None = None
        if isinstance(target, dict) and target.get("id") is not None:
            game_id = str(target["id"])
        if game_id is None:
            return
        self.rolled_back_games.add(game_id)
        games = self.state.get("games")
        if isinstance(games, list):
            self.state["games"] = [
                g for g in games if not (isinstance(g, dict) and str(g.get("id")) == game_id)
            ]
        self.rounds = {k: v for k, v in self.rounds.items() if k[0] != game_id}
        self.current_round_by_game.pop(game_id, None)
        self.purchases = [p for p in self.purchases if p.game_id != game_id]
        self.pending_utility_casts = [
            c for c in self.pending_utility_casts if c.game_id != game_id
        ]
        self.damage_events = [d for d in self.damage_events if d.game_id != game_id]

    def _handle_purchase(self, event: dict[str, Any]) -> None:
        actor = event.get("actor")
        target = event.get("target")
        if not isinstance(actor, dict) or actor.get("id") is None:
            return
        if not isinstance(target, dict):
            return
        item_id = _extract_item_id(target)
        if item_id is None:
            return
        game = _current_game(self.state, event)
        game_id = str(game["id"]) if game is not None and game.get("id") is not None else None
        round_num = self.current_round_by_game.get(game_id) if game_id is not None else None
        self.purchases.append(
            PurchaseEvent(
                game_id=game_id,
                round_number=round_num,
                player_id=str(actor["id"]),
                item_id=item_id,
            )
        )

    def _handle_undo_purchase(self, event: dict[str, Any]) -> None:
        actor = event.get("actor")
        target = event.get("target")
        if not isinstance(actor, dict) or actor.get("id") is None:
            return
        if not isinstance(target, dict):
            return
        player_id = str(actor["id"])
        item_id = _extract_item_id(target)
        if item_id is None:
            return
        game = _current_game(self.state, event)
        game_id = str(game["id"]) if game is not None and game.get("id") is not None else None

        for idx in range(len(self.purchases) - 1, -1, -1):
            purchase = self.purchases[idx]
            if (
                purchase.player_id == player_id
                and purchase.item_id == item_id
                and (game_id is None or purchase.game_id in (None, game_id))
            ):
                self.purchases.pop(idx)
                break

        _remove_item_from_player_inventory(self.state, player_id, item_id)

    def _get_or_create_round(self, game_id: str, round_number: int) -> _RoundDraft:
        key = (game_id, round_number)
        draft = self.rounds.get(key)
        if draft is None:
            draft = _RoundDraft(
                series_id=self.series_id,
                game_id=game_id,
                round_number=round_number,
            )
            self.rounds[key] = draft
        self.current_round_by_game[game_id] = round_number
        return draft

    def _handle_round_start(
        self,
        game: dict[str, Any],
        event: dict[str, Any],
        occurred_at: str | None,
    ) -> None:
        game_id = str(game["id"])
        seg = _current_segment(game, event)
        round_number = _as_int(seg.get("sequenceNumber"), default=0) if seg is not None else 0
        if round_number <= 0:
            return
        draft = self._get_or_create_round(game_id, round_number)
        if draft.started_at is None:
            draft.started_at = occurred_at
        if draft.start_clock_seconds is None:
            draft.start_clock_seconds = _extract_clock_seconds(game)
        _capture_team_economy(draft, game)

    def _handle_freezetime_end(
        self,
        game: dict[str, Any],
        event: dict[str, Any],
        occurred_at: str | None,
    ) -> None:
        game_id = str(game["id"])
        seg = _current_segment(game, event)
        round_number = (
            _as_int(seg.get("sequenceNumber"), default=0)
            if seg is not None
            else self.current_round_by_game.get(game_id, 0)
        )
        if round_number <= 0:
            return
        draft = self._get_or_create_round(game_id, round_number)
        if draft.freezetime_ended_at is None and occurred_at is not None:
            draft.freezetime_ended_at = occurred_at
        _capture_team_economy(draft, game)

    def _lookup_player_context(
        self,
        game: dict[str, Any],
        game_id: str,
        player_id: str,
        actor: dict[str, Any] | None,
    ) -> tuple[str | None, str | None, str | None]:
        team_id: str | None = None
        side: str | None = None
        character_id: str | None = None

        if isinstance(actor, dict):
            actor_state = actor.get("state")
            if isinstance(actor_state, dict):
                if actor_state.get("teamId") is not None:
                    team_id = str(actor_state["teamId"])
                raw_side = actor_state.get("side")
                if isinstance(raw_side, str) and raw_side:
                    side = raw_side

        roster_map = self.rosters.get((self.series_id, game_id))
        if roster_map is not None and player_id in roster_map:
            entry = roster_map[player_id]
            if team_id is None and entry.team_id:
                team_id = entry.team_id
            if entry.character_id:
                character_id = entry.character_id
            if side is None and entry.side:
                side = entry.side

        if team_id is None or side is None or character_id is None:
            teams = game.get("teams")
            if isinstance(teams, list):
                for team in teams:
                    if not isinstance(team, dict):
                        continue
                    players = team.get("players")
                    if not isinstance(players, list):
                        continue
                    for player in players:
                        if not isinstance(player, dict) or str(player.get("id")) != player_id:
                            continue
                        if team_id is None and team.get("id") is not None:
                            team_id = str(team["id"])
                        if side is None and isinstance(team.get("side"), str) and team["side"]:
                            side = team["side"]
                        if character_id is None:
                            char_obj = player.get("character")
                            if isinstance(char_obj, dict) and char_obj.get("id") is not None:
                                character_id = str(char_obj["id"])
                        break

        return team_id, side, character_id

    def _handle_player_used_ability(
        self,
        game: dict[str, Any],
        event: dict[str, Any],
        occurred_at: str | None,
    ) -> None:
        if not self.supplement_casts:
            return
        event_id = event.get("id")
        if not isinstance(event_id, str):
            return
        supp = self.supplement_casts.get(event_id)
        if supp is None:
            return

        game_id = str(game["id"])
        round_number = self.current_round_by_game.get(game_id)
        actor = event.get("actor")
        actor_dict = actor if isinstance(actor, dict) else None
        player_id = supp.player_id or (
            str(actor_dict["id"])
            if actor_dict is not None and actor_dict.get("id") is not None
            else ""
        )
        team_id, side, character_id = self._lookup_player_context(
            game, game_id, player_id, actor_dict
        )
        if round_number is not None and team_id is not None and side is None:
            draft = self.rounds.get((game_id, round_number))
            if draft is not None:
                side = draft.team_sides.get(team_id)

        self.pending_utility_casts.append(
            _PendingUtilityCast(
                game_id=game_id,
                round_number=round_number,
                occurred_at=occurred_at or supp.occurred_at,
                supp=supp,
                team_id=team_id,
                side=side,
                character_id=character_id,
                map_bounds=_extract_map_bounds(game),
            )
        )

    def _handle_player_damaged_player(
        self,
        game_id: str,
        event: dict[str, Any],
        occurred_at: str | None,
    ) -> None:
        actor = event.get("actor")
        target = event.get("target")
        if not isinstance(actor, dict) or actor.get("id") is None:
            return
        if not isinstance(target, dict) or target.get("id") is None:
            return

        ability_sources = _extract_ability_damage_sources(actor)
        if not ability_sources:
            return

        round_number = self.current_round_by_game.get(game_id)
        source_player_id = str(actor["id"])
        victim_id = str(target["id"])
        victim_x, victim_y = _extract_player_position_2d(target)

        for ability in ability_sources:
            self.damage_events.append(
                DamageEventRecord(
                    series_id=self.series_id,
                    game_id=game_id,
                    round_number=round_number,
                    occurred_at=occurred_at,
                    source_player_id=source_player_id,
                    ability=ability,
                    victim_id=victim_id,
                    victim_x=victim_x,
                    victim_y=victim_y,
                )
            )

    def _handle_bomb_plant(self, game_id: str, occurred_at: str | None) -> None:
        round_number = self.current_round_by_game.get(game_id)
        if round_number is None:
            return
        draft = self.rounds.get((game_id, round_number))
        if draft is not None and draft.bomb_planted_at is None:
            draft.bomb_planted_at = occurred_at

    def _handle_team_won_round(self, game_id: str, event: dict[str, Any]) -> None:
        round_number = self.current_round_by_game.get(game_id)
        if round_number is None:
            return
        draft = self.rounds.get((game_id, round_number))
        actor = event.get("actor")
        if (
            draft is not None
            and isinstance(actor, dict)
            and actor.get("type") == "team"
            and actor.get("id") is not None
        ):
            draft.winner_team_id = str(actor["id"])

    def _handle_round_end(
        self,
        game: dict[str, Any],
        event: dict[str, Any],
        occurred_at: str | None,
    ) -> None:
        game_id = str(game["id"])
        seg = _current_segment(game, event)
        round_number = (
            _as_int(seg.get("sequenceNumber"), default=0)
            if seg is not None
            else self.current_round_by_game.get(game_id, 0)
        )
        if round_number <= 0:
            return
        draft = self._get_or_create_round(game_id, round_number)
        draft.ended_at = occurred_at
        draft.end_clock_seconds = _extract_clock_seconds(game)
        draft.finished = True

        if isinstance(seg, dict):
            seg_teams = seg.get("teams")
            if isinstance(seg_teams, list):
                for team in seg_teams:
                    if not isinstance(team, dict) or team.get("id") is None:
                        continue
                    tid = str(team["id"])
                    if tid not in draft.team_order:
                        draft.team_order.append(tid)
                    side = team.get("side")
                    if isinstance(side, str) and side:
                        draft.team_sides[tid] = side
                    if draft.winner_team_id is None and team.get("won") is True:
                        draft.winner_team_id = tid

        roster_map = self.rosters.get((self.series_id, game_id))
        _capture_player_rounds(draft, game, seg, roster_map)

    def finalize(self) -> SessionReplay:
        valid = bool(self.state.get("valid", False))
        rounds_out: list[RoundRecord] = []
        econ_out: list[TeamEconomyRecord] = []
        player_rounds_out: list[PlayerRoundRecord] = []

        for (_, _), draft in sorted(self.rounds.items(), key=lambda kv: (kv[0][0], kv[0][1])):
            if draft.game_id in self.rolled_back_games:
                continue
            team1_id = draft.team_order[0] if len(draft.team_order) > 0 else None
            team2_id = draft.team_order[1] if len(draft.team_order) > 1 else None
            max_loadout = max(draft.team_loadout.values(), default=0)
            round_type = classify_round_type(draft.round_number, max_loadout)

            rounds_out.append(
                RoundRecord(
                    series_id=draft.series_id,
                    game_id=draft.game_id,
                    round_number=draft.round_number,
                    started_at=draft.started_at,
                    ended_at=draft.ended_at,
                    start_clock_seconds=draft.start_clock_seconds,
                    end_clock_seconds=draft.end_clock_seconds,
                    finished=draft.finished,
                    winner_team_id=draft.winner_team_id,
                    team1_id=team1_id,
                    team1_side=draft.team_sides.get(team1_id) if team1_id is not None else None,
                    team2_id=team2_id,
                    team2_side=draft.team_sides.get(team2_id) if team2_id is not None else None,
                    bomb_planted_at=draft.bomb_planted_at,
                    round_type=round_type,
                    freezetime_ended_at=draft.freezetime_ended_at,
                )
            )

            for tid in draft.team_order:
                loadout = draft.team_loadout.get(tid, 0)
                econ_out.append(
                    TeamEconomyRecord(
                        series_id=draft.series_id,
                        game_id=draft.game_id,
                        round_number=draft.round_number,
                        team_id=tid,
                        side=draft.team_sides.get(tid),
                        money=draft.team_money.get(tid, 0),
                        loadout_value=loadout,
                        round_type=classify_round_type(draft.round_number, loadout),
                    )
                )

            for pid in sorted(draft.player_rounds.keys()):
                player_rounds_out.append(draft.player_rounds[pid])

        utility_casts_out: list[UtilityCastRecord] = []
        for pending in self.pending_utility_casts:
            if pending.game_id in self.rolled_back_games:
                continue
            cast_draft: _RoundDraft | None = (
                self.rounds.get((pending.game_id, pending.round_number))
                if pending.round_number is not None
                else None
            )
            t_round_seconds, phase = compute_round_timing(
                occurred_at=pending.occurred_at,
                freezetime_ended_at=(
                    cast_draft.freezetime_ended_at if cast_draft is not None else None
                ),
                bomb_planted_at=cast_draft.bomb_planted_at if cast_draft is not None else None,
            )
            supp = pending.supp
            low_rate = self.series_low_rate or (
                supp.frame_gap_ms is not None and supp.frame_gap_ms >= LOW_RATE_FRAME_GAP_MS
            )
            est = estimate_landing(
                ability=supp.ability,
                position=supp.position,
                view=supp.view,
                velocity=supp.velocity,
                quality=supp.quality,
                low_rate=low_rate,
                map_bounds=pending.map_bounds,
            )
            utility_casts_out.append(
                UtilityCastRecord(
                    series_id=self.series_id,
                    game_id=pending.game_id,
                    grid_event_id=supp.grid_event_id,
                    occurred_at=pending.occurred_at,
                    round_number=pending.round_number,
                    t_round_seconds=t_round_seconds,
                    phase=phase,
                    player_id=supp.player_id,
                    team_id=pending.team_id,
                    side=pending.side,
                    character_id=pending.character_id,
                    ability=supp.ability,
                    slot=supp.slot,
                    quality=supp.quality,
                    low_rate=low_rate,
                    cast_x=supp.position.x if supp.position is not None else None,
                    cast_y=supp.position.y if supp.position is not None else None,
                    cast_z=supp.position.z if supp.position is not None else None,
                    view_x=supp.view.x if supp.view is not None else None,
                    view_y=supp.view.y if supp.view is not None else None,
                    view_z=supp.view.z if supp.view is not None else None,
                    vel_x=supp.velocity.x if supp.velocity is not None else None,
                    vel_y=supp.velocity.y if supp.velocity is not None else None,
                    vel_z=supp.velocity.z if supp.velocity is not None else None,
                    est_x=est.est_x,
                    est_y=est.est_y,
                    family=est.family,
                    confidence=est.confidence,
                    capped=est.capped,
                )
            )

        damage_events_out = [
            d for d in self.damage_events if d.game_id not in self.rolled_back_games
        ]

        return SessionReplay(
            session_number=self.session_number,
            valid=valid,
            final_state=self.state,
            rounds=rounds_out,
            team_economy=econ_out,
            player_rounds=player_rounds_out,
            purchases=list(self.purchases),
            rolled_back_games=set(self.rolled_back_games),
            utility_casts=utility_casts_out,
            damage_events=damage_events_out,
        )


def replay_envelopes(
    series_id: str,
    envelopes: Iterable[dict[str, Any]],
    rosters: dict[tuple[str, str], dict[str, RosterEntry]] | None = None,
    supplement_casts: dict[str, SupplementCast] | None = None,
    series_low_rate: bool = False,
) -> ReplayResult:
    """Replay a stream of GRID envelopes, separating feed sessions and keeping only valid ones."""
    sessions: list[SessionReplay] = []
    current: _SessionAccumulator | None = None
    session_counter = 0

    for envelope in envelopes:
        occurred_at_raw = envelope.get("occurredAt")
        occurred_at = str(occurred_at_raw) if occurred_at_raw is not None else None
        events = envelope.get("events")
        if not isinstance(events, list):
            continue
        for event in events:
            if not isinstance(event, dict):
                continue
            event_type = str(event.get("type", ""))
            if event_type == "grid-started-feed":
                if current is not None and current.seen_events > 0:
                    sessions.append(current.finalize())
                session_counter += 1
                current = _SessionAccumulator(
                    series_id,
                    session_counter,
                    rosters,
                    supplement_casts=supplement_casts,
                    series_low_rate=series_low_rate,
                )
                continue
            if current is None:
                session_counter += 1
                current = _SessionAccumulator(
                    series_id,
                    session_counter,
                    rosters,
                    supplement_casts=supplement_casts,
                    series_low_rate=series_low_rate,
                )
            current.apply_event(occurred_at, event)

    if current is not None and current.seen_events > 0:
        sessions.append(current.finalize())

    valid_sessions = [s for s in sessions if s.valid]
    rounds_by_key: dict[tuple[str, int], RoundRecord] = {}
    econ_by_key: dict[tuple[str, int, str], TeamEconomyRecord] = {}
    player_rounds_by_key: dict[tuple[str, int, str], PlayerRoundRecord] = {}
    utility_casts_by_key: dict[str, UtilityCastRecord] = {}
    damage_events_out: list[DamageEventRecord] = []

    for session in valid_sessions:
        for r in session.rounds:
            rounds_by_key[(r.game_id, r.round_number)] = r
        for e in session.team_economy:
            econ_by_key[(e.game_id, e.round_number, e.team_id)] = e
        for p in session.player_rounds:
            player_rounds_by_key[(p.game_id, p.round_number, p.player_id)] = p
        for u in session.utility_casts:
            utility_casts_by_key[u.grid_event_id] = u
        damage_events_out.extend(session.damage_events)

    return ReplayResult(
        series_id=series_id,
        sessions=sessions,
        valid_sessions=valid_sessions,
        rounds=list(rounds_by_key.values()),
        team_economy=list(econ_by_key.values()),
        player_rounds=list(player_rounds_by_key.values()),
        utility_casts=list(utility_casts_by_key.values()),
        damage_events=damage_events_out,
    )
