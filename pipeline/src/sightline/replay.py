"""GRID event replay core with partial state merging, reversals, and session handling."""

from __future__ import annotations

import copy
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from sightline.economy import RoundType, classify_round_type
from sightline.meta import RosterEntry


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


@dataclass
class ReplayResult:
    """Aggregated replay output across valid feed sessions of a series."""

    series_id: str
    sessions: list[SessionReplay]
    valid_sessions: list[SessionReplay]
    rounds: list[RoundRecord]
    team_economy: list[TeamEconomyRecord]
    player_rounds: list[PlayerRoundRecord]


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
    player_rounds: dict[str, PlayerRoundRecord] = field(default_factory=dict)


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
    ) -> None:
        self.series_id = series_id
        self.session_number = session_number
        self.rosters = rosters or {}
        self.state: dict[str, Any] = {}
        self.rounds: dict[tuple[str, int], _RoundDraft] = {}
        self.current_round_by_game: dict[str, int] = {}
        self.rolled_back_games: set[str] = set()
        self.purchases: list[PurchaseEvent] = []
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
            self._handle_freezetime_end(game, event)
        elif event_type == "player-completed-plantBomb":
            self._handle_bomb_plant(game_id, occurred_at)
        elif event_type == "team-won-round":
            self._handle_team_won_round(game_id, event)
        elif event_type == "game-ended-round":
            self._handle_round_end(game, event, occurred_at)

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

    def _handle_freezetime_end(self, game: dict[str, Any], event: dict[str, Any]) -> None:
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
        _capture_team_economy(draft, game)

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

        return SessionReplay(
            session_number=self.session_number,
            valid=valid,
            final_state=self.state,
            rounds=rounds_out,
            team_economy=econ_out,
            player_rounds=player_rounds_out,
            purchases=list(self.purchases),
            rolled_back_games=set(self.rolled_back_games),
        )


def replay_envelopes(
    series_id: str,
    envelopes: Iterable[dict[str, Any]],
    rosters: dict[tuple[str, str], dict[str, RosterEntry]] | None = None,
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
                current = _SessionAccumulator(series_id, session_counter, rosters)
                continue
            if current is None:
                session_counter += 1
                current = _SessionAccumulator(series_id, session_counter, rosters)
            current.apply_event(occurred_at, event)

    if current is not None and current.seen_events > 0:
        sessions.append(current.finalize())

    valid_sessions = [s for s in sessions if s.valid]
    rounds_by_key: dict[tuple[str, int], RoundRecord] = {}
    econ_by_key: dict[tuple[str, int, str], TeamEconomyRecord] = {}
    player_rounds_by_key: dict[tuple[str, int, str], PlayerRoundRecord] = {}

    for session in valid_sessions:
        for r in session.rounds:
            rounds_by_key[(r.game_id, r.round_number)] = r
        for e in session.team_economy:
            econ_by_key[(e.game_id, e.round_number, e.team_id)] = e
        for p in session.player_rounds:
            player_rounds_by_key[(p.game_id, p.round_number, p.player_id)] = p

    return ReplayResult(
        series_id=series_id,
        sessions=sessions,
        valid_sessions=valid_sessions,
        rounds=list(rounds_by_key.values()),
        team_economy=list(econ_by_key.values()),
        player_rounds=list(player_rounds_by_key.values()),
    )
