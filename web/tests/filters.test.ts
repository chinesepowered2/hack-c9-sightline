import { describe, expect, it } from 'vitest';
import {
  decodeFilters,
  encodeFilters,
  formatTeamLabel,
  getDefaultFilters,
  sortTeamsForSelector,
  type FilterState,
} from '../src/state/filters';
import { SYNTHETIC_MANIFEST } from './fixtures/synthetic';

describe('filter defaults and team ordering', () => {
  it('pins Cloud9 (2025) and Cloud9 GC first, then opponents alphabetically', () => {
    const ordered = sortTeamsForSelector(SYNTHETIC_MANIFEST.teams);
    expect(ordered.map((t) => t.team_id)).toEqual(['79', '3429', '100', '52324', '900']);
    expect(formatTeamLabel(ordered[0]!)).toBe('Cloud9 (2025 season)');
    expect(formatTeamLabel(ordered[1]!)).toBe('Cloud9 GC (2026 season)');
  });

  it('selects FlyQuest Red (52324) and its most-played map by default', () => {
    const defaults = getDefaultFilters(SYNTHETIC_MANIFEST);
    expect(defaults.teamId).toBe('52324');
    expect(defaults.map).toBe('haven');
    expect(defaults.side).toBe('defender');
    expect(defaults.layer).toBe('landing');
    expect(defaults.abilityGroups).toEqual(['sentinel']);
    expect(defaults.phase).toBe('all');
    expect(defaults.tMin).toBe(0);
    expect(defaults.tMax).toBe(100);
    expect(defaults.minSample).toBe(8);
    expect(defaults.includeLowSample).toBe(false);
  });
});

describe('URL filter codec', () => {
  it('omits defaults when encoding default state', () => {
    const defaults = getDefaultFilters(SYNTHETIC_MANIFEST);
    expect(encodeFilters(defaults, defaults)).toBe('');
    expect(decodeFilters('', defaults)).toEqual(defaults);
  });

  it('roundtrips complex state with arrays, optional fields, and empty ability groups', () => {
    const defaults = getDefaultFilters(SYNTHETIC_MANIFEST);
    const custom: FilterState = {
      teamId: '79',
      map: 'ascent',
      side: 'attacker',
      layer: 'cast',
      abilityGroups: ['flashes', 'recon'],
      abilities: ['recon-bolt', 'shock-bolt'],
      roundTypes: ['full', 'pistol'],
      phase: 'post',
      tMin: 20,
      tMax: 60,
      playerId: 'PlayerA',
      agent: 'sova',
      patch: '12.11',
      event: 'Split 2',
      year: '2026',
      opponent: '3429',
      minSample: 12,
      includeLowSample: true,
    };

    const encoded = encodeFilters(custom, defaults);
    expect(encoded).toContain('team=79');
    expect(encoded).toContain('groups=flashes%2Crecon');
    expect(encoded).toContain('rt=full%2Cpistol');

    const decoded = decodeFilters(`?${encoded}`, defaults);
    expect(decoded).toEqual(custom);

    const emptyGroups: FilterState = { ...defaults, abilityGroups: [] };
    const encodedEmpty = encodeFilters(emptyGroups, defaults);
    expect(encodedEmpty).toBe('groups=none');
    expect(decodeFilters(encodedEmpty, defaults).abilityGroups).toEqual([]);
  });

  it('normalizes swapped or out-of-range time bounds and invalid enum values', () => {
    const defaults = getDefaultFilters(SYNTHETIC_MANIFEST);
    const decoded = decodeFilters('?side=bogus&layer=nope&tMin=80&tMax=20&minSample=0', defaults);
    expect(decoded.side).toBe(defaults.side);
    expect(decoded.layer).toBe(defaults.layer);
    expect(decoded.tMin).toBe(20);
    expect(decoded.tMax).toBe(80);
    expect(decoded.minSample).toBe(defaults.minSample);
  });
});
