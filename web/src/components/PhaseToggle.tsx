import type { PhaseFilter } from '../data/types';

export interface PhaseToggleProps {
  readonly value: PhaseFilter;
  readonly onChange: (next: PhaseFilter) => void;
}

const PHASE_OPTIONS: readonly { readonly id: PhaseFilter; readonly label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'pre', label: 'Pre-plant' },
  { id: 'post', label: 'Post-plant' },
];

export function PhaseToggle({ value, onChange }: PhaseToggleProps) {
  return (
    <div className="segmented-control" role="radiogroup" aria-label="Round phase">
      {PHASE_OPTIONS.map((opt) => (
        <button
          key={opt.id}
          type="button"
          role="radio"
          aria-checked={value === opt.id}
          className={value === opt.id ? 'seg-btn seg-btn-active' : 'seg-btn'}
          onClick={() => onChange(opt.id)}
        >
          {opt.label}
        </button>
      ))}
    </div>
  );
}
