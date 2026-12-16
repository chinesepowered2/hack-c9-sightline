import type { AggregatedCell } from '../data/aggregate';
import type { Bounds } from '../data/types';

export interface DrawRect {
  readonly x: number;
  readonly y: number;
  readonly width: number;
  readonly height: number;
}

export function computeDrawRect(
  width: number,
  height: number,
  padding = 20,
  bounds?: Bounds,
): DrawRect {
  const availW = Math.max(1, width - padding * 2);
  const availH = Math.max(1, height - padding * 2);
  if (bounds === undefined) {
    const size = Math.min(availW, availH);
    return {
      x: (width - size) / 2,
      y: (height - size) / 2,
      width: size,
      height: size,
    };
  }
  const spanX = Math.max(1, bounds.max_x - bounds.min_x);
  const spanY = Math.max(1, bounds.max_y - bounds.min_y);
  const scale = Math.min(availW / spanX, availH / spanY);
  const drawW = spanX * scale;
  const drawH = spanY * scale;
  return {
    x: (width - drawW) / 2,
    y: (height - drawH) / 2,
    width: drawW,
    height: drawH,
  };
}

export function xScale(bounds: Bounds, rect: DrawRect): number {
  return rect.width / Math.max(1, bounds.max_x - bounds.min_x);
}

export function yScale(bounds: Bounds, rect: DrawRect): number {
  return rect.height / Math.max(1, bounds.max_y - bounds.min_y);
}

export function mapToCanvas(
  cx: number,
  cy: number,
  bounds: Bounds,
  rect: DrawRect,
): { readonly px: number; readonly py: number } {
  const spanX = Math.max(1, bounds.max_x - bounds.min_x);
  const spanY = Math.max(1, bounds.max_y - bounds.min_y);
  const nx = (cx - bounds.min_x) / spanX;
  const ny = (cy - bounds.min_y) / spanY;
  return {
    px: rect.x + nx * rect.width,
    py: rect.y + (1 - ny) * rect.height,
  };
}

export function findCellAtCanvasPoint(
  px: number,
  py: number,
  cells: readonly AggregatedCell[],
  bounds: Bounds,
  widthBins: number,
  rect: DrawRect,
): AggregatedCell | null {
  if (cells.length === 0 || widthBins <= 0) return null;
  const cellPx = rect.width / widthBins;
  const hitRadius = Math.max(cellPx * 0.75, 8);
  let best: AggregatedCell | null = null;
  let bestDistSq = hitRadius * hitRadius;

  for (const cell of cells) {
    const pos = mapToCanvas(cell.cx, cell.cy, bounds, rect);
    const dx = pos.px - px;
    const dy = pos.py - py;
    const dSq = dx * dx + dy * dy;
    if (dSq <= bestDistSq) {
      bestDistSq = dSq;
      best = cell;
    }
  }
  return best;
}

export function findNeighborCell(
  current: AggregatedCell,
  cells: readonly AggregatedCell[],
  dxDir: number,
  dyDir: number,
): AggregatedCell {
  let best = current;
  let bestScore = Number.POSITIVE_INFINITY;

  for (const cand of cells) {
    if (cand.key === current.key) continue;
    const dx = cand.cx - current.cx;
    const dy = cand.cy - current.cy;

    const primary = dxDir !== 0 ? dx * dxDir : dy * dyDir;
    if (primary <= 1e-3) continue;
    const secondary = dxDir !== 0 ? Math.abs(dy) : Math.abs(dx);
    const score = primary + secondary * 2.5;
    if (score < bestScore) {
      bestScore = score;
      best = cand;
    }
  }
  return best;
}