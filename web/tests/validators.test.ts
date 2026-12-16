import { describe, expect, it } from 'vitest';
import {
  SchemaError,
  validateManifest,
  validateMapDensity,
  validateOpMapProfile,
  validateTeamCounterPlan,
  validateTeamMapBundle,
  validateTeamPistolProfile,
  validateTeamSelfScout,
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

describe('validator range and integrity checks', () => {
  const VALIDATION_ROW_NULLS = {
    ability: 'slow-orb',
    family: 'orb',
    n_pairs: 12,
    median_error: null,
    p25_error: null,
    p75_error: null,
    fitted_v0: null,
    holdout_median_error: null,
  };

  it('distinguishes missing nullable keys from explicit null', () => {
    expect(validateManifest({
      ...SYNTHETIC_MANIFEST,
      validation: [VALIDATION_ROW_NULLS],
    }).validation).toHaveLength(1);
    const { median_error: omitted, ...rowMissing } = VALIDATION_ROW_NULLS;
    expect(omitted).toBeNull();
    expect(() =>
      validateManifest({ ...SYNTHETIC_MANIFEST, validation: [rowMissing] }),
    ).toThrowError(/median_error/);
  });

  it('rejects non-integer counts, negative counts and non-positive bins', () => {
    expect(() => validateManifest({
      ...SYNTHETIC_MANIFEST,
      min_sample_default: 2.5,
    })).toThrowError(SchemaError);
    expect(() => validateManifest({
      ...SYNTHETIC_MANIFEST,
      width_bins: 0,
    })).toThrowError(/positive integer/);
    expect(() =>
      validateManifest({
        ...SYNTHETIC_MANIFEST,
        counts: { ...SYNTHETIC_MANIFEST.counts, teams: -1 },
      }),
    ).toThrowError(SchemaError);
    expect(() =>
      validateTeamMapBundle({
        ...SYNTHETIC_TEAM_MAP,
        margins: { ...SYNTHETIC_TEAM_MAP.margins, total_rounds: 4.5 },
      }),
    ).toThrowError(/integer/);
  });

  it('rejects unordered bounds and out-of-byte-range density values', () => {
    const haven = SYNTHETIC_MANIFEST.maps['haven'];
    expect(haven).toBeDefined();
    if (haven !== undefined) {
      expect(() =>
        validateManifest({
          ...SYNTHETIC_MANIFEST,
          maps: {
            ...SYNTHETIC_MANIFEST.maps,
            haven: { ...haven, bounds: { min_x: 100, max_x: 0, min_y: 0, max_y: 100 } },
          },
        }),
      ).toThrowError(/ordered/);
    }
    const density = {
      map: 'haven',
      width: 4,
      height: 4,
      bounds: { min_x: 0, max_x: 100, min_y: 0, max_y: 100 },
      total_ticks: 10,
    };
    for (const bad of [256, -1, 1.5]) {
      const values = Array.from({ length: 16 }, () => 0);
      values[0] = bad;
      expect(() => validateMapDensity({ ...density, values })).toThrowError(/integer in \[0, 255]/);
    }
    expect(() => validateMapDensity({
      ...density,
      width: 0,
      values: [],
    })).toThrowError(/positive integer/);
  });

  it('enforces the time bucket allowlist including freeze and 90+', () => {
    const rebucketed = (bucket: string) => ({
      ...SYNTHETIC_TEAM_MAP,
      groups: SYNTHETIC_TEAM_MAP.groups.map((g) => ({ ...g, time_bucket: bucket })),
    });
    expect(validateTeamMapBundle(rebucketed('freeze')).groups.length).toBe(SYNTHETIC_TEAM_MAP.groups.length);
    expect(validateTeamMapBundle(rebucketed('90+')).groups.length).toBe(SYNTHETIC_TEAM_MAP.groups.length);
    expect(() => validateTeamMapBundle(rebucketed('made-up'))).toThrowError(/time bucket/);
    expect(() => validateTeamMapBundle(rebucketed('95+'))).toThrowError(/time bucket/);
  });

  it('rejects duplicate group ids, orphan cells and negative weights', () => {
    const g0 = SYNTHETIC_TEAM_MAP.groups[0];
    const c0 = SYNTHETIC_TEAM_MAP.cells[0];
    expect(g0).toBeDefined();
    expect(c0).toBeDefined();
    if (g0 === undefined || c0 === undefined) return;
    expect(() =>
      validateTeamMapBundle({ ...SYNTHETIC_TEAM_MAP, groups: [...SYNTHETIC_TEAM_MAP.groups, g0] }),
    ).toThrowError(/duplicate group_id/);
    expect(() =>
      validateTeamMapBundle({
        ...SYNTHETIC_TEAM_MAP,
        cells: [...SYNTHETIC_TEAM_MAP.cells, [999999, 1, 2, 1, 1]],
      }),
    ).toThrowError(/orphan cell/);
    expect(() =>
      validateTeamMapBundle({
        ...SYNTHETIC_TEAM_MAP,
        cells: [[c0[0], c0[1], c0[2], -1, c0[4]], ...SYNTHETIC_TEAM_MAP.cells.slice(1)],
      }),
    ).toThrowError(/non-negative/);
  });

  it('rejects ratios above 1 and numerators above their denominators', () => {
    const fp = SYNTHETIC_TEAM_MAP.fingerprints[0];
    expect(fp).toBeDefined();
    if (fp !== undefined) {
      expect(() =>
        validateTeamMapBundle({ ...SYNTHETIC_TEAM_MAP, fingerprints: [{ ...fp, share: 1.4 }] }),
      ).toThrowError(/ratio/);
      expect(() =>
        validateTeamMapBundle({
          ...SYNTHETIC_TEAM_MAP,
          fingerprints: [{ ...fp, n_rounds: fp.denom_rounds + 1, share: 1 }],
        }),
      ).toThrowError(/denom_rounds/);
    }
    const cov = SYNTHETIC_TEAM_MAP.fingerprint_coverage[0];
    if (cov !== undefined) {
      expect(() =>
        validateTeamMapBundle({
          ...SYNTHETIC_TEAM_MAP,
          fingerprint_coverage: [{ ...cov, clustered_casts: cov.total_casts + 1 }],
        }),
      ).toThrowError(/total_casts/);
    }

    const lotus = SYNTHETIC_PISTOL.maps.lotus;
    expect(() =>
      validateTeamPistolProfile({
        ...SYNTHETIC_PISTOL,
        maps: { lotus: { ...lotus, by_side: [{ ...SYNTHETIC_PISTOL_SIDE, wins: 13 }] } },
      }),
    ).toThrowError(/wins/);
    expect(() =>
      validateTeamPistolProfile({
        ...SYNTHETIC_PISTOL,
        maps: { lotus: { ...lotus, by_side: [{ ...SYNTHETIC_PISTOL_SIDE, first_duel_wins: 7 }] } },
      }),
    ).toThrowError(/first_duel_wins/);
    expect(() =>
      validateTeamPistolProfile({
        ...SYNTHETIC_PISTOL,
        maps: { lotus: { ...lotus, by_side: [{ ...SYNTHETIC_PISTOL_SIDE, win_rate: 1.5 }] } },
      }),
    ).toThrowError(/ratio/);
    expect(() =>
      validateTeamPistolProfile({
        ...SYNTHETIC_PISTOL,
        maps: {
          lotus: {
            ...lotus,
            top_weapons: [{ weapon: 'ghost', kills: 21, total_kills: 20, share: 1 }],
          },
        },
      }),
    ).toThrowError(/total_kills/);
    expect(() =>
      validateTeamCounterPlan({
        team_id: '52324',
        team_name: 'FlyQuest Red',
        min_support: 1.2,
        min_rounds: 10,
        cards: [],
      }),
    ).toThrowError(/ratio/);
  });

  it('rejects op profiles with merged stretches above raw or buys above rounds', () => {
    const OP_BASE = {
      team_id: '52324',
      team_name: 'FlyQuest Red',
      map: 'haven',
      width_bins: 48,
      bounds: { min_x: 0, max_x: 10000, min_y: 0, max_y: 10000 },
      raw_stretches: 10,
      merged_stretches: 8,
      buy_rates: [],
      player_buy_rates: [],
      holders: [],
      windows: [],
      handoffs: [],
    };
    expect(validateOpMapProfile(OP_BASE).merged_stretches).toBe(8);
    expect(() => validateOpMapProfile({
      ...OP_BASE,
      merged_stretches: 11,
    })).toThrowError(/raw_stretches/);
    const BUY = {
      round_type: 'full',
      n_rounds: 10,
      n_matches: 3,
      operator_rounds: 7,
      operator_rate: 0.7,
      odin_rounds: 1,
      odin_rate: 0.1,
      low_sample: false,
    };
    expect(() =>
      validateOpMapProfile({
        ...OP_BASE,
        buy_rates: [{ ...BUY, operator_rounds: 11, operator_rate: 1 }],
      }),
    ).toThrowError(/operator_rounds/);
    expect(() =>
      validateOpMapProfile({ ...OP_BASE, buy_rates: [{ ...BUY, operator_rate: 1.2 }] }),
    ).toThrowError(/ratio/);
  });

  it('requires explicit null entropy and rejects out-of-range entropy and habits', () => {
    const ssSide = {
      entropy_norm: 0.4,
      n_clusters: 3,
      n_rounds: 20,
      n_matches: 4,
      low_sample: false,
      top_readable_habits: [],
    };
    const SS = {
      team_id: '79',
      team_name: 'Cloud9',
      seasons: ['2025'],
      maps: { haven: { defender: ssSide } },
    };
    expect(validateTeamSelfScout(SS).maps['haven']?.['defender']?.entropy_norm).toBe(0.4);
    expect(
      validateTeamSelfScout({
        ...SS,
        maps: { haven: { defender: { ...ssSide, entropy_norm: null } } },
      })
        .maps['haven']?.['defender']?.entropy_norm,
    ).toBeNull();
    const { entropy_norm: droppedEntropy, ...sideMissingEntropy } = ssSide;
    expect(droppedEntropy).toBe(0.4);
    expect(() =>
      validateTeamSelfScout({ ...SS, maps: { haven: { defender: sideMissingEntropy } } }),
    ).toThrowError(/entropy_norm/);
    expect(() =>
      validateTeamSelfScout({
        ...SS,
        maps: { haven: { defender: { ...ssSide, entropy_norm: 1.5 } } },
      }),
    ).toThrowError(/ratio/);
    const habit = {
      player: 'a',
      agent: 'sova',
      ability: 'recon-bolt',
      callout: 'A Long',
      cx: 1,
      cy: 2,
      n_rounds: 30,
      denom_rounds: 20,
      n_matches: 4,
      share: 0.5,
      low_sample: false,
    };
    expect(() =>
      validateTeamSelfScout({
        ...SS,
        maps: { haven: { defender: { ...ssSide, top_readable_habits: [habit] } } },
      }),
    ).toThrowError(/denom_rounds/);
  });
});

