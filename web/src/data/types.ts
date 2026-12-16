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
  readonly min_sample_default: number;
  readonly width_bins: number;
  readonly density_bins: number;
  readonly pruned_dimensions: readonly string[];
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

export interface TeamMapBundle {
  readonly team_id: string;
  readonly team_name: string;
  readonly map: string;
  readonly width_bins: number;
  readonly bounds: Bounds;
  readonly pruned_dimensions: readonly string[];
  readonly cell_schema: readonly string[];
  readonly margins: CubeMargins;
  readonly groups: readonly CubeGroup[];
  readonly cells: readonly CubeCell[];
  readonly fingerprints: readonly Fingerprint[];
  readonly fingerprint_coverage: readonly FingerprintCoverage[];
}
