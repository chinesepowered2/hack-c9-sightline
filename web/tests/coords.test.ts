import { describe, expect, it } from 'vitest';
import {
  computeDrawRect,
  findCellAtCanvasPoint,
  mapToCanvas,
  xScale,
  yScale,
} from '../src/heatmap/coords';
import type { AggregatedCell } from '../src/data/aggregate';
import type { Bounds } from '../src/data/types';

const BIND_BOUNDS: Bounds = { min_x: 0, max_x: 16000, min_y: 0, max_y: 13350 };
const SQUARE_BOUNDS: Bounds = { min_x: -5000, max_x: 5000, min_y: -5000, max_y: 5000 };

describe('aspect-preserving draw rect', () => {
  it('letterboxes non-square bounds inside the available square', () => {
    const rect = computeDrawRect(640, 640, 20, BIND_BOUNDS);
    expect(rect.width).toBeCloseTo(600, 6);
    expect(rect.height).toBeCloseTo((600 * 13350) / 16000, 6);
    expect(rect.x).toBeCloseTo(20, 6);
    expect(rect.y).toBeCloseTo((640 - rect.height) / 2, 6);
    expect(rect.height).toBeLessThan(rect.width);
  });

  it('keeps square bounds square and centered', () => {
    const rect = computeDrawRect(640, 640, 20, SQUARE_BOUNDS);
    expect(rect.width).toBe(600);
    expect(rect.height).toBe(600);
    expect(rect.x).toBe(20);
    expect(rect.y).toBe(20);
  });

  it('maps a world circle to a screen circle (equal per-axis pixel scale)', () => {
    const rect = computeDrawRect(640, 640, 20, BIND_BOUNDS);
    expect(xScale(BIND_BOUNDS, rect)).toBeCloseTo(yScale(BIND_BOUNDS, rect), 10);

    const origin = mapToCanvas(8000, 6675, BIND_BOUNDS, rect);
    const east = mapToCanvas(8100, 6675, BIND_BOUNDS, rect);
    const north = mapToCanvas(8000, 6775, BIND_BOUNDS, rect);
    const dxPx = east.px - origin.px;
    const dyPx = origin.py - north.py;
    expect(dxPx).toBeGreaterThan(0);
    expect(dyPx).toBeGreaterThan(0);
    expect(dxPx).toBeCloseTo(dyPx, 8);
    expect(dxPx).toBeCloseTo(100 * xScale(BIND_BOUNDS, rect), 8);
    expect(dyPx).toBeCloseTo(100 * yScale(BIND_BOUNDS, rect), 8);
  });

  it('hit testing uses the same projection as drawing', () => {
    const rect = computeDrawRect(640, 640, 20, BIND_BOUNDS);
    const cell: AggregatedCell = {
      key: '8000.0,6675.0',
      cx: 8000,
      cy: 6675,
      weightSum: 3,
      n: 4,
      meanConfidence: 0.75,
    };
    const pos = mapToCanvas(cell.cx, cell.cy, BIND_BOUNDS, rect);
    const hit = findCellAtCanvasPoint(pos.px + 2, pos.py - 2, [cell], BIND_BOUNDS, 48, rect);
    expect(hit?.key).toBe(cell.key);

    const miss = findCellAtCanvasPoint(pos.px + 200, pos.py, [cell], BIND_BOUNDS, 48, rect);
    expect(miss).toBeNull();
  });
});