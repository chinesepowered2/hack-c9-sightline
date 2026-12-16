"""Build precomputed tactical aggregates from local DuckDB into typed dataclasses.

Methodology notes:
- Grid binning: 48x48 uniform bins over per-map union bounds (from games_meta, rounded to
  1 decimal). Only bin centers (or cluster means snapped to bin centers) are exported.
- Landing re-estimation: arc-family casts are re-estimated at build time using fitted_v0
  from validation_stats when present (via estimate_landing(..., v0_override=...)).
- Setup fingerprints: pure-numpy DBSCAN (eps=350 cm, min_samples=4) over landing positions
  per (team, map, side, player, agent, ability). Defense early window covers freeze-time
  setups and [0, 30] s pre-plant ([-35, 30] s, excluding post-plant); attack early window
  covers [0, 40] s pre-plant. Only clusters with >= 4 casts are retained.
- Op stretch merging (Conductor addendum 2): consecutive stretches of the same player in the
  same round with gap <= 3 s (next.t_start - prev.t_end <= 3) are merged before time-window
  bucketing (freeze for starts < 0, then 0-20, 20-40, 40+) and hold-duration averaging. Counter
  cards only use the numeric windows. Raw DuckDB rows stay untouched.
- Op aggression classification: a merged defense stretch is classified as aggressive_forward
  when net_displacement_cm <= 1500 cm AND its mean position is closer to the attacker freeze
  centroid than to the defender freeze centroid (halves split by the perpendicular bisector
  between the two freeze-tick centroids); otherwise passive_deep.
- Self-scout predictability: per (player, agent, ability) group with at least one early-setup
  cluster, normalized Shannon entropy H / log(max(2, k)) over that group's cluster round counts
  plus one residual count of early-cast rounds not covered by any cluster. The team map-side
  score is the mean of group entropies weighted by each group's early-cast round count.
  0 = every group repeats one setup, 1 = uniform variety; None when no clusters exist.
- Map callouts: A/B site centers from deterministic k-means (k=2) over bomb_plant_x/y when
  available, falling back to weighted k-means (k=2) over post-plant move_ticks bins (or
  post-plant kills). Deterministic A/B rule: higher (x + y) is labeled "A site", lower is
  "B site". Spawns are attacker/defender freeze-phase tick centroids. Mid is the midpoint of
  A and B nudged to the densest 96x96 movement bin within 20% of map width. Clusters outside
  20% of map diagonal from all anchors fall back honestly to a coarse 3x3 grid ("top-left",
  "center", etc.).
"""

from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import duckdb
import numpy as np

from sightline import CODE_VERSION
from sightline.counterplans import (
    MIN_SAMPLE_DEFAULT,
    CounterCard,
    OpWindowClusterInput,
    PistolSideInput,
    SetupFingerprintInput,
    generate_counter_cards,
)
from sightline.estimator import MapBounds, Vec3, estimate_landing
from sightline.meta import resolve_data_dir

UTILITY_BINS = 48
DENSITY_BINS = 96
DBSCAN_EPS_CM = 350.0
DBSCAN_MIN_SAMPLES = 4
OP_MERGE_GAP_S = 3
OP_HANDOFF_GAP_S = 15
OP_AGGRESSIVE_MAX_NET_DISP_CM = 1500.0
DEFENSE_EARLY_MIN_T_S = -35.0
DEFENSE_EARLY_MAX_T_S = 30.0
ATTACK_EARLY_MAX_T_S = 40.0
FIRST_CONTACT_MAX_S = 5.0


def first_kills_cte() -> str:
    """Kills within the opening-contact window that count as first duels."""
    return f"""first_kills AS (
                SELECT
                    series_id, game_id, round_number, killer_team_id,
                    ROW_NUMBER() OVER (
                        PARTITION BY series_id, game_id, round_number
                        ORDER BY COALESCE(t_round_seconds, 1e9), COALESCE(occurred_at, '')
                    ) AS rn
                FROM kills
                WHERE round_number IS NOT NULL
                  AND t_round_seconds IS NOT NULL
                  AND t_round_seconds <= {FIRST_CONTACT_MAX_S}
            )"""

OpWindowName = Literal["freeze", "0-20", "20-40", "40+"]
AggressionKind = Literal["aggressive_forward", "passive_deep"]

type GroupKey = tuple[str, str, str, str, str, str, str, str, str, str, str, str]
type CellBinMap = dict[tuple[int, int], list[float]]
type AbilityKey = tuple[str, str, str]
type SsGroupKey = tuple[str, str, str, str, str, str]


@dataclass(frozen=True)
class GridSpec:
    """Uniform 2D bin lattice over a map's bounding box."""

    min_x: float
    max_x: float
    min_y: float
    max_y: float
    n_bins: int = UTILITY_BINS

    @property
    def step_x(self) -> float:
        span = self.max_x - self.min_x
        return span / self.n_bins if span > 0.0 else 1.0

    @property
    def step_y(self) -> float:
        span = self.max_y - self.min_y
        return span / self.n_bins if span > 0.0 else 1.0

    def bin_index(self, x: float, y: float) -> tuple[int, int]:
        ix = int(math.floor((x - self.min_x) / self.step_x))
        iy = int(math.floor((y - self.min_y) / self.step_y))
        ix = max(0, min(self.n_bins - 1, ix))
        iy = max(0, min(self.n_bins - 1, iy))
        return ix, iy

    def bin_center(self, ix: int, iy: int) -> tuple[float, float]:
        cx = round(self.min_x + (ix + 0.5) * self.step_x, 1)
        cy = round(self.min_y + (iy + 0.5) * self.step_y, 1)
        return cx, cy

    def snap(self, x: float, y: float) -> tuple[float, float]:
        ix, iy = self.bin_index(x, y)
        return self.bin_center(ix, iy)


@dataclass(frozen=True)
class RawOpStretch:
    """Raw DuckDB op_stretches row loaded for merging and profiling."""

    series_id: str
    game_id: str
    round_number: int
    player_id: str
    player_name: str
    team_id: str
    side: str
    agent: str
    map_name: str
    t_start: int
    t_end: int
    mean_x: float
    mean_y: float
    path_length_cm: float
    net_displacement_cm: float
    n_op_kills: int
    died_holding: bool


@dataclass(frozen=True)
class MergedOpStretch:
    """Merged Operator holding stretch after bridging feed gaps <= 3 s."""

    series_id: str
    game_id: str
    round_number: int
    player_id: str
    player_name: str
    team_id: str
    side: str
    agent: str
    map_name: str
    t_start: int
    t_end: int
    hold_seconds: int
    mean_x: float
    mean_y: float
    path_length_cm: float
    net_displacement_cm: float
    n_op_kills: int
    died_holding: bool
    raw_count: int


@dataclass(frozen=True)
class CalloutAnchor:
    """Named map anchor coordinate snapped to the 48x48 bin center lattice."""

    label: str
    kind: str
    cx: float
    cy: float
    n_support: int


@dataclass(frozen=True)
class MapCallouts:
    """Derived map anchors and methodology metadata."""

    map_name: str
    bounds: dict[str, float]
    width_bins: int
    site_source: str
    ab_rule: str
    callouts: list[CalloutAnchor]


@dataclass(frozen=True)
class MapDensity:
    """96x96 log1p movement density raster normalized to 0..255."""

    map_name: str
    width: int
    height: int
    bounds: dict[str, float]
    total_ticks: int
    values: list[int]


@dataclass(frozen=True)
class ValidationSummaryRow:
    """Validation stats row carried into manifest.json."""

    ability: str
    family: str
    n_pairs: int
    median_error: float | None
    p25_error: float | None
    p75_error: float | None
    fitted_v0: float | None
    holdout_median_error: float | None


@dataclass(frozen=True)
class CubeGroup:
    """Utility cube group metadata and denominators."""

    group_id: int
    layer: str
    ability: str
    side: str
    round_type: str
    time_bucket: str
    phase: str
    player: str
    agent: str
    patch: str
    event: str
    year: str
    opponent_team_id: str
    n_rounds: int
    n_matches: int
    patches: list[str]
    events: list[str]
    first_date: str
    last_date: str
    low_sample: bool


@dataclass(frozen=True)
class CubeCell:
    """Binned utility cube cell at a 48x48 bin center."""

    group_id: int
    cx: float
    cy: float
    weight_sum: float
    n: int


@dataclass(frozen=True)
class TeamMapMargins:
    """Denominator round counts per (team_id, map)."""

    total_rounds: int
    total_matches: int
    by_side: dict[str, int]
    by_round_type: dict[str, int]
    by_side_phase: dict[str, int]


@dataclass(frozen=True)
class SetupFingerprint:
    """DBSCAN setup cluster with support >= 4 casts and bin-snapped center."""

    side: str
    player: str
    agent: str
    ability: str
    cx: float
    cy: float
    spread_cm: float
    n_casts: int
    n_rounds: int
    denom_rounds: int
    n_matches: int
    share: float
    callout: str
    low_sample: bool


@dataclass(frozen=True)
class FingerprintCoverage:
    """Share of early casts captured inside clusters per (side, player, agent, ability)."""

    side: str
    player: str
    agent: str
    ability: str
    clustered_casts: int
    total_casts: int
    coverage: float


@dataclass(frozen=True)
class TeamMapUtility:
    """Combined utility cube, margins, and setup fingerprints per (team_id, map)."""

    team_id: str
    team_name: str
    map_name: str
    width_bins: int
    bounds: dict[str, float]
    margins: TeamMapMargins
    ability_margins: dict[str, dict[str, int]]
    groups: list[CubeGroup]
    cells: list[CubeCell]
    fingerprints: list[SetupFingerprint]
    fingerprint_coverage: list[FingerprintCoverage]


@dataclass(frozen=True)
class WeaponBuyRate:
    """Team-level Operator/Odin post-buy possession rate for a round_type."""

    round_type: str
    n_rounds: int
    n_matches: int
    operator_rounds: int
    operator_rate: float
    odin_rounds: int
    odin_rate: float
    low_sample: bool


@dataclass(frozen=True)
class PlayerWeaponBuyRate:
    """Player-level Operator/Odin post-buy possession rate for a round_type."""

    player: str
    agent: str
    round_type: str
    n_rounds: int
    operator_rounds: int
    operator_rate: float
    odin_rounds: int
    odin_rate: float
    low_sample: bool


@dataclass(frozen=True)
class OpHolderStat:
    """Operator holder summary from merged stretches."""

    player: str
    agent: str
    n_stretches: int
    n_rounds: int
    n_matches: int


@dataclass(frozen=True)
class OpWindowCluster:
    """Defense Op setup cluster (support >= 4) within a time window."""

    cx: float
    cy: float
    callout: str
    n_stretches: int
    n_rounds: int
    n_matches: int
    share: float
    mean_hold_s: float
    op_kills: int
    died_holding: int
    aggression: AggressionKind
    top_holder: str
    top_agent: str
    low_sample: bool


@dataclass(frozen=True)
class OpWindowStat:
    """Defense Op time window summary (0-20, 20-40, 40+)."""

    window: OpWindowName
    n_stretches: int
    n_rounds: int
    n_matches: int
    mean_hold_s: float
    op_kills: int
    died_holding: int
    aggressive_count: int
    passive_count: int
    low_sample: bool
    clusters: list[OpWindowCluster]
    callouts: list[OpWindowCluster]


@dataclass(frozen=True)
class OpHandoffStat:
    """Operator possession hand-off count between teammates within 15 s."""

    from_player: str
    to_player: str
    n: int
    n_rounds: int
    n_matches: int


@dataclass(frozen=True)
class OpMapProfile:
    """Full Operator/Odin profile per (team_id, map)."""

    team_id: str
    team_name: str
    map_name: str
    width_bins: int
    bounds: dict[str, float]
    raw_stretches: int
    merged_stretches: int
    buy_rates: list[WeaponBuyRate]
    player_buy_rates: list[PlayerWeaponBuyRate]
    holders: list[OpHolderStat]
    windows: list[OpWindowStat]
    handoffs: list[OpHandoffStat]


@dataclass(frozen=True)
class PistolSideStat:
    """Per-side pistol round win and opening-duel stats."""

    side: str
    n_rounds: int
    wins: int
    win_rate: float
    first_duel_wins: int
    first_duel_total: int
    first_duel_win_rate: float
    first_duel_low_sample: bool
    low_sample: bool


@dataclass(frozen=True)
class PistolWeaponStat:
    """Pistol round kill weapon breakdown with denominator."""

    weapon: str
    kills: int
    total_kills: int
    share: float


@dataclass(frozen=True)
class PistolMapProfile:
    """Pistol round tendencies per (team_id, map)."""

    map_name: str
    total_pistol_rounds: int
    n_matches: int
    low_sample: bool
    by_side: list[PistolSideStat]
    top_weapons: list[PistolWeaponStat]


@dataclass(frozen=True)
class TeamPistolProfile:
    """All pistol tendencies for a team across maps."""

    team_id: str
    team_name: str
    maps: dict[str, PistolMapProfile]


@dataclass(frozen=True)
class ReadableHabit:
    """Top readable setup habit surfaced in self-scout."""

    player: str
    agent: str
    ability: str
    callout: str
    cx: float
    cy: float
    n_rounds: int
    denom_rounds: int
    n_matches: int
    share: float
    low_sample: bool


@dataclass(frozen=True)
class SelfScoutSide:
    """Predictability score (normalized entropy) and top habits for one map+side."""

    entropy_norm: float | None
    n_clusters: int
    n_rounds: int
    n_matches: int
    low_sample: bool
    top_readable_habits: list[ReadableHabit]


@dataclass(frozen=True)
class TeamSelfScout:
    """Self-scout predictability profile across maps for one team."""

    team_id: str
    team_name: str
    seasons: list[str]
    maps: dict[str, dict[str, SelfScoutSide]]


@dataclass(frozen=True)
class TeamCounterPlan:
    """Deterministic counter-plan cards for one team."""

    team_id: str
    team_name: str
    cards: list[CounterCard]


@dataclass(frozen=True)
class TeamManifestEntry:
    """Team metadata summary for manifest.json."""

    team_id: str
    name: str
    seasons: list[str]
    n_matches: int
    n_rounds: int
    maps: list[str]
    map_rounds: dict[str, int]


@dataclass(frozen=True)
class DemoChoice:
    """Deterministic demo opponent pick for the Cloud9 GC story."""

    opponent_team_id: str
    basis: str


@dataclass(frozen=True)
class MapManifestEntry:
    """Map metadata summary for manifest.json."""

    map_name: str
    bounds: dict[str, float]
    width_bins: int
    density_bins: int
    n_rounds: int
    n_matches: int


@dataclass(frozen=True)
class BuildArtifacts:
    """Complete in-memory and serialized output of `sightline build`."""

    code_version: str
    built_at: str
    teams: list[TeamManifestEntry]
    maps: dict[str, MapManifestEntry]
    validation: list[ValidationSummaryRow]
    densities: dict[str, MapDensity]
    callouts: dict[str, MapCallouts]
    team_maps: dict[str, dict[str, TeamMapUtility]]
    op_profiles: dict[str, dict[str, OpMapProfile]]
    pistol_profiles: dict[str, TeamPistolProfile]
    counter_plans: dict[str, TeamCounterPlan]
    self_scouts: dict[str, TeamSelfScout]
    raw_op_stretches: int
    merged_op_stretches: int
    demo: DemoChoice | None


@dataclass(frozen=True)
class BuildSummary:
    """Concise summary returned by build_aggregates."""

    n_teams: int
    n_maps: int
    n_team_maps: int
    n_counter_cards: int
    raw_op_stretches: int
    merged_op_stretches: int
    artifact_path: Path


def dbscan(
    points: np.ndarray,
    eps: float = DBSCAN_EPS_CM,
    min_samples: int = DBSCAN_MIN_SAMPLES,
) -> np.ndarray:
    """Pure-numpy deterministic DBSCAN returning cluster labels (0..k-1) or -1 for noise."""
    n = int(points.shape[0])
    labels = np.full(n, -1, dtype=np.int64)
    if n == 0 or n < min_samples:
        return labels

    eps_sq = float(eps) * float(eps)
    visited = np.zeros(n, dtype=bool)
    cluster_id = 0

    def region_query(idx: int) -> list[int]:
        diffs = points - points[idx]
        dist_sq = diffs[:, 0] * diffs[:, 0] + diffs[:, 1] * diffs[:, 1]
        return [int(j) for j in np.flatnonzero(dist_sq <= eps_sq)]

    for i in range(n):
        if visited[i]:
            continue
        visited[i] = True
        neighbors = region_query(i)
        if len(neighbors) < min_samples:
            labels[i] = -1
            continue

        labels[i] = cluster_id
        queue: list[int] = list(neighbors)
        in_queue: set[int] = set(neighbors)
        pos = 0
        while pos < len(queue):
            q = queue[pos]
            pos += 1
            if not visited[q]:
                visited[q] = True
                q_neighbors = region_query(q)
                if len(q_neighbors) >= min_samples:
                    for nb in q_neighbors:
                        if nb not in in_queue:
                            in_queue.add(nb)
                            queue.append(nb)
            if labels[q] == -1:
                labels[q] = cluster_id
        cluster_id += 1

    return labels


def kmeans_2(
    points: np.ndarray,
    weights: np.ndarray | None = None,
    max_iter: int = 50,
) -> tuple[tuple[float, float], tuple[float, float]]:
    """Deterministic 2-means clustering initialized by min/max (x + y) points."""
    n = int(points.shape[0])
    if n == 0:
        return (0.0, 0.0), (0.0, 0.0)
    if n == 1:
        p = (float(points[0, 0]), float(points[0, 1]))
        return p, p

    w = np.ones(n, dtype=np.float64) if weights is None else weights.astype(np.float64)
    sums = points[:, 0] + points[:, 1]
    idx_min = int(np.argmin(sums))
    idx_max = int(np.argmax(sums))
    if idx_min == idx_max:
        idx_max = 1 if idx_min == 0 else 0

    c0 = points[idx_min].astype(np.float64).copy()
    c1 = points[idx_max].astype(np.float64).copy()

    for _ in range(max_iter):
        d0 = np.sum((points - c0) ** 2, axis=1)
        d1 = np.sum((points - c1) ** 2, axis=1)
        assign1 = d1 < d0
        mask0 = ~assign1
        mask1 = assign1
        new_c0 = c0
        new_c1 = c1
        if np.any(mask0) and float(np.sum(w[mask0])) > 0.0:
            new_c0 = np.average(points[mask0], axis=0, weights=w[mask0])
        if np.any(mask1) and float(np.sum(w[mask1])) > 0.0:
            new_c1 = np.average(points[mask1], axis=0, weights=w[mask1])
        if float(np.sum((new_c0 - c0) ** 2) + np.sum((new_c1 - c1) ** 2)) < 1e-6:
            c0, c1 = new_c0, new_c1
            break
        c0, c1 = new_c0, new_c1

    return (float(c0[0]), float(c0[1])), (float(c1[0]), float(c1[1]))


def normalized_entropy(counts: Sequence[int | float]) -> float | None:
    """Compute normalized Shannon entropy H / log(max(2, k)) in [0, 1].

    Returns None when no positive counts exist, 0.0 for a single cluster, and 1.0 for
    a uniform distribution over k >= 2 clusters.
    """
    pos = [float(c) for c in counts if c > 0]
    if not pos:
        return None
    k = len(pos)
    if k == 1:
        return 0.0
    total = sum(pos)
    h = 0.0
    for c in pos:
        p = c / total
        if p > 0.0:
            h -= p * math.log(p)
    return max(0.0, min(1.0, h / math.log(max(2, k))))


def time_bucket_for_cast(t_round_seconds: float | None, phase: str) -> str:
    """Bucket a cast timestamp into 'freeze', 10 s buckets '0-10' to '80-90', or '90+'."""
    if phase == "freeze" or (t_round_seconds is not None and t_round_seconds < 0.0):
        return "freeze"
    if t_round_seconds is None:
        return "0-10"
    if t_round_seconds >= 90.0:
        return "90+"
    idx = max(0, int(t_round_seconds // 10.0))
    return f"{idx * 10}-{(idx + 1) * 10}"


def op_time_window(t_start: int) -> OpWindowName:
    """Assign a merged Op stretch start to freeze (< 0), 0-20, 20-40, or 40+."""
    if t_start < 0:
        return "freeze"
    if t_start < 20:
        return "0-20"
    if t_start < 40:
        return "20-40"
    return "40+"


def pick_demo_opponent(
    series_teams: Sequence[tuple[str, str, str, str]],
    team_round_counts: dict[str, int],
    team_id: str = "3429",
    year: str = "2026",
) -> str | None:
    """Most series vs team_id in year; ties by opponent total rounds, then id."""
    counts: dict[str, set[str]] = defaultdict(set)
    for sid, yr, t1, t2 in series_teams:
        if yr != year:
            continue
        if t1 == team_id and t2 and t2 != team_id:
            counts[t2].add(sid)
        elif t2 == team_id and t1 and t1 != team_id:
            counts[t1].add(sid)
    if not counts:
        return None
    return min(
        counts.keys(),
        key=lambda opp: (-len(counts[opp]), -team_round_counts.get(opp, 0), opp),
    )


def merge_op_stretches(
    stretches: Sequence[RawOpStretch],
    max_gap_s: int = OP_MERGE_GAP_S,
) -> list[MergedOpStretch]:
    """Merge consecutive Op stretches of the same player+round when gap <= max_gap_s."""
    grouped: dict[tuple[str, str, int, str], list[RawOpStretch]] = defaultdict(list)
    for s in stretches:
        grouped[(s.series_id, s.game_id, s.round_number, s.player_id)].append(s)

    merged: list[MergedOpStretch] = []
    for key in sorted(grouped.keys()):
        items = sorted(grouped[key], key=lambda r: (r.t_start, r.t_end))
        runs: list[list[RawOpStretch]] = []
        for item in items:
            if not runs:
                runs.append([item])
            else:
                prev = runs[-1][-1]
                if item.t_start - prev.t_end <= max_gap_s:
                    runs[-1].append(item)
                else:
                    runs.append([item])

        for run in runs:
            first = run[0]
            last = run[-1]
            t_start = first.t_start
            t_end = max(r.t_end for r in run)
            hold_seconds = max(1, t_end - t_start)
            weights = [max(1, r.t_end - r.t_start + 1) for r in run]
            w_sum = float(sum(weights))
            mean_x = sum(r.mean_x * w for r, w in zip(run, weights, strict=True)) / w_sum
            mean_y = sum(r.mean_y * w for r, w in zip(run, weights, strict=True)) / w_sum
            path_len = sum(r.path_length_cm for r in run)
            end_to_end = math.hypot(last.mean_x - first.mean_x, last.mean_y - first.mean_y)
            net_disp = max(max(r.net_displacement_cm for r in run), end_to_end)
            merged.append(
                MergedOpStretch(
                    series_id=first.series_id,
                    game_id=first.game_id,
                    round_number=first.round_number,
                    player_id=first.player_id,
                    player_name=first.player_name,
                    team_id=first.team_id,
                    side=first.side,
                    agent=first.agent,
                    map_name=first.map_name,
                    t_start=t_start,
                    t_end=t_end,
                    hold_seconds=hold_seconds,
                    mean_x=mean_x,
                    mean_y=mean_y,
                    path_length_cm=path_len,
                    net_displacement_cm=net_disp,
                    n_op_kills=sum(r.n_op_kills for r in run),
                    died_holding=any(r.died_holding for r in run),
                    raw_count=len(run),
                )
            )

    return merged


def classify_op_aggression(
    mean_x: float,
    mean_y: float,
    net_displacement_cm: float,
    attacker_spawn: tuple[float, float] | None,
    defender_spawn: tuple[float, float] | None,
) -> AggressionKind:
    """Classify a defense Op stretch as aggressive_forward or passive_deep.

    Aggressive forward requires net_displacement_cm <= 1500 cm and being closer to
    the attacker freeze-tick centroid than to the defender freeze-tick centroid.
    """
    if attacker_spawn is None or defender_spawn is None:
        return "passive_deep"
    if net_displacement_cm > OP_AGGRESSIVE_MAX_NET_DISP_CM:
        return "passive_deep"
    dist_atk = math.hypot(mean_x - attacker_spawn[0], mean_y - attacker_spawn[1])
    dist_def = math.hypot(mean_x - defender_spawn[0], mean_y - defender_spawn[1])
    return "aggressive_forward" if dist_atk < dist_def else "passive_deep"


def extract_handoffs(
    merged_stretches: Sequence[MergedOpStretch],
    max_gap_s: int = OP_HANDOFF_GAP_S,
) -> list[OpHandoffStat]:
    """Extract teammate-to-teammate Op hand-offs within max_gap_s in the same round."""
    by_round: dict[tuple[str, str, int, str], list[MergedOpStretch]] = defaultdict(list)
    for s in merged_stretches:
        by_round[(s.series_id, s.game_id, s.round_number, s.team_id)].append(s)

    pair_counts: dict[tuple[str, str], int] = defaultdict(int)
    pair_rounds: dict[tuple[str, str], set[tuple[str, str, int]]] = defaultdict(set)
    pair_series: dict[tuple[str, str], set[str]] = defaultdict(set)

    for (sid, gid, rnum, _tid), items in by_round.items():
        ordered = sorted(items, key=lambda r: (r.t_start, r.t_end, r.player_id))
        for prev, curr in zip(ordered, ordered[1:], strict=False):
            if prev.player_id == curr.player_id:
                continue
            gap = curr.t_start - prev.t_end
            if 0 <= gap <= max_gap_s:
                pair = (prev.player_name, curr.player_name)
                pair_counts[pair] += 1
                pair_rounds[pair].add((sid, gid, rnum))
                pair_series[pair].add(sid)

    result = [
        OpHandoffStat(
            from_player=pair[0],
            to_player=pair[1],
            n=count,
            n_rounds=len(pair_rounds[pair]),
            n_matches=len(pair_series[pair]),
        )
        for pair, count in pair_counts.items()
    ]
    result.sort(key=lambda h: (-h.n, h.from_player, h.to_player))
    return result


def assign_callout(
    cx: float,
    cy: float,
    callouts: Sequence[CalloutAnchor],
    grid: GridSpec,
) -> str:
    """Assign nearest map anchor within 20% of map diagonal, else coarse 3x3 grid name."""
    diag = math.hypot(grid.max_x - grid.min_x, grid.max_y - grid.min_y)
    threshold = 0.20 * diag if diag > 0.0 else 0.0

    best_label: str | None = None
    best_dist = float("inf")
    for anchor in callouts:
        d = math.hypot(cx - anchor.cx, cy - anchor.cy)
        if d < best_dist:
            best_dist = d
            best_label = anchor.label

    if best_label is not None and best_dist <= threshold:
        return best_label

    span_x = max(1e-6, grid.max_x - grid.min_x)
    span_y = max(1e-6, grid.max_y - grid.min_y)
    col = min(2, max(0, int(((cx - grid.min_x) / span_x) * 3.0)))
    row = min(2, max(0, int(((cy - grid.min_y) / span_y) * 3.0)))
    row_names = ("bottom", "mid", "top")
    col_names = ("left", "center", "right")
    if row == 1 and col == 1:
        return "center"
    return f"{row_names[row]}-{col_names[col]}"


def aggregate_window_callouts(
    items: Sequence[MergedOpStretch],
    aggs: Sequence[AggressionKind],
    w_rounds: int,
    anchors: Sequence[CalloutAnchor],
    grid: GridSpec,
) -> list[OpWindowCluster]:
    """Roll merged window stretches up to callouts with rounds-based support."""
    buckets: dict[str, list[int]] = defaultdict(list)
    for i, s in enumerate(items):
        cx, cy = grid.snap(s.mean_x, s.mean_y)
        buckets[assign_callout(cx, cy, anchors, grid)].append(i)

    out: list[OpWindowCluster] = []
    for callout in sorted(buckets.keys()):
        idxs = buckets[callout]
        co_items = [items[i] for i in idxs]
        co_aggs = [aggs[i] for i in idxs]
        n_r = len({(s.series_id, s.game_id, s.round_number) for s in co_items})
        share = n_r / w_rounds if w_rounds > 0 else 0.0
        cx, cy = grid.snap(
            float(np.mean([s.mean_x for s in co_items])),
            float(np.mean([s.mean_y for s in co_items])),
        )
        co_agg: AggressionKind = (
            "aggressive_forward"
            if sum(1 for a in co_aggs if a == "aggressive_forward") > len(co_aggs) / 2.0
            else "passive_deep"
        )
        h_counts: dict[tuple[str, str], int] = defaultdict(int)
        for s in co_items:
            h_counts[(s.player_name, s.agent)] += 1
        top_h, top_a = max(h_counts.items(), key=lambda kv: (kv[1], kv[0]))[0]
        out.append(
            OpWindowCluster(
                cx=cx,
                cy=cy,
                callout=callout,
                n_stretches=len(co_items),
                n_rounds=n_r,
                n_matches=len({s.series_id for s in co_items}),
                share=round(share, 3),
                mean_hold_s=round(sum(s.hold_seconds for s in co_items) / len(co_items), 2),
                op_kills=sum(s.n_op_kills for s in co_items),
                died_holding=sum(1 for s in co_items if s.died_holding),
                aggression=co_agg,
                top_holder=top_h,
                top_agent=top_a,
                low_sample=n_r < MIN_SAMPLE_DEFAULT,
            )
        )
    out.sort(key=lambda c: (-c.share, -c.n_rounds, c.callout))
    return out


def _table_columns(conn: duckdb.DuckDBPyConnection, table_name: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info('{table_name}')").fetchall()
    return {str(r[1]) for r in rows}


def _load_meta_player_names(data_dir: Path | None) -> dict[str, str]:
    resolved = resolve_data_dir(data_dir)
    players_csv = resolved / "meta" / "players.csv"
    if not players_csv.exists():
        return {}
    mapping: dict[str, str] = {}
    with players_csv.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("title", "").strip().lower() != "val":
                continue
            pid = row.get("player_id", "").strip()
            name = row.get("name", "").strip()
            if pid and name:
                mapping[pid] = name
    return mapping


def _extract_year(iso_str: str | None) -> str:
    if iso_str and len(iso_str) >= 4 and iso_str[:4].isdigit():
        return iso_str[:4]
    return "unknown"


def _extract_date(iso_str: str | None) -> str:
    if iso_str and len(iso_str) >= 10:
        return iso_str[:10]
    return ""


def _bounds_dict(grid: GridSpec) -> dict[str, float]:
    return {
        "min_x": round(grid.min_x, 1),
        "max_x": round(grid.max_x, 1),
        "min_y": round(grid.min_y, 1),
        "max_y": round(grid.max_y, 1),
    }


def _load_map_grids(conn: duckdb.DuckDBPyConnection) -> dict[str, GridSpec]:
    rows = conn.execute(
        """
        SELECT
            LOWER(COALESCE(NULLIF(map_name, ''), map)) AS mname,
            MIN(map_min_x), MAX(map_max_x), MIN(map_min_y), MAX(map_max_y)
        FROM games_meta
        WHERE COALESCE(NULLIF(map_name, ''), map) IS NOT NULL
        GROUP BY 1
        ORDER BY 1
        """
    ).fetchall()

    grids: dict[str, GridSpec] = {}
    for row in rows:
        mname = str(row[0]).strip().lower()
        if not mname:
            continue
        min_x, max_x, min_y, max_y = row[1], row[2], row[3], row[4]
        if None in (min_x, max_x, min_y, max_y):
            fb = conn.execute(
                """
                WITH gm AS (
                    SELECT series_id, game_id,
                           LOWER(COALESCE(NULLIF(map_name, ''), map)) AS mname
                    FROM games_meta
                    GROUP BY 1, 2, 3
                )
                SELECT MIN(t.x), MAX(t.x), MIN(t.y), MAX(t.y)
                FROM move_ticks t
                JOIN gm ON gm.series_id = t.series_id AND gm.game_id = t.game_id
                WHERE gm.mname = ?
                """,
                [mname],
            ).fetchone()
            if fb is not None and None not in fb:
                min_x, max_x, min_y, max_y = (
                    float(fb[0]) - 500.0,
                    float(fb[1]) + 500.0,
                    float(fb[2]) - 500.0,
                    float(fb[3]) + 500.0,
                )
            else:
                min_x, max_x, min_y, max_y = -10000.0, 10000.0, -10000.0, 10000.0
        bx0 = round(float(min_x), 1)
        bx1 = round(float(max_x), 1)
        by0 = round(float(min_y), 1)
        by1 = round(float(max_y), 1)
        if bx1 <= bx0:
            bx1 = bx0 + 1000.0
        if by1 <= by0:
            by1 = by0 + 1000.0
        grids[mname] = GridSpec(min_x=bx0, max_x=bx1, min_y=by0, max_y=by1, n_bins=UTILITY_BINS)
    return grids


SpawnPair = tuple[tuple[float, float] | None, tuple[float, float] | None]


def _build_map_densities_and_callouts(
    conn: duckdb.DuckDBPyConnection,
    map_grids: dict[str, GridSpec],
    rounds_cols: set[str],
) -> tuple[dict[str, MapDensity], dict[str, MapCallouts], dict[str, SpawnPair]]:
    densities: dict[str, MapDensity] = {}
    callouts_by_map: dict[str, MapCallouts] = {}
    spawns_by_map: dict[str, tuple[tuple[float, float] | None, tuple[float, float] | None]] = {}

    has_plant_xy = "bomb_plant_x" in rounds_cols and "bomb_plant_y" in rounds_cols

    for mname, grid in sorted(map_grids.items()):
        d_grid = GridSpec(
            min_x=grid.min_x,
            max_x=grid.max_x,
            min_y=grid.min_y,
            max_y=grid.max_y,
            n_bins=DENSITY_BINS,
        )

        # 96x96 movement density raster computed in DuckDB for speed
        bin_rows = conn.execute(
            """
            WITH gm AS (
                SELECT series_id, game_id,
                       MAX(LOWER(COALESCE(NULLIF(map_name, ''), map))) AS mname
                FROM games_meta
                GROUP BY 1, 2
            )
            SELECT
                GREATEST(0, LEAST(?, CAST(FLOOR((t.x - ?) / ?) AS INTEGER))) AS ix,
                GREATEST(0, LEAST(?, CAST(FLOOR((t.y - ?) / ?) AS INTEGER))) AS iy,
                COUNT(*) AS cnt
            FROM move_ticks t
            JOIN gm ON gm.series_id = t.series_id AND gm.game_id = t.game_id
            WHERE gm.mname = ?
            GROUP BY 1, 2
            """,
            [
                DENSITY_BINS - 1,
                d_grid.min_x,
                d_grid.step_x,
                DENSITY_BINS - 1,
                d_grid.min_y,
                d_grid.step_y,
                mname,
            ],
        ).fetchall()

        counts_2d = np.zeros((DENSITY_BINS, DENSITY_BINS), dtype=np.int64)
        total_ticks = 0
        for ix_raw, iy_raw, cnt_raw in bin_rows:
            ix = int(ix_raw)
            iy = int(iy_raw)
            cnt = int(cnt_raw)
            counts_2d[iy, ix] = cnt
            total_ticks += cnt

        log_grid = np.log1p(counts_2d.astype(np.float64))
        max_log = float(np.max(log_grid)) if total_ticks > 0 else 0.0
        if max_log > 0.0:
            norm = np.rint(255.0 * log_grid / max_log).astype(np.int64)
        else:
            norm = np.zeros((DENSITY_BINS, DENSITY_BINS), dtype=np.int64)

        densities[mname] = MapDensity(
            map_name=mname,
            width=DENSITY_BINS,
            height=DENSITY_BINS,
            bounds=_bounds_dict(grid),
            total_ticks=total_ticks,
            values=[int(v) for v in norm.reshape(-1).tolist()],
        )

        # Spawns from freeze-phase tick centroids per side
        spawn_rows = conn.execute(
            """
            WITH gm AS (
                SELECT series_id, game_id,
                       MAX(LOWER(COALESCE(NULLIF(map_name, ''), map))) AS mname
                FROM games_meta
                GROUP BY 1, 2
            )
            SELECT t.side, AVG(t.x), AVG(t.y), COUNT(*)
            FROM move_ticks t
            JOIN gm ON gm.series_id = t.series_id AND gm.game_id = t.game_id
            WHERE gm.mname = ? AND t.phase = 'freeze' AND t.side IN ('attacker', 'defender')
            GROUP BY 1
            """,
            [mname],
        ).fetchall()

        atk_spawn: tuple[float, float] | None = None
        atk_n = 0
        def_spawn: tuple[float, float] | None = None
        def_n = 0
        for s_side, ax, ay, cnt in spawn_rows:
            if s_side == "attacker" and ax is not None and ay is not None:
                atk_spawn = (float(ax), float(ay))
                atk_n = int(cnt)
            elif s_side == "defender" and ax is not None and ay is not None:
                def_spawn = (float(ax), float(ay))
                def_n = int(cnt)

        spawns_by_map[mname] = (atk_spawn, def_spawn)

        # Site centers: prefer bomb_plant_x/y, fallback to weighted post-plant move_ticks bins
        site_pts: np.ndarray | None = None
        site_weights: np.ndarray | None = None
        site_source = "bomb_plant_positions"
        site_support = 0

        if has_plant_xy:
            plant_rows = conn.execute(
                """
                WITH gm AS (
                    SELECT series_id, game_id,
                           MAX(LOWER(COALESCE(NULLIF(map_name, ''), map))) AS mname
                    FROM games_meta
                    GROUP BY 1, 2
                )
                SELECT r.bomb_plant_x, r.bomb_plant_y
                FROM rounds r
                JOIN gm ON gm.series_id = r.series_id AND gm.game_id = r.game_id
                WHERE gm.mname = ?
                  AND r.bomb_plant_x IS NOT NULL
                  AND r.bomb_plant_y IS NOT NULL
                """,
                [mname],
            ).fetchall()
            if len(plant_rows) >= 2:
                site_pts = np.array(
                    [[float(r[0]), float(r[1])] for r in plant_rows], dtype=np.float64
                )
                site_support = len(plant_rows)

        if site_pts is None:
            post_bins = conn.execute(
                """
                WITH gm AS (
                    SELECT series_id, game_id,
                           MAX(LOWER(COALESCE(NULLIF(map_name, ''), map))) AS mname
                    FROM games_meta
                    GROUP BY 1, 2
                )
                SELECT
                    GREATEST(0, LEAST(?, CAST(FLOOR((t.x - ?) / ?) AS INTEGER))) AS ix,
                    GREATEST(0, LEAST(?, CAST(FLOOR((t.y - ?) / ?) AS INTEGER))) AS iy,
                    COUNT(*) AS cnt
                FROM move_ticks t
                JOIN gm ON gm.series_id = t.series_id AND gm.game_id = t.game_id
                WHERE gm.mname = ? AND t.phase = 'post'
                GROUP BY 1, 2
                """,
                [
                    UTILITY_BINS - 1,
                    grid.min_x,
                    grid.step_x,
                    UTILITY_BINS - 1,
                    grid.min_y,
                    grid.step_y,
                    mname,
                ],
            ).fetchall()
            if len(post_bins) >= 2:
                pts_list = [grid.bin_center(int(r[0]), int(r[1])) for r in post_bins]
                site_pts = np.array(pts_list, dtype=np.float64)
                site_weights = np.array([float(r[2]) for r in post_bins], dtype=np.float64)
                site_source = "post_plant_move_ticks"
                site_support = int(sum(int(r[2]) for r in post_bins))

        if site_pts is None:
            kill_rows = conn.execute(
                """
                WITH gm AS (
                    SELECT series_id, game_id,
                           MAX(LOWER(COALESCE(NULLIF(map_name, ''), map))) AS mname
                    FROM games_meta
                    GROUP BY 1, 2
                )
                SELECT k.victim_x, k.victim_y
                FROM kills k
                JOIN gm ON gm.series_id = k.series_id AND gm.game_id = k.game_id
                WHERE gm.mname = ? AND k.phase = 'post'
                  AND k.victim_x IS NOT NULL AND k.victim_y IS NOT NULL
                """,
                [mname],
            ).fetchall()
            if len(kill_rows) >= 2:
                site_pts = np.array(
                    [[float(r[0]), float(r[1])] for r in kill_rows], dtype=np.float64
                )
                site_source = "post_plant_kills"
                site_support = len(kill_rows)

        anchors: list[CalloutAnchor] = []
        if site_pts is not None:
            c0, c1 = kmeans_2(site_pts, weights=site_weights)
            # Deterministic A/B labeling: higher (x + y) is A site, lower is B site.
            if (c0[0] + c0[1]) >= (c1[0] + c1[1]):
                a_raw, b_raw = c0, c1
            else:
                a_raw, b_raw = c1, c0
            ax_s, ay_s = grid.snap(a_raw[0], a_raw[1])
            bx_s, by_s = grid.snap(b_raw[0], b_raw[1])
            anchors.append(
                CalloutAnchor(label="A site", kind="site", cx=ax_s, cy=ay_s, n_support=site_support)
            )
            anchors.append(
                CalloutAnchor(label="B site", kind="site", cx=bx_s, cy=by_s, n_support=site_support)
            )

            # Mid: midpoint between A and B nudged to densest 96x96 bin within 20% of map width
            mid_x = 0.5 * (a_raw[0] + b_raw[0])
            mid_y = 0.5 * (a_raw[1] + b_raw[1])
            if total_ticks > 0:
                mix, miy = d_grid.bin_index(mid_x, mid_y)
                rad = max(2, int(round(0.20 * DENSITY_BINS)))
                y0, y1 = max(0, miy - rad), min(DENSITY_BINS, miy + rad + 1)
                x0, x1 = max(0, mix - rad), min(DENSITY_BINS, mix + rad + 1)
                sub = counts_2d[y0:y1, x0:x1]
                if sub.size > 0 and int(np.max(sub)) > 0:
                    best_flat = int(np.argmax(sub))
                    by_rel, bx_rel = divmod(best_flat, sub.shape[1])
                    mid_x, mid_y = d_grid.bin_center(x0 + bx_rel, y0 + by_rel)
            mx_s, my_s = grid.snap(mid_x, mid_y)
            anchors.append(
                CalloutAnchor(label="Mid", kind="mid", cx=mx_s, cy=my_s, n_support=total_ticks)
            )

        if atk_spawn is not None:
            sx, sy = grid.snap(atk_spawn[0], atk_spawn[1])
            anchors.append(
                CalloutAnchor(
                    label="Attacker spawn", kind="spawn", cx=sx, cy=sy, n_support=atk_n
                )
            )
        if def_spawn is not None:
            sx, sy = grid.snap(def_spawn[0], def_spawn[1])
            anchors.append(
                CalloutAnchor(
                    label="Defender spawn", kind="spawn", cx=sx, cy=sy, n_support=def_n
                )
            )

        callouts_by_map[mname] = MapCallouts(
            map_name=mname,
            bounds=_bounds_dict(grid),
            width_bins=UTILITY_BINS,
            site_source=site_source,
            ab_rule="A site = higher (x + y), B site = lower (x + y)",
            callouts=anchors,
        )

    return densities, callouts_by_map, spawns_by_map


def build_aggregates(
    db_path: Path,
    out_dir: Path,
    *,
    data_dir: Path | None = None,
) -> BuildSummary:
    """Compute all tactical aggregates from DuckDB into typed dataclasses and save to out_dir."""
    conn = duckdb.connect(str(db_path), read_only=True)
    try:
        pr_cols = _table_columns(conn, "player_rounds")
        rounds_cols = _table_columns(conn, "rounds")

        # Load player display names (DuckDB player_rounds.player_name -> meta/players.csv -> id)
        player_names: dict[str, str] = _load_meta_player_names(data_dir)
        if "player_name" in pr_cols:
            for pid_raw, pname_raw in conn.execute(
                """
                SELECT player_id, MAX(player_name)
                FROM player_rounds
                WHERE player_name IS NOT NULL AND player_name != ''
                GROUP BY 1
                """
            ).fetchall():
                player_names[str(pid_raw)] = str(pname_raw)

        def p_name(player_id: str) -> str:
            return player_names.get(player_id, "unknown")

        # Validation stats + fitted v0 map for arc re-estimation
        val_rows = conn.execute(
            """
            SELECT ability, family, n_pairs, median_error, p25_error, p75_error,
                   fitted_v0, holdout_median_error
            FROM validation_stats
            ORDER BY ability
            """
        ).fetchall()
        validation_summary: list[ValidationSummaryRow] = []
        fitted_v0_by_ability: dict[str, float] = {}
        for vr in val_rows:
            ability = str(vr[0])
            fitted_v0 = float(vr[6]) if vr[6] is not None else None
            if fitted_v0 is not None:
                fitted_v0_by_ability[ability] = fitted_v0
            validation_summary.append(
                ValidationSummaryRow(
                    ability=ability,
                    family=str(vr[1]),
                    n_pairs=int(vr[2]),
                    median_error=round(float(vr[3]), 1) if vr[3] is not None else None,
                    p25_error=round(float(vr[4]), 1) if vr[4] is not None else None,
                    p75_error=round(float(vr[5]), 1) if vr[5] is not None else None,
                    fitted_v0=round(fitted_v0, 1) if fitted_v0 is not None else None,
                    holdout_median_error=round(float(vr[7]), 1) if vr[7] is not None else None,
                )
            )

        # Map grids, densities, callouts, spawns
        map_grids = _load_map_grids(conn)
        densities, callouts_by_map, spawns_by_map = _build_map_densities_and_callouts(
            conn, map_grids, rounds_cols
        )

        # Team display names, seasons, patches per map, and game metadata lookup
        game_rows = conn.execute(
            """
            WITH gm AS (
                SELECT
                    g.series_id,
                    g.game_id,
                    MAX(LOWER(COALESCE(NULLIF(g.map_name, ''), g.map))) AS mname,
                    MAX(g.patch) AS patch,
                    MAX(g.started_at) AS started_at,
                    MAX(g.team1_id) AS team1_id,
                    MAX(g.team1_name) AS team1_name,
                    MAX(g.team2_id) AS team2_id,
                    MAX(g.team2_name) AS team2_name
                FROM games_meta g
                GROUP BY 1, 2
            )
            SELECT
                gm.series_id, gm.game_id, gm.mname, gm.patch, gm.started_at,
                gm.team1_id, gm.team1_name, gm.team2_id, gm.team2_name,
                s.event, s.scheduled_start
            FROM gm
            LEFT JOIN series_meta s ON s.series_id = gm.series_id
            ORDER BY COALESCE(gm.started_at, s.scheduled_start, ''), gm.series_id, gm.game_id
            """
        ).fetchall()

        team_names: dict[str, str] = {}
        series_year_teams: dict[str, tuple[str, str, str]] = {}
        team_seasons: dict[str, set[str]] = defaultdict(set)
        team_map_patches: dict[tuple[str, str], set[str]] = defaultdict(set)
        game_info: dict[tuple[str, str], dict[str, str]] = {}

        for gr in game_rows:
            sid, gid = str(gr[0]), str(gr[1])
            mname = str(gr[2] or "").strip().lower()
            patch = str(gr[3] or "unknown").strip() or "unknown"
            started_at = str(gr[4] or gr[10] or "")
            t1_id, t1_name = str(gr[5] or ""), str(gr[6] or "")
            t2_id, t2_name = str(gr[7] or ""), str(gr[8] or "")
            event = str(gr[9] or "unknown").strip() or "unknown"
            year = _extract_year(started_at)
            date_str = _extract_date(started_at)

            game_info[(sid, gid)] = {
                "map": mname,
                "patch": patch,
                "event": event,
                "year": year,
                "date": date_str,
                "team1_id": t1_id,
                "team2_id": t2_id,
            }
            series_year_teams.setdefault(sid, (year, t1_id, t2_id))
            for tid, tname in ((t1_id, t1_name), (t2_id, t2_name)):
                if tid:
                    if tname:
                        team_names[tid] = tname
                    if year != "unknown":
                        team_seasons[tid].add(year)
                    if mname and patch != "unknown":
                        team_map_patches[(tid, mname)].add(patch)

        # B3. Margins per (team_id, map) + map-level round counts
        econ_round_rows = conn.execute(
            """
            WITH gm AS (
                SELECT series_id, game_id,
                       MAX(LOWER(COALESCE(NULLIF(map_name, ''), map))) AS mname
                FROM games_meta
                GROUP BY 1, 2
            )
            SELECT
                e.team_id, gm.mname, e.series_id, e.game_id, e.round_number,
                e.side, e.round_type, (r.bomb_planted_at IS NOT NULL) AS has_post
            FROM team_economy e
            JOIN gm ON gm.series_id = e.series_id AND gm.game_id = e.game_id
            LEFT JOIN rounds r
              ON r.series_id = e.series_id
             AND r.game_id = e.game_id
             AND r.round_number = e.round_number
            WHERE gm.mname IS NOT NULL AND e.team_id IS NOT NULL
            """
        ).fetchall()

        tm_rounds: dict[tuple[str, str], set[tuple[str, str, int]]] = defaultdict(set)
        tm_series: dict[tuple[str, str], set[str]] = defaultdict(set)
        tm_by_side: dict[tuple[str, str], dict[str, int]] = defaultdict(lambda: defaultdict(int))
        tm_by_rtype: dict[tuple[str, str], dict[str, int]] = defaultdict(lambda: defaultdict(int))
        tm_by_side_phase: dict[tuple[str, str], dict[str, int]] = defaultdict(
            lambda: defaultdict(int)
        )
        map_total_rounds: dict[str, set[tuple[str, str, int]]] = defaultdict(set)
        map_total_series: dict[str, set[str]] = defaultdict(set)
        team_total_rounds: dict[str, set[tuple[str, str, int]]] = defaultdict(set)
        team_total_series: dict[str, set[str]] = defaultdict(set)
        round_type_lookup: dict[tuple[str, str, int, str], str] = {}

        for er in econ_round_rows:
            tid, mname = str(er[0]), str(er[1])
            sid, gid, rnum = str(er[2]), str(er[3]), int(er[4])
            side = str(er[5] or "unknown")
            rtype = str(er[6] or "full")
            has_post = bool(er[7])
            rkey = (sid, gid, rnum)
            tm_key = (tid, mname)
            tm_rounds[tm_key].add(rkey)
            tm_series[tm_key].add(sid)
            tm_by_side[tm_key][side] += 1
            tm_by_rtype[tm_key][rtype] += 1
            tm_by_side_phase[tm_key][f"{side}:pre"] += 1
            if has_post:
                tm_by_side_phase[tm_key][f"{side}:post"] += 1
            map_total_rounds[mname].add(rkey)
            map_total_series[mname].add(sid)
            team_total_rounds[tid].add(rkey)
            team_total_series[tid].add(sid)
            round_type_lookup[(sid, gid, rnum, tid)] = rtype

        # Player-side round denominators for setup fingerprints
        player_side_rounds: dict[tuple[str, str, str, str], int] = defaultdict(int)
        pr_side_rows = conn.execute(
            """
            WITH gm AS (
                SELECT series_id, game_id,
                       MAX(LOWER(COALESCE(NULLIF(map_name, ''), map))) AS mname
                FROM games_meta
                GROUP BY 1, 2
            )
            SELECT p.team_id, gm.mname, e.side, p.player_id, COUNT(*)
            FROM player_rounds p
            JOIN gm ON gm.series_id = p.series_id AND gm.game_id = p.game_id
            JOIN team_economy e
              ON e.series_id = p.series_id
             AND e.game_id = p.game_id
             AND e.round_number = p.round_number
             AND e.team_id = p.team_id
            WHERE gm.mname IS NOT NULL AND e.side IS NOT NULL
            GROUP BY 1, 2, 3, 4
            """
        ).fetchall()
        for tid_r, mname_r, side_r, pid_r, cnt_r in pr_side_rows:
            player_side_rounds[(str(tid_r), str(mname_r), str(side_r), str(pid_r))] = int(cnt_r)

        # B2 & B4. Utility cube + setup fingerprints
        cast_rows = conn.execute(
            """
            SELECT
                series_id, game_id, round_number, t_round_seconds, phase,
                player_id, team_id, side, character_id, ability,
                quality, low_rate,
                cast_x, cast_y, cast_z,
                view_x, view_y, view_z,
                vel_x, vel_y, vel_z,
                est_x, est_y, family, confidence
            FROM utility_casts
            WHERE team_id IS NOT NULL AND ability IS NOT NULL
            """
        ).fetchall()

        # Accumulators per (team_id, map)
        cube_cells_acc: dict[tuple[str, str], dict[GroupKey, CellBinMap]] = defaultdict(
            lambda: defaultdict(dict)
        )
        cube_rounds_acc: dict[tuple[str, str], dict[GroupKey, set[tuple[str, str, int]]]] = (
            defaultdict(lambda: defaultdict(set))
        )
        cube_series_acc: dict[tuple[str, str], dict[GroupKey, set[str]]] = defaultdict(
            lambda: defaultdict(set)
        )
        cube_dates_acc: dict[tuple[str, str], dict[GroupKey, list[str]]] = defaultdict(
            lambda: defaultdict(list)
        )
        ability_rounds_acc: dict[tuple[str, str], dict[AbilityKey, set[tuple[str, str, int]]]] = (
            defaultdict(lambda: defaultdict(set))
        )
        ability_series_acc: dict[tuple[str, str], dict[AbilityKey, set[str]]] = defaultdict(
            lambda: defaultdict(set)
        )

        # Early landing casts for DBSCAN setup fingerprints
        # Key: (team_id, map, side, player_id, agent, ability)
        early_casts: dict[
            tuple[str, str, str, str, str, str], list[tuple[float, float, str, str, int]]
        ] = defaultdict(list)

        for cr in cast_rows:
            sid, gid = str(cr[0]), str(cr[1])
            ginfo = game_info.get((sid, gid))
            if ginfo is None:
                continue
            mname = ginfo["map"]
            grid = map_grids.get(mname)
            if grid is None:
                continue

            rnum = int(cr[2]) if cr[2] is not None else 0
            t_sec = float(cr[3]) if cr[3] is not None else None
            raw_phase = str(cr[4] or "pre")
            pid = str(cr[5])
            tid = str(cr[6])
            side = str(cr[7] or "unknown")
            agent = str(cr[8] or "unknown")
            ability = str(cr[9])
            quality = str(cr[10] or "ok")
            low_rate = bool(cr[11])
            cast_x = float(cr[12]) if cr[12] is not None else None
            cast_y = float(cr[13]) if cr[13] is not None else None
            cast_z = float(cr[14]) if cr[14] is not None else None
            view_x = float(cr[15]) if cr[15] is not None else None
            view_y = float(cr[16]) if cr[16] is not None else None
            view_z = float(cr[17]) if cr[17] is not None else None
            vel_x = float(cr[18]) if cr[18] is not None else None
            vel_y = float(cr[19]) if cr[19] is not None else None
            vel_z = float(cr[20]) if cr[20] is not None else None
            est_x = float(cr[21]) if cr[21] is not None else None
            est_y = float(cr[22]) if cr[22] is not None else None
            family = str(cr[23] or "other")
            confidence = float(cr[24]) if cr[24] is not None else 0.0

            # Re-estimate arc landings with fitted_v0 when present
            if (
                family == "arc"
                and ability in fitted_v0_by_ability
                and cast_x is not None
                and cast_y is not None
                and cast_z is not None
                and view_x is not None
                and view_y is not None
                and view_z is not None
            ):
                vel_vec = (
                    Vec3(vel_x, vel_y, vel_z)
                    if vel_x is not None and vel_y is not None and vel_z is not None
                    else None
                )
                re_est = estimate_landing(
                    ability=ability,
                    position=Vec3(cast_x, cast_y, cast_z),
                    view=Vec3(view_x, view_y, view_z),
                    velocity=vel_vec,
                    quality=quality,
                    low_rate=low_rate,
                    v0_override=fitted_v0_by_ability[ability],
                    map_bounds=MapBounds(
                        min_x=grid.min_x,
                        min_y=grid.min_y,
                        max_x=grid.max_x,
                        max_y=grid.max_y,
                    ),
                )
                est_x = re_est.est_x
                est_y = re_est.est_y
                confidence = re_est.confidence

            t_bucket = time_bucket_for_cast(t_sec, raw_phase)
            phase = "post" if raw_phase == "post" else "pre"
            rtype = round_type_lookup.get((sid, gid, rnum, tid), "full")
            opp_id = ginfo["team2_id"] if tid == ginfo["team1_id"] else ginfo["team1_id"]
            player_disp = p_name(pid)
            tm_key = (tid, mname)

            if cast_x is not None and cast_y is not None:
                gkey_cast: GroupKey = (
                    "cast",
                    ability,
                    side,
                    rtype,
                    t_bucket,
                    phase,
                    player_disp,
                    agent,
                    ginfo["patch"],
                    ginfo["event"],
                    ginfo["year"],
                    opp_id,
                )
                b_idx = grid.bin_index(cast_x, cast_y)
                cell = cube_cells_acc[tm_key][gkey_cast].get(b_idx)
                if cell is None:
                    cell = [0.0, 0.0]
                    cube_cells_acc[tm_key][gkey_cast][b_idx] = cell
                cell[0] += 1.0
                cell[1] += 1.0
                cube_rounds_acc[tm_key][gkey_cast].add((sid, gid, rnum))
                cube_series_acc[tm_key][gkey_cast].add(sid)
                ability_rounds_acc[tm_key][(ability, side, "cast")].add((sid, gid, rnum))
                ability_series_acc[tm_key][(ability, side, "cast")].add(sid)
                if ginfo["date"]:
                    cube_dates_acc[tm_key][gkey_cast].append(ginfo["date"])

            if est_x is not None and est_y is not None:
                gkey_land: GroupKey = (
                    "landing",
                    ability,
                    side,
                    rtype,
                    t_bucket,
                    phase,
                    player_disp,
                    agent,
                    ginfo["patch"],
                    ginfo["event"],
                    ginfo["year"],
                    opp_id,
                )
                b_idx = grid.bin_index(est_x, est_y)
                cell = cube_cells_acc[tm_key][gkey_land].get(b_idx)
                if cell is None:
                    cell = [0.0, 0.0]
                    cube_cells_acc[tm_key][gkey_land][b_idx] = cell
                cell[0] += confidence
                cell[1] += 1.0
                cube_rounds_acc[tm_key][gkey_land].add((sid, gid, rnum))
                cube_series_acc[tm_key][gkey_land].add(sid)
                ability_rounds_acc[tm_key][(ability, side, "landing")].add((sid, gid, rnum))
                ability_series_acc[tm_key][(ability, side, "landing")].add(sid)
                if ginfo["date"]:
                    cube_dates_acc[tm_key][gkey_land].append(ginfo["date"])

                # Early casts for setup fingerprints
                is_def_early = (
                    side == "defender"
                    and raw_phase != "post"
                    and t_sec is not None
                    and DEFENSE_EARLY_MIN_T_S <= t_sec <= DEFENSE_EARLY_MAX_T_S
                )
                is_atk_early = (
                    side == "attacker"
                    and raw_phase == "pre"
                    and t_sec is not None
                    and 0.0 <= t_sec <= ATTACK_EARLY_MAX_T_S
                )
                if is_def_early or is_atk_early:
                    early_casts[(tid, mname, side, pid, agent, ability)].append(
                        (est_x, est_y, sid, gid, rnum)
                    )

        # Assemble TeamMapUtility per (team_id, map)
        all_tm_keys = sorted(set(tm_rounds.keys()) | set(cube_cells_acc.keys()))
        team_maps: dict[str, dict[str, TeamMapUtility]] = defaultdict(dict)
        fingerprints_for_counter: dict[str, dict[str, list[SetupFingerprintInput]]] = defaultdict(
            lambda: defaultdict(list)
        )

        # Index early_casts by (tid, mname)
        early_by_tm: dict[
            tuple[str, str],
            list[tuple[str, str, str, str, list[tuple[float, float, str, str, int]]]],
        ] = defaultdict(list)
        for (tid, mname, side, pid, agent, ability), pts in early_casts.items():
            early_by_tm[(tid, mname)].append((side, pid, agent, ability, pts))

        ss_group_stats: dict[
            SsGroupKey, tuple[int, list[int], set[tuple[str, str, int]]]
        ] = {}

        for tid, mname in all_tm_keys:
            grid = map_grids.get(mname)
            if grid is None:
                continue
            anchors = callouts_by_map[mname].callouts if mname in callouts_by_map else []
            tname = team_names.get(tid, tid)
            tm_key = (tid, mname)

            margins = TeamMapMargins(
                total_rounds=len(tm_rounds.get(tm_key, set())),
                total_matches=len(tm_series.get(tm_key, set())),
                by_side=dict(sorted(tm_by_side.get(tm_key, {}).items())),
                by_round_type=dict(sorted(tm_by_rtype.get(tm_key, {}).items())),
                by_side_phase=dict(sorted(tm_by_side_phase.get(tm_key, {}).items())),
            )

            groups: list[CubeGroup] = []
            cells: list[CubeCell] = []
            for gid_idx, gkey in enumerate(sorted(cube_cells_acc.get(tm_key, {}).keys())):
                (
                    layer,
                    ability,
                    side,
                    rtype,
                    t_bucket,
                    phase,
                    player_disp,
                    agent,
                    patch,
                    event,
                    year,
                    opp_id,
                ) = gkey
                n_r = len(cube_rounds_acc[tm_key][gkey])
                n_m = len(cube_series_acc[tm_key][gkey])
                dates = sorted(cube_dates_acc[tm_key][gkey])
                groups.append(
                    CubeGroup(
                        group_id=gid_idx,
                        layer=layer,
                        ability=ability,
                        side=side,
                        round_type=rtype,
                        time_bucket=t_bucket,
                        phase=phase,
                        player=player_disp,
                        agent=agent,
                        patch=patch,
                        event=event,
                        year=year,
                        opponent_team_id=opp_id,
                        n_rounds=n_r,
                        n_matches=n_m,
                        patches=[patch] if patch != "unknown" else [],
                        events=[event] if event != "unknown" else [],
                        first_date=dates[0] if dates else "",
                        last_date=dates[-1] if dates else "",
                        low_sample=n_r < MIN_SAMPLE_DEFAULT,
                    )
                )
                for (ix, iy), (w_sum, cnt_f) in sorted(cube_cells_acc[tm_key][gkey].items()):
                    cx, cy = grid.bin_center(ix, iy)
                    cells.append(
                        CubeCell(
                            group_id=gid_idx,
                            cx=cx,
                            cy=cy,
                            weight_sum=round(w_sum, 2),
                            n=int(cnt_f),
                        )
                    )

            fps: list[SetupFingerprint] = []
            covs: list[FingerprintCoverage] = []
            for side, pid, agent, ability, pts in sorted(early_by_tm.get(tm_key, [])):
                total_casts = len(pts)
                player_disp = p_name(pid)
                early_rkeys = {(p[2], p[3], p[4]) for p in pts}
                ss_group_stats[(tid, mname, side, player_disp, agent, ability)] = (
                    len(early_rkeys),
                    [],
                    set(),
                )
                denom_r = player_side_rounds.get(
                    (tid, mname, side, pid),
                    tm_by_side.get(tm_key, {}).get(side, 0),
                )
                arr = np.array([[p[0], p[1]] for p in pts], dtype=np.float64)
                labels = dbscan(arr, eps=DBSCAN_EPS_CM, min_samples=DBSCAN_MIN_SAMPLES)
                clustered_casts = 0

                unique_labels = sorted(int(lbl) for lbl in set(labels.tolist()) if int(lbl) >= 0)
                for lbl in unique_labels:
                    idxs = [i for i, v in enumerate(labels.tolist()) if int(v) == lbl]
                    if len(idxs) < DBSCAN_MIN_SAMPLES:
                        continue
                    clustered_casts += len(idxs)
                    cl_pts = arr[idxs]
                    mx = float(np.mean(cl_pts[:, 0]))
                    my = float(np.mean(cl_pts[:, 1]))
                    spread = float(
                        np.mean(np.hypot(cl_pts[:, 0] - mx, cl_pts[:, 1] - my))
                    )
                    cx, cy = grid.snap(mx, my)
                    r_set = {(pts[i][2], pts[i][3], pts[i][4]) for i in idxs}
                    s_set = {pts[i][2] for i in idxs}
                    n_r = len(r_set)
                    eff_denom = max(denom_r, n_r)
                    share = min(1.0, n_r / eff_denom) if eff_denom > 0 else 0.0
                    callout = assign_callout(cx, cy, anchors, grid)
                    ss_entry = ss_group_stats[(tid, mname, side, player_disp, agent, ability)]
                    ss_entry[1].append(n_r)
                    ss_entry[2].update(r_set)
                    fp = SetupFingerprint(
                        side=side,
                        player=player_disp,
                        agent=agent,
                        ability=ability,
                        cx=cx,
                        cy=cy,
                        spread_cm=round(spread, 1),
                        n_casts=len(idxs),
                        n_rounds=n_r,
                        denom_rounds=eff_denom,
                        n_matches=len(s_set),
                        share=round(share, 3),
                        callout=callout,
                        low_sample=(
                            n_r < MIN_SAMPLE_DEFAULT or denom_r < MIN_SAMPLE_DEFAULT
                        ),
                    )
                    fps.append(fp)
                    fingerprints_for_counter[tid][mname].append(
                        SetupFingerprintInput(
                            map_name=mname,
                            side=side,
                            player=player_disp,
                            agent=agent,
                            ability=ability,
                            callout=callout,
                            n_rounds=n_r,
                            denom_rounds=eff_denom,
                            share=share,
                            n_matches=len(s_set),
                        )
                    )

                cov_val = round(clustered_casts / total_casts, 3) if total_casts > 0 else 0.0
                covs.append(
                    FingerprintCoverage(
                        side=side,
                        player=player_disp,
                        agent=agent,
                        ability=ability,
                        clustered_casts=clustered_casts,
                        total_casts=total_casts,
                        coverage=cov_val,
                    )
                )

            fps.sort(key=lambda f: (-f.share, -f.n_rounds, f.side, f.player, f.ability))
            ability_margins = {
                f"{a}|{s}|{lay}": {
                    "n_rounds": len(ability_rounds_acc[tm_key][(a, s, lay)]),
                    "n_matches": len(ability_series_acc[tm_key][(a, s, lay)]),
                }
                for (a, s, lay) in sorted(ability_rounds_acc.get(tm_key, {}).keys())
            }
            team_maps[tid][mname] = TeamMapUtility(
                team_id=tid,
                team_name=tname,
                map_name=mname,
                width_bins=UTILITY_BINS,
                bounds=_bounds_dict(grid),
                margins=margins,
                ability_margins=ability_margins,
                groups=groups,
                cells=cells,
                fingerprints=fps,
                fingerprint_coverage=covs,
            )

        # B5. Op profile per (team_id, map)
        op_col_expr = "COALESCE(p.has_operator, FALSE)" if "has_operator" in pr_cols else "FALSE"
        odin_col_expr = "COALESCE(p.has_odin, FALSE)" if "has_odin" in pr_cols else "FALSE"
        buy_rows = conn.execute(
            f"""
            WITH gm AS (
                SELECT series_id, game_id,
                       MAX(LOWER(COALESCE(NULLIF(map_name, ''), map))) AS mname
                FROM games_meta
                GROUP BY 1, 2
            )
            SELECT
                p.team_id, gm.mname, e.round_type,
                p.series_id, p.game_id, p.round_number,
                p.player_id, COALESCE(p.character_id, 'unknown'),
                {op_col_expr} AS has_op,
                {odin_col_expr} AS has_odin
            FROM player_rounds p
            JOIN gm ON gm.series_id = p.series_id AND gm.game_id = p.game_id
            JOIN team_economy e
              ON e.series_id = p.series_id
             AND e.game_id = p.game_id
             AND e.round_number = p.round_number
             AND e.team_id = p.team_id
            WHERE gm.mname IS NOT NULL
            """
        ).fetchall()

        team_buy_rounds: dict[tuple[str, str, str], set[tuple[str, str, int]]] = defaultdict(set)
        team_buy_series: dict[tuple[str, str, str], set[str]] = defaultdict(set)
        team_op_rounds: dict[tuple[str, str, str], set[tuple[str, str, int]]] = defaultdict(set)
        team_odin_rounds: dict[tuple[str, str, str], set[tuple[str, str, int]]] = defaultdict(set)

        player_buy_rounds: dict[tuple[str, str, str, str, str], int] = defaultdict(int)
        player_op_rounds: dict[tuple[str, str, str, str, str], int] = defaultdict(int)
        player_odin_rounds: dict[tuple[str, str, str, str, str], int] = defaultdict(int)

        for br in buy_rows:
            tid, mname, rtype = str(br[0]), str(br[1]), str(br[2] or "full")
            sid, gid, rnum = str(br[3]), str(br[4]), int(br[5])
            pid, agent = str(br[6]), str(br[7])
            has_op, has_odin = bool(br[8]), bool(br[9])
            rkey = (sid, gid, rnum)
            tk = (tid, mname, rtype)
            team_buy_rounds[tk].add(rkey)
            team_buy_series[tk].add(sid)
            if has_op:
                team_op_rounds[tk].add(rkey)
            if has_odin:
                team_odin_rounds[tk].add(rkey)

            pk = (tid, mname, p_name(pid), agent, rtype)
            player_buy_rounds[pk] += 1
            if has_op:
                player_op_rounds[pk] += 1
            if has_odin:
                player_odin_rounds[pk] += 1

        stretch_rows = conn.execute(
            """
            WITH gm AS (
                SELECT series_id, game_id,
                       MAX(LOWER(COALESCE(NULLIF(map_name, ''), map))) AS mname
                FROM games_meta
                GROUP BY 1, 2
            )
            SELECT
                o.series_id, o.game_id, o.round_number, o.player_id, o.team_id,
                o.side, COALESCE(o.character_id, 'unknown'), gm.mname,
                o.t_start, o.t_end, o.mean_x, o.mean_y,
                COALESCE(o.path_length_cm, 0.0), COALESCE(o.net_displacement_cm, 0.0),
                COALESCE(o.n_op_kills, 0), COALESCE(o.died_holding, FALSE)
            FROM op_stretches o
            JOIN gm ON gm.series_id = o.series_id AND gm.game_id = o.game_id
            WHERE gm.mname IS NOT NULL AND o.team_id IS NOT NULL
            """
        ).fetchall()

        raw_stretches_all: list[RawOpStretch] = [
            RawOpStretch(
                series_id=str(sr[0]),
                game_id=str(sr[1]),
                round_number=int(sr[2]),
                player_id=str(sr[3]),
                player_name=p_name(str(sr[3])),
                team_id=str(sr[4]),
                side=str(sr[5] or "unknown"),
                agent=str(sr[6]),
                map_name=str(sr[7]),
                t_start=int(sr[8]),
                t_end=int(sr[9]),
                mean_x=float(sr[10]),
                mean_y=float(sr[11]),
                path_length_cm=float(sr[12]),
                net_displacement_cm=float(sr[13]),
                n_op_kills=int(sr[14]),
                died_holding=bool(sr[15]),
            )
            for sr in stretch_rows
        ]
        merged_stretches_all = merge_op_stretches(raw_stretches_all, max_gap_s=OP_MERGE_GAP_S)

        raw_by_tm: dict[tuple[str, str], int] = defaultdict(int)
        for rs in raw_stretches_all:
            raw_by_tm[(rs.team_id, rs.map_name)] += 1
        merged_by_tm: dict[tuple[str, str], list[MergedOpStretch]] = defaultdict(list)
        for ms in merged_stretches_all:
            merged_by_tm[(ms.team_id, ms.map_name)].append(ms)

        op_profiles: dict[str, dict[str, OpMapProfile]] = defaultdict(dict)
        op_clusters_for_counter: dict[str, dict[str, list[OpWindowClusterInput]]] = defaultdict(
            lambda: defaultdict(list)
        )

        for tid, mname in all_tm_keys:
            grid = map_grids.get(mname)
            if grid is None:
                continue
            anchors = callouts_by_map[mname].callouts if mname in callouts_by_map else []
            atk_spawn, def_spawn = spawns_by_map.get(mname, (None, None))
            tname = team_names.get(tid, tid)

            buy_rates: list[WeaponBuyRate] = []
            for rtype in ("pistol", "eco", "half", "full"):
                tk = (tid, mname, rtype)
                n_r = len(team_buy_rounds.get(tk, set()))
                if n_r == 0:
                    continue
                op_r = len(team_op_rounds.get(tk, set()))
                od_r = len(team_odin_rounds.get(tk, set()))
                buy_rates.append(
                    WeaponBuyRate(
                        round_type=rtype,
                        n_rounds=n_r,
                        n_matches=len(team_buy_series.get(tk, set())),
                        operator_rounds=op_r,
                        operator_rate=round(op_r / n_r, 3),
                        odin_rounds=od_r,
                        odin_rate=round(od_r / n_r, 3),
                        low_sample=n_r < MIN_SAMPLE_DEFAULT,
                    )
                )

            p_buy_rates: list[PlayerWeaponBuyRate] = []
            for (p_tid, p_map, p_disp, p_agent, rtype), n_r in sorted(player_buy_rounds.items()):
                if p_tid != tid or p_map != mname:
                    continue
                op_r = player_op_rounds.get((p_tid, p_map, p_disp, p_agent, rtype), 0)
                od_r = player_odin_rounds.get((p_tid, p_map, p_disp, p_agent, rtype), 0)
                p_buy_rates.append(
                    PlayerWeaponBuyRate(
                        player=p_disp,
                        agent=p_agent,
                        round_type=rtype,
                        n_rounds=n_r,
                        operator_rounds=op_r,
                        operator_rate=round(op_r / n_r, 3),
                        odin_rounds=od_r,
                        odin_rate=round(od_r / n_r, 3),
                        low_sample=n_r < MIN_SAMPLE_DEFAULT,
                    )
                )

            tm_merged = merged_by_tm.get((tid, mname), [])
            holder_stretches: dict[tuple[str, str], int] = defaultdict(int)
            holder_rounds: dict[tuple[str, str], set[tuple[str, str, int]]] = defaultdict(set)
            holder_series: dict[tuple[str, str], set[str]] = defaultdict(set)
            for ms in tm_merged:
                hk = (ms.player_name, ms.agent)
                holder_stretches[hk] += 1
                holder_rounds[hk].add((ms.series_id, ms.game_id, ms.round_number))
                holder_series[hk].add(ms.series_id)

            holders = [
                OpHolderStat(
                    player=hk[0],
                    agent=hk[1],
                    n_stretches=cnt,
                    n_rounds=len(holder_rounds[hk]),
                    n_matches=len(holder_series[hk]),
                )
                for hk, cnt in holder_stretches.items()
            ]
            holders.sort(key=lambda h: (-h.n_stretches, h.player, h.agent))

            def_stretches = [ms for ms in tm_merged if ms.side == "defender"]
            by_win: dict[OpWindowName, list[MergedOpStretch]] = {
                "freeze": [],
                "0-20": [],
                "20-40": [],
                "40+": [],
            }
            for ms in def_stretches:
                by_win[op_time_window(ms.t_start)].append(ms)

            windows: list[OpWindowStat] = []
            for win_name in ("freeze", "0-20", "20-40", "40+"):
                w_items = by_win[win_name]
                w_n = len(w_items)
                w_rounds = len({(s.series_id, s.game_id, s.round_number) for s in w_items})
                w_matches = len({s.series_id for s in w_items})
                w_hold = round(sum(s.hold_seconds for s in w_items) / w_n, 2) if w_n > 0 else 0.0
                w_kills = sum(s.n_op_kills for s in w_items)
                w_died = sum(1 for s in w_items if s.died_holding)
                w_aggs: list[AggressionKind] = [
                    classify_op_aggression(
                        s.mean_x, s.mean_y, s.net_displacement_cm, atk_spawn, def_spawn
                    )
                    for s in w_items
                ]
                agg_cnt = sum(1 for a in w_aggs if a == "aggressive_forward")
                pas_cnt = w_n - agg_cnt

                w_clusters: list[OpWindowCluster] = []
                if w_n >= DBSCAN_MIN_SAMPLES:
                    arr = np.array([[s.mean_x, s.mean_y] for s in w_items], dtype=np.float64)
                    labels = dbscan(arr, eps=DBSCAN_EPS_CM, min_samples=DBSCAN_MIN_SAMPLES)
                    for lbl in sorted(int(v) for v in set(labels.tolist()) if int(v) >= 0):
                        idxs = [i for i, v in enumerate(labels.tolist()) if int(v) == lbl]
                        if len(idxs) < DBSCAN_MIN_SAMPLES:
                            continue
                        cl_items = [w_items[i] for i in idxs]
                        cl_aggs = [w_aggs[i] for i in idxs]
                        mx = float(np.mean(arr[idxs, 0]))
                        my = float(np.mean(arr[idxs, 1]))
                        cx, cy = grid.snap(mx, my)
                        callout = assign_callout(cx, cy, anchors, grid)
                        cl_rounds = len(
                            {(s.series_id, s.game_id, s.round_number) for s in cl_items}
                        )
                        cl_matches = len({s.series_id for s in cl_items})
                        share = cl_rounds / w_rounds if w_rounds > 0 else 0.0
                        cl_agg: AggressionKind = (
                            "aggressive_forward"
                            if sum(1 for a in cl_aggs if a == "aggressive_forward")
                            > len(cl_aggs) / 2.0
                            else "passive_deep"
                        )
                        h_counts: dict[tuple[str, str], int] = defaultdict(int)
                        for s in cl_items:
                            h_counts[(s.player_name, s.agent)] += 1
                        top_h, top_a = max(h_counts.items(), key=lambda kv: (kv[1], kv[0]))[0]
                        w_clusters.append(
                            OpWindowCluster(
                                cx=cx,
                                cy=cy,
                                callout=callout,
                                n_stretches=len(cl_items),
                                n_rounds=cl_rounds,
                                n_matches=cl_matches,
                                share=round(share, 3),
                                mean_hold_s=round(
                                    sum(s.hold_seconds for s in cl_items) / len(cl_items), 2
                                ),
                                op_kills=sum(s.n_op_kills for s in cl_items),
                                died_holding=sum(1 for s in cl_items if s.died_holding),
                                aggression=cl_agg,
                                top_holder=top_h,
                                top_agent=top_a,
                                low_sample=cl_rounds < MIN_SAMPLE_DEFAULT,
                            )
                        )

                w_callouts = aggregate_window_callouts(w_items, w_aggs, w_rounds, anchors, grid)
                if win_name != "freeze":
                    for co in w_callouts:
                        op_clusters_for_counter[tid][mname].append(
                            OpWindowClusterInput(
                                window=win_name,
                                callout=co.callout,
                                aggression=co.aggression,
                                n_stretches=co.n_stretches,
                                n_rounds=co.n_rounds,
                                window_n_stretches=w_n,
                                window_n_rounds=w_rounds,
                                share=co.n_rounds / w_rounds if w_rounds > 0 else 0.0,
                                n_matches=co.n_matches,
                                top_holder=co.top_holder,
                                top_agent=co.top_agent,
                            )
                        )

                w_clusters.sort(key=lambda c: (-c.n_stretches, c.callout))
                windows.append(
                    OpWindowStat(
                        window=win_name,
                        n_stretches=w_n,
                        n_rounds=w_rounds,
                        n_matches=w_matches,
                        mean_hold_s=w_hold,
                        op_kills=w_kills,
                        died_holding=w_died,
                        aggressive_count=agg_cnt,
                        passive_count=pas_cnt,
                        low_sample=w_rounds < MIN_SAMPLE_DEFAULT,
                        clusters=w_clusters,
                        callouts=w_callouts,
                    )
                )

            handoffs = extract_handoffs(tm_merged, max_gap_s=OP_HANDOFF_GAP_S)
            op_profiles[tid][mname] = OpMapProfile(
                team_id=tid,
                team_name=tname,
                map_name=mname,
                width_bins=UTILITY_BINS,
                bounds=_bounds_dict(grid),
                raw_stretches=raw_by_tm.get((tid, mname), 0),
                merged_stretches=len(tm_merged),
                buy_rates=buy_rates,
                player_buy_rates=p_buy_rates,
                holders=holders,
                windows=windows,
                handoffs=handoffs,
            )

        # B6. Pistol tendencies per (team_id, map)
        pistol_rows = conn.execute(
            f"""
            WITH gm AS (
                SELECT series_id, game_id,
                       MAX(LOWER(COALESCE(NULLIF(map_name, ''), map))) AS mname
                FROM games_meta
                GROUP BY 1, 2
            ),
            {first_kills_cte()}
            SELECT
                e.team_id, gm.mname, e.side,
                e.series_id, e.game_id, e.round_number,
                (r.winner_team_id = e.team_id) AS won,
                fk.killer_team_id
            FROM team_economy e
            JOIN gm ON gm.series_id = e.series_id AND gm.game_id = e.game_id
            LEFT JOIN rounds r
              ON r.series_id = e.series_id
             AND r.game_id = e.game_id
             AND r.round_number = e.round_number
            LEFT JOIN first_kills fk
              ON fk.series_id = e.series_id
             AND fk.game_id = e.game_id
             AND fk.round_number = e.round_number
             AND fk.rn = 1
            WHERE e.round_type = 'pistol' AND gm.mname IS NOT NULL
            """
        ).fetchall()

        pistol_weapon_rows = conn.execute(
            """
            WITH gm AS (
                SELECT series_id, game_id,
                       MAX(LOWER(COALESCE(NULLIF(map_name, ''), map))) AS mname
                FROM games_meta
                GROUP BY 1, 2
            )
            SELECT k.killer_team_id, gm.mname, COALESCE(NULLIF(k.weapon, ''), 'unknown'), COUNT(*)
            FROM kills k
            JOIN gm ON gm.series_id = k.series_id AND gm.game_id = k.game_id
            JOIN team_economy e
              ON e.series_id = k.series_id
             AND e.game_id = k.game_id
             AND e.round_number = k.round_number
             AND e.team_id = k.killer_team_id
            WHERE e.round_type = 'pistol' AND k.killer_team_id IS NOT NULL AND gm.mname IS NOT NULL
            GROUP BY 1, 2, 3
            """
        ).fetchall()

        p_side_rounds: dict[tuple[str, str, str], int] = defaultdict(int)
        p_side_wins: dict[tuple[str, str, str], int] = defaultdict(int)
        p_side_fd_wins: dict[tuple[str, str, str], int] = defaultdict(int)
        p_side_fd_total: dict[tuple[str, str, str], int] = defaultdict(int)
        p_tm_series: dict[tuple[str, str], set[str]] = defaultdict(set)
        p_tm_rounds: dict[tuple[str, str], int] = defaultdict(int)

        for pr in pistol_rows:
            tid, mname, side = str(pr[0]), str(pr[1]), str(pr[2] or "unknown")
            sid = str(pr[3])
            won = bool(pr[6]) if pr[6] is not None else False
            fk_tid = str(pr[7]) if pr[7] is not None else None
            p_tm_series[(tid, mname)].add(sid)
            p_tm_rounds[(tid, mname)] += 1
            sk = (tid, mname, side)
            p_side_rounds[sk] += 1
            if won:
                p_side_wins[sk] += 1
            if fk_tid is not None:
                p_side_fd_total[sk] += 1
                if fk_tid == tid:
                    p_side_fd_wins[sk] += 1

        p_weapons: dict[tuple[str, str], list[tuple[str, int]]] = defaultdict(list)
        for tid_w, mname_w, weapon_w, cnt_w in pistol_weapon_rows:
            p_weapons[(str(tid_w), str(mname_w))].append((str(weapon_w), int(cnt_w)))

        all_team_ids = sorted(
            set(team_names.keys())
            | {tid for tid, _ in all_tm_keys}
            | {tid for tid, _ in p_tm_rounds}
        )
        pistol_profiles: dict[str, TeamPistolProfile] = {}
        pistol_for_counter: dict[str, dict[str, list[PistolSideInput]]] = defaultdict(
            lambda: defaultdict(list)
        )

        for tid in all_team_ids:
            tname = team_names.get(tid, tid)
            t_pistol_maps: dict[str, PistolMapProfile] = {}
            maps_for_team = sorted(
                {m for (t, m) in p_tm_rounds if t == tid}
                | {m for (t, m) in all_tm_keys if t == tid}
            )
            for mname in maps_for_team:
                tot_r = p_tm_rounds.get((tid, mname), 0)
                n_m = len(p_tm_series.get((tid, mname), set()))
                if tot_r == 0:
                    continue
                side_stats: list[PistolSideStat] = []
                for side in ("attacker", "defender"):
                    sk = (tid, mname, side)
                    sr = p_side_rounds.get(sk, 0)
                    if sr == 0:
                        continue
                    sw = p_side_wins.get(sk, 0)
                    fd_w = p_side_fd_wins.get(sk, 0)
                    fd_t = p_side_fd_total.get(sk, 0)
                    wr = sw / sr
                    fd_wr = (fd_w / fd_t) if fd_t > 0 else 0.0
                    side_stats.append(
                        PistolSideStat(
                            side=side,
                            n_rounds=sr,
                            wins=sw,
                            win_rate=round(wr, 3),
                            first_duel_wins=fd_w,
                            first_duel_total=fd_t,
                            first_duel_win_rate=round(fd_wr, 3),
                            first_duel_low_sample=fd_t < MIN_SAMPLE_DEFAULT,
                            low_sample=sr < MIN_SAMPLE_DEFAULT,
                        )
                    )
                    pistol_for_counter[tid][mname].append(
                        PistolSideInput(
                            map_name=mname,
                            side=side,
                            n_rounds=sr,
                            wins=sw,
                            win_rate=wr,
                            first_duel_wins=fd_w,
                            first_duel_total=fd_t,
                            first_duel_win_rate=fd_wr,
                            n_matches=n_m,
                        )
                    )

                w_list = sorted(p_weapons.get((tid, mname), []), key=lambda x: (-x[1], x[0]))
                tot_kills = sum(c for _, c in w_list)
                top_weapons = [
                    PistolWeaponStat(
                        weapon=w,
                        kills=c,
                        total_kills=tot_kills,
                        share=round(c / tot_kills, 3) if tot_kills > 0 else 0.0,
                    )
                    for w, c in w_list[:8]
                ]
                t_pistol_maps[mname] = PistolMapProfile(
                    map_name=mname,
                    total_pistol_rounds=tot_r,
                    n_matches=n_m,
                    low_sample=tot_r < MIN_SAMPLE_DEFAULT,
                    by_side=side_stats,
                    top_weapons=top_weapons,
                )
            pistol_profiles[tid] = TeamPistolProfile(
                team_id=tid, team_name=tname, maps=t_pistol_maps
            )

        # B7. Counter plans + B8. Self-scout
        counter_plans: dict[str, TeamCounterPlan] = {}
        self_scouts: dict[str, TeamSelfScout] = {}
        total_cards = 0

        for tid in all_team_ids:
            tname = team_names.get(tid, tid)
            patches_for_team = {
                m: sorted(ps) for (t, m), ps in team_map_patches.items() if t == tid
            }
            cards = generate_counter_cards(
                op_clusters_by_map=dict(op_clusters_for_counter.get(tid, {})),
                fingerprints_by_map=dict(fingerprints_for_counter.get(tid, {})),
                pistol_sides_by_map=dict(pistol_for_counter.get(tid, {})),
                map_patches=patches_for_team,
            )
            counter_plans[tid] = TeamCounterPlan(team_id=tid, team_name=tname, cards=cards)
            total_cards += len(cards)

            ss_maps: dict[str, dict[str, SelfScoutSide]] = {}
            for mname, tmu in sorted(team_maps.get(tid, {}).items()):
                side_dict: dict[str, SelfScoutSide] = {}
                for side in ("defender", "attacker"):
                    s_fps = [fp for fp in tmu.fingerprints if fp.side == side]
                    s_rounds = tmu.margins.by_side.get(side, 0)
                    s_matches = tmu.margins.total_matches
                    ent_weighted = 0.0
                    ent_weight = 0
                    for gk, (early_n, cl_counts, covered) in sorted(ss_group_stats.items()):
                        if gk[0] != tid or gk[1] != mname or gk[2] != side or not cl_counts:
                            continue
                        residual = max(0, early_n - len(covered))
                        counts: list[int] = [*cl_counts]
                        if residual > 0:
                            counts.append(residual)
                        g_ent = normalized_entropy(counts)
                        if g_ent is not None and early_n > 0:
                            ent_weighted += g_ent * early_n
                            ent_weight += early_n
                    ent = ent_weighted / ent_weight if ent_weight > 0 else None
                    top_habits = [
                        ReadableHabit(
                            player=fp.player,
                            agent=fp.agent,
                            ability=fp.ability,
                            callout=fp.callout,
                            cx=fp.cx,
                            cy=fp.cy,
                            n_rounds=fp.n_rounds,
                            denom_rounds=fp.denom_rounds,
                            n_matches=fp.n_matches,
                            share=fp.share,
                            low_sample=fp.low_sample,
                        )
                        for fp in sorted(
                            s_fps, key=lambda f: (-f.share, -f.n_rounds, f.player, f.ability)
                        )[:3]
                    ]
                    side_dict[side] = SelfScoutSide(
                        entropy_norm=round(ent, 3) if ent is not None else None,
                        n_clusters=len(s_fps),
                        n_rounds=s_rounds,
                        n_matches=s_matches,
                        low_sample=s_rounds < MIN_SAMPLE_DEFAULT,
                        top_readable_habits=top_habits,
                    )
                ss_maps[mname] = side_dict

            self_scouts[tid] = TeamSelfScout(
                team_id=tid,
                team_name=tname,
                seasons=sorted(team_seasons.get(tid, set())),
                maps=ss_maps,
            )

        team_manifest = [
            TeamManifestEntry(
                team_id=tid,
                name=team_names.get(tid, tid),
                seasons=sorted(team_seasons.get(tid, set())),
                n_matches=len(team_total_series.get(tid, set())),
                n_rounds=len(team_total_rounds.get(tid, set())),
                maps=sorted(team_maps.get(tid, {}).keys()),
                map_rounds={
                    m: len(tm_rounds.get((tid, m), set()))
                    for m in sorted(team_maps.get(tid, {}).keys())
                },
            )
            for tid in all_team_ids
        ]
        demo_opp = pick_demo_opponent(
            [(sid, yr, t1, t2) for sid, (yr, t1, t2) in sorted(series_year_teams.items())],
            {tid: len(rs) for tid, rs in team_total_rounds.items()},
        )
        demo_choice = (
            DemoChoice(
                opponent_team_id=demo_opp,
                basis="most 2026 matches vs Cloud9 GC (3429), tie-break most total rounds",
            )
            if demo_opp is not None
            else None
        )

        map_manifest = {
            mname: MapManifestEntry(
                map_name=mname,
                bounds=_bounds_dict(grid),
                width_bins=UTILITY_BINS,
                density_bins=DENSITY_BINS,
                n_rounds=len(map_total_rounds.get(mname, set())),
                n_matches=len(map_total_series.get(mname, set())),
            )
            for mname, grid in sorted(map_grids.items())
        }

        artifacts = BuildArtifacts(
            code_version=CODE_VERSION,
            built_at=datetime.now(tz=UTC).isoformat(),
            teams=team_manifest,
            maps=map_manifest,
            validation=validation_summary,
            densities=densities,
            callouts=callouts_by_map,
            team_maps=dict(team_maps),
            op_profiles=dict(op_profiles),
            pistol_profiles=pistol_profiles,
            counter_plans=counter_plans,
            self_scouts=self_scouts,
            raw_op_stretches=len(raw_stretches_all),
            merged_op_stretches=len(merged_stretches_all),
            demo=demo_choice,
        )

        out_dir.mkdir(parents=True, exist_ok=True)
        artifact_path = out_dir / "build_artifacts.json"
        with artifact_path.open("w", encoding="utf-8") as handle:
            json.dump(asdict(artifacts), handle, separators=(",", ":"))

        return BuildSummary(
            n_teams=len(team_manifest),
            n_maps=len(map_manifest),
            n_team_maps=len(all_tm_keys),
            n_counter_cards=total_cards,
            raw_op_stretches=len(raw_stretches_all),
            merged_op_stretches=len(merged_stretches_all),
            artifact_path=artifact_path,
        )
    finally:
        conn.close()


def load_build_artifacts(build_dir: Path) -> dict[str, Any]:
    """Load serialized build artifacts from build_dir/build_artifacts.json."""
    artifact_path = build_dir / "build_artifacts.json"
    with artifact_path.open("r", encoding="utf-8") as handle:
        data: dict[str, Any] = json.load(handle)
    return data
