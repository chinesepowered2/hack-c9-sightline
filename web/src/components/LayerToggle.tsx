import { useRef } from 'react';
import type { KeyboardEvent } from 'react';
import type { LayerType } from '../data/types';

export interface LayerToggleProps {
  readonly value: LayerType;
  readonly onChange: (next: LayerType) => void;
}

const LAYER_OPTIONS: readonly {
  readonly id: LayerType;
  readonly title: string;
  readonly sub: string;
}[] = [
  { id: 'landing', title: 'Landing spots', sub: 'Estimated, confidence ringed (cividis)' },
  { id: 'cast', title: 'Cast positions', sub: 'Exact from feed (viridis)' },
];

export function LayerToggle({ value, onChange }: LayerToggleProps) {
  const btnRefs = useRef<(HTMLButtonElement | null)[]>([]);

  const handleKeyDown = (event: KeyboardEvent<HTMLButtonElement>, index: number): void => {
    const delta =
      event.key === 'ArrowRight' || event.key === 'ArrowDown'
        ? 1
        : event.key === 'ArrowLeft' || event.key === 'ArrowUp'
          ? -1
          : 0;
    if (delta === 0) return;
    event.preventDefault();
    const nextIndex = (index + delta + LAYER_OPTIONS.length) % LAYER_OPTIONS.length;
    const next = LAYER_OPTIONS[nextIndex];
    if (next === undefined) return;
    onChange(next.id);
    btnRefs.current[nextIndex]?.focus();
  };

  return (
    <div className="layer-toggle" role="radiogroup" aria-label="Heatmap layer">
      {LAYER_OPTIONS.map((opt, index) => (
        <button
          key={opt.id}
          ref={(el) => {
            btnRefs.current[index] = el;
          }}
          type="button"
          role="radio"
          aria-checked={value === opt.id}
          tabIndex={value === opt.id ? 0 : -1}
          className={value === opt.id ? 'toggle-card toggle-card-active' : 'toggle-card'}
          onClick={() => onChange(opt.id)}
          onKeyDown={(event) => handleKeyDown(event, index)}
        >
          <span className="toggle-card-title">{opt.title}</span>
          <span className="toggle-card-sub">{opt.sub}</span>
        </button>
      ))}
    </div>
  );
}
