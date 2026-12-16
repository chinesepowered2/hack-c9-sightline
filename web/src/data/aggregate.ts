import { getAbilityGroup } from './abilities';
import type {
  AbilityGroup,
  CubeGroup,
  CubeMargins,
  Fingerprint,
  LayerType,
  PhaseFilter,
  RoundType,
  SideFilter,
  TeamMapBundle,
} from './types';

export interface AggregationFilters {
  readonly side: SideFilter;
  readonly layer: LayerType;
  readonly abilityGroups: readonly AbilityGroup[];
  readonly abilities: readonly string[];
  readonly roundTypes: readonly RoundType[];
  readonly phase: PhaseFilter;
  readonly tMin: number;
  readonly tMax: number;
  readonly playerId?: string;
  readonly agent?: string;
  readonly patch?: string;
  readonly event?: string;
  readonly year?: string;
  readonly opponent?: string;
  readonly minSample: number;
  readonly includeLowSample: boolean;
}

export interface AggregatedCell {
  readonly key: string;
  readonly cx: number;
  readonly cy: number;
  readonly weightSum: number;
  readonly n: number;
  readonly meanConfidence: number;
}

export interface LowSampleSummary {
  readonly key: string;
  readonly player: string;
  readonly agent: string;
  readonly ability: string;
  readonly side: string;
  readonly nRounds: number;
  readonly nMatches: number;
}

export interface ChipAbility {
  readonly ability: string;
  readonly nRounds: number;
  readonly nMatches: number;
}

export interface AggregationResult {
  readonly cells: readonly AggregatedCell[];
  readonly maxWeight: number;
  readonly totalWeight: number;
  readonly totalCasts: number;
  readonly matchingGroupCount: number;
  readonly includedGroupCount: number;
  readonly excludedLowSampleAbilityCount: number;
  readonly lowSampleSummaries: readonly LowSampleSummary[];
  readonly chipAbility: ChipAbility | null;
  readonly denomRounds: number;
  readonly denomBasis: string;
  readonly denomNotes: readonly string[];
  readonly contributingRounds: number;
  readonly nMatches: number;
  readonly patches: readonly string[];
  readonly events: readonly string[];
  readonly firstDate: string;
  readonly lastDate: string;
  readonly isLowSample: boolean;
}

export const TIME_BUCKETS: readonly string[] = [
  'freeze',
  '0-10',
  '10-20',
  '20-30',
  '30-40',
  '40-50',
  '50-60',
  '60-70',
  '70-80',
  '80-90',
  '90+',
];

export function timeBucketMatches(bucket: string, tMin: number, tMax: number): boolean {
  if (bucket === 'freeze') {
    return tMin <= 0;
  }
  if (bucket === '90+') {
    if (tMin === tMax) {
      return tMin >= 90;
    }
    return tMax > 90;
  }
  if (!TIME_BUCKETS.includes(bucket)) {
    return false;
  }
  const [s, e] = bucket.split('-');
  const start = Number(s);
  const end = Number(e);
  if (tMin === tMax) {
    return start <= tMin && tMin < end;
  }
  return start < tMax && end > tMin;
}

function groupMatchesAbility(
  ability: string,
  abilityGroups: readonly AbilityGroup[],
  abilities: readonly string[],
): boolean {
  if (abilities.length > 0) {
    return abilities.includes(ability);
  }
  if (abilityGroups.length === 0) {
    return false;
  }
  return abilityGroups.includes(getAbilityGroup(ability));
}

function groupMatchesFilters(group: CubeGroup, filters: AggregationFilters): boolean {
  if (group.layer !== filters.layer) return false;
  if (filters.side !== 'all' && group.side !== filters.side) return false;
  if (!groupMatchesAbility(group.ability, filters.abilityGroups, filters.abilities)) return false;
  if (filters.roundTypes.length > 0 && !filters.roundTypes.includes(group.round_type)) return false;
  if (filters.phase !== 'all' && group.phase !== filters.phase) return false;
  if (!timeBucketMatches(group.time_bucket, filters.tMin, filters.tMax)) return false;
  if (filters.playerId && group.player !== filters.playerId) return false;
  if (filters.agent && group.agent !== filters.agent) return false;
  if (filters.year && group.year !== filters.year) return false;
  if (filters.opponent && group.opponent_team_id !== filters.opponent) return false;
  if (filters.patch) {
    const hasPatch = group.patch === filters.patch || group.patches.includes(filters.patch);
    if (!hasPatch) return false;
  }
  if (filters.event) {
    const hasEvent = group.event === filters.event || group.events.includes(filters.event);
    if (!hasEvent) return false;
  }
  return true;
}

export interface DenominatorResolution {
  readonly rounds: number;
  readonly basis: string;
  readonly notes: readonly string[];
}

const CANONICAL_ROUND_TYPES: readonly RoundType[] = ['pistol', 'eco', 'half', 'full'];

function phaseWord(phase: PhaseFilter): string {
  return phase === 'pre' ? 'pre-plant' : 'post-plant';
}

export function resolveDenominator(
  margins: CubeMargins,
  side: SideFilter,
  phase: PhaseFilter,
  roundTypes: readonly RoundType[],
): DenominatorResolution {
  const notes: string[] = [];
  let rounds = margins.total_rounds;
  let basis = 'all rounds';

  if (side !== 'all' && phase !== 'all') {
    const exact = margins.by_side_phase[`${side}:${phase}`];
    if (exact !== undefined) {
      rounds = exact;
      basis = `${phaseWord(phase)} ${side} rounds`;
    } else {
      const sideOnly = margins.by_side[side];
      if (sideOnly !== undefined) {
        rounds = sideOnly;
        basis = `${side} rounds`;
        notes.push('phase');
      }
    }
  } else if (side !== 'all') {
    const sideOnly = margins.by_side[side];
    if (sideOnly !== undefined) {
      rounds = sideOnly;
      basis = `${side} rounds`;
    }
  } else if (phase !== 'all') {
    const atk = margins.by_side_phase[`attacker:${phase}`];
    const def = margins.by_side_phase[`defender:${phase}`];
    if (atk !== undefined && def !== undefined) {
      rounds = atk + def;
      basis = `${phaseWord(phase)} rounds`;
    }
  }

  const activeRoundTypes = CANONICAL_ROUND_TYPES.filter((rt) => roundTypes.includes(rt));
  if (activeRoundTypes.length > 0 && activeRoundTypes.length < 4) {
    if (side === 'all' && phase === 'all') {
      let sum = 0;
      let complete = true;
      for (const rt of activeRoundTypes) {
        const v = margins.by_round_type[rt];
        if (v === undefined) {
          complete = false;
          break;
        }
        sum += v;
      }
      if (complete) {
        return { rounds: sum, basis: `${activeRoundTypes.join('+')} rounds`, notes };
      }
      notes.push('round-type');
    } else {
      notes.push('round-type');
    }
  }

  return { rounds, basis, notes };
}

export function computeDenominator(
  margins: CubeMargins,
  side: SideFilter,
  phase: PhaseFilter,
  roundTypes: readonly RoundType[],
): number {
  return resolveDenominator(margins, side, phase, roundTypes).rounds;
}

export function hasUnreflectedDenominatorFilters(
  filters: Pick<
    AggregationFilters,
    'tMin' | 'tMax' | 'playerId' | 'agent' | 'patch' | 'event' | 'year' | 'opponent'
  >,
): boolean {
  return (
    Boolean(
      filters.playerId ||
        filters.agent ||
        filters.patch ||
        filters.event ||
        filters.year ||
        filters.opponent,
    ) ||
    filters.tMin > 0 ||
    filters.tMax < 100
  );
}

export function formatDenominatorLabel(
  resolution: Pick<DenominatorResolution, 'basis' | 'notes'>,
  mapName: string,
  beforePlayerTime: boolean,
): string {
  const notes = beforePlayerTime ? [...resolution.notes, 'player/time'] : resolution.notes;
  const suffix = notes.length > 0 ? ` (before ${notes.join(', ')} filters)` : '';
  return `${resolution.basis} on ${mapName}${suffix}`;
}

export function aggregateCube(bundle: TeamMapBundle, filters: AggregationFilters): AggregationResult {
  const includedGroupIds = new Set<number>();
  const lowSampleMap = new Map<string, LowSampleSummary>();
  const gatedAbilities = new Set<string>();
  const includedAbilities = new Map<string, ChipAbility>();
  const patchSet = new Set<string>();
  const eventSet = new Set<string>();

  let matchingGroupCount = 0;
  let includedGroupCount = 0;
  let contributingRounds = 0;
  let maxMatches = 0;
  let firstDate = '';
  let lastDate = '';

  for (const group of bundle.groups) {
    if (!groupMatchesFilters(group, filters)) {
      continue;
    }
    matchingGroupCount += 1;

    const abilityKey = `${group.ability}|${group.side}|${group.layer}`;
    const margin = bundle.ability_margins[abilityKey];
    const abilityRounds = margin !== undefined ? margin.n_rounds : group.n_rounds;
    const abilityMatches = margin !== undefined ? margin.n_matches : group.n_matches;
    const abilityLowSample = abilityRounds < filters.minSample;

    if (abilityLowSample) {
      const lsKey = `${group.side}|${group.ability}`;
      const existing = lowSampleMap.get(lsKey);
      if (existing === undefined || abilityRounds > existing.nRounds) {
        lowSampleMap.set(lsKey, {
          key: lsKey,
          player: '',
          agent: '',
          ability: group.ability,
          side: group.side,
          nRounds: Math.max(existing?.nRounds ?? 0, abilityRounds),
          nMatches: Math.max(existing?.nMatches ?? 0, abilityMatches),
        });
      }
      if (!filters.includeLowSample) {
        gatedAbilities.add(lsKey);
        continue;
      }
    }

    const prevChip = includedAbilities.get(group.ability);
    if (prevChip === undefined || abilityRounds > prevChip.nRounds) {
      includedAbilities.set(group.ability, {
        ability: group.ability,
        nRounds: abilityRounds,
        nMatches: abilityMatches,
      });
    }

    includedGroupIds.add(group.group_id);
    includedGroupCount += 1;
    if (group.n_rounds > contributingRounds) {
      contributingRounds = group.n_rounds;
    }
    if (group.n_matches > maxMatches) {
      maxMatches = group.n_matches;
    }
    for (const p of group.patches) {
      if (p) patchSet.add(p);
    }
    if (group.patch) patchSet.add(group.patch);
    for (const ev of group.events) {
      if (ev) eventSet.add(ev);
    }
    if (group.event) eventSet.add(group.event);
    if (group.first_date && (!firstDate || group.first_date < firstDate)) {
      firstDate = group.first_date;
    }
    if (group.last_date && (!lastDate || group.last_date > lastDate)) {
      lastDate = group.last_date;
    }
  }

  const cellMap = new Map<string, { cx: number; cy: number; weightSum: number; n: number }>();
  for (const cell of bundle.cells) {
    const [gid, cx, cy, weightSum, n] = cell;
    if (!includedGroupIds.has(gid)) {
      continue;
    }
    const key = `${cx.toFixed(1)},${cy.toFixed(1)}`;
    const acc = cellMap.get(key);
    if (acc === undefined) {
      cellMap.set(key, { cx, cy, weightSum, n });
    } else {
      acc.weightSum += weightSum;
      acc.n += n;
    }
  }

  const cells: AggregatedCell[] = [];
  let maxWeight = 0;
  let totalWeight = 0;
  let totalCasts = 0;

  for (const [key, acc] of cellMap.entries()) {
    const meanConfidence = acc.n > 0 ? Math.min(1, acc.weightSum / acc.n) : 0;
    cells.push({
      key,
      cx: acc.cx,
      cy: acc.cy,
      weightSum: acc.weightSum,
      n: acc.n,
      meanConfidence,
    });
    if (acc.weightSum > maxWeight) {
      maxWeight = acc.weightSum;
    }
    totalWeight += acc.weightSum;
    totalCasts += acc.n;
  }

  cells.sort((a, b) => b.weightSum - a.weightSum || a.key.localeCompare(b.key));

  const denom = resolveDenominator(bundle.margins, filters.side, filters.phase, filters.roundTypes);
  const nMatches = includedGroupCount > 0 ? Math.min(bundle.margins.total_matches, maxMatches) : 0;
  const patches = Array.from(patchSet).sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));
  const events = Array.from(eventSet).sort();
  const lowSampleSummaries = Array.from(lowSampleMap.values()).sort(
    (a, b) => b.nRounds - a.nRounds || a.ability.localeCompare(b.ability),
  );

  let chipAbility: ChipAbility | null = null;
  for (const chip of includedAbilities.values()) {
    if (
      chipAbility === null ||
      chip.nRounds > chipAbility.nRounds ||
      (chip.nRounds === chipAbility.nRounds && chip.ability < chipAbility.ability)
    ) {
      chipAbility = chip;
    }
  }

  const effectiveSample = chipAbility !== null ? chipAbility.nRounds : 0;
  const isLowSample = effectiveSample < filters.minSample;

  return {
    cells,
    maxWeight,
    totalWeight,
    totalCasts,
    matchingGroupCount,
    includedGroupCount,
    excludedLowSampleAbilityCount: gatedAbilities.size,
    lowSampleSummaries,
    chipAbility,
    denomRounds: denom.rounds,
    denomBasis: denom.basis,
    denomNotes: denom.notes,
    contributingRounds,
    nMatches,
    patches,
    events,
    firstDate,
    lastDate,
    isLowSample,
  };
}

export interface FilteredFingerprint {
  readonly fingerprint: Fingerprint;
  readonly pct: number;
  readonly isLowSample: boolean;
  readonly shareText: string;
}

export function formatFingerprintShare(fp: Fingerprint): { pct: number; text: string } {
  const ratio = fp.denom_rounds > 0 ? fp.n_rounds / fp.denom_rounds : fp.share;
  const pct = Math.round(ratio * 100);
  const sideWord = fp.side === 'defender' ? 'defense' : 'attack';
  return {
    pct,
    text: `used in ${fp.n_rounds}/${fp.denom_rounds} ${sideWord} rounds (${pct}%)`,
  };
}

export function filterFingerprints(
  bundle: TeamMapBundle,
  filters: Pick<
    AggregationFilters,
    'side' | 'abilityGroups' | 'abilities' | 'playerId' | 'agent' | 'minSample'
  >,
): readonly FilteredFingerprint[] {
  const out: FilteredFingerprint[] = [];
  for (const fp of bundle.fingerprints) {
    if (filters.side !== 'all' && fp.side !== filters.side) continue;
    if (!groupMatchesAbility(fp.ability, filters.abilityGroups, filters.abilities)) continue;
    if (filters.playerId && fp.player !== filters.playerId) continue;
    if (filters.agent && fp.agent !== filters.agent) continue;

    const { pct, text } = formatFingerprintShare(fp);
    const isLowSample = fp.n_rounds < filters.minSample || fp.denom_rounds < filters.minSample;
    out.push({
      fingerprint: fp,
      pct,
      isLowSample,
      shareText: text,
    });
  }

  out.sort(
    (a, b) =>
      b.pct - a.pct ||
      b.fingerprint.n_rounds - a.fingerprint.n_rounds ||
      a.fingerprint.ability.localeCompare(b.fingerprint.ability),
  );
  return out;
}

export interface BundleFacetOptions {
  readonly abilities: readonly string[];
  readonly abilityGroupCounts: Readonly<Record<AbilityGroup, number>>;
  readonly players: readonly string[];
  readonly agents: readonly string[];
  readonly patches: readonly string[];
  readonly events: readonly string[];
  readonly years: readonly string[];
  readonly opponents: readonly string[];
}

export function extractBundleFacets(bundle: TeamMapBundle): BundleFacetOptions {
  const abilitySet = new Set<string>();
  const playerSet = new Set<string>();
  const agentSet = new Set<string>();
  const patchSet = new Set<string>();
  const eventSet = new Set<string>();
  const yearSet = new Set<string>();
  const opponentSet = new Set<string>();

  const groupAbilitySets: Record<AbilityGroup, Set<string>> = {
    sentinel: new Set(),
    recon: new Set(),
    smokes: new Set(),
    stalls: new Set(),
    flashes: new Set(),
    other: new Set(),
  };

  for (const g of bundle.groups) {
    abilitySet.add(g.ability);
    groupAbilitySets[getAbilityGroup(g.ability)].add(g.ability);
    if (g.player) playerSet.add(g.player);
    if (g.agent) agentSet.add(g.agent);
    if (g.year) yearSet.add(g.year);
    if (g.opponent_team_id) opponentSet.add(g.opponent_team_id);
    if (g.patch) patchSet.add(g.patch);
    for (const p of g.patches) {
      if (p) patchSet.add(p);
    }
    if (g.event) eventSet.add(g.event);
    for (const ev of g.events) {
      if (ev) eventSet.add(ev);
    }
  }

  return {
    abilities: Array.from(abilitySet).sort(),
    abilityGroupCounts: {
      sentinel: groupAbilitySets.sentinel.size,
      recon: groupAbilitySets.recon.size,
      smokes: groupAbilitySets.smokes.size,
      stalls: groupAbilitySets.stalls.size,
      flashes: groupAbilitySets.flashes.size,
      other: groupAbilitySets.other.size,
    },
    players: Array.from(playerSet).sort(),
    agents: Array.from(agentSet).sort(),
    patches: Array.from(patchSet).sort((a, b) => a.localeCompare(b, undefined, { numeric: true })),
    events: Array.from(eventSet).sort(),
    years: Array.from(yearSet).sort(),
    opponents: Array.from(opponentSet).sort(),
  };
}
