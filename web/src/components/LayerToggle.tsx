import type { LayerType } from '../data/types';

export interface LayerToggleProps {
  readonly value: LayerType;
  readonly onChange: (next: LayerType) => void;
}

export function LayerToggle({ value, onChange }: LayerToggleProps) {
  return (
    <div className="layer-toggle" role="radiogroup" aria-label="Heatmap layer">
      <button
        type="button"
        role="radio"
        aria-checked={value === 'landing'}
        className={value === 'landing' ? 'toggle-card toggle-card-active' : 'toggle-card'}
        onClick={() => onChange('landing')}
      >
        <span className="toggle-card-title">Landing spots</span>
        <span className="toggle-card-sub">Estimated, confidence ringed (cividis)</span>
      </button>
      <button
        type="button"
        role="radio"
        aria-checked={value === 'cast'}
        className={value === 'cast' ? 'toggle-card toggle-card-active' : 'toggle-card'}
        onClick={() => onChange('cast')}
      >
        <span className="toggle-card-title">Cast positions</span>
        <span className="toggle-card-sub">Exact from feed (viridis)</span>
      </button>
    </div>
  );
}
