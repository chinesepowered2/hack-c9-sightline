import { describe, expect, it } from 'vitest';
import { relativeLuminance, sampleColormap } from '../src/heatmap/colormaps';

describe('color-blind-safe colormaps', () => {
  it('viridis has strictly increasing relative luminance across samples', () => {
    const samples = [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0];
    let prev = -1;
    for (const t of samples) {
      const lum = relativeLuminance(sampleColormap('viridis', t));
      expect(lum).toBeGreaterThan(prev);
      prev = lum;
    }
  });

  it('cividis has strictly increasing relative luminance across samples', () => {
    const samples = [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0];
    let prev = -1;
    for (const t of samples) {
      const lum = relativeLuminance(sampleColormap('cividis', t));
      expect(lum).toBeGreaterThan(prev);
      prev = lum;
    }
  });

  it('clamps out-of-range inputs cleanly', () => {
    expect(sampleColormap('viridis', -5)).toEqual(sampleColormap('viridis', 0));
    expect(sampleColormap('cividis', 99)).toEqual(sampleColormap('cividis', 1));
    expect(sampleColormap('cividis', Number.NaN)).toEqual(sampleColormap('cividis', 0));
  });
});
