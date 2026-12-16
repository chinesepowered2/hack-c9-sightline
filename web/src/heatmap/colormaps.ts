export type ColormapName = 'viridis' | 'cividis';

export type Rgb = readonly [number, number, number];

const VIRIDIS_STOPS: readonly Rgb[] = [
  [68, 1, 84],
  [72, 23, 105],
  [71, 44, 122],
  [64, 65, 134],
  [56, 85, 140],
  [47, 103, 142],
  [39, 121, 142],
  [32, 138, 141],
  [31, 155, 137],
  [45, 172, 127],
  [72, 188, 112],
  [108, 203, 93],
  [149, 215, 70],
  [192, 224, 48],
  [231, 229, 32],
  [253, 231, 37],
];

const CIVIDIS_STOPS: readonly Rgb[] = [
  [0, 32, 77],
  [0, 42, 102],
  [25, 56, 108],
  [51, 69, 109],
  [72, 82, 109],
  [91, 95, 110],
  [109, 108, 113],
  [126, 121, 117],
  [143, 135, 121],
  [161, 149, 122],
  [179, 164, 121],
  [198, 180, 116],
  [217, 196, 107],
  [235, 212, 92],
  [248, 224, 71],
  [253, 234, 69],
];

function clamp01(t: number): number {
  if (!Number.isFinite(t)) return 0;
  if (t <= 0) return 0;
  if (t >= 1) return 1;
  return t;
}

export function sampleColormap(name: ColormapName, t: number): Rgb {
  const stops = name === 'viridis' ? VIRIDIS_STOPS : CIVIDIS_STOPS;
  const u = clamp01(t);
  const scaled = u * (stops.length - 1);
  const idx = Math.floor(scaled);
  const nextIdx = Math.min(stops.length - 1, idx + 1);
  const frac = scaled - idx;

  const c0 = stops[idx] ?? stops[0]!;
  const c1 = stops[nextIdx] ?? stops[stops.length - 1]!;

  return [
    Math.round(c0[0] + (c1[0] - c0[0]) * frac),
    Math.round(c0[1] + (c1[1] - c0[1]) * frac),
    Math.round(c0[2] + (c1[2] - c0[2]) * frac),
  ];
}

export function rgbToCss(rgb: Rgb, alpha = 1): string {
  if (alpha >= 1) {
    return `rgb(${rgb[0]}, ${rgb[1]}, ${rgb[2]})`;
  }
  return `rgba(${rgb[0]}, ${rgb[1]}, ${rgb[2]}, ${alpha.toFixed(3)})`;
}

export function relativeLuminance(rgb: Rgb): number {
  const toLinear = (c: number): number => {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * toLinear(rgb[0]) + 0.7152 * toLinear(rgb[1]) + 0.0722 * toLinear(rgb[2]);
}

export function buildGradientCss(name: ColormapName): string {
  const stops: string[] = [];
  for (let i = 0; i <= 8; i += 1) {
    const t = i / 8;
    stops.push(`${rgbToCss(sampleColormap(name, t))} ${Math.round(t * 100)}%`);
  }
  return `linear-gradient(90deg, ${stops.join(', ')})`;
}
