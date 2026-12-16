import type {
  Bounds,
  Callout,
  CubeCell,
  CubeGroup,
  CubeMargins,
  Fingerprint,
  FingerprintCoverage,
  LayerType,
  Manifest,
  ManifestCounts,
  ManifestMapEntry,
  ManifestTeam,
  MapCallouts,
  MapDensity,
  PhaseValue,
  RoundType,
  SideValue,
  TeamMapBundle,
  ValidationRow,
} from './types';

export class SchemaError extends Error {
  public readonly path: string;

  public constructor(path: string, message: string) {
    super(`Schema error at ${path}: ${message}`);
    this.name = 'SchemaError';
    this.path = path;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function expectRecord(value: unknown, path: string): Record<string, unknown> {
  if (!isRecord(value)) {
    throw new SchemaError(path, `expected object, got ${Array.isArray(value) ? 'array' : typeof value}`);
  }
  return value;
}

function expectArray(value: unknown, path: string): readonly unknown[] {
  if (!Array.isArray(value)) {
    throw new SchemaError(path, `expected array, got ${typeof value}`);
  }
  return value;
}

function expectString(value: unknown, path: string): string {
  if (typeof value !== 'string') {
    throw new SchemaError(path, `expected string, got ${typeof value}`);
  }
  return value;
}

function expectNumber(value: unknown, path: string): number {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    throw new SchemaError(path, `expected finite number, got ${typeof value}`);
  }
  return value;
}

function expectNullableNumber(value: unknown, path: string): number | null {
  if (value === null || value === undefined) {
    return null;
  }
  return expectNumber(value, path);
}

function expectBoolean(value: unknown, path: string): boolean {
  if (typeof value !== 'boolean') {
    throw new SchemaError(path, `expected boolean, got ${typeof value}`);
  }
  return value;
}

function expectStringArray(value: unknown, path: string): readonly string[] {
  const arr = expectArray(value, path);
  return arr.map((item, idx) => expectString(item, `${path}[${idx}]`));
}

function expectNumberArray(value: unknown, path: string): readonly number[] {
  const arr = expectArray(value, path);
  return arr.map((item, idx) => expectNumber(item, `${path}[${idx}]`));
}

function expectNumberRecord(value: unknown, path: string): Readonly<Record<string, number>> {
  const rec = expectRecord(value, path);
  const out: Record<string, number> = {};
  for (const [k, v] of Object.entries(rec)) {
    out[k] = expectNumber(v, `${path}.${k}`);
  }
  return out;
}

function validateBounds(value: unknown, path: string): Bounds {
  const rec = expectRecord(value, path);
  return {
    min_x: expectNumber(rec['min_x'], `${path}.min_x`),
    max_x: expectNumber(rec['max_x'], `${path}.max_x`),
    min_y: expectNumber(rec['min_y'], `${path}.min_y`),
    max_y: expectNumber(rec['max_y'], `${path}.max_y`),
  };
}

function validateLayer(value: unknown, path: string): LayerType {
  const s = expectString(value, path);
  if (s === 'cast' || s === 'landing') {
    return s;
  }
  throw new SchemaError(path, `expected 'cast' or 'landing', got '${s}'`);
}

function validateSide(value: unknown, path: string): SideValue {
  const s = expectString(value, path);
  if (s === 'attacker' || s === 'defender') {
    return s;
  }
  throw new SchemaError(path, `expected 'attacker' or 'defender', got '${s}'`);
}

function validatePhase(value: unknown, path: string): PhaseValue {
  const s = expectString(value, path);
  if (s === 'pre' || s === 'post') {
    return s;
  }
  throw new SchemaError(path, `expected 'pre' or 'post', got '${s}'`);
}

function validateRoundType(value: unknown, path: string): RoundType {
  const s = expectString(value, path);
  if (s === 'pistol' || s === 'eco' || s === 'half' || s === 'full') {
    return s;
  }
  throw new SchemaError(path, `expected round type (pistol|eco|half|full), got '${s}'`);
}

function validateManifestTeam(value: unknown, path: string): ManifestTeam {
  const rec = expectRecord(value, path);
  return {
    team_id: expectString(rec['team_id'], `${path}.team_id`),
    name: expectString(rec['name'], `${path}.name`),
    seasons: expectStringArray(rec['seasons'], `${path}.seasons`),
    n_matches: expectNumber(rec['n_matches'], `${path}.n_matches`),
    n_rounds: expectNumber(rec['n_rounds'], `${path}.n_rounds`),
    maps: expectStringArray(rec['maps'], `${path}.maps`),
  };
}

function validateManifestMapEntry(value: unknown, path: string): ManifestMapEntry {
  const rec = expectRecord(value, path);
  return {
    bounds: validateBounds(rec['bounds'], `${path}.bounds`),
    width_bins: expectNumber(rec['width_bins'], `${path}.width_bins`),
    density_bins: expectNumber(rec['density_bins'], `${path}.density_bins`),
    n_rounds: expectNumber(rec['n_rounds'], `${path}.n_rounds`),
    n_matches: expectNumber(rec['n_matches'], `${path}.n_matches`),
  };
}

function validateValidationRow(value: unknown, path: string): ValidationRow {
  const rec = expectRecord(value, path);
  return {
    ability: expectString(rec['ability'], `${path}.ability`),
    family: expectString(rec['family'], `${path}.family`),
    n_pairs: expectNumber(rec['n_pairs'], `${path}.n_pairs`),
    median_error: expectNullableNumber(rec['median_error'], `${path}.median_error`),
    p25_error: expectNullableNumber(rec['p25_error'], `${path}.p25_error`),
    p75_error: expectNullableNumber(rec['p75_error'], `${path}.p75_error`),
    fitted_v0: expectNullableNumber(rec['fitted_v0'], `${path}.fitted_v0`),
    holdout_median_error: expectNullableNumber(rec['holdout_median_error'], `${path}.holdout_median_error`),
  };
}

function validateManifestCounts(value: unknown, path: string): ManifestCounts {
  const rec = expectRecord(value, path);
  return {
    teams: expectNumber(rec['teams'], `${path}.teams`),
    maps: expectNumber(rec['maps'], `${path}.maps`),
    files: expectNumber(rec['files'], `${path}.files`),
    raw_op_stretches: expectNumber(rec['raw_op_stretches'], `${path}.raw_op_stretches`),
    merged_op_stretches: expectNumber(rec['merged_op_stretches'], `${path}.merged_op_stretches`),
  };
}

export function validateManifest(raw: unknown): Manifest {
  const rec = expectRecord(raw, 'manifest');
  const teamsArr = expectArray(rec['teams'], 'manifest.teams');
  const teams = teamsArr.map((item, idx) => validateManifestTeam(item, `manifest.teams[${idx}]`));

  const mapsRec = expectRecord(rec['maps'], 'manifest.maps');
  const maps: Record<string, ManifestMapEntry> = {};
  for (const [k, v] of Object.entries(mapsRec)) {
    maps[k] = validateManifestMapEntry(v, `manifest.maps.${k}`);
  }

  const valArr = expectArray(rec['validation'], 'manifest.validation');
  const validation = valArr.map((item, idx) => validateValidationRow(item, `manifest.validation[${idx}]`));

  return {
    code_version: expectString(rec['code_version'], 'manifest.code_version'),
    generated_at: expectString(rec['generated_at'], 'manifest.generated_at'),
    min_sample_default: expectNumber(rec['min_sample_default'], 'manifest.min_sample_default'),
    width_bins: expectNumber(rec['width_bins'], 'manifest.width_bins'),
    density_bins: expectNumber(rec['density_bins'], 'manifest.density_bins'),
    pruned_dimensions: expectStringArray(rec['pruned_dimensions'], 'manifest.pruned_dimensions'),
    teams,
    maps,
    validation,
    counts: validateManifestCounts(rec['counts'], 'manifest.counts'),
    files: expectStringArray(rec['files'], 'manifest.files'),
  };
}

export function validateMapDensity(raw: unknown): MapDensity {
  const rec = expectRecord(raw, 'density');
  const width = expectNumber(rec['width'], 'density.width');
  const height = expectNumber(rec['height'], 'density.height');
  const values = expectNumberArray(rec['values'], 'density.values');
  if (values.length !== width * height) {
    throw new SchemaError(
      'density.values',
      `expected ${width * height} values (${width}x${height}), got ${values.length}`,
    );
  }
  return {
    map: expectString(rec['map'], 'density.map'),
    width,
    height,
    bounds: validateBounds(rec['bounds'], 'density.bounds'),
    total_ticks: expectNumber(rec['total_ticks'], 'density.total_ticks'),
    values,
  };
}

function validateCallout(value: unknown, path: string): Callout {
  const rec = expectRecord(value, path);
  return {
    label: expectString(rec['label'], `${path}.label`),
    kind: expectString(rec['kind'], `${path}.kind`),
    cx: expectNumber(rec['cx'], `${path}.cx`),
    cy: expectNumber(rec['cy'], `${path}.cy`),
    n_support: expectNumber(rec['n_support'], `${path}.n_support`),
  };
}

export function validateMapCallouts(raw: unknown): MapCallouts {
  const rec = expectRecord(raw, 'callouts');
  const methodRec = expectRecord(rec['method'], 'callouts.method');
  const calloutArr = expectArray(rec['callouts'], 'callouts.callouts');
  return {
    map: expectString(rec['map'], 'callouts.map'),
    width_bins: expectNumber(rec['width_bins'], 'callouts.width_bins'),
    bounds: validateBounds(rec['bounds'], 'callouts.bounds'),
    method: {
      site_source: expectString(methodRec['site_source'], 'callouts.method.site_source'),
      ab_rule: expectString(methodRec['ab_rule'], 'callouts.method.ab_rule'),
    },
    callouts: calloutArr.map((item, idx) => validateCallout(item, `callouts.callouts[${idx}]`)),
  };
}

function validateCubeMargins(value: unknown, path: string): CubeMargins {
  const rec = expectRecord(value, path);
  return {
    total_rounds: expectNumber(rec['total_rounds'], `${path}.total_rounds`),
    total_matches: expectNumber(rec['total_matches'], `${path}.total_matches`),
    by_side: expectNumberRecord(rec['by_side'], `${path}.by_side`),
    by_round_type: expectNumberRecord(rec['by_round_type'], `${path}.by_round_type`),
    by_side_phase: expectNumberRecord(rec['by_side_phase'], `${path}.by_side_phase`),
  };
}

function validateCubeGroup(value: unknown, path: string): CubeGroup {
  const rec = expectRecord(value, path);
  const patchVal = rec['patch'];
  const eventVal = rec['event'];
  const base: CubeGroup = {
    group_id: expectNumber(rec['group_id'], `${path}.group_id`),
    layer: validateLayer(rec['layer'], `${path}.layer`),
    ability: expectString(rec['ability'], `${path}.ability`),
    side: validateSide(rec['side'], `${path}.side`),
    round_type: validateRoundType(rec['round_type'], `${path}.round_type`),
    time_bucket: expectString(rec['time_bucket'], `${path}.time_bucket`),
    phase: validatePhase(rec['phase'], `${path}.phase`),
    player: expectString(rec['player'], `${path}.player`),
    agent: expectString(rec['agent'], `${path}.agent`),
    year: expectString(rec['year'], `${path}.year`),
    opponent_team_id: expectString(rec['opponent_team_id'], `${path}.opponent_team_id`),
    n_rounds: expectNumber(rec['n_rounds'], `${path}.n_rounds`),
    n_matches: expectNumber(rec['n_matches'], `${path}.n_matches`),
    patches: expectStringArray(rec['patches'], `${path}.patches`),
    events: expectStringArray(rec['events'], `${path}.events`),
    first_date: expectString(rec['first_date'], `${path}.first_date`),
    last_date: expectString(rec['last_date'], `${path}.last_date`),
    low_sample: expectBoolean(rec['low_sample'], `${path}.low_sample`),
    patch: patchVal !== undefined ? expectString(patchVal, `${path}.patch`) : undefined,
    event: eventVal !== undefined ? expectString(eventVal, `${path}.event`) : undefined,
  };
  return base;
}

function validateCubeCell(value: unknown, path: string): CubeCell {
  const arr = expectArray(value, path);
  if (arr.length !== 5) {
    throw new SchemaError(path, `expected 5-tuple [group_id, cx, cy, weight_sum, n], got length ${arr.length}`);
  }
  return [
    expectNumber(arr[0], `${path}[0]`),
    expectNumber(arr[1], `${path}[1]`),
    expectNumber(arr[2], `${path}[2]`),
    expectNumber(arr[3], `${path}[3]`),
    expectNumber(arr[4], `${path}[4]`),
  ];
}

function validateFingerprint(value: unknown, path: string): Fingerprint {
  const rec = expectRecord(value, path);
  return {
    side: validateSide(rec['side'], `${path}.side`),
    player: expectString(rec['player'], `${path}.player`),
    agent: expectString(rec['agent'], `${path}.agent`),
    ability: expectString(rec['ability'], `${path}.ability`),
    cx: expectNumber(rec['cx'], `${path}.cx`),
    cy: expectNumber(rec['cy'], `${path}.cy`),
    spread_cm: expectNumber(rec['spread_cm'], `${path}.spread_cm`),
    n_casts: expectNumber(rec['n_casts'], `${path}.n_casts`),
    n_rounds: expectNumber(rec['n_rounds'], `${path}.n_rounds`),
    denom_rounds: expectNumber(rec['denom_rounds'], `${path}.denom_rounds`),
    n_matches: expectNumber(rec['n_matches'], `${path}.n_matches`),
    share: expectNumber(rec['share'], `${path}.share`),
    callout: expectString(rec['callout'], `${path}.callout`),
    low_sample: expectBoolean(rec['low_sample'], `${path}.low_sample`),
  };
}

function validateFingerprintCoverage(value: unknown, path: string): FingerprintCoverage {
  const rec = expectRecord(value, path);
  return {
    side: validateSide(rec['side'], `${path}.side`),
    player: expectString(rec['player'], `${path}.player`),
    agent: expectString(rec['agent'], `${path}.agent`),
    ability: expectString(rec['ability'], `${path}.ability`),
    clustered_casts: expectNumber(rec['clustered_casts'], `${path}.clustered_casts`),
    total_casts: expectNumber(rec['total_casts'], `${path}.total_casts`),
    coverage: expectNumber(rec['coverage'], `${path}.coverage`),
  };
}

export function validateTeamMapBundle(raw: unknown): TeamMapBundle {
  const rec = expectRecord(raw, 'teamMap');
  const groupsArr = expectArray(rec['groups'], 'teamMap.groups');
  const cellsArr = expectArray(rec['cells'], 'teamMap.cells');
  const fpsArr = expectArray(rec['fingerprints'], 'teamMap.fingerprints');
  const covArr = expectArray(rec['fingerprint_coverage'], 'teamMap.fingerprint_coverage');

  return {
    team_id: expectString(rec['team_id'], 'teamMap.team_id'),
    team_name: expectString(rec['team_name'], 'teamMap.team_name'),
    map: expectString(rec['map'], 'teamMap.map'),
    width_bins: expectNumber(rec['width_bins'], 'teamMap.width_bins'),
    bounds: validateBounds(rec['bounds'], 'teamMap.bounds'),
    pruned_dimensions: expectStringArray(rec['pruned_dimensions'], 'teamMap.pruned_dimensions'),
    cell_schema: expectStringArray(rec['cell_schema'], 'teamMap.cell_schema'),
    margins: validateCubeMargins(rec['margins'], 'teamMap.margins'),
    groups: groupsArr.map((item, idx) => validateCubeGroup(item, `teamMap.groups[${idx}]`)),
    cells: cellsArr.map((item, idx) => validateCubeCell(item, `teamMap.cells[${idx}]`)),
    fingerprints: fpsArr.map((item, idx) => validateFingerprint(item, `teamMap.fingerprints[${idx}]`)),
    fingerprint_coverage: covArr.map((item, idx) =>
      validateFingerprintCoverage(item, `teamMap.fingerprint_coverage[${idx}]`),
    ),
  };
}
