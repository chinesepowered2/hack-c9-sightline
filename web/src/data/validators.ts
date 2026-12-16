import type {
  AbilityMargin,
  AggressionKind,
  Bounds,
  Callout,
  CounterCard,
  CounterCardKind,
  CubeCell,
  CubeGroup,
  CubeMargins,
  Fingerprint,
  FingerprintCoverage,
  LayerType,
  Manifest,
  ManifestDemo,
  ManifestCounts,
  ManifestMapEntry,
  ManifestTeam,
  MapCallouts,
  MapDensity,
  OpHandoffStat,
  OpHolderStat,
  OpMapProfile,
  OpWindowCluster,
  OpWindowName,
  OpWindowStat,
  PhaseValue,
  PistolMapProfile,
  PistolSideStat,
  PistolWeaponStat,
  PlayerWeaponBuyRate,
  ReadableHabit,
  RoundType,
  SelfScoutSide,
  SideValue,
  TeamCounterPlan,
  TeamMapBundle,
  TeamPistolProfile,
  TeamSelfScout,
  ValidationRow,
  WeaponBuyRate,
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
  const mapRoundsRec = expectRecord(rec['map_rounds'], `${path}.map_rounds`);
  const mapRounds: Record<string, number> = {};
  for (const [k, v] of Object.entries(mapRoundsRec)) {
    mapRounds[k] = expectNumber(v, `${path}.map_rounds.${k}`);
  }
  return {
    team_id: expectString(rec['team_id'], `${path}.team_id`),
    name: expectString(rec['name'], `${path}.name`),
    seasons: expectStringArray(rec['seasons'], `${path}.seasons`),
    n_matches: expectNumber(rec['n_matches'], `${path}.n_matches`),
    n_rounds: expectNumber(rec['n_rounds'], `${path}.n_rounds`),
    maps: expectStringArray(rec['maps'], `${path}.maps`),
    map_rounds: mapRounds,
  };
}

function validateManifestDemo(value: unknown, path: string): ManifestDemo | null {
  if (value === null || value === undefined) {
    return null;
  }
  const rec = expectRecord(value, path);
  return {
    opponent_team_id: expectString(rec['opponent_team_id'], `${path}.opponent_team_id`),
    basis: expectString(rec['basis'], `${path}.basis`),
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

  const compressionRaw = rec['compression'];
  let compression: 'gzip' | 'none' = 'none';
  if (compressionRaw !== undefined) {
    if (compressionRaw !== 'gzip' && compressionRaw !== 'none') {
      throw new SchemaError('manifest.compression', `expected gzip or none, got "${String(compressionRaw)}"`);
    }
    compression = compressionRaw;
  }

  return {
    code_version: expectString(rec['code_version'], 'manifest.code_version'),
    generated_at: expectString(rec['generated_at'], 'manifest.generated_at'),
    compression,
    min_sample_default: expectNumber(rec['min_sample_default'], 'manifest.min_sample_default'),
    width_bins: expectNumber(rec['width_bins'], 'manifest.width_bins'),
    density_bins: expectNumber(rec['density_bins'], 'manifest.density_bins'),
    pruned_dimensions: expectStringArray(rec['pruned_dimensions'], 'manifest.pruned_dimensions'),
    demo: validateManifestDemo(rec['demo'], 'manifest.demo'),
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

  const cellSchema = expectStringArray(rec['cell_schema'], 'teamMap.cell_schema');
  const expectedSchema = ['group_id', 'cx', 'cy', 'weight_sum', 'n'];
  if (
    cellSchema.length !== expectedSchema.length ||
    cellSchema.some((col, idx) => col !== expectedSchema[idx])
  ) {
    throw new SchemaError(
      'teamMap.cell_schema',
      `expected exactly [${expectedSchema.join(', ')}], got [${cellSchema.join(', ')}]`,
    );
  }

  const amRec = expectRecord(rec['ability_margins'], 'teamMap.ability_margins');
  const abilityMargins: Record<string, AbilityMargin> = {};
  for (const [k, v] of Object.entries(amRec)) {
    const parts = k.split('|');
    if (parts.length !== 3 || (parts[0] ?? '') === '') {
      throw new SchemaError('teamMap.ability_margins', `malformed key "${k}"`);
    }
    const mrec = expectRecord(v, `teamMap.ability_margins.${k}`);
    abilityMargins[k] = {
      n_rounds: expectNumber(mrec['n_rounds'], `teamMap.ability_margins.${k}.n_rounds`),
      n_matches: expectNumber(mrec['n_matches'], `teamMap.ability_margins.${k}.n_matches`),
    };
  }

  return {
    team_id: expectString(rec['team_id'], 'teamMap.team_id'),
    team_name: expectString(rec['team_name'], 'teamMap.team_name'),
    map: expectString(rec['map'], 'teamMap.map'),
    width_bins: expectNumber(rec['width_bins'], 'teamMap.width_bins'),
    bounds: validateBounds(rec['bounds'], 'teamMap.bounds'),
    pruned_dimensions: expectStringArray(rec['pruned_dimensions'], 'teamMap.pruned_dimensions'),
    cell_schema: cellSchema,
    margins: validateCubeMargins(rec['margins'], 'teamMap.margins'),
    ability_margins: abilityMargins,
    groups: groupsArr.map((item, idx) => validateCubeGroup(item, `teamMap.groups[${idx}]`)),
    cells: cellsArr.map((item, idx) => validateCubeCell(item, `teamMap.cells[${idx}]`)),
    fingerprints: fpsArr.map((item, idx) => validateFingerprint(item, `teamMap.fingerprints[${idx}]`)),
    fingerprint_coverage: covArr.map((item, idx) =>
      validateFingerprintCoverage(item, `teamMap.fingerprint_coverage[${idx}]`),
    ),
  };
}

function expectNullableString(value: unknown, path: string): string | null {
  if (value === null || value === undefined) {
    return null;
  }
  return expectString(value, path);
}

function validateOpWindowName(value: unknown, path: string): OpWindowName {
  const s = expectString(value, path);
  if (s === 'freeze' || s === '0-20' || s === '20-40' || s === '40+') {
    return s;
  }
  throw new SchemaError(path, `expected op window (freeze|0-20|20-40|40+), got "${s}"`);
}

function validateAggression(value: unknown, path: string): AggressionKind {
  const s = expectString(value, path);
  if (s === 'aggressive_forward' || s === 'passive_deep') {
    return s;
  }
  throw new SchemaError(path, `expected aggression (aggressive_forward|passive_deep), got "${s}"`);
}

function validateWeaponBuyRate(value: unknown, path: string): WeaponBuyRate {
  const rec = expectRecord(value, path);
  return {
    round_type: validateRoundType(rec['round_type'], `${path}.round_type`),
    n_rounds: expectNumber(rec['n_rounds'], `${path}.n_rounds`),
    n_matches: expectNumber(rec['n_matches'], `${path}.n_matches`),
    operator_rounds: expectNumber(rec['operator_rounds'], `${path}.operator_rounds`),
    operator_rate: expectNumber(rec['operator_rate'], `${path}.operator_rate`),
    odin_rounds: expectNumber(rec['odin_rounds'], `${path}.odin_rounds`),
    odin_rate: expectNumber(rec['odin_rate'], `${path}.odin_rate`),
    low_sample: expectBoolean(rec['low_sample'], `${path}.low_sample`),
  };
}

function validatePlayerWeaponBuyRate(value: unknown, path: string): PlayerWeaponBuyRate {
  const rec = expectRecord(value, path);
  return {
    player: expectString(rec['player'], `${path}.player`),
    agent: expectString(rec['agent'], `${path}.agent`),
    round_type: validateRoundType(rec['round_type'], `${path}.round_type`),
    n_rounds: expectNumber(rec['n_rounds'], `${path}.n_rounds`),
    operator_rounds: expectNumber(rec['operator_rounds'], `${path}.operator_rounds`),
    operator_rate: expectNumber(rec['operator_rate'], `${path}.operator_rate`),
    odin_rounds: expectNumber(rec['odin_rounds'], `${path}.odin_rounds`),
    odin_rate: expectNumber(rec['odin_rate'], `${path}.odin_rate`),
    low_sample: expectBoolean(rec['low_sample'], `${path}.low_sample`),
  };
}

function validateOpHolderStat(value: unknown, path: string): OpHolderStat {
  const rec = expectRecord(value, path);
  return {
    player: expectString(rec['player'], `${path}.player`),
    agent: expectString(rec['agent'], `${path}.agent`),
    n_stretches: expectNumber(rec['n_stretches'], `${path}.n_stretches`),
    n_rounds: expectNumber(rec['n_rounds'], `${path}.n_rounds`),
    n_matches: expectNumber(rec['n_matches'], `${path}.n_matches`),
  };
}

function validateOpWindowCluster(value: unknown, path: string): OpWindowCluster {
  const rec = expectRecord(value, path);
  return {
    cx: expectNumber(rec['cx'], `${path}.cx`),
    cy: expectNumber(rec['cy'], `${path}.cy`),
    callout: expectString(rec['callout'], `${path}.callout`),
    n_stretches: expectNumber(rec['n_stretches'], `${path}.n_stretches`),
    n_rounds: expectNumber(rec['n_rounds'], `${path}.n_rounds`),
    n_matches: expectNumber(rec['n_matches'], `${path}.n_matches`),
    share: expectNumber(rec['share'], `${path}.share`),
    mean_hold_s: expectNumber(rec['mean_hold_s'], `${path}.mean_hold_s`),
    op_kills: expectNumber(rec['op_kills'], `${path}.op_kills`),
    died_holding: expectNumber(rec['died_holding'], `${path}.died_holding`),
    aggression: validateAggression(rec['aggression'], `${path}.aggression`),
    top_holder: expectString(rec['top_holder'], `${path}.top_holder`),
    top_agent: expectString(rec['top_agent'], `${path}.top_agent`),
    low_sample: expectBoolean(rec['low_sample'], `${path}.low_sample`),
  };
}

function validateOpWindowStat(value: unknown, path: string): OpWindowStat {
  const rec = expectRecord(value, path);
  const clustersArr = expectArray(rec['clusters'], `${path}.clusters`);
  const calloutsArr = expectArray(rec['callouts'], `${path}.callouts`);
  return {
    window: validateOpWindowName(rec['window'], `${path}.window`),
    n_stretches: expectNumber(rec['n_stretches'], `${path}.n_stretches`),
    n_rounds: expectNumber(rec['n_rounds'], `${path}.n_rounds`),
    n_matches: expectNumber(rec['n_matches'], `${path}.n_matches`),
    mean_hold_s: expectNumber(rec['mean_hold_s'], `${path}.mean_hold_s`),
    op_kills: expectNumber(rec['op_kills'], `${path}.op_kills`),
    died_holding: expectNumber(rec['died_holding'], `${path}.died_holding`),
    aggressive_count: expectNumber(rec['aggressive_count'], `${path}.aggressive_count`),
    passive_count: expectNumber(rec['passive_count'], `${path}.passive_count`),
    low_sample: expectBoolean(rec['low_sample'], `${path}.low_sample`),
    clusters: clustersArr.map((item, idx) => validateOpWindowCluster(item, `${path}.clusters[${idx}]`)),
    callouts: calloutsArr.map((item, idx) => validateOpWindowCluster(item, `${path}.callouts[${idx}]`)),
  };
}

function validateOpHandoffStat(value: unknown, path: string): OpHandoffStat {
  const rec = expectRecord(value, path);
  return {
    from_player: expectString(rec['from_player'], `${path}.from_player`),
    to_player: expectString(rec['to_player'], `${path}.to_player`),
    n: expectNumber(rec['n'], `${path}.n`),
    n_rounds: expectNumber(rec['n_rounds'], `${path}.n_rounds`),
    n_matches: expectNumber(rec['n_matches'], `${path}.n_matches`),
  };
}

export function validateOpMapProfile(raw: unknown): OpMapProfile {
  const rec = expectRecord(raw, 'opProfile');
  const buyRatesArr = expectArray(rec['buy_rates'], 'opProfile.buy_rates');
  const playerBuyArr = expectArray(rec['player_buy_rates'], 'opProfile.player_buy_rates');
  const holdersArr = expectArray(rec['holders'], 'opProfile.holders');
  const windowsArr = expectArray(rec['windows'], 'opProfile.windows');
  const handoffsArr = expectArray(rec['handoffs'], 'opProfile.handoffs');

  return {
    team_id: expectString(rec['team_id'], 'opProfile.team_id'),
    team_name: expectString(rec['team_name'], 'opProfile.team_name'),
    map: expectString(rec['map'], 'opProfile.map'),
    width_bins: expectNumber(rec['width_bins'], 'opProfile.width_bins'),
    bounds: validateBounds(rec['bounds'], 'opProfile.bounds'),
    raw_stretches: expectNumber(rec['raw_stretches'], 'opProfile.raw_stretches'),
    merged_stretches: expectNumber(rec['merged_stretches'], 'opProfile.merged_stretches'),
    buy_rates: buyRatesArr.map((item, idx) => validateWeaponBuyRate(item, `opProfile.buy_rates[${idx}]`)),
    player_buy_rates: playerBuyArr.map((item, idx) =>
      validatePlayerWeaponBuyRate(item, `opProfile.player_buy_rates[${idx}]`),
    ),
    holders: holdersArr.map((item, idx) => validateOpHolderStat(item, `opProfile.holders[${idx}]`)),
    windows: windowsArr.map((item, idx) => validateOpWindowStat(item, `opProfile.windows[${idx}]`)),
    handoffs: handoffsArr.map((item, idx) => validateOpHandoffStat(item, `opProfile.handoffs[${idx}]`)),
  };
}

function validatePistolSideStat(value: unknown, path: string): PistolSideStat {
  const rec = expectRecord(value, path);
  return {
    side: validateSide(rec['side'], `${path}.side`),
    n_rounds: expectNumber(rec['n_rounds'], `${path}.n_rounds`),
    wins: expectNumber(rec['wins'], `${path}.wins`),
    win_rate: expectNumber(rec['win_rate'], `${path}.win_rate`),
    first_duel_wins: expectNumber(rec['first_duel_wins'], `${path}.first_duel_wins`),
    first_duel_total: expectNumber(rec['first_duel_total'], `${path}.first_duel_total`),
    first_duel_win_rate: expectNumber(rec['first_duel_win_rate'], `${path}.first_duel_win_rate`),
    first_duel_low_sample: expectBoolean(rec['first_duel_low_sample'], `${path}.first_duel_low_sample`),
    low_sample: expectBoolean(rec['low_sample'], `${path}.low_sample`),
  };
}

function validatePistolWeaponStat(value: unknown, path: string): PistolWeaponStat {
  const rec = expectRecord(value, path);
  return {
    weapon: expectString(rec['weapon'], `${path}.weapon`),
    kills: expectNumber(rec['kills'], `${path}.kills`),
    total_kills: expectNumber(rec['total_kills'], `${path}.total_kills`),
    share: expectNumber(rec['share'], `${path}.share`),
  };
}

function validatePistolMapProfile(value: unknown, path: string): PistolMapProfile {
  const rec = expectRecord(value, path);
  const bySideArr = expectArray(rec['by_side'], `${path}.by_side`);
  const topWeaponsArr = expectArray(rec['top_weapons'], `${path}.top_weapons`);
  return {
    map_name: expectString(rec['map_name'], `${path}.map_name`),
    total_pistol_rounds: expectNumber(rec['total_pistol_rounds'], `${path}.total_pistol_rounds`),
    n_matches: expectNumber(rec['n_matches'], `${path}.n_matches`),
    low_sample: expectBoolean(rec['low_sample'], `${path}.low_sample`),
    by_side: bySideArr.map((item, idx) => validatePistolSideStat(item, `${path}.by_side[${idx}]`)),
    top_weapons: topWeaponsArr.map((item, idx) =>
      validatePistolWeaponStat(item, `${path}.top_weapons[${idx}]`),
    ),
  };
}

export function validateTeamPistolProfile(raw: unknown): TeamPistolProfile {
  const rec = expectRecord(raw, 'pistol');
  const mapsRec = expectRecord(rec['maps'], 'pistol.maps');
  const maps: Record<string, PistolMapProfile> = {};
  for (const [k, v] of Object.entries(mapsRec)) {
    maps[k] = validatePistolMapProfile(v, `pistol.maps.${k}`);
  }
  return {
    team_id: expectString(rec['team_id'], 'pistol.team_id'),
    team_name: expectString(rec['team_name'], 'pistol.team_name'),
    maps,
  };
}

function validateCounterCardKind(value: unknown, path: string): CounterCardKind {
  const kind = expectString(value, path);
  if (kind === 'op_setup_window' || kind === 'trap_setup' || kind === 'pistol_pattern') {
    return kind;
  }
  throw new SchemaError(path, `unknown counter card kind "${kind}"`);
}

function expectCount(value: unknown, path: string): number {
  const n = expectNumber(value, path);
  if (!Number.isInteger(n) || n < 0) {
    throw new SchemaError(path, `expected non-negative integer, got ${n}`);
  }
  return n;
}

function validateCounterCard(value: unknown, path: string): CounterCard {
  const rec = expectRecord(value, path);
  const support = expectNumber(rec['support'], `${path}.support`);
  if (support < 0 || support > 1) {
    throw new SchemaError(`${path}.support`, `expected ratio in [0, 1], got ${support}`);
  }
  const numerator = expectCount(rec['numerator'], `${path}.numerator`);
  const denominator = expectCount(rec['denominator'], `${path}.denominator`);
  if (numerator > denominator) {
    throw new SchemaError(
      `${path}.numerator`,
      `numerator ${numerator} exceeds denominator ${denominator}`,
    );
  }
  return {
    id: expectString(rec['id'], `${path}.id`),
    kind: validateCounterCardKind(rec['kind'], `${path}.kind`),
    map: expectString(rec['map'], `${path}.map`),
    side: validateSide(rec['side'], `${path}.side`),
    title: expectString(rec['title'], `${path}.title`),
    text: expectString(rec['text'], `${path}.text`),
    support,
    numerator,
    denominator,
    n_matches: expectCount(rec['n_matches'], `${path}.n_matches`),
    patches: expectStringArray(rec['patches'], `${path}.patches`),
    callout: expectNullableString(rec['callout'], `${path}.callout`),
    low_sample: expectBoolean(rec['low_sample'], `${path}.low_sample`),
  };
}

export function validateTeamCounterPlan(raw: unknown): TeamCounterPlan {
  const rec = expectRecord(raw, 'counter');
  const cardsArr = expectArray(rec['cards'], 'counter.cards');
  return {
    team_id: expectString(rec['team_id'], 'counter.team_id'),
    team_name: expectString(rec['team_name'], 'counter.team_name'),
    min_support: expectNumber(rec['min_support'], 'counter.min_support'),
    min_rounds: expectCount(rec['min_rounds'], 'counter.min_rounds'),
    cards: cardsArr.map((item, idx) => validateCounterCard(item, `counter.cards[${idx}]`)),
  };
}

function validateReadableHabit(value: unknown, path: string): ReadableHabit {
  const rec = expectRecord(value, path);
  return {
    player: expectString(rec['player'], `${path}.player`),
    agent: expectString(rec['agent'], `${path}.agent`),
    ability: expectString(rec['ability'], `${path}.ability`),
    callout: expectString(rec['callout'], `${path}.callout`),
    cx: expectNumber(rec['cx'], `${path}.cx`),
    cy: expectNumber(rec['cy'], `${path}.cy`),
    n_rounds: expectNumber(rec['n_rounds'], `${path}.n_rounds`),
    denom_rounds: expectNumber(rec['denom_rounds'], `${path}.denom_rounds`),
    n_matches: expectNumber(rec['n_matches'], `${path}.n_matches`),
    share: expectNumber(rec['share'], `${path}.share`),
    low_sample: expectBoolean(rec['low_sample'], `${path}.low_sample`),
  };
}

function validateSelfScoutSide(value: unknown, path: string): SelfScoutSide {
  const rec = expectRecord(value, path);
  const habitsArr = expectArray(rec['top_readable_habits'], `${path}.top_readable_habits`);
  return {
    entropy_norm: expectNullableNumber(rec['entropy_norm'], `${path}.entropy_norm`),
    n_clusters: expectNumber(rec['n_clusters'], `${path}.n_clusters`),
    n_rounds: expectNumber(rec['n_rounds'], `${path}.n_rounds`),
    n_matches: expectNumber(rec['n_matches'], `${path}.n_matches`),
    low_sample: expectBoolean(rec['low_sample'], `${path}.low_sample`),
    top_readable_habits: habitsArr.map((item, idx) =>
      validateReadableHabit(item, `${path}.top_readable_habits[${idx}]`),
    ),
  };
}

export function validateTeamSelfScout(raw: unknown): TeamSelfScout {
  const rec = expectRecord(raw, 'selfscout');
  const mapsRec = expectRecord(rec['maps'], 'selfscout.maps');
  const maps: Record<string, Record<string, SelfScoutSide>> = {};
  for (const [mname, sidesVal] of Object.entries(mapsRec)) {
    const sidesRec = expectRecord(sidesVal, `selfscout.maps.${mname}`);
    const sidesOut: Record<string, SelfScoutSide> = {};
    for (const [sname, sdata] of Object.entries(sidesRec)) {
      sidesOut[sname] = validateSelfScoutSide(sdata, `selfscout.maps.${mname}.${sname}`);
    }
    maps[mname] = sidesOut;
  }
  return {
    team_id: expectString(rec['team_id'], 'selfscout.team_id'),
    team_name: expectString(rec['team_name'], 'selfscout.team_name'),
    seasons: expectStringArray(rec['seasons'], 'selfscout.seasons'),
    maps,
  };
}
