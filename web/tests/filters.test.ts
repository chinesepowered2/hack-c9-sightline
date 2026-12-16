import { describe, expect, it } from 'vitest';
import {
  decodeFilters,
  encodeFilters,
  formatTeamLabel,
  getDefaultFilters,
  pickMostPlayedMap,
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

  it('takes the demo opponent from manifest.demo and falls back only when absent', () => {
    const overridden = getDefaultFilters({
      ...SYNTHETIC_MANIFEST,
      demo: { opponent_team_id: '100', basis: 'test pick' },
    });
    expect(overridden.teamId).toBe('100');
    expect(overridden.map).toBe('pearl');

    const absent = getDefaultFilters({ ...SYNTHETIC_MANIFEST, demo: null });
    expect(absent.teamId).toBe('52324');
  });

  it('picks the most-played map from the team map_rounds, not corpus-wide counts', () => {
    const havenEntry = SYNTHETIC_MANIFEST.maps['haven'];
    const ascentEntry = SYNTHETIC_MANIFEST.maps['ascent'];
    expect(havenEntry).toBeDefined();
    expect(ascentEntry).toBeDefined();
    if (havenEntry === undefined || ascentEntry === undefined) return;
    const corpusSkewed = {
      ...SYNTHETIC_MANIFEST,
      maps: {
        ...SYNTHETIC_MANIFEST.maps,
        ascent: { ...ascentEntry, n_rounds: 10000 },
        haven: { ...havenEntry, n_rounds: 5 },
      },
    };
    const team = {
      team_id: 'x',
      name: 'Test Team',
      seasons: ['2026'],
      n_matches: 4,
      n_rounds: 100,
      maps: ['ascent', 'haven'],
      map_rounds: { ascent: 10, haven: 90 },
    };
    expect(pickMostPlayedMap(team, corpusSkewed)).toBe('haven');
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

describe('URL hardening', () => {
  it('encodes cleared abilities and round types as explicit none', () => {
    const base: FilterState = {
      ...getDefaultFilters(SYNTHETIC_MANIFEST),
      abilities: ['recon-bolt'],
      roundTypes: ['full'],
    };
    const cleared: FilterState = { ...base, abilities: [], roundTypes: [] };
    const encoded = encodeFilters(cleared, base);
    expect(encoded).toContain('abilities=none');
    expect(encoded).toContain('rt=none');
    const decoded = decodeFilters(encoded, base, SYNTHETIC_MANIFEST);
    expect(decoded.abilities).toEqual([]);
    expect(decoded.roundTypes).toEqual([]);
  });

  it('falls back to defaults when any list token is invalid', () => {
    const defaults = getDefaultFilters(SYNTHETIC_MANIFEST);
    const decoded = decodeFilters(
      '?groups=sentinel,bogus&rt=full,nope&abilities=recon-bolt,..%2Fetc',
      defaults,
      SYNTHETIC_MANIFEST,
    );
    expect(decoded.abilityGroups).toEqual(defaults.abilityGroups);
    expect(decoded.roundTypes).toEqual(defaults.roundTypes);
    expect(decoded.abilities).toEqual(defaults.abilities);
  });

  it('rejects unknown and traversal team/map values with safe fallback', () => {
    const defaults = getDefaultFilters(SYNTHETIC_MANIFEST);
    const unknown = decodeFilters('?team=999999&map=not-a-map', defaults, SYNTHETIC_MANIFEST);
    expect(unknown.teamId).toBe(defaults.teamId);
    expect(unknown.map).toBe(defaults.map);

    const traversal = `?team=${encodeURIComponent('../../etc')}&map=${encodeURIComponent('../secret')}`;
    const withManifest = decodeFilters(traversal, defaults, SYNTHETIC_MANIFEST);
    expect(withManifest.teamId).toBe(defaults.teamId);
    expect(withManifest.map).toBe(defaults.map);
    const withoutManifest = decodeFilters(traversal, defaults);
    expect(withoutManifest.teamId).toBe(defaults.teamId);
    expect(withoutManifest.map).toBe(defaults.map);
  });

  it('repairs a team-map combination the team never plays', () => {
    const defaults = getDefaultFilters(SYNTHETIC_MANIFEST);
    const mismatch = decodeFilters('?team=100&map=haven', defaults, SYNTHETIC_MANIFEST);
    expect(mismatch.teamId).toBe('100');
    expect(mismatch.map).toBe('pearl');
    const teamOnly = decodeFilters('?team=100', defaults, SYNTHETIC_MANIFEST);
    expect(teamOnly.map).toBe('pearl');
  });

  it('accepts apostrophe ability tokens and round-trips cleared groups', () => {
    const defaults = getDefaultFilters(SYNTHETIC_MANIFEST);
    const decoded = decodeFilters(
      `?abilities=${encodeURIComponent("hunter's-fury,viper's-pit")}`,
      defaults,
      SYNTHETIC_MANIFEST,
    );
    expect(decoded.abilities).toEqual(["hunter's-fury", "viper's-pit"]);

    const cleared: FilterState = { ...defaults, abilityGroups: [] };
    const decodedCleared = decodeFilters(encodeFilters(cleared, defaults), defaults, SYNTHETIC_MANIFEST);
    expect(decodedCleared.abilityGroups).toEqual([]);
  });
});

