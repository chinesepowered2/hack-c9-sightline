import { describe, expect, it } from 'vitest';
import {
  aggregateCube,
  computeDenominator,
  filterFingerprints,
  formatDenominatorLabel,
  formatFingerprintShare,
  hasUnreflectedDenominatorFilters,
  resolveDenominator,
  timeBucketMatches,
  type AggregationFilters,
} from '../src/data/aggregate';
import { SYNTHETIC_TEAM_MAP, SYNTHETIC_TEAM_MAP_MICRO } from './fixtures/synthetic';

const BASE_FILTERS: AggregationFilters = {
  side: 'defender',
  layer: 'landing',
  abilityGroups: ['sentinel'],
  abilities: [],
  roundTypes: [],
  phase: 'all',
  tMin: 0,
  tMax: 100,
  minSample: 8,
  includeLowSample: false,
};

describe('cube aggregation and low-sample gating', () => {
  it('excludes low-sample groups from heat by default while surfacing them in summaries', () => {
    const res = aggregateCube(SYNTHETIC_TEAM_MAP, BASE_FILTERS);
    expect(res.matchingGroupCount).toBe(2);
    expect(res.includedGroupCount).toBe(1);
    expect(res.excludedLowSampleAbilityCount).toBe(1);
    expect(res.lowSampleSummaries).toHaveLength(1);
    expect(res.lowSampleSummaries[0]?.ability).toBe('turret');
    expect(res.chipAbility?.ability).toBe('alarmbot');
    expect(res.chipAbility?.nRounds).toBe(14);
    expect(res.chipAbility?.nMatches).toBe(2);
    expect(res.isLowSample).toBe(false);

    expect(res.cells).toHaveLength(1);
    expect(res.cells[0]?.n).toBe(12);
    expect(res.cells[0]?.weightSum).toBeCloseTo(9.6, 5);
    expect(res.cells[0]?.meanConfidence).toBeCloseTo(0.8, 5);
    expect(res.denomRounds).toBe(22);
    expect(res.nMatches).toBe(2);
    expect(res.patches).toEqual(['12.10', '12.11']);
  });

  it('includes low-sample groups when includeLowSample is true and sums overlapping bins', () => {
    const res = aggregateCube(SYNTHETIC_TEAM_MAP, {
      ...BASE_FILTERS,
      includeLowSample: true,
    });
    expect(res.includedGroupCount).toBe(2);
    expect(res.excludedLowSampleAbilityCount).toBe(0);
    expect(res.cells).toHaveLength(2);

    const shared = res.cells.find((c) => c.cx === 2500 && c.cy === 4000);
    expect(shared).toBeDefined();
    expect(shared?.n).toBe(17);
    expect(shared?.weightSum).toBeCloseTo(11.6, 5);

    const lowConf = res.cells.find((c) => c.cx === 6000 && c.cy === 7000);
    expect(lowConf).toBeDefined();
    expect(lowConf?.meanConfidence).toBeCloseTo(0.375, 5);
  });

  it('filters by layer, side, ability group, phase, and time window', () => {
    const castRes = aggregateCube(SYNTHETIC_TEAM_MAP, {
      ...BASE_FILTERS,
      layer: 'cast',
    });
    expect(castRes.cells).toHaveLength(1);
    expect(castRes.cells[0]?.cx).toBe(2400);
    expect(castRes.cells[0]?.meanConfidence).toBe(1);

    const atkRecon = aggregateCube(SYNTHETIC_TEAM_MAP, {
      ...BASE_FILTERS,
      side: 'attacker',
      abilityGroups: ['recon'],
      phase: 'post',
      tMin: 20,
      tMax: 40,
    });
    expect(atkRecon.cells).toHaveLength(1);
    expect(atkRecon.cells[0]?.cx).toBe(8000);
    expect(atkRecon.denomRounds).toBe(12);
    expect(atkRecon.cells[0]?.meanConfidence).toBeCloseTo(0.4, 5);
  });

  it('gates at ability-side level: tiny micro-groups of a strong ability stay in the heat', () => {
    const res = aggregateCube(SYNTHETIC_TEAM_MAP_MICRO, BASE_FILTERS);
    expect(res.matchingGroupCount).toBe(3);
    expect(res.includedGroupCount).toBe(2);
    expect(res.excludedLowSampleAbilityCount).toBe(1);
    expect(res.cells).toHaveLength(2);
    const micro = res.cells.find((c) => c.cx === 3000 && c.cy === 4500);
    expect(micro).toBeDefined();
    expect(micro?.n).toBe(3);
    expect(res.chipAbility?.ability).toBe('alarmbot');
    expect(res.chipAbility?.nRounds).toBe(14);
    expect(res.isLowSample).toBe(false);
  });

  it('flags an empty filtered result as low sample with no chip ability', () => {
    const res = aggregateCube(SYNTHETIC_TEAM_MAP, {
      ...BASE_FILTERS,
      abilities: ['nonexistent-ability'],
    });
    expect(res.matchingGroupCount).toBe(0);
    expect(res.includedGroupCount).toBe(0);
    expect(res.cells).toHaveLength(0);
    expect(res.chipAbility).toBeNull();
    expect(res.isLowSample).toBe(true);
    expect(res.nMatches).toBe(0);
  });
});

describe('fingerprint share math and filtering', () => {
  it('computes rounded share text and badges low-sample fingerprints without hiding them', () => {
    const fp0 = SYNTHETIC_TEAM_MAP.fingerprints[0]!;
    const formatted = formatFingerprintShare(fp0);
    expect(formatted.pct).toBe(64);
    expect(formatted.text).toBe('used in 14/22 defense rounds (64%)');

    const listed = filterFingerprints(SYNTHETIC_TEAM_MAP, {
      side: 'defender',
      abilityGroups: ['sentinel'],
      abilities: [],
      minSample: 8,
    });
    expect(listed).toHaveLength(2);
    expect(listed[0]?.isLowSample).toBe(false);
    expect(listed[1]?.isLowSample).toBe(true);
    expect(listed[1]?.shareText).toBe('used in 5/22 defense rounds (23%)');
  });
});

describe('time bucket window matching', () => {
  it('keeps freeze, matches 90+ as open-ended, and honors slider ranges', () => {
    expect(timeBucketMatches('freeze', 0, 100)).toBe(true);
    expect(timeBucketMatches('freeze', 10, 100)).toBe(false);
    expect(timeBucketMatches('90+', 0, 100)).toBe(true);
    expect(timeBucketMatches('90+', 0, 90)).toBe(false);
    expect(timeBucketMatches('90+', 95, 100)).toBe(true);
    expect(timeBucketMatches('90+', 95, 95)).toBe(true);
    expect(timeBucketMatches('90+', 80, 80)).toBe(false);
    expect(timeBucketMatches('0-10', 0, 20)).toBe(true);
    expect(timeBucketMatches('80-90', 85, 100)).toBe(true);
    expect(timeBucketMatches('80-90', 90, 100)).toBe(false);
    expect(timeBucketMatches('0-10', 10, 10)).toBe(false);
    expect(timeBucketMatches('10-20', 10, 10)).toBe(true);
    expect(timeBucketMatches('80-90', 90, 90)).toBe(false);
    expect(timeBucketMatches('90+', 90, 90)).toBe(true);
    expect(timeBucketMatches('made-up', 0, 100)).toBe(false);
    expect(timeBucketMatches('0-10x', 0, 100)).toBe(false);
    expect(timeBucketMatches('freeze', 0, 0)).toBe(true);
  });
});

describe('denominator resolution and honest labels', () => {
  const margins = SYNTHETIC_TEAM_MAP.margins;

  it('uses exact margins at the deepest matching key', () => {
    expect(resolveDenominator(margins, 'defender', 'all', [])).toEqual({
      rounds: 22,
      basis: 'defender rounds',
      notes: [],
    });
    expect(resolveDenominator(margins, 'defender', 'pre', [])).toEqual({
      rounds: 22,
      basis: 'pre-plant defender rounds',
      notes: [],
    });
    expect(resolveDenominator(margins, 'all', 'post', [])).toEqual({
      rounds: 22,
      basis: 'post-plant rounds',
      notes: [],
    });
    expect(resolveDenominator(margins, 'all', 'all', ['eco', 'half'])).toEqual({
      rounds: 20,
      basis: 'eco+half rounds',
      notes: [],
    });
    expect(resolveDenominator(margins, 'all', 'all', ['pistol', 'eco', 'half', 'full'])).toEqual({
      rounds: 44,
      basis: 'all rounds',
      notes: [],
    });
  });

  it('never invents a scaled estimate for side plus round-type cross-tabs', () => {
    const res = resolveDenominator(margins, 'defender', 'all', ['eco']);
    expect(res.rounds).toBe(22);
    expect(res.basis).toBe('defender rounds');
    expect(res.notes).toEqual(['round-type']);
    expect(computeDenominator(margins, 'defender', 'all', ['eco'])).toBe(22);

    const preEco = resolveDenominator(margins, 'defender', 'pre', ['eco']);
    expect(preEco.rounds).toBe(22);
    expect(preEco.notes).toEqual(['round-type']);
  });

  it('declares broadened bases when a margin key is missing', () => {
    const noPhase = { ...margins, by_side_phase: {} };
    const res = resolveDenominator(noPhase, 'defender', 'pre', []);
    expect(res.rounds).toBe(22);
    expect(res.basis).toBe('defender rounds');
    expect(res.notes).toEqual(['phase']);

    const noSide = { ...margins, by_side: {}, by_side_phase: {} };
    const total = resolveDenominator(noSide, 'defender', 'pre', []);
    expect(total.rounds).toBe(44);
    expect(total.basis).toBe('all rounds');
    expect(total.notes).toEqual([]);
  });

  it('labels name the basis and flag unreflected filters', () => {
    expect(
      formatDenominatorLabel({ basis: 'defender rounds', notes: ['round-type'] }, 'Haven', true),
    ).toBe('defender rounds on Haven (before round-type, player/time filters)');
    expect(formatDenominatorLabel({ basis: 'defender rounds', notes: [] }, 'Haven', false)).toBe(
      'defender rounds on Haven',
    );

    expect(hasUnreflectedDenominatorFilters(BASE_FILTERS)).toBe(false);
    expect(hasUnreflectedDenominatorFilters({ ...BASE_FILTERS, tMin: 20 })).toBe(true);
    expect(hasUnreflectedDenominatorFilters({ ...BASE_FILTERS, playerId: 'p1' })).toBe(true);
    expect(hasUnreflectedDenominatorFilters({ ...BASE_FILTERS, opponent: '100' })).toBe(true);

    const res = aggregateCube(SYNTHETIC_TEAM_MAP, BASE_FILTERS);
    expect(res.denomBasis).toBe('defender rounds');
    expect(res.denomNotes).toEqual([]);
  });
});
