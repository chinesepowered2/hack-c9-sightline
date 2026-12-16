import type { AggregatedCell } from '../data/aggregate';
import type {
  Bounds,
  Callout,
  Fingerprint,
  LayerType,
  MapDensity,
  OpWindowCluster,
} from '../data/types';
import { rgbToCss, sampleColormap } from './colormaps';
import { computeDrawRect, mapToCanvas, xScale, yScale, type DrawRect } from './coords';

export interface RenderHeatmapOptions {
  readonly canvas: HTMLCanvasElement;
  readonly width: number;
  readonly height: number;
  readonly dpr: number;
  readonly density: MapDensity;
  readonly callouts: readonly Callout[];
  readonly bounds: Bounds;
  readonly widthBins: number;
  readonly layer: LayerType;
  readonly cells: readonly AggregatedCell[];
  readonly maxWeight: number;
  readonly selectedFingerprint: Fingerprint | null;
  readonly focusedCellKey: string | null;
  readonly hoveredCellKey: string | null;
}

interface PlacedLabel {
  readonly x: number;
  readonly y: number;
  readonly w: number;
  readonly h: number;
}

function overlaps(a: PlacedLabel, b: PlacedLabel): boolean {
  return !(a.x + a.w < b.x || b.x + b.w < a.x || a.y + a.h < b.y || b.y + b.h < a.y);
}

function drawDensityBase(
  ctx: CanvasRenderingContext2D,
  density: MapDensity,
  rect: DrawRect,
): void {
  const { width, height, values } = density;
  if (width <= 0 || height <= 0) return;

  const cellW = rect.width / width;
  const cellH = rect.height / height;

  for (let iy = 0; iy < height; iy += 1) {
    const drawRow = height - 1 - iy;
    const py = rect.y + drawRow * cellH;
    const rowOffset = iy * width;

    for (let ix = 0; ix < width; ix += 1) {
      const raw = values[rowOffset + ix] ?? 0;
      if (raw <= 0) continue;
      const t = Math.pow(raw / 255, 0.78);
      const r = Math.round(16 + t * 52);
      const g = Math.round(30 + t * 68);
      const b = Math.round(54 + t * 84);
      ctx.fillStyle = `rgb(${r}, ${g}, ${b})`;
      ctx.fillRect(rect.x + ix * cellW, py, cellW + 0.45, cellH + 0.45);
    }
  }
}

function drawGridFrame(ctx: CanvasRenderingContext2D, rect: DrawRect): void {
  ctx.strokeStyle = 'rgba(148, 163, 184, 0.16)';
  ctx.lineWidth = 1;
  ctx.strokeRect(rect.x, rect.y, rect.width, rect.height);
}

function drawHeatCells(
  ctx: CanvasRenderingContext2D,
  cells: readonly AggregatedCell[],
  maxWeight: number,
  bounds: Bounds,
  widthBins: number,
  layer: LayerType,
  rect: DrawRect,
  focusedCellKey: string | null,
  hoveredCellKey: string | null,
): void {
  if (cells.length === 0 || maxWeight <= 0 || widthBins <= 0) return;

  const colormap = layer === 'cast' ? 'viridis' : 'cividis';
  const cellSize = rect.width / widthBins;
  const half = cellSize / 2;

  for (const cell of cells) {
    const norm = Math.max(0, Math.min(1, cell.weightSum / maxWeight));
    const color = sampleColormap(colormap, 0.14 + norm * 0.86);
    const alpha = 0.34 + norm * 0.62;
    const pos = mapToCanvas(cell.cx, cell.cy, bounds, rect);
    const spotRadius = Math.max(cellSize * 0.86, 5.5);

    const grad = ctx.createRadialGradient(
      pos.px,
      pos.py,
      Math.max(1, cellSize * 0.14),
      pos.px,
      pos.py,
      spotRadius,
    );
    grad.addColorStop(0, rgbToCss(color, alpha));
    grad.addColorStop(0.58, rgbToCss(color, alpha * 0.68));
    grad.addColorStop(1, rgbToCss(color, 0));

    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.arc(pos.px, pos.py, spotRadius, 0, Math.PI * 2);
    ctx.fill();

    if (layer === 'landing' && cell.meanConfidence < 0.5) {
      ctx.save();
      ctx.strokeStyle = 'rgba(248, 250, 252, 0.85)';
      ctx.lineWidth = 1.25;
      ctx.setLineDash([3, 2]);
      ctx.beginPath();
      ctx.arc(pos.px, pos.py, Math.max(cellSize * 0.62, 5.5), 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();
    }

    if (cell.key === hoveredCellKey || cell.key === focusedCellKey) {
      ctx.save();
      ctx.strokeStyle = cell.key === focusedCellKey ? '#f8fafc' : '#38bdf8';
      ctx.lineWidth = 2;
      ctx.strokeRect(pos.px - half - 1, pos.py - half - 1, cellSize + 2, cellSize + 2);
      ctx.restore();
    }
  }
}

function drawFingerprintMarker(
  ctx: CanvasRenderingContext2D,
  fp: Fingerprint,
  bounds: Bounds,
  rect: DrawRect,
): void {
  const pos = mapToCanvas(fp.cx, fp.cy, bounds, rect);
  const rx = Math.max(14, Math.min(48, fp.spread_cm * xScale(bounds, rect)));
  const ry = Math.max(14, Math.min(48, fp.spread_cm * yScale(bounds, rect)));
  const radius = Math.max(rx, ry);

  ctx.save();
  ctx.strokeStyle = '#38bdf8';
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.ellipse(pos.px, pos.py, rx, ry, 0, 0, Math.PI * 2);
  ctx.stroke();

  ctx.fillStyle = 'rgba(56, 189, 248, 0.14)';
  ctx.fill();

  ctx.fillStyle = '#38bdf8';
  ctx.beginPath();
  ctx.arc(pos.px, pos.py, 4, 0, Math.PI * 2);
  ctx.fill();

  const badge = `n=${fp.n_rounds}/${fp.denom_rounds}`;
  ctx.font = '600 11px "IBM Plex Mono", monospace';
  const tw = ctx.measureText(badge).width;
  const bx = Math.min(rect.x + rect.width - tw - 12, Math.max(rect.x + 4, pos.px + radius + 6));
  const by = Math.max(rect.y + 18, pos.py - 6);

  ctx.fillStyle = 'rgba(15, 23, 42, 0.92)';
  ctx.fillRect(bx - 4, by - 12, tw + 8, 17);
  ctx.strokeStyle = '#38bdf8';
  ctx.lineWidth = 1;
  ctx.strokeRect(bx - 4, by - 12, tw + 8, 17);
  ctx.fillStyle = '#e0f2fe';
  ctx.fillText(badge, bx, by);
  ctx.restore();
}

function drawCallouts(
  ctx: CanvasRenderingContext2D,
  callouts: readonly Callout[],
  bounds: Bounds,
  rect: DrawRect,
): void {
  if (callouts.length === 0) return;

  ctx.save();
  ctx.font = '500 11px "IBM Plex Sans", sans-serif';
  ctx.textBaseline = 'middle';

  const placed: PlacedLabel[] = [];
  const offsets: readonly (readonly [number, number])[] = [
    [0, -10],
    [0, 14],
    [14, 0],
    [-14, 0],
    [14, -14],
    [-14, 14],
  ];

  for (const callout of callouts) {
    const pos = mapToCanvas(callout.cx, callout.cy, bounds, rect);
    const label = callout.label;
    const tw = ctx.measureText(label).width;
    const th = 14;

    let chosenX = pos.px - tw / 2;
    let chosenY = pos.py - 10;

    for (const [ox, oy] of offsets) {
      const candX = Math.max(rect.x + 4, Math.min(rect.x + rect.width - tw - 4, pos.px + ox - tw / 2));
      const candY = Math.max(rect.y + 10, Math.min(rect.y + rect.height - 10, pos.py + oy));
      const box: PlacedLabel = { x: candX - 3, y: candY - th / 2, w: tw + 6, h: th };
      if (!placed.some((p) => overlaps(p, box))) {
        chosenX = candX;
        chosenY = candY;
        placed.push(box);
        break;
      }
    }

    ctx.fillStyle = 'rgba(15, 23, 42, 0.72)';
    ctx.fillRect(chosenX - 3, chosenY - 7, tw + 6, 14);
    ctx.fillStyle = callout.kind === 'site' ? 'rgba(226, 232, 240, 0.9)' : 'rgba(148, 163, 184, 0.85)';
    ctx.fillText(label, chosenX, chosenY);
  }
  ctx.restore();
}

export function renderHeatmapCanvas(opts: RenderHeatmapOptions): DrawRect {
  const { canvas, width, height, dpr } = opts;
  const targetW = Math.max(1, Math.round(width * dpr));
  const targetH = Math.max(1, Math.round(height * dpr));
  if (canvas.width !== targetW || canvas.height !== targetH) {
    canvas.width = targetW;
    canvas.height = targetH;
  }

  const ctx = canvas.getContext('2d');
  const rect = computeDrawRect(width, height, 20, opts.bounds);
  if (ctx === null) {
    return rect;
  }

  ctx.save();
  ctx.scale(dpr, dpr);

  ctx.fillStyle = '#070d19';
  ctx.fillRect(0, 0, width, height);

  drawDensityBase(ctx, opts.density, rect);
  drawGridFrame(ctx, rect);
  drawHeatCells(
    ctx,
    opts.cells,
    opts.maxWeight,
    opts.bounds,
    opts.widthBins,
    opts.layer,
    rect,
    opts.focusedCellKey,
    opts.hoveredCellKey,
  );
  drawCallouts(ctx, opts.callouts, opts.bounds, rect);

  if (opts.selectedFingerprint !== null) {
    drawFingerprintMarker(ctx, opts.selectedFingerprint, opts.bounds, rect);
  }

  ctx.restore();
  return rect;
}

export interface RenderOpSetupOptions {
  readonly canvas: HTMLCanvasElement;
  readonly width: number;
  readonly height: number;
  readonly dpr: number;
  readonly density: MapDensity;
  readonly callouts: readonly Callout[];
  readonly bounds: Bounds;
  readonly clusters: readonly OpWindowCluster[];
  readonly selectedIndex: number | null;
}

export function renderOpSetupCanvas(opts: RenderOpSetupOptions): DrawRect {
  const { canvas, width, height, dpr } = opts;
  const targetW = Math.max(1, Math.round(width * dpr));
  const targetH = Math.max(1, Math.round(height * dpr));
  if (canvas.width !== targetW || canvas.height !== targetH) {
    canvas.width = targetW;
    canvas.height = targetH;
  }

  const ctx = canvas.getContext('2d');
  const rect = computeDrawRect(width, height, 20, opts.bounds);
  if (ctx === null) {
    return rect;
  }

  ctx.save();
  ctx.scale(dpr, dpr);
  ctx.fillStyle = '#070d19';
  ctx.fillRect(0, 0, width, height);

  drawDensityBase(ctx, opts.density, rect);
  drawGridFrame(ctx, rect);
  drawCallouts(ctx, opts.callouts, opts.bounds, rect);

  const maxStretches = opts.clusters.reduce((acc, c) => Math.max(acc, c.n_stretches), 1);

  opts.clusters.forEach((cluster, idx) => {
    const pos = mapToCanvas(cluster.cx, cluster.cy, opts.bounds, rect);
    const ratio = Math.max(0.25, Math.min(1, cluster.n_stretches / maxStretches));
    const radius = 10 + ratio * 16;
    const isAgg = cluster.aggression === 'aggressive_forward';
    const baseColor = sampleColormap('cividis', isAgg ? 0.92 : 0.34);
    const isSelected = opts.selectedIndex === idx;

    const halo = ctx.createRadialGradient(pos.px, pos.py, 2, pos.px, pos.py, radius * 1.6);
    halo.addColorStop(0, rgbToCss(baseColor, 0.45));
    halo.addColorStop(1, rgbToCss(baseColor, 0));
    ctx.fillStyle = halo;
    ctx.beginPath();
    ctx.arc(pos.px, pos.py, radius * 1.6, 0, Math.PI * 2);
    ctx.fill();

    ctx.save();
    ctx.fillStyle = rgbToCss(baseColor, 0.88);
    ctx.strokeStyle = isSelected ? '#f8fafc' : isAgg ? '#fde68a' : '#93c5fd';
    ctx.lineWidth = isSelected ? 3 : 1.75;

    if (isAgg) {
      ctx.beginPath();
      ctx.moveTo(pos.px, pos.py - radius);
      ctx.lineTo(pos.px + radius, pos.py);
      ctx.lineTo(pos.px, pos.py + radius);
      ctx.lineTo(pos.px - radius, pos.py);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    } else {
      ctx.beginPath();
      ctx.arc(pos.px, pos.py, radius, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    }

    const label = `${Math.round(cluster.share * 100)}% (n=${cluster.n_rounds} rounds)`;
    ctx.font = '600 11px "IBM Plex Mono", monospace';
    const tw = ctx.measureText(label).width;
    const bx = Math.min(rect.x + rect.width - tw - 10, Math.max(rect.x + 6, pos.px + radius + 6));
    const by = Math.max(rect.y + 18, Math.min(rect.y + rect.height - 8, pos.py + 4));

    ctx.fillStyle = 'rgba(15, 23, 42, 0.92)';
    ctx.fillRect(bx - 4, by - 12, tw + 8, 17);
    ctx.strokeStyle = isSelected ? '#f8fafc' : rgbToCss(baseColor, 0.8);
    ctx.lineWidth = 1;
    ctx.strokeRect(bx - 4, by - 12, tw + 8, 17);
    ctx.fillStyle = '#f8fafc';
    ctx.fillText(label, bx, by);
    ctx.restore();
  });

  ctx.restore();
  return rect;
}
