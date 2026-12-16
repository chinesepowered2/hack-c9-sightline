import { describe, expect, it } from 'vitest';
import {
  aggregateCube,
  filterFingerprints,
  formatFingerprintShare,
  type AggregationFilters,
} from '../src/data/aggregate';
import { SYNTHETIC_TEAM_MAP } from './fixtures/synthetic';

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
    expect(res.excludedLowSampleGroupCount).toBe(1);
    expect(res.lowSampleSummaries).toHaveLength(1);
    expect(res.lowSampleSummaries[0]?.ability).toBe('turret');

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
    expect(res.excludedLowSampleGroupCount).toBe(0);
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
