import { formatAbilityLabel } from '../data/abilities';
import type { BundleFacetOptions } from '../data/aggregate';
import type { AbilityGroup, Manifest, RoundType, SideFilter } from '../data/types';
import {
  formatTeamLabel,
  pickMostPlayedMap,
  sortTeamsForSelector,
  type FilterState,
} from '../state/filters';
import { AbilityGroupChips } from './AbilityGroupChips';
import { LayerToggle } from './LayerToggle';
import { PhaseToggle } from './PhaseToggle';
import { TimeSlider } from './TimeSlider';

export interface FilterRailProps {
  readonly manifest: Manifest;
  readonly filters: FilterState;
  readonly facets: BundleFacetOptions;
  readonly onChange: (updater: (prev: FilterState) => FilterState) => void;
  readonly onReset: () => void;
}

const SIDE_OPTIONS: readonly { readonly id: SideFilter; readonly label: string }[] = [
  { id: 'defender', label: 'Defense' },
  { id: 'attacker', label: 'Attack' },
  { id: 'all', label: 'All' },
];

const ROUND_TYPE_OPTIONS: readonly { readonly id: RoundType; readonly label: string }[] = [
  { id: 'pistol', label: 'Pistol' },
  { id: 'eco', label: 'Eco' },
  { id: 'half', label: 'Half' },
  { id: 'full', label: 'Full' },
];

function capitalize(value: string): string {
  return value.length > 0 ? value[0]!.toUpperCase() + value.slice(1) : value;
}

export function FilterRail({ manifest, filters, facets, onChange, onReset }: FilterRailProps) {
  const sortedTeams = sortTeamsForSelector(manifest.teams);
  const teamById = new Map(manifest.teams.map((t) => [t.team_id, t]));
  const currentTeam = teamById.get(filters.teamId);
  const availableMaps = currentTeam ? currentTeam.maps : Object.keys(manifest.maps).sort();

  const handleTeamChange = (nextTeamId: string): void => {
    const nextTeam = teamById.get(nextTeamId);
    onChange((prev) => {
      const nextMap =
        nextTeam !== undefined && nextTeam.maps.includes(prev.map)
          ? prev.map
          : nextTeam !== undefined
            ? pickMostPlayedMap(nextTeam, manifest)
            : prev.map;
      return {
        ...prev,
        teamId: nextTeamId,
        map: nextMap,
        abilities: [],
        playerId: undefined,
        agent: undefined,
        patch: undefined,
        event: undefined,
        year: undefined,
        opponent: undefined,
      };
    });
  };

  const handleToggleGroup = (group: AbilityGroup): void => {
    onChange((prev) => {
      const exists = prev.abilityGroups.includes(group);
      const nextGroups = exists
        ? prev.abilityGroups.filter((g) => g !== group)
        : [...prev.abilityGroups, group];
      return { ...prev, abilityGroups: nextGroups, abilities: [] };
    });
  };

  const handleToggleAbility = (ability: string): void => {
    onChange((prev) => {
      const exists = prev.abilities.includes(ability);
      const nextAbilities = exists
        ? prev.abilities.filter((a) => a !== ability)
        : [...prev.abilities, ability];
      return { ...prev, abilities: nextAbilities };
    });
  };

  const handleToggleRoundType = (rt: RoundType): void => {
    onChange((prev) => {
      const exists = prev.roundTypes.includes(rt);
      const nextRt = exists
        ? prev.roundTypes.filter((item) => item !== rt)
        : [...prev.roundTypes, rt];
      return { ...prev, roundTypes: nextRt };
    });
  };

  return (
    <aside className="filter-rail" aria-label="Scouting filters">
      <div className="rail-header">
        <h2 className="rail-title">Filters</h2>
        <button type="button" className="btn-link" onClick={onReset}>
          Reset defaults
        </button>
      </div>

      <details className="rail-section" open>
        <summary className="rail-summary">Team and Map</summary>
        <div className="rail-body">
          <label className="field-label" htmlFor="filter-team">
            Team ({manifest.teams.length})
          </label>
          <select
            id="filter-team"
            className="field-select"
            value={filters.teamId}
            onChange={(e) => handleTeamChange(e.target.value)}
          >
            {sortedTeams.map((team) => (
              <option key={team.team_id} value={team.team_id}>
                {formatTeamLabel(team)} [{team.n_rounds} rds, {team.n_matches}m]
              </option>
            ))}
          </select>

          <label className="field-label" htmlFor="filter-map">
            Map ({availableMaps.length})
          </label>
          <select
            id="filter-map"
            className="field-select"
            value={filters.map}
            onChange={(e) =>
              onChange((prev) => ({
                ...prev,
                map: e.target.value,
                abilities: [],
                playerId: undefined,
                agent: undefined,
              }))
            }
          >
            {availableMaps.map((mname) => {
              const info = manifest.maps[mname];
              const suffix = info ? ` (${info.n_rounds} rds, ${info.n_matches}m)` : '';
              return (
                <option key={mname} value={mname}>
                  {capitalize(mname)}
                  {suffix}
                </option>
              );
            })}
          </select>

          <span className="field-label">Side</span>
          <div className="segmented-control" role="radiogroup" aria-label="Side">
            {SIDE_OPTIONS.map((opt) => (
              <button
                key={opt.id}
                type="button"
                role="radio"
                aria-checked={filters.side === opt.id}
                className={filters.side === opt.id ? 'seg-btn seg-btn-active' : 'seg-btn'}
                onClick={() => onChange((prev) => ({ ...prev, side: opt.id }))}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
      </details>

      <details className="rail-section" open>
        <summary className="rail-summary">Heatmap Layer</summary>
        <div className="rail-body">
          <LayerToggle
            value={filters.layer}
            onChange={(layer) => onChange((prev) => ({ ...prev, layer }))}
          />
        </div>
      </details>

      <details className="rail-section" open>
        <summary className="rail-summary">Utility Groups and Abilities</summary>
        <div className="rail-body">
          <AbilityGroupChips
            selected={filters.abilityGroups}
            counts={facets.abilityGroupCounts}
            onToggle={handleToggleGroup}
          />

          {facets.abilities.length > 0 ? (
            <div className="ability-picker">
              <div className="ability-picker-header">
                <span className="field-label">Specific abilities ({facets.abilities.length})</span>
                {filters.abilities.length > 0 ? (
                  <button
                    type="button"
                    className="btn-link"
                    onClick={() => onChange((prev) => ({ ...prev, abilities: [] }))}
                  >
                    Clear
                  </button>
                ) : null}
              </div>
              <div className="ability-list">
                {facets.abilities.map((ab) => {
                  const checked = filters.abilities.includes(ab);
                  return (
                    <label key={ab} className="check-item">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => handleToggleAbility(ab)}
                      />
                      <span>{formatAbilityLabel(ab)}</span>
                    </label>
                  );
                })}
              </div>
            </div>
          ) : null}
        </div>
      </details>

      <details className="rail-section" open>
        <summary className="rail-summary">Time, Phase and Economy</summary>
        <div className="rail-body">
          <span className="field-label">Round phase</span>
          <PhaseToggle
            value={filters.phase}
            onChange={(phase) => onChange((prev) => ({ ...prev, phase }))}
          />

          <span className="field-label">Round time window</span>
          <TimeSlider
            tMin={filters.tMin}
            tMax={filters.tMax}
            onChange={(tMin, tMax) => onChange((prev) => ({ ...prev, tMin, tMax }))}
          />

          <span className="field-label">Round type (empty = all)</span>
          <div className="chip-grid" role="group" aria-label="Round types">
            {ROUND_TYPE_OPTIONS.map((rt) => {
              const active = filters.roundTypes.includes(rt.id);
              return (
                <button
                  key={rt.id}
                  type="button"
                  aria-pressed={active}
                  className={active ? 'chip chip-active' : 'chip'}
                  onClick={() => handleToggleRoundType(rt.id)}
                >
                  {rt.label}
                </button>
              );
            })}
          </div>
        </div>
      </details>

      <details className="rail-section">
        <summary className="rail-summary">Player, Agent and Match Context</summary>
        <div className="rail-body">
          <label className="field-label" htmlFor="filter-player">
            Player ({facets.players.length})
          </label>
          <select
            id="filter-player"
            className="field-select"
            value={filters.playerId ?? ''}
            onChange={(e) =>
              onChange((prev) => ({ ...prev, playerId: e.target.value || undefined }))
            }
          >
            <option value="">All players</option>
            {facets.players.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>

          <label className="field-label" htmlFor="filter-agent">
            Agent ({facets.agents.length})
          </label>
          <select
            id="filter-agent"
            className="field-select"
            value={filters.agent ?? ''}
            onChange={(e) =>
              onChange((prev) => ({ ...prev, agent: e.target.value || undefined }))
            }
          >
            <option value="">All agents</option>
            {facets.agents.map((ag) => (
              <option key={ag} value={ag}>
                {capitalize(ag)}
              </option>
            ))}
          </select>

          <label className="field-label" htmlFor="filter-patch">
            Patch ({facets.patches.length})
          </label>
          <select
            id="filter-patch"
            className="field-select"
            value={filters.patch ?? ''}
            onChange={(e) =>
              onChange((prev) => ({ ...prev, patch: e.target.value || undefined }))
            }
          >
            <option value="">All patches</option>
            {facets.patches.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>

          <label className="field-label" htmlFor="filter-event">
            Event ({facets.events.length})
          </label>
          <select
            id="filter-event"
            className="field-select"
            value={filters.event ?? ''}
            onChange={(e) =>
              onChange((prev) => ({ ...prev, event: e.target.value || undefined }))
            }
          >
            <option value="">All events</option>
            {facets.events.map((ev) => (
              <option key={ev} value={ev}>
                {ev}
              </option>
            ))}
          </select>

          <label className="field-label" htmlFor="filter-year">
            Year ({facets.years.length})
          </label>
          <select
            id="filter-year"
            className="field-select"
            value={filters.year ?? ''}
            onChange={(e) =>
              onChange((prev) => ({ ...prev, year: e.target.value || undefined }))
            }
          >
            <option value="">All years</option>
            {facets.years.map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>

          <label className="field-label" htmlFor="filter-opponent">
            Opponent ({facets.opponents.length})
          </label>
          <select
            id="filter-opponent"
            className="field-select"
            value={filters.opponent ?? ''}
            onChange={(e) =>
              onChange((prev) => ({ ...prev, opponent: e.target.value || undefined }))
            }
          >
            <option value="">All opponents</option>
            {facets.opponents.map((oppId) => {
              const oppTeam = teamById.get(oppId);
              return (
                <option key={oppId} value={oppId}>
                  {oppTeam ? oppTeam.name : `Team ${oppId}`}
                </option>
              );
            })}
          </select>
        </div>
      </details>

      <details className="rail-section" open>
        <summary className="rail-summary">Sample Policy</summary>
        <div className="rail-body">
          <div className="slider-row">
            <label className="field-label" htmlFor="filter-min-sample">
              Min sample
            </label>
            <input
              id="filter-min-sample"
              type="number"
              className="field-number"
              min={1}
              max={100}
              value={filters.minSample}
              onChange={(e) => {
                const n = Number(e.target.value);
                if (Number.isFinite(n) && n >= 1) {
                  onChange((prev) => ({ ...prev, minSample: Math.min(100, Math.round(n)) }));
                }
              }}
            />
            <span className="slider-val">rds</span>
          </div>

          <label className="check-item">
            <input
              type="checkbox"
              checked={filters.includeLowSample}
              onChange={(e) =>
                onChange((prev) => ({ ...prev, includeLowSample: e.target.checked }))
              }
            />
            <span>Include low-sample groups (&lt;{filters.minSample} rds) in heatmap</span>
          </label>
        </div>
      </details>
    </aside>
  );
}
