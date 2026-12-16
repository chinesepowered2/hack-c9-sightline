import { useRef } from 'react';
import type { KeyboardEvent } from 'react';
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
    const nextIndex = (index + delta + PHASE_OPTIONS.length) % PHASE_OPTIONS.length;
    const next = PHASE_OPTIONS[nextIndex];
    if (next === undefined) return;
    onChange(next.id);
    btnRefs.current[nextIndex]?.focus();
  };

  return (
    <div className="segmented-control" role="radiogroup" aria-label="Round phase">
      {PHASE_OPTIONS.map((opt, index) => (
        <button
          key={opt.id}
          ref={(el) => {
            btnRefs.current[index] = el;
          }}
          type="button"
          role="radio"
          aria-checked={value === opt.id}
          tabIndex={value === opt.id ? 0 : -1}
          className={value === opt.id ? 'seg-btn seg-btn-active' : 'seg-btn'}
          onClick={() => onChange(opt.id)}
          onKeyDown={(event) => handleKeyDown(event, index)}
        >
          {opt.label}
        </button>
      ))}
    </div>
  );
}
