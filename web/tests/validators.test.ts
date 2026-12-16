import { describe, expect, it } from 'vitest';
import {
  SchemaError,
  validateManifest,
  validateMapDensity,
  validateTeamMapBundle,
} from '../src/data/validators';
import { SYNTHETIC_MANIFEST, SYNTHETIC_TEAM_MAP } from './fixtures/synthetic';

describe('runtime schema validators', () => {
  it('accepts valid synthetic manifest and team-map bundle', () => {
    expect(validateManifest(SYNTHETIC_MANIFEST).code_version).toBe('0.4.0');
    expect(validateTeamMapBundle(SYNTHETIC_TEAM_MAP).team_id).toBe('52324');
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
});
