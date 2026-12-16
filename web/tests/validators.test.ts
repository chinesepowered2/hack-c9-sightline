import { describe, expect, it } from 'vitest';
import {
  SchemaError,
  validateManifest,
  validateMapDensity,
  validateTeamMapBundle,
  validateTeamPistolProfile,
} from '../src/data/validators';
import { SYNTHETIC_MANIFEST, SYNTHETIC_TEAM_MAP } from './fixtures/synthetic';

const SYNTHETIC_PISTOL_SIDE = {
  side: 'defender',
  n_rounds: 12,
  wins: 7,
  win_rate: 0.583,
  first_duel_wins: 4,
  first_duel_total: 6,
  first_duel_win_rate: 0.667,
  first_duel_low_sample: true,
  low_sample: false,
};

const SYNTHETIC_PISTOL = {
  team_id: '52324',
  team_name: 'FlyQuest Red',
  maps: {
    lotus: {
      map_name: 'lotus',
      total_pistol_rounds: 12,
      n_matches: 3,
      low_sample: false,
      by_side: [SYNTHETIC_PISTOL_SIDE],
      top_weapons: [{ weapon: 'ghost', kills: 9, total_kills: 20, share: 0.45 }],
    },
  },
};

describe('runtime schema validators', () => {
  it('accepts valid synthetic manifest and team-map bundle', () => {
    const manifest = validateManifest(SYNTHETIC_MANIFEST);
    expect(manifest.code_version).toBe('0.4.0');
    expect(manifest.demo?.opponent_team_id).toBe('52324');
    expect(manifest.demo?.basis).toContain('Cloud9 GC');
    expect(manifest.teams[0]?.map_rounds['ascent']).toBe(40);
    expect(validateTeamMapBundle(SYNTHETIC_TEAM_MAP).team_id).toBe('52324');
  });

  it('accepts a null demo and rejects teams without map_rounds', () => {
    expect(validateManifest({ ...SYNTHETIC_MANIFEST, demo: null }).demo).toBeNull();
    const brokenTeam = {
      team_id: '900',
      name: 'Zeta Alpha',
      seasons: ['2026'],
      n_matches: 4,
      n_rounds: 90,
      maps: ['ascent'],
    };
    expect(() =>
      validateManifest({ ...SYNTHETIC_MANIFEST, teams: [brokenTeam] }),
    ).toThrowError(/map_rounds/);
    expect(() =>
      validateManifest({ ...SYNTHETIC_MANIFEST, demo: { opponent_team_id: 42 } }),
    ).toThrowError(/manifest\.demo/);
  });

  it('rejects malformed manifest with descriptive SchemaError instead of crashing', () => {
    expect(() => validateManifest(null)).toThrowError(SchemaError);
    expect(() => validateManifest({ ...SYNTHETIC_MANIFEST, teams: 'not-an-array' })).toThrowError(
      /manifest\.teams/,
    );
    expect(() =>
      validateManifest({
        ...SYNTHETIC_MANIFEST,
        counts: { ...SYNTHETIC_MANIFEST.counts, teams: 'five' },
      }),
    ).toThrowError(/manifest\.counts\.teams/);
  });

  it('rejects density raster when values length mismatches width*height', () => {
    expect(() =>
      validateMapDensity({
        map: 'haven',
        width: 4,
        height: 4,
        bounds: { min_x: 0, max_x: 100, min_y: 0, max_y: 100 },
        total_ticks: 10,
        values: [0, 1, 2],
      }),
    ).toThrowError(/expected 16 values/);
  });

  it('rejects malformed team-map cells and invalid layer enum', () => {
    expect(() =>
      validateTeamMapBundle({
        ...SYNTHETIC_TEAM_MAP,
        cells: [[1, 100, 200]],
      }),
    ).toThrowError(/expected 5-tuple/);

    expect(() =>
      validateTeamMapBundle({
        ...SYNTHETIC_TEAM_MAP,
        groups: [{ ...SYNTHETIC_TEAM_MAP.groups[0], layer: 'unknown' }],
      }),
    ).toThrowError(/expected 'cast' or 'landing'/);
  });

  it('requires the first-duel low-sample badge field on pistol sides', () => {
    const profile = validateTeamPistolProfile(SYNTHETIC_PISTOL);
    expect(profile.maps['lotus']?.by_side[0]?.first_duel_low_sample).toBe(true);

    const { first_duel_low_sample: omitted, ...sideWithoutBadge } = SYNTHETIC_PISTOL_SIDE;
    expect(omitted).toBe(true);
    expect(() =>
      validateTeamPistolProfile({
        ...SYNTHETIC_PISTOL,
        maps: {
          lotus: { ...SYNTHETIC_PISTOL.maps.lotus, by_side: [sideWithoutBadge] },
        },
      }),
    ).toThrowError(/first_duel_low_sample/);
  });
});
