"""Deterministic rule-based counter-plan card generator (no LLM)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

COUNTER_MIN_SUPPORT = 0.60
COUNTER_MIN_ROUNDS = 10
MIN_SAMPLE_DEFAULT = 8

CounterCardKind = Literal["op_setup_window", "trap_setup", "pistol_pattern"]

UTILITY_ANSWERS: dict[str, str] = {
    "trapwire": "Sova Shock Bolt, Raze Paint Shells, or Breach Aftershock",
    "spycam": "early dart/dog clear or pre-aimed shot before entry",
    "cyber_cage": "wait out cage duration or flash through choke",
    "alarmbot": "Sova Shock Bolt, KAY/O FRAG/ment, or Raze Paint Shells",
    "turret": "smoke line of sight or jump-spot and break with rifle",
    "nanoswarm": "Sova Shock Bolt or bait detonation before execute",
    "trademark": "Sova Shock Bolt, Raze Paint Shells, or smoke-walk clear",
    "shear": "bait wall trigger with utility or jump-peek before entry",
    "arc_rose": "turn flash or break wall-mounted rose on sight",
    "razorvine": "bait activation or clear with Sova Shock Bolt",
    "barrier_mesh": "break center orb early or rotate past choke",
    "sonic_sensor": "silent walk past sensor or clear with recon/damage utility",
    "gravnet": "default spacing to avoid multi-player snare",
    "recon_bolt": "pre-aim common lineup spot and shoot dart immediately",
    "haunt": "pre-aim high lineup and break eye before full reveal",
    "zero_point": "play off-angles outside knife radius or shoot knife",
}

DEFAULT_UTILITY_ANSWER = "recon drone, prowler, or flash clear before entry"


@dataclass(frozen=True)
class SetupFingerprintInput:
    """Minimal fingerprint fields required by deterministic counter rules."""

    map_name: str
    side: str
    player: str
    agent: str
    ability: str
    callout: str
    n_rounds: int
    denom_rounds: int
    share: float
    n_matches: int


@dataclass(frozen=True)
class OpWindowClusterInput:
    """Minimal Op setup window cluster fields required by deterministic counter rules."""

    window: str
    callout: str
    aggression: str
    n_stretches: int
    n_rounds: int
    window_n_stretches: int
    window_n_rounds: int
    share: float
    n_matches: int
    top_holder: str
    top_agent: str


@dataclass(frozen=True)
class PistolSideInput:
    """Minimal per-side pistol stats required by deterministic counter rules."""

    map_name: str
    side: str
    n_rounds: int
    wins: int
    win_rate: float
    first_duel_wins: int
    first_duel_total: int
    first_duel_win_rate: float
    n_matches: int


@dataclass(frozen=True)
class CounterCard:
    """Deterministic anti-strat suggestion card with full evidence."""

    id: str
    kind: CounterCardKind
    map_name: str
    side: str
    title: str
    text: str
    support: float
    numerator: int
    denominator: int
    n_matches: int
    patches: list[str]
    callout: str | None
    low_sample: bool


def _slug(value: str) -> str:
    cleaned = "".join(ch.lower() if ch.isalnum() else "-" for ch in value)
    parts = [p for p in cleaned.split("-") if p]
    return "-".join(parts) if parts else "unknown"


def _utility_answer(ability: str) -> str:
    key = ability.strip().lower().replace(" ", "_").replace("-", "_")
    return UTILITY_ANSWERS.get(key, DEFAULT_UTILITY_ANSWER)


def _meets_threshold(support: float, denominator: int) -> bool:
    return denominator >= COUNTER_MIN_ROUNDS and support >= COUNTER_MIN_SUPPORT - 1e-12


def generate_counter_cards(
    *,
    op_clusters_by_map: dict[str, list[OpWindowClusterInput]],
    fingerprints_by_map: dict[str, list[SetupFingerprintInput]],
    pistol_sides_by_map: dict[str, list[PistolSideInput]],
    map_patches: dict[str, list[str]],
) -> list[CounterCard]:
    """Generate deterministic counter-plan cards (support >= 60%, n >= 10 rounds)."""
    cards: list[CounterCard] = []

    next_window_map = {"0-20": "20-40", "20-40": "40+"}

    for map_name in sorted(op_clusters_by_map.keys()):
        clusters = op_clusters_by_map[map_name]
        patches = list(map_patches.get(map_name, []))
        best_by_window: dict[str, OpWindowClusterInput] = {}
        for cl in clusters:
            prev = best_by_window.get(cl.window)
            if prev is None or (cl.share, cl.n_stretches) > (prev.share, prev.n_stretches):
                best_by_window[cl.window] = cl

        for idx, cl in enumerate(clusters):
            if not _meets_threshold(cl.share, cl.window_n_rounds):
                continue
            if cl.n_rounds < COUNTER_MIN_ROUNDS:
                continue
            pct = round(cl.share * 100.0)
            rotate_clause = ""
            nxt_win = next_window_map.get(cl.window)
            if nxt_win is not None and nxt_win in best_by_window:
                nxt = best_by_window[nxt_win]
                if (
                    nxt.callout != cl.callout
                    and _meets_threshold(nxt.share, nxt.window_n_rounds)
                    and nxt.n_rounds >= COUNTER_MIN_ROUNDS
                ):
                    nxt_pct = round(nxt.share * 100.0)
                    rotate_clause = (
                        f"; then shifts to {nxt.callout} "
                        f"({nxt_pct}% of {nxt.window_n_rounds} rounds in {nxt_win} s)"
                    )
            agg_label = (
                "aggressive forward" if cl.aggression == "aggressive_forward" else "passive deep"
            )
            holder_desc = (
                f"{cl.top_holder} on {cl.top_agent}" if cl.top_agent else cl.top_holder
            )
            text = (
                f"Their Op ({holder_desc}) holds {cl.callout} in {pct}% of {cl.window} s rounds "
                f"({cl.n_rounds}/{cl.window_n_rounds} rounds, "
                f"{cl.n_stretches}/{cl.window_n_stretches} stretches, {agg_label}): "
                f"smoke {cl.callout} or wait out the timing{rotate_clause}."
            )
            cards.append(
                CounterCard(
                    id=f"op-{_slug(map_name)}-{_slug(cl.window)}-{_slug(cl.callout)}-{idx}",
                    kind="op_setup_window",
                    map_name=map_name,
                    side="defender",
                    title=f"Deny {cl.callout} Op in {cl.window} s ({pct}%)",
                    text=text,
                    support=round(cl.share, 3),
                    numerator=cl.n_rounds,
                    denominator=cl.window_n_rounds,
                    n_matches=cl.n_matches,
                    patches=patches,
                    callout=cl.callout,
                    low_sample=cl.n_rounds < MIN_SAMPLE_DEFAULT,
                )
            )

    for map_name in sorted(fingerprints_by_map.keys()):
        patches = list(map_patches.get(map_name, []))
        for idx, fp in enumerate(fingerprints_by_map[map_name]):
            if not _meets_threshold(fp.share, fp.denom_rounds):
                continue
            if fp.n_rounds < COUNTER_MIN_ROUNDS:
                continue
            pct = round(fp.share * 100.0)
            answer = _utility_answer(fp.ability)
            text = (
                f"Clear {fp.callout} {fp.ability} ({fp.player} on {fp.agent}, "
                f"{pct}%: {fp.n_rounds}/{fp.denom_rounds} {fp.side} rounds) before execute; "
                f"utility answer: {answer}."
            )
            cards.append(
                CounterCard(
                    id=(
                        f"trap-{_slug(map_name)}-{_slug(fp.side)}-"
                        f"{_slug(fp.ability)}-{_slug(fp.callout)}-{idx}"
                    ),
                    kind="trap_setup",
                    map_name=map_name,
                    side=fp.side,
                    title=f"Clear {fp.callout} {fp.ability} ({pct}%)",
                    text=text,
                    support=round(fp.share, 3),
                    numerator=fp.n_rounds,
                    denominator=fp.denom_rounds,
                    n_matches=fp.n_matches,
                    patches=patches,
                    callout=fp.callout,
                    low_sample=fp.denom_rounds < MIN_SAMPLE_DEFAULT,
                )
            )

    for map_name in sorted(pistol_sides_by_map.keys()):
        patches = list(map_patches.get(map_name, []))
        for ps in pistol_sides_by_map[map_name]:
            if _meets_threshold(ps.first_duel_win_rate, ps.first_duel_total):
                pct = round(ps.first_duel_win_rate * 100.0)
                advice = (
                    "avoid dry 1v1 peeks; trade with flash or double-swing"
                    if ps.side == "attacker"
                    else "use recon/flash before taking opening contact"
                )
                text = (
                    f"On {map_name} {ps.side} pistol, they win {pct}% of opening duels "
                    f"({ps.first_duel_wins}/{ps.first_duel_total} rounds): {advice}."
                )
                cards.append(
                    CounterCard(
                        id=f"pistol-{_slug(map_name)}-{_slug(ps.side)}-first-duel",
                        kind="pistol_pattern",
                        map_name=map_name,
                        side=ps.side,
                        title=f"Respect {ps.side} pistol opening duels ({pct}%)",
                        text=text,
                        support=round(ps.first_duel_win_rate, 3),
                        numerator=ps.first_duel_wins,
                        denominator=ps.first_duel_total,
                        n_matches=ps.n_matches,
                        patches=patches,
                        callout=None,
                        low_sample=ps.first_duel_total < MIN_SAMPLE_DEFAULT,
                    )
                )
            elif _meets_threshold(ps.win_rate, ps.n_rounds):
                pct = round(ps.win_rate * 100.0)
                advice = (
                    "prepare anti-rush utility and crossfires"
                    if ps.side == "attacker"
                    else "default slower and clear retake utility"
                )
                text = (
                    f"On {map_name} {ps.side} pistol, they convert {pct}% of rounds "
                    f"({ps.wins}/{ps.n_rounds} rounds): {advice}."
                )
                cards.append(
                    CounterCard(
                        id=f"pistol-{_slug(map_name)}-{_slug(ps.side)}-winrate",
                        kind="pistol_pattern",
                        map_name=map_name,
                        side=ps.side,
                        title=f"Prep against {ps.side} pistol ({pct}% win rate)",
                        text=text,
                        support=round(ps.win_rate, 3),
                        numerator=ps.wins,
                        denominator=ps.n_rounds,
                        n_matches=ps.n_matches,
                        patches=patches,
                        callout=None,
                        low_sample=ps.n_rounds < MIN_SAMPLE_DEFAULT,
                    )
                )

    cards.sort(key=lambda c: (-c.support, -c.denominator, c.map_name, c.kind, c.id))
    return cards
