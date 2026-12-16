export interface Bounds {
  readonly min_x: number;
  readonly max_x: number;
  readonly min_y: number;
  readonly max_y: number;
}

export interface ManifestTeam {
  readonly team_id: string;
  readonly name: string;
  readonly seasons: readonly string[];
  readonly n_matches: number;
  readonly n_rounds: number;
  readonly maps: readonly string[];
  readonly map_rounds: Readonly<Record<string, number>>;
}

export interface ManifestDemo {
  readonly opponent_team_id: string;
  readonly basis: string;
}

export interface ManifestMapEntry {
  readonly bounds: Bounds;
  readonly width_bins: number;
  readonly density_bins: number;
  readonly n_rounds: number;
  readonly n_matches: number;
}

export interface ValidationRow {
  readonly ability: string;
  readonly family: string;
  readonly n_pairs: number;
  readonly median_error: number | null;
  readonly p25_error: number | null;
  readonly p75_error: number | null;
  readonly fitted_v0: number | null;
  readonly holdout_median_error: number | null;
}

export interface ManifestCounts {
  readonly teams: number;
  readonly maps: number;
  readonly files: number;
  readonly raw_op_stretches: number;
  readonly merged_op_stretches: number;
}

export interface Manifest {
  readonly code_version: string;
  readonly generated_at: string;
  readonly compression: 'gzip' | 'none';
  readonly min_sample_default: number;
  readonly width_bins: number;
  readonly density_bins: number;
  readonly pruned_dimensions: readonly string[];
  readonly demo: ManifestDemo | null;
  readonly teams: readonly ManifestTeam[];
  readonly maps: Readonly<Record<string, ManifestMapEntry>>;
  readonly validation: readonly ValidationRow[];
  readonly counts: ManifestCounts;
  readonly files: readonly string[];
}

export interface MapDensity {
  readonly map: string;
  readonly width: number;
  readonly height: number;
  readonly bounds: Bounds;
  readonly total_ticks: number;
  readonly values: readonly number[];
}

export interface Callout {
  readonly label: string;
  readonly kind: string;
  readonly cx: number;
  readonly cy: number;
  readonly n_support: number;
}

export interface MapCallouts {
  readonly map: string;
  readonly width_bins: number;
  readonly bounds: Bounds;
  readonly method: {
    readonly site_source: string;
    readonly ab_rule: string;
  };
  readonly callouts: readonly Callout[];
}

export interface MapBundle {
  readonly density: MapDensity;
  readonly callouts: MapCallouts;
}

export type LayerType = 'cast' | 'landing';
export type SideValue = 'attacker' | 'defender';
export type SideFilter = 'attacker' | 'defender' | 'all';
export type PhaseValue = 'pre' | 'post';
export type PhaseFilter = 'pre' | 'post' | 'all';
export type RoundType = 'pistol' | 'eco' | 'half' | 'full';
export type AbilityGroup = 'sentinel' | 'recon' | 'smokes' | 'stalls' | 'flashes' | 'other';

export interface CubeMargins {
  readonly total_rounds: number;
  readonly total_matches: number;
  readonly by_side: Readonly<Record<string, number>>;
  readonly by_round_type: Readonly<Record<string, number>>;
  readonly by_side_phase: Readonly<Record<string, number>>;
}

export interface CubeGroup {
  readonly group_id: number;
  readonly layer: LayerType;
  readonly ability: string;
  readonly side: SideValue;
  readonly round_type: RoundType;
  readonly time_bucket: string;
  readonly phase: PhaseValue;
  readonly player: string;
  readonly agent: string;
  readonly year: string;
  readonly opponent_team_id: string;
  readonly n_rounds: number;
  readonly n_matches: number;
  readonly patches: readonly string[];
  readonly events: readonly string[];
  readonly first_date: string;
  readonly last_date: string;
  readonly low_sample: boolean;
  readonly patch?: string;
  readonly event?: string;
}

export type CubeCell = readonly [number, number, number, number, number];

export interface Fingerprint {
  readonly side: SideValue;
  readonly player: string;
  readonly agent: string;
  readonly ability: string;
  readonly cx: number;
  readonly cy: number;
  readonly spread_cm: number;
  readonly n_casts: number;
  readonly n_rounds: number;
  readonly denom_rounds: number;
  readonly n_matches: number;
  readonly share: number;
  readonly callout: string;
  readonly low_sample: boolean;
}

export interface FingerprintCoverage {
  readonly side: SideValue;
  readonly player: string;
  readonly agent: string;
  readonly ability: string;
  readonly clustered_casts: number;
  readonly total_casts: number;
  readonly coverage: number;
}

export interface AbilityMargin {
  readonly n_rounds: number;
  readonly n_matches: number;
}

export interface TeamMapBundle {
  readonly team_id: string;
  readonly team_name: string;
  readonly map: string;
  readonly width_bins: number;
  readonly bounds: Bounds;
  readonly pruned_dimensions: readonly string[];
  readonly cell_schema: readonly string[];
  readonly margins: CubeMargins;
  readonly ability_margins: Readonly<Record<string, AbilityMargin>>;
  readonly groups: readonly CubeGroup[];
  readonly cells: readonly CubeCell[];
  readonly fingerprints: readonly Fingerprint[];
  readonly fingerprint_coverage: readonly FingerprintCoverage[];
}

export type OpWindowName = 'freeze' | '0-20' | '20-40' | '40+';
export type AggressionKind = 'aggressive_forward' | 'passive_deep';

export interface WeaponBuyRate {
  readonly round_type: RoundType;
  readonly n_rounds: number;
  readonly n_matches: number;
  readonly operator_rounds: number;
  readonly operator_rate: number;
  readonly odin_rounds: number;
  readonly odin_rate: number;
  readonly low_sample: boolean;
}

export interface PlayerWeaponBuyRate {
  readonly player: string;
  readonly agent: string;
  readonly round_type: RoundType;
  readonly n_rounds: number;
  readonly operator_rounds: number;
  readonly operator_rate: number;
  readonly odin_rounds: number;
  readonly odin_rate: number;
  readonly low_sample: boolean;
}

export interface OpHolderStat {
  readonly player: string;
  readonly agent: string;
  readonly n_stretches: number;
  readonly n_rounds: number;
  readonly n_matches: number;
}

export interface OpWindowCluster {
  readonly cx: number;
  readonly cy: number;
  readonly callout: string;
  readonly n_stretches: number;
  readonly n_rounds: number;
  readonly n_matches: number;
  readonly share: number;
  readonly mean_hold_s: number;
  readonly op_kills: number;
  readonly died_holding: number;
  readonly aggression: AggressionKind;
  readonly top_holder: string;
  readonly top_agent: string;
  readonly low_sample: boolean;
}

export interface OpWindowStat {
  readonly window: OpWindowName;
  readonly n_stretches: number;
  readonly n_rounds: number;
  readonly n_matches: number;
  readonly mean_hold_s: number;
  readonly op_kills: number;
  readonly died_holding: number;
  readonly aggressive_count: number;
  readonly passive_count: number;
  readonly low_sample: boolean;
  readonly clusters: readonly OpWindowCluster[];
  readonly callouts: readonly OpWindowCluster[];
}

export interface OpHandoffStat {
  readonly from_player: string;
  readonly to_player: string;
  readonly n: number;
  readonly n_rounds: number;
  readonly n_matches: number;
}

export interface OpMapProfile {
  readonly team_id: string;
  readonly team_name: string;
  readonly map: string;
  readonly width_bins: number;
  readonly bounds: Bounds;
  readonly raw_stretches: number;
  readonly merged_stretches: number;
  readonly buy_rates: readonly WeaponBuyRate[];
  readonly player_buy_rates: readonly PlayerWeaponBuyRate[];
  readonly holders: readonly OpHolderStat[];
  readonly windows: readonly OpWindowStat[];
  readonly handoffs: readonly OpHandoffStat[];
}

export interface PistolSideStat {
  readonly side: SideValue;
  readonly n_rounds: number;
  readonly wins: number;
  readonly win_rate: number;
  readonly first_duel_wins: number;
  readonly first_duel_total: number;
  readonly first_duel_win_rate: number;
  readonly first_duel_low_sample: boolean;
  readonly low_sample: boolean;
}

export interface PistolWeaponStat {
  readonly weapon: string;
  readonly kills: number;
  readonly total_kills: number;
  readonly share: number;
}

export interface PistolMapProfile {
  readonly map_name: string;
  readonly total_pistol_rounds: number;
  readonly n_matches: number;
  readonly low_sample: boolean;
  readonly by_side: readonly PistolSideStat[];
  readonly top_weapons: readonly PistolWeaponStat[];
}

export interface TeamPistolProfile {
  readonly team_id: string;
  readonly team_name: string;
  readonly maps: Readonly<Record<string, PistolMapProfile>>;
}

export type CounterCardKind = 'op_setup_window' | 'trap_setup' | 'pistol_pattern';

export interface CounterCard {
  readonly id: string;
  readonly kind: CounterCardKind;
  readonly map: string;
  readonly side: SideValue;
  readonly title: string;
  readonly text: string;
  readonly support: number;
  readonly numerator: number;
  readonly denominator: number;
  readonly n_matches: number;
  readonly patches: readonly string[];
  readonly callout: string | null;
  readonly low_sample: boolean;
}

export interface TeamCounterPlan {
  readonly team_id: string;
  readonly team_name: string;
  readonly min_support: number;
  readonly min_rounds: number;
  readonly cards: readonly CounterCard[];
}

export interface ReadableHabit {
  readonly player: string;
  readonly agent: string;
  readonly ability: string;
  readonly callout: string;
  readonly cx: number;
  readonly cy: number;
  readonly n_rounds: number;
  readonly denom_rounds: number;
  readonly n_matches: number;
  readonly share: number;
  readonly low_sample: boolean;
}

export interface SelfScoutSide {
  readonly entropy_norm: number | null;
  readonly n_clusters: number;
  readonly n_rounds: number;
  readonly n_matches: number;
  readonly low_sample: boolean;
  readonly top_readable_habits: readonly ReadableHabit[];
}

export interface TeamSelfScout {
  readonly team_id: string;
  readonly team_name: string;
  readonly seasons: readonly string[];
  readonly maps: Readonly<Record<string, Readonly<Record<string, SelfScoutSide>>>>;
}
