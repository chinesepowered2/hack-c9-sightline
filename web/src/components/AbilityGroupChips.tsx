import { ABILITY_GROUP_LABELS, ABILITY_GROUP_ORDER } from '../data/abilities';
import type { AbilityGroup } from '../data/types';

export interface AbilityGroupChipsProps {
  readonly selected: readonly AbilityGroup[];
  readonly counts: Readonly<Record<AbilityGroup, number>>;
  readonly onToggle: (group: AbilityGroup) => void;
}

export function AbilityGroupChips({ selected, counts, onToggle }: AbilityGroupChipsProps) {
  return (
    <div className="chip-grid" role="group" aria-label="Utility ability groups">
      {ABILITY_GROUP_ORDER.map((group) => {
        const isSelected = selected.includes(group);
        const count = counts[group] ?? 0;
        return (
          <button
            key={group}
            type="button"
            aria-pressed={isSelected}
            className={isSelected ? 'chip chip-active' : 'chip'}
            onClick={() => onToggle(group)}
          >
            <span>{ABILITY_GROUP_LABELS[group]}</span>
            <span className="chip-count">{count}</span>
          </button>
        );
      })}
    </div>
  );
}
